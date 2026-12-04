import random
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone

from .models import (
    Activity,
    ActivityQuestion,
    Grade,
    PrazoIndividual,
    Question,
    Submission,
    SubmissionAnswer,
)
from .services_notas import arredondar_nota


def prazo_efetivo(atividade, aluno):
    """Retorna o prazo individual do aluno ou o prazo geral da atividade."""
    prazo = PrazoIndividual.objects.filter(
        atividade=atividade,
        aluno=aluno,
    ).values_list("nova_data_entrega", flat=True).first()
    return prazo or atividade.data_entrega


def prazo_encerrado(atividade, aluno):
    """Verifica se o prazo já passou; o dia da entrega continua válido até 23:59."""
    prazo = prazo_efetivo(atividade, aluno)
    return prazo is not None and timezone.localdate() > prazo


def aluno_elegivel_recuperacao(atividade, aluno):
    """Verifica se o aluno possui base de nota elegível para a recuperação."""
    if atividade.tipo != Activity.TIPO_RECUPERACAO:
        return True

    notas = Grade.objects.filter(
        aluno=aluno,
        turma=atividade.turma,
        atividade__modulo=atividade.modulo,
        ativo=True,
    )
    if atividade.modo_recuperacao == Activity.RECUPERACAO_PROVA:
        return notas.filter(
            atividade__tipo=Activity.TIPO_PROVA,
        ).exists()
    if atividade.modo_recuperacao == Activity.RECUPERACAO_UNIDADE:
        return notas.exists()
    return False


def pode_entregar(atividade, aluno):
    """Valida a política de entrega conforme a atividade e o contexto do aluno."""
    if not atividade.ativo or not atividade.modulo.ativo:
        raise ValidationError("A atividade ou o módulo está inativo.")
    if not atividade.publicado:
        raise ValidationError("A atividade ainda não foi publicada.")

    turma = atividade.turma
    if not turma.ativo:
        raise ValidationError("A turma está inativa.")
    if atividade.data_inicio is not None and timezone.localdate() < atividade.data_inicio:
        raise ValidationError("A atividade ainda não foi liberada.")
    if not turma.enrollments.filter(aluno=aluno, ativo=True).exists():
        raise ValidationError("O aluno não está matriculado na turma.")
    if getattr(aluno, "role", None) != "aluno":
        raise ValidationError("Somente alunos podem entregar atividades.")

    if atividade.tipo == Activity.TIPO_RECUPERACAO:
        if not aluno_elegivel_recuperacao(atividade, aluno):
            raise ValidationError("O aluno não é elegível para esta recuperação.")
        if prazo_encerrado(atividade, aluno):
            raise ValidationError("O prazo desta recuperação foi encerrado.")

    if atividade.tipo == Activity.TIPO_TRABALHO:
        return True

    if atividade.tipo == Activity.TIPO_LISTA and not atividade.pontuada:
        return True

    if prazo_encerrado(atividade, aluno):
        raise ValidationError("O prazo de entrega foi encerrado.")

    entregas = Submission.objects.filter(
        atividade=atividade,
        aluno=aluno,
    )
    if entregas.filter(status=Submission.STATUS_ENTREGUE).exists():
        raise ValidationError("Esta atividade permite somente uma entrega.")
    return True


def _questoes_da_tentativa(atividade):
    """Seleciona as questões da atividade ou sorteia uma parte do pool."""
    vinculos = list(
        ActivityQuestion.objects.filter(
            atividade=atividade,
            questao__ativo=True,
            questao__no_banco=True,
        ).select_related("questao").order_by("ordem", "created_at")
    )
    if not vinculos:
        raise ValidationError("A atividade não possui questões disponíveis.")

    questoes = [vinculo.questao for vinculo in vinculos]
    if atividade.quantidade_sorteio is None:
        return questoes
    if atividade.quantidade_sorteio > len(questoes):
        raise ValidationError(
            "O pool não possui questões suficientes para o sorteio.")
    return random.sample(questoes, atividade.quantidade_sorteio)


def _letras_alternativas(questao):
    """Retorna as letras das alternativas atualmente preenchidas."""
    letras = []
    for indice, campo in enumerate(Question.CAMPOS_ALTERNATIVAS):
        if getattr(questao, campo, "").strip():
            letras.append(chr(ord("A") + indice))
    return letras


def iniciar_tentativa(atividade, aluno):
    """Inicia ou retorna uma tentativa em andamento, com questões embaralhadas."""
    finalizar_tentativa_expirada_do_aluno(atividade, aluno)
    pode_entregar(atividade, aluno)

    if atividade.tipo in (
        Activity.TIPO_PROVA,
        Activity.TIPO_TESTE,
    ) or (atividade.tipo == Activity.TIPO_LISTA and atividade.pontuada):
        numero_tentativa = 1
    else:
        numero_tentativa = (
            Submission.objects.filter(
                atividade=atividade,
                aluno=aluno,
            ).aggregate(maior=Max("tentativa"))["maior"] or 0
        ) + 1

    with transaction.atomic():
        andamento = Submission.objects.select_for_update().filter(
            atividade=atividade,
            aluno=aluno,
            status=Submission.STATUS_EM_ANDAMENTO,
        ).first()
        if andamento is not None:
            return andamento

        submission = Submission(
            atividade=atividade,
            aluno=aluno,
            tentativa=numero_tentativa,
            status=Submission.STATUS_EM_ANDAMENTO,
            iniciada_em=timezone.now(),
        )

        try:
            submission.full_clean()
            submission.save()

            questoes = _questoes_da_tentativa(atividade)
            if atividade.tipo in (
                Activity.TIPO_PROVA,
                Activity.TIPO_TESTE,
            ) or (atividade.tipo == Activity.TIPO_LISTA and atividade.pontuada):
                questoes = random.sample(
                    questoes,
                    len(questoes),
                )

            for ordem, questao in enumerate(questoes, start=1):
                letras = _letras_alternativas(questao)
                random.shuffle(letras)
                resposta = SubmissionAnswer(
                    submission=submission,
                    questao=questao,
                    ordem=ordem,
                    alternativas_ordem=letras,
                )
                resposta.full_clean()
                resposta.save()
        except IntegrityError as exc:
            raise ValidationError(
                "A tentativa já existe ou está sendo criada simultaneamente."
            ) from exc

    return submission


def _normalizar_respostas(respostas):
    """Converte os formatos de respostas aceitos em um mapa por questão."""
    normalizadas = {}
    if isinstance(respostas, dict):
        itens = respostas.get("respostas")
        if isinstance(itens, list):
            for item in itens:
                if not isinstance(item, dict):
                    continue
                questao_id = item.get("questao") or item.get("questao_id")
                resposta = (
                    item.get("resposta")
                    or item.get("resposta_marcada")
                    or item.get("texto")
                )
                if questao_id is not None:
                    normalizadas[str(questao_id)] = resposta
        else:
            for chave, valor in respostas.items():
                if chave in ("questoes", "respostas"):
                    continue
                normalizadas[str(chave)] = valor
    else:
        for item in respostas or []:
            if not isinstance(item, dict):
                continue
            questao_id = item.get("questao") or item.get("questao_id")
            resposta = (
                item.get("resposta")
                or item.get("resposta_marcada")
                or item.get("texto")
            )
            if questao_id is not None:
                normalizadas[str(questao_id)] = resposta
    return normalizadas


def salvar_respostas(submission, respostas):
    """Valida e grava as alternativas marcadas em uma tentativa em andamento."""
    if submission.status != Submission.STATUS_EM_ANDAMENTO:
        raise ValidationError("A tentativa já foi entregue.")
    if finalizar_tentativa_expirada(submission):
        raise ValidationError(
            "O prazo desta tentativa encerrou; ela foi entregue automaticamente.")

    normalizadas = _normalizar_respostas(respostas)
    with transaction.atomic():
        submission = Submission.objects.select_for_update().get(pk=submission.pk)
        respostas_db = list(
            SubmissionAnswer.objects.select_for_update().filter(
                submission=submission,
            ).select_related("questao")
        )

        for resposta in respostas_db:
            chave = str(resposta.questao_id)
            if chave not in normalizadas:
                continue
            texto = normalizadas[chave]
            if texto is None:
                texto = ""
            texto = str(texto).strip()
            if texto and texto not in resposta.questao.alternativas():
                raise ValidationError(
                    f"A resposta da questão {resposta.ordem} não corresponde a uma alternativa.")
            resposta.resposta_marcada = texto
            resposta.full_clean()
            resposta.save(update_fields=["resposta_marcada", "correta"])
    return submission


def _corrigir_respostas(submission):
    """Compara as respostas marcadas com os gabaritos e retorna acertos e total."""
    respostas = submission.respostas.select_related("questao")
    acertos = 0
    total = respostas.count()
    for resposta in respostas:
        correta = bool(
            resposta.resposta_marcada
            and resposta.resposta_marcada == resposta.questao.resposta_correta
        )
        resposta.correta = correta
        resposta.save(update_fields=["correta"])
        if correta:
            acertos += 1
    return acertos, total


def _upsert_grade(submission, valor, origem="automatica", valor_automatico=None):
    """Cria ou atualiza a nota do aluno na atividade em uma única operação."""
    atividade = submission.atividade
    grade, _ = Grade.objects.update_or_create(
        aluno=submission.aluno,
        turma=atividade.turma,
        atividade=atividade,
        defaults={
            "valor": valor,
            "origem": origem,
            "valor_automatico": valor_automatico,
            "ativo": True,
        },
    )
    return grade


def entregar_tentativa(submission):
    """Corrige uma tentativa, registra a entrega e cria ou atualiza a nota automática."""
    if submission.status == Submission.STATUS_ENTREGUE:
        raise ValidationError("Esta tentativa já foi entregue.")
    if finalizar_tentativa_expirada(submission):
        raise ValidationError(
            "O prazo desta tentativa encerrou; ela foi entregue automaticamente.")

    pode_entregar(submission.atividade, submission.aluno)

    with transaction.atomic():
        submission = Submission.objects.select_for_update().select_related(
            "atividade",
            "aluno",
        ).get(pk=submission.pk)
        acertos, total = _corrigir_respostas(submission)

        atrasada = prazo_encerrado(
            submission.atividade,
            submission.aluno,
        )
        submission.status = Submission.STATUS_ENTREGUE
        submission.entregue_em = timezone.now()
        submission.atrasada = atrasada
        if atrasada:
            submission.decisao_atraso = Submission.DECISAO_PENDENTE
        submission.full_clean()
        submission.save(update_fields=[
            "status",
            "entregue_em",
            "atrasada",
            "decisao_atraso",
            "updated_at",
        ])

        if submission.atividade.tipo == Activity.TIPO_LISTA and not submission.atividade.pontuada:
            return submission

        peso = submission.atividade.peso
        if peso is None:
            raise ValidationError("A atividade pontuada não possui peso.")
        if total == 0:
            raise ValidationError("A tentativa não possui questões.")

        valor = (Decimal(str(peso)) * Decimal(acertos) / Decimal(total))
        valor = arredondar_nota(valor)
        _upsert_grade(
            submission,
            valor,
            origem="automatica",
            valor_automatico=valor,
        )

    return submission


def finalizar_tentativa_expirada_do_aluno(atividade, aluno):
    """Corrige a tentativa em andamento do aluno quando o prazo dele já terminou."""
    andamento = Submission.objects.filter(
        atividade=atividade,
        aluno=aluno,
        status=Submission.STATUS_EM_ANDAMENTO,
    ).first()
    return andamento is not None and finalizar_tentativa_expirada(andamento)


def finalizar_tentativa_expirada(submission):
    """Corrige e entrega a tentativa em andamento se o prazo do aluno já terminou."""
    if submission.status != Submission.STATUS_EM_ANDAMENTO:
        return False
    if not prazo_encerrado(submission.atividade, submission.aluno):
        return False

    try:
        with transaction.atomic():
            submission = Submission.objects.select_for_update().select_related(
                "atividade",
                "aluno",
            ).get(pk=submission.pk)
            if submission.status != Submission.STATUS_EM_ANDAMENTO:
                return False
            acertos, total = _corrigir_respostas(submission)
            submission.status = Submission.STATUS_ENTREGUE
            submission.entregue_em = timezone.now()
            submission.atrasada = True
            submission.decisao_atraso = Submission.DECISAO_PENDENTE
            submission.full_clean()
            submission.save(update_fields=[
                "status",
                "entregue_em",
                "atrasada",
                "decisao_atraso",
                "updated_at",
            ])
            if submission.atividade.tipo != Activity.TIPO_LISTA or submission.atividade.pontuada:
                peso = submission.atividade.peso
                if peso is not None and total:
                    valor = (
                        Decimal(str(peso))
                        * Decimal(acertos)
                        / Decimal(total)
                    )
                    _upsert_grade(
                        submission,
                        arredondar_nota(valor),
                    )
    except ValidationError:
        return False
    return True


def finalizar_tentativas_expiradas(atividade):
    """Corrige tentativas em andamento cujo prazo individual já terminou."""
    submissions = Submission.objects.filter(
        atividade=atividade,
        status=Submission.STATUS_EM_ANDAMENTO,
    ).select_related("atividade", "aluno")

    return [
        submission
        for submission in submissions
        if finalizar_tentativa_expirada(submission)
    ]


def entregar_trabalho(atividade, aluno, arquivo=None, texto=""):
    """Cria uma nova tentativa entregue para um trabalho, com arquivo ou texto."""
    pode_entregar(atividade, aluno)
    if atividade.tipo != Activity.TIPO_TRABALHO:
        raise ValidationError("Esta atividade não é um trabalho.")
    if not arquivo and not (texto or "").strip():
        raise ValidationError("Envie um arquivo ou informe o texto do trabalho.")

    numero_tentativa = (
        Submission.objects.filter(
            atividade=atividade,
            aluno=aluno,
        ).aggregate(maior=Max("tentativa"))["maior"] or 0
    ) + 1

    with transaction.atomic():
        submission = Submission(
            atividade=atividade,
            aluno=aluno,
            tentativa=numero_tentativa,
            status=Submission.STATUS_ENTREGUE,
            iniciada_em=timezone.now(),
            entregue_em=timezone.now(),
            atrasada=prazo_encerrado(atividade, aluno),
            texto=(texto or "").strip(),
            arquivo=arquivo,
        )
        if submission.atrasada:
            submission.decisao_atraso = Submission.DECISAO_PENDENTE
        submission.full_clean()
        submission.save()
    return submission


def solicitar_revisao(submission):
    """Abre uma solicitação de revisão dentro da janela e do limite permitidos."""
    atividade = submission.atividade
    if atividade.tipo != Activity.TIPO_TRABALHO:
        raise ValidationError("Somente trabalhos permitem solicitação de revisão.")
    if submission.revisao_solicitada:
        raise ValidationError("Já existe uma solicitação de revisão aberta.")
    prazo = prazo_efetivo(atividade, submission.aluno)
    if prazo is not None:
        limite = prazo - timedelta(days=2)
        if timezone.localdate() > limite:
            raise ValidationError(
                "A revisão só pode ser solicitada até 2 dias antes do prazo.")
    if submission.status != Submission.STATUS_ENTREGUE:
        raise ValidationError("A entrega precisa estar concluída.")
    if submission.revisado_em is not None:
        raise ValidationError("Esta entrega já foi revisada.")

    revisoes = Submission.objects.filter(
        atividade=atividade,
        aluno=submission.aluno,
        revisado_em__isnull=False,
    ).count()
    if revisoes >= atividade.max_revisoes:
        raise ValidationError("O limite de revisões desta atividade foi atingido.")

    submission.revisao_solicitada = True
    submission.save(update_fields=["revisao_solicitada", "updated_at"])
    return submission


def responder_revisao(submission, feedback):
    """Registra o feedback do professor e conclui uma solicitação de revisão."""
    atividade = submission.atividade
    if atividade.tipo != Activity.TIPO_TRABALHO:
        raise ValidationError("Somente trabalhos permitem revisão.")
    if not submission.revisao_solicitada:
        raise ValidationError("Não existe solicitação de revisão aberta.")
    if submission.revisado_em is not None:
        raise ValidationError("Esta solicitação já foi respondida.")
    if prazo_encerrado(atividade, submission.aluno):
        raise ValidationError("O prazo para responder à revisão foi encerrado.")

    feedback = (feedback or "").strip()
    if not feedback:
        raise ValidationError("Informe o feedback da revisão.")

    submission.feedback = feedback
    submission.revisado_em = timezone.now()
    submission.revisao_solicitada = False
    submission.save(update_fields=[
        "revisao_solicitada",
        "feedback",
        "revisado_em",
        "updated_at",
    ])
    return submission


def decidir_atraso(submission, aceitar):
    """Aceita ou recusa um atraso e gera nota zero quando houver recusa."""
    if not submission.atrasada:
        raise ValidationError("Esta entrega não está marcada como atrasada.")
    if submission.decisao_atraso not in (
        None,
        Submission.DECISAO_PENDENTE,
    ):
        raise ValidationError("A decisão de atraso já foi registrada.")

    submission.decisao_atraso = (
        Submission.DECISAO_ACEITA
        if aceitar
        else Submission.DECISAO_RECUSADA
    )
    submission.save(update_fields=["decisao_atraso", "updated_at"])

    if not aceitar:
        _upsert_grade(
            submission,
            Decimal("0.00"),
            origem="automatica",
            valor_automatico=Decimal("0.00"),
        )
    return submission


def corrigir_trabalho(submission, valor):
    """Define manualmente a nota de uma entrega de trabalho."""
    atividade = submission.atividade
    if atividade.tipo != Activity.TIPO_TRABALHO:
        raise ValidationError("Somente entregas de trabalho podem ser corrigidas aqui.")
    if atividade.peso is not None:
        try:
            nota = Decimal(str(valor)).quantize(Decimal("0.01"))
        except InvalidOperation as exc:
            raise ValidationError("Nota inválida.") from exc
        if nota < 0 or nota > atividade.peso:
            raise ValidationError(
                f"A nota deve estar entre 0 e o peso da atividade ({atividade.peso}).")
    else:
        raise ValidationError("A atividade não possui peso.")

    grade_atual = Grade.objects.filter(
        aluno=submission.aluno,
        turma=atividade.turma,
        atividade=atividade,
    ).first()
    valor_automatico = (
        grade_atual.valor_automatico
        if grade_atual is not None
        else grade_atual
    )

    grade = _upsert_grade(
        submission,
        arredondar_nota(nota),
        origem="manual",
        valor_automatico=valor_automatico,
    )
    return grade


def conceder_prazo(atividade, aluno, nova_data, professor):
    """Concede ou atualiza o prazo efetivo de um aluno em uma atividade."""
    if getattr(professor, "role", None) != "professor":
        raise ValidationError("Somente professores podem conceder prazos.")
    if atividade.turma.professor_id != professor.id:
        raise ValidationError("O professor não é dono da turma.")
    if not atividade.turma.enrollments.filter(aluno=aluno, ativo=True).exists():
        raise ValidationError("O aluno não está matriculado na turma.")
    if nova_data is None:
        raise ValidationError("Informe a nova data de entrega.")

    prazo, _ = PrazoIndividual.objects.update_or_create(
        atividade=atividade,
        aluno=aluno,
        defaults={
            "nova_data_entrega": nova_data,
            "criado_por": professor,
        },
    )
    prazo.full_clean()
    prazo.save()
    return prazo


def gabarito_liberado(submission):
    """Indica se o gabarito pode ser exibido para esta entrega concluída."""
    if submission.status != Submission.STATUS_ENTREGUE:
        return False

    atividade = submission.atividade
    if atividade.tipo == Activity.TIPO_LISTA and not atividade.pontuada:
        return True
    if atividade.tipo in (
        Activity.TIPO_PROVA,
        Activity.TIPO_TESTE,
        Activity.TIPO_LISTA,
    ) and atividade.pontuada:
        if atividade.data_entrega is None:
            return False
        return timezone.localdate() > atividade.data_entrega
    return False
