from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Exists, Max, OuterRef
from django.utils import timezone

from .models import Activity, Grade, Module, PrazoIndividual, Submission
from .services_notas import peso_bloqueado, peso_para_nova_atividade
from .services_questoes import validar_publicacao_questoes

RESULTADO_EXCLUIDA = "excluida"
RESULTADO_DESATIVADA = "desativada"

# Status possíveis de uma atividade para o aluno; usados também na validação do filtro da listagem global.
STATUS_ATIVIDADE_ALUNO = (
    "pendente",
    "em_andamento",
    "entregue",
    "atraso",
    "atrasada_aguardando_decisao",
    "concluida",
)

# Campos que o professor pode informar; o restante (turma, módulo, publicação) é controlado pelos services.
CAMPOS_EDITAVEIS = (
    "titulo",
    "descricao",
    "tipo",
    "pontuada",
    "peso",
    "data_inicio",
    "data_entrega",
    "max_revisoes",
    "quantidade_sorteio",
    "modo_recuperacao",
    "ativo",
)


def _filtrar_campos(dados):
    return {campo: dados[campo] for campo in CAMPOS_EDITAVEIS if campo in dados}


def _validar_modulo_da_turma(turma, modulo):
    if modulo.turma_id != turma.id:
        raise ValidationError("O módulo não pertence a esta turma.")

    if not modulo.ativo:
        raise ValidationError("O módulo está inativo.")


def criar_modulo(turma, nome):
    """Cria um módulo no fim da sequência de módulos da turma."""
    nome = (nome or "").strip()
    if not nome:
        raise ValidationError("O nome do módulo é obrigatório.")

    try:
        with transaction.atomic():
            maior_ordem = turma.modulos.aggregate(
                maior=Max("ordem"))["maior"] or 0
            return Module.objects.create(
                turma=turma,
                nome=nome,
                ordem=maior_ordem + 1,
            )
    except IntegrityError as exc:
        raise ValidationError(
            "Não foi possível criar o módulo. Tente novamente.") from exc


def desativar_modulo(modulo):
    """Desativa o módulo, desde que não tenha atividades ativas."""
    if modulo.atividades.filter(ativo=True).exists():
        raise ValidationError(
            "Não é possível desativar um módulo com atividades ativas.")

    modulo.ativo = False
    modulo.save(update_fields=["ativo", "updated_at"])
    return modulo


def criar_atividade(turma, modulo, dados):
    """Cria uma atividade não publicada, definindo o peso conforme o critério do módulo."""
    campos = _filtrar_campos(dados)
    tipo = campos.get("tipo")

    if tipo not in dict(Activity.TIPOS_ATIVIDADE):
        raise ValidationError("Informe um tipo de atividade válido.")

    peso_informado = campos.pop("peso", None)

    with transaction.atomic():
        # O bloqueio evita que duas criações simultâneas ultrapassem os 10 pontos do módulo.
        modulo = Module.objects.select_for_update().get(pk=modulo.pk)
        _validar_modulo_da_turma(turma, modulo)

        peso = peso_para_nova_atividade(
            modulo,
            tipo,
            campos.get("pontuada", True),
            peso_informado,
            ativa=campos.get("ativo", True),
        )

        atividade = Activity(
            turma=turma,
            modulo=modulo,
            peso=peso,
            publicado=False,
            **campos,
        )
        atividade.full_clean()
        atividade.save()

    return atividade


def atualizar_atividade(atividade, dados):
    """Atualiza a atividade; tipo e módulo são imutáveis e o peso trava após haver notas."""
    campos = _filtrar_campos(dados)

    if campos.pop("tipo", atividade.tipo) != atividade.tipo:
        raise ValidationError(
            "O tipo da atividade não pode ser alterado depois de criada.")

    pontuada = campos.get("pontuada", atividade.pontuada)
    peso_informado = campos.pop("peso", None)
    if peso_informado is None and pontuada:
        peso_informado = atividade.peso

    with transaction.atomic():
        modulo = Module.objects.select_for_update().get(pk=atividade.modulo_id)

        novo_peso = peso_para_nova_atividade(
            modulo,
            atividade.tipo,
            pontuada,
            peso_informado,
            atividade_id=atividade.pk,
            ativa=campos.get("ativo", atividade.ativo),
        )

        mudou_pontuacao = (
            novo_peso != atividade.peso or pontuada != atividade.pontuada
        )
        if mudou_pontuacao and peso_bloqueado(atividade):
            raise ValidationError(
                "O peso e a pontuação não podem ser alterados depois que há notas lançadas."
            )

        for campo, valor in campos.items():
            setattr(atividade, campo, valor)
        atividade.peso = novo_peso

        atividade.full_clean()
        atividade.save()

    return atividade


def publicar_atividade(atividade):
    """Torna a atividade visível aos alunos, validando que ela está pronta."""
    if not atividade.ativo or not atividade.modulo.ativo:
        raise ValidationError("Atividades inativas não podem ser publicadas.")

    if atividade.publicado:
        raise ValidationError("A atividade já está publicada.")

    if atividade.pontuada and atividade.peso is None:
        raise ValidationError("A atividade pontuada precisa ter um peso.")

    if atividade.tipo in Activity.TIPOS_COM_QUESTOES:
        validar_publicacao_questoes(atividade)

    atividade.full_clean()
    atividade.publicado = True
    atividade.save(update_fields=["publicado", "updated_at"])
    return atividade


def desativar_ou_excluir_atividade(atividade):
    """Exclui a atividade sem histórico; caso contrário apenas a desativa."""
    if peso_bloqueado(atividade):
        atividade.ativo = False
        atividade.save(update_fields=["ativo", "updated_at"])
        return RESULTADO_DESATIVADA

    atividade.delete()
    return RESULTADO_EXCLUIDA


def calcular_status_lote(atividades, aluno):
    """Calcula status e nota em lote, com uma consulta por tipo de dado."""
    atividades = list(atividades)
    if not atividades:
        return {}

    atividade_ids = [atividade.pk for atividade in atividades]
    submissions = Submission.objects.filter(
        atividade_id__in=atividade_ids,
        aluno=aluno,
    ).order_by("-tentativa")
    grades = Grade.objects.filter(
        atividade_id__in=atividade_ids,
        aluno=aluno,
        ativo=True,
    )

    submissao_por_atividade = {}
    for submission in submissions:
        submissao_por_atividade.setdefault(
            submission.atividade_id,
            submission,
        )

    nota_por_atividade = {
        grade.atividade_id: grade
        for grade in grades
    }
    prazos_por_atividade = {
        prazo.atividade_id: prazo.nova_data_entrega
        for prazo in PrazoIndividual.objects.filter(
            atividade_id__in=atividade_ids,
            aluno=aluno,
        )
    }
    hoje = timezone.localdate()

    resultado = {}
    for atividade in atividades:
        submission = submissao_por_atividade.get(atividade.pk)
        grade = nota_por_atividade.get(atividade.pk)

        prazo = prazos_por_atividade.get(
            atividade.pk,
            atividade.data_entrega,
        )

        if grade is not None:
            status = "concluida"
        elif (
            submission is not None
            and submission.status == Submission.STATUS_ENTREGUE
            and submission.atrasada
            and submission.decisao_atraso == Submission.DECISAO_PENDENTE
        ):
            status = "atrasada_aguardando_decisao"
        elif (
            submission is not None
            and submission.status == Submission.STATUS_ENTREGUE
        ):
            status = "entregue"
        elif (
            submission is not None
            and submission.status == Submission.STATUS_EM_ANDAMENTO
        ):
            status = "em_andamento"
        elif prazo is not None and hoje > prazo:
            status = "atraso"
        else:
            status = "pendente"

        resultado[atividade.pk] = {
            "status": status,
            "nota": grade.valor if grade is not None else None,
            "submission": submission,
            "prazo_efetivo": prazo,
        }
    return resultado


def filtrar_atividades_por_status(atividades, dados_status, status):
    """Mantém apenas as atividades cujo status calculado em lote é o informado."""
    return [
        atividade
        for atividade in atividades
        if dados_status[atividade.pk]["status"] == status
    ]


def contar_entregas_por_atividade(atividade_ids):
    """Conta, em duas consultas, os alunos com entrega concluída e os que ainda aguardam nota."""
    atividade_ids = list(atividade_ids)
    contagens = {
        atividade_id: {"total_entregas": 0, "entregas_a_corrigir": 0}
        for atividade_id in atividade_ids
    }
    if not atividade_ids:
        return contagens

    entregues = Submission.objects.filter(
        atividade_id__in=atividade_ids,
        status=Submission.STATUS_ENTREGUE,
    )
    totais = (
        entregues.order_by()
        .values_list("atividade_id")
        .annotate(total=Count("aluno", distinct=True))
    )
    for atividade_id, total in totais:
        contagens[atividade_id]["total_entregas"] = total

    sem_nota = entregues.filter(
        ~Exists(
            Grade.objects.filter(
                aluno=OuterRef("aluno"),
                atividade=OuterRef("atividade"),
                ativo=True,
            )
        )
    )
    pendentes = (
        sem_nota.order_by()
        .values_list("atividade_id")
        .annotate(total=Count("aluno", distinct=True))
    )
    for atividade_id, total in pendentes:
        contagens[atividade_id]["entregas_a_corrigir"] = total
    return contagens


def agrupar_atividades_por_abas(atividades, aluno):
    """Agrupa atividades em pendentes e concluídas usando dados em lote."""
    atividades = list(atividades)
    dados = calcular_status_lote(atividades, aluno)
    pendentes = []
    concluidas = []
    for atividade in atividades:
        item = dados[atividade.pk]
        if item["status"] == "concluida":
            concluidas.append(atividade)
        else:
            pendentes.append(atividade)
    return {
        "pendentes": pendentes,
        "concluidas": concluidas,
    }


def listar_atividades_pendentes(atividades, aluno):
    """Retorna apenas as atividades ainda não concluídas."""
    return agrupar_atividades_por_abas(atividades, aluno)["pendentes"]


def listar_atividades_concluidas(atividades, aluno):
    """Retorna apenas as atividades já concluídas por Grade."""
    return agrupar_atividades_por_abas(atividades, aluno)["concluidas"]


def obter_resumo_atividades_turma(turma):
    """Resume quantidade de atividades e entregas da turma para o professor."""
    atividades = Activity.objects.filter(
        turma=turma,
        ativo=True,
    )
    return {
        "total": atividades.count(),
        "publicadas": atividades.filter(publicado=True).count(),
        "pendentes_publicacao": atividades.filter(publicado=False).count(),
        "entregas": Submission.objects.filter(
            atividade__turma=turma,
        ).count(),
        "entregas_concluidas": Submission.objects.filter(
            atividade__turma=turma,
            status=Submission.STATUS_ENTREGUE,
        ).count(),
    }


def obter_resumo_aluno(aluno, turma=None):
    """Resume pendências, conclusões e próximos prazos do aluno."""
    atividades = Activity.objects.filter(
        ativo=True,
        publicado=True,
        turma__enrollments__aluno=aluno,
        turma__enrollments__ativo=True,
    )
    if turma is not None:
        atividades = atividades.filter(turma=turma)
    atividades = list(atividades.distinct())
    dados = calcular_status_lote(atividades, aluno)

    pendentes = [
        atividade
        for atividade in atividades
        if dados[atividade.pk]["status"] != "concluida"
    ]
    concluidas = [
        atividade
        for atividade in atividades
        if dados[atividade.pk]["status"] == "concluida"
    ]
    proximos = [
        {
            "atividade_id": atividade.pk,
            "titulo": atividade.titulo,
            "prazo": dados[atividade.pk]["prazo_efetivo"],
        }
        for atividade in pendentes
        if dados[atividade.pk]["prazo_efetivo"] is not None
    ]
    proximos.sort(key=lambda item: item["prazo"])

    return {
        "pendentes": len(pendentes),
        "concluidas": len(concluidas),
        "proximos_prazos": proximos[:5],
    }