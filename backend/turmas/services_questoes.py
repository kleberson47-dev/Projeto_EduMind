import random

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from .models import Activity, ActivityQuestion, Module, Question


CAMPOS_EDITAVEIS_QUESTAO = (
    "enunciado",
    "alternativa_a",
    "alternativa_b",
    "alternativa_c",
    "alternativa_d",
    "alternativa_e",
    "resposta_correta",
    "justificativa",
    "dificuldade",
    "no_banco",
    "atividade_origem",
    "ativo",
)


def _filtrar_campos_questao(dados):
    return {
        campo: dados[campo]
        for campo in CAMPOS_EDITAVEIS_QUESTAO
        if campo in dados
    }


def _validar_modulo_da_turma(turma, modulo):
    if modulo.turma_id != turma.id:
        raise ValidationError("O módulo não pertence a esta turma.")
    if not modulo.ativo:
        raise ValidationError("O módulo está inativo.")


def validar_alternativas_questao(dados):
    """Valida A-E sem alterar os textos: resposta exata, sequência e duplicidade."""
    textos = [
        (dados.get(campo) or "").strip()
        for campo in Question.CAMPOS_ALTERNATIVAS
    ]

    if not textos[0] or not textos[1]:
        raise ValidationError(
            "A questão precisa ter ao menos as alternativas A e B.")

    primeiro_vazio = next(
        (indice for indice, texto in enumerate(textos) if not texto),
        None,
    )
    if primeiro_vazio is not None and any(textos[primeiro_vazio:]):
        raise ValidationError(
            "As alternativas devem ser preenchidas em sequência, sem lacunas.")

    preenchidas = [texto for texto in textos if texto]
    normalizadas = [" ".join(texto.split()).casefold()
                    for texto in preenchidas]
    if len(set(normalizadas)) != len(normalizadas):
        raise ValidationError("As alternativas não podem ser repetidas.")

    resposta = (dados.get("resposta_correta") or "").strip()
    if resposta not in preenchidas:
        raise ValidationError(
            "A resposta correta deve ser exatamente o texto de uma das alternativas.")


def validar_questao(questao):
    """Executa a validação completa do model para uma questão já construída."""
    questao.full_clean()
    validar_alternativas_questao({
        campo: getattr(questao, campo)
        for campo in Question.CAMPOS_ALTERNATIVAS
    } | {"resposta_correta": questao.resposta_correta})


def criar_questao(turma, modulo, dados):
    """Cria uma questão ativa no banco da turma e do módulo informados."""
    campos = _filtrar_campos_questao(dados)
    _validar_modulo_da_turma(turma, modulo)

    atividade_origem = campos.get("atividade_origem")
    if atividade_origem is not None:
        if atividade_origem.tipo == Activity.TIPO_LISTA:
            campos["no_banco"] = True
        elif atividade_origem.tipo in (
            Activity.TIPO_PROVA,
            Activity.TIPO_TESTE,
        ):
            campos["no_banco"] = bool(campos.get("no_banco", False))

    validar_alternativas_questao(campos)

    with transaction.atomic():
        modulo = Module.objects.select_for_update().get(pk=modulo.pk)
        _validar_modulo_da_turma(turma, modulo)

        questao = Question(
            turma=turma,
            modulo=modulo,
            no_banco=campos.get("no_banco", True),
            ativo=campos.get("ativo", True),
            **{
                campo: valor
                for campo, valor in campos.items()
                if campo not in ("no_banco", "ativo")
            },
        )
        validar_questao(questao)
        try:
            questao.save()
        except IntegrityError as exc:
            raise ValidationError(
                "Não foi possível criar a questão. Tente novamente.") from exc

    return questao


def atualizar_questao(questao, dados):
    """Edita uma questão; turma, módulo e atividade de origem são controlados."""
    campos = _filtrar_campos_questao(dados)

    if questao.usos_em_atividades.filter(
        atividade__ativo=True,
        atividade__publicado=True,
    ).exists():
        raise ValidationError(
            "Questões vinculadas a atividades publicadas não podem ser alteradas.")

    novos_valores = {campo: campos[campo] for campo in campos}
    dados_validacao = {}
    for campo in Question.CAMPOS_ALTERNATIVAS:
        dados_validacao[campo] = novos_valores.get(
            campo, getattr(questao, campo))
    dados_validacao["resposta_correta"] = novos_valores.get(
        "resposta_correta", questao.resposta_correta)
    validar_alternativas_questao(dados_validacao)

    with transaction.atomic():
        questao = Question.objects.select_for_update().get(pk=questao.pk)
        for campo, valor in campos.items():
            setattr(questao, campo, valor)
        validar_questao(questao)
        try:
            questao.save()
        except IntegrityError as exc:
            raise ValidationError(
                "Não foi possível atualizar a questão. Tente novamente.") from exc

    return questao


editar_questao = atualizar_questao


def desativar_questao(questao):
    """Desativa a questão sem removê-la do histórico de atividades."""
    if questao.usos_em_atividades.filter(
        atividade__ativo=True,
        atividade__publicado=True,
    ).exists():
        raise ValidationError(
            "Não é possível desativar uma questão usada em uma atividade publicada.")

    questao.ativo = False
    questao.save(update_fields=["ativo", "updated_at"])
    return questao


def atividade_ja_iniciada(atividade):
    """Uma atividade não pode mudar após publicação ou após qualquer nota lançada."""
    return atividade.publicado or atividade.notas.exists()


def adicionar_questao_atividade(atividade, questao, ordem=None):
    if atividade_ja_iniciada(atividade):
        raise ValidationError(
            "Não é possível alterar questões depois que a atividade foi iniciada.")

    if atividade.tipo not in Activity.TIPOS_COM_QUESTOES:
        raise ValidationError("Este tipo de atividade não utiliza questões.")
    if questao.turma_id != atividade.turma_id:
        raise ValidationError(
            "A questão não pertence à turma da atividade.")
    if questao.modulo_id != atividade.modulo_id:
        raise ValidationError(
            "A questão não pertence ao módulo da atividade.")
    if not questao.ativo or not questao.no_banco:
        raise ValidationError(
            "Apenas questões ativas do banco podem ser vinculadas.")

    with transaction.atomic():
        atividade = Activity.objects.select_for_update().get(pk=atividade.pk)
        if atividade_ja_iniciada(atividade):
            raise ValidationError(
                "Não é possível alterar questões depois que a atividade foi iniciada.")

        if ordem is None:
            from django.db.models import Max
            ultima_ordem = ActivityQuestion.objects.filter(
                atividade=atividade).aggregate(maior=Max("ordem"))["maior"] or 0
            ordem = ultima_ordem + 1
        vinculo = ActivityQuestion(
            atividade=atividade,
            questao=questao,
            ordem=ordem,
        )
        vinculo.full_clean()
        try:
            vinculo.save()
        except IntegrityError as exc:
            raise ValidationError(
                "Esta questão já está vinculada ou a ordem está em uso.") from exc

    return vinculo


def remover_questao_atividade(atividade, questao):
    if atividade_ja_iniciada(atividade):
        raise ValidationError(
            "Não é possível alterar questões depois que a atividade foi iniciada.")

    with transaction.atomic():
        atividade = Activity.objects.select_for_update().get(pk=atividade.pk)
        if atividade_ja_iniciada(atividade):
            raise ValidationError(
                "Não é possível alterar questões depois que a atividade foi iniciada.")

        vinculo = ActivityQuestion.objects.filter(
            atividade=atividade,
            questao=questao,
        ).first()
        if vinculo is None:
            raise ValidationError("A questão não está vinculada à atividade.")

        vinculo.delete()
        restantes = list(ActivityQuestion.objects.filter(
            atividade=atividade).order_by("ordem", "created_at"))
        for nova_ordem, item in enumerate(restantes, start=1):
            if item.ordem != nova_ordem:
                item.ordem = nova_ordem
                item.save(update_fields=["ordem", "updated_at"])


def _resolver_ids_questoes(questoes):
    return [
        questao.pk if isinstance(questao, Question) else int(questao)
        for questao in questoes
    ]


def _validar_atividade_para_montagem(atividade):
    if not atividade.ativo or not atividade.modulo.ativo:
        raise ValidationError(
            "A atividade precisa estar ativa e seu módulo também deve estar ativo.")
    if atividade.publicado:
        raise ValidationError(
            "Não é possível alterar questões de uma atividade já publicada.")
    if atividade.tipo not in Activity.TIPOS_COM_QUESTOES:
        raise ValidationError(
            "Este tipo de atividade não utiliza questões.")


def _montar_vinculos(atividade, ids_questoes, quantidade_sorteio=None):
    atividade_instancia = atividade
    if not ids_questoes:
        raise ValidationError("Informe ao menos uma questão.")
    if len(set(ids_questoes)) != len(ids_questoes):
        raise ValidationError("Uma questão não pode ser informada mais de uma vez.")

    questoes = list(Question.objects.filter(
        pk__in=ids_questoes,
        turma_id=atividade.turma_id,
        modulo_id=atividade.modulo_id,
        no_banco=True,
        ativo=True,
    ))
    questoes_por_id = {questao.pk: questao for questao in questoes}
    if len(questoes) != len(ids_questoes):
        raise ValidationError(
            "Todas as questões devem pertencer ao banco ativo do módulo da atividade.")

    with transaction.atomic():
        atividade = Activity.objects.select_for_update().get(pk=atividade.pk)
        _validar_atividade_para_montagem(atividade)

        atividade.quantidade_sorteio = quantidade_sorteio
        atividade.full_clean()

        if quantidade_sorteio is not None:
            if quantidade_sorteio > len(ids_questoes):
                raise ValidationError(
                    "A quantidade sorteada não pode exceder o tamanho do pool.")

        atividade.save(update_fields=["quantidade_sorteio", "updated_at"])
        atividade_instancia.quantidade_sorteio = quantidade_sorteio

        ActivityQuestion.objects.filter(
            atividade=atividade).delete()

        for ordem, questao_id in enumerate(ids_questoes, start=1):
            vinculo = ActivityQuestion(
                atividade=atividade,
                questao=questoes_por_id[questao_id],
                ordem=ordem,
            )
            vinculo.full_clean()
            vinculo.save()

    return list(ActivityQuestion.objects.filter(
        atividade=atividade).select_related("questao").order_by("ordem"))


def montar_questoes_fixas(atividade, questoes):
    """Define questões fixas na ordem informada."""
    _validar_atividade_para_montagem(atividade)
    ids_questoes = _resolver_ids_questoes(questoes)
    return _montar_vinculos(atividade, ids_questoes, None)


def montar_pool_sorteio(atividade, questoes, quantidade=None):
    """Define o pool e o número de questões sorteadas para a atividade."""
    _validar_atividade_para_montagem(atividade)
    ids_questoes = _resolver_ids_questoes(questoes)

    if quantidade is None:
        quantidade = atividade.quantidade_sorteio
    if quantidade is None:
        raise ValidationError(
            "Informe a quantidade de questões sorteadas.")
    if quantidade < 1:
        raise ValidationError(
            "A quantidade de questões sorteadas deve ser maior que zero.")

    return _montar_vinculos(
        atividade,
        ids_questoes,
        quantidade_sorteio=int(quantidade),
    )


def sortear_questoes(atividade):
    """Retorna questões fixas em ordem ou um sorteio aleatório do pool."""
    vinculos = list(ActivityQuestion.objects.filter(
        atividade=atividade,
        questao__ativo=True,
        questao__no_banco=True,
    ).select_related("questao").order_by("ordem"))

    if not vinculos:
        raise ValidationError("A atividade não possui questões.")

    if atividade.quantidade_sorteio is None:
        return [vinculo.questao for vinculo in vinculos]

    if atividade.quantidade_sorteio > len(vinculos):
        raise ValidationError(
            "A atividade não possui questões suficientes para o sorteio.")

    selecionadas = random.sample(
        [vinculo.questao for vinculo in vinculos],
        atividade.quantidade_sorteio,
    )
    return selecionadas


def validar_publicacao_questoes(atividade):
    """Valida requisitos das questões antes de publicar uma atividade."""
    if not atividade.ativo or not atividade.modulo.ativo:
        raise ValidationError(
            "Atividades inativas não podem ser publicadas.")
    if atividade.tipo not in Activity.TIPOS_COM_QUESTOES:
        raise ValidationError(
            "Este tipo de atividade não utiliza questões.")

    atividade.full_clean()

    vinculos = list(ActivityQuestion.objects.filter(
        atividade=atividade,
    ).select_related("questao"))

    if not vinculos:
        raise ValidationError("A atividade precisa ter questões vinculadas.")

    for vinculo in vinculos:
        if not vinculo.questao.ativo:
            raise ValidationError(
                "Não é possível publicar com questões desativadas.")
        if not vinculo.questao.no_banco:
            raise ValidationError(
                "Todas as questões vinculadas devem estar no banco.")
        if vinculo.questao.turma_id != atividade.turma_id:
            raise ValidationError(
                "Todas as questões devem pertencer à turma da atividade.")
        if vinculo.questao.modulo_id != atividade.modulo_id:
            raise ValidationError(
                "Todas as questões devem pertencer ao módulo da atividade.")
        validar_questao(vinculo.questao)

    if atividade.quantidade_sorteio is not None:
        if atividade.quantidade_sorteio > len(vinculos):
            raise ValidationError(
                "A quantidade sorteada excede o tamanho do pool.")
    return True


validar_publicacao = validar_publicacao_questoes
validar_publicacao_atividade = validar_publicacao_questoes
