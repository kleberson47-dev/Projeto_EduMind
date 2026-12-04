from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from ..models import Activity, Question
from ..services_atividades import criar_atividade
from ..services_questoes import (
    criar_questao,
    montar_pool_sorteio,
    montar_questoes_fixas,
    validar_alternativas_questao,
    atualizar_questao,
)
from .common_serializers import ModuloDaTurmaField, traduzir_erros_de_dominio


class QuestionNestedSerializer(serializers.Serializer):
    enunciado = serializers.CharField()
    alternativa_a = serializers.CharField()
    alternativa_b = serializers.CharField()
    alternativa_c = serializers.CharField(required=False, allow_blank=True, default="")
    alternativa_d = serializers.CharField(required=False, allow_blank=True, default="")
    alternativa_e = serializers.CharField(required=False, allow_blank=True, default="")
    resposta_correta = serializers.CharField()
    justificativa = serializers.CharField(required=False, allow_blank=True, default="")
    dificuldade = serializers.ChoiceField(
        choices=Question.DIFICULDADES,
        required=False,
        default=Question.DIFICULDADE_MEDIO,
    )
    no_banco = serializers.BooleanField(required=False, default=False)

    def validate_enunciado(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(
                "O enunciado da questão é obrigatório.")
        return value

    def validate(self, attrs):
        dados = {
            campo: attrs.get(campo, "")
            for campo in Question.CAMPOS_ALTERNATIVAS
        }
        dados["resposta_correta"] = attrs.get("resposta_correta", "")
        try:
            validar_alternativas_questao(dados)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(
                serializers.as_serializer_error(exc)) from exc
        return attrs


class QuestionSerializer(serializers.ModelSerializer):
    turma = serializers.PrimaryKeyRelatedField(read_only=True)
    modulo = ModuloDaTurmaField(required=False)
    atividade_origem = serializers.PrimaryKeyRelatedField(
        queryset=Activity.objects.all(),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = Question
        fields = [
            "id",
            "turma",
            "modulo",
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
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "turma",
            "created_at",
            "updated_at",
        ]

    def validate_enunciado(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(
                "O enunciado da questão é obrigatório.")
        return value

    def validate(self, attrs):
        dados = {}
        for campo in Question.CAMPOS_ALTERNATIVAS:
            dados[campo] = attrs.get(
                campo,
                getattr(self.instance, campo, ""),
            )
        dados["resposta_correta"] = attrs.get(
            "resposta_correta",
            getattr(self.instance, "resposta_correta", ""),
        )
        try:
            validar_alternativas_questao(dados)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(
                serializers.as_serializer_error(exc)) from exc

        turma = self.context.get("turma")
        modulo = attrs.get(
            "modulo",
            getattr(self.instance, "modulo", None),
        )
        if (
            self.instance is not None
            and modulo is not None
            and modulo.pk != self.instance.modulo_id
        ):
            raise serializers.ValidationError(
                {"modulo": "O módulo da questão não pode ser alterado."})
        atividade_origem = attrs.get(
            "atividade_origem",
            getattr(self.instance, "atividade_origem", None),
        )
        if turma is not None:
            if modulo is not None and modulo.turma_id != turma.id:
                raise serializers.ValidationError(
                    {"modulo": "O módulo não pertence a esta turma."})
            if (
                atividade_origem is not None
                and atividade_origem.turma_id != turma.id
            ):
                raise serializers.ValidationError(
                    {"atividade_origem":
                     "A atividade de origem não pertence a esta turma."})
        return attrs

    def create(self, validated_data):
        turma = self.context.get("turma")
        if turma is None:
            raise serializers.ValidationError("Turma não informada.")

        modulo = validated_data.pop("modulo")
        with traduzir_erros_de_dominio():
            return criar_questao(turma, modulo, validated_data)

    def update(self, instance, validated_data):
        validated_data.pop("modulo", None)
        validated_data.pop("turma", None)
        with traduzir_erros_de_dominio():
            return atualizar_questao(instance, validated_data)


class QuestionGlobalSerializer(serializers.ModelSerializer):
    turma_id = serializers.IntegerField(source="turma.id", read_only=True)
    turma_nome = serializers.CharField(source="turma.nome", read_only=True)
    modulo_id = serializers.IntegerField(source="modulo.id", read_only=True)
    modulo_nome = serializers.CharField(source="modulo.nome", read_only=True)

    class Meta:
        model = Question
        fields = [
            "id",
            "turma_id",
            "turma_nome",
            "modulo_id",
            "modulo_nome",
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
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class QuestionParaResponderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Question
        fields = [
            "id",
            "enunciado",
            "alternativa_a",
            "alternativa_b",
            "alternativa_c",
            "alternativa_d",
            "alternativa_e",
            "dificuldade",
        ]
        read_only_fields = fields


class ActivityCreateComQuestoesSerializer(serializers.Serializer):
    modulo = ModuloDaTurmaField()
    titulo = serializers.CharField(max_length=255)
    descricao = serializers.CharField(required=False, allow_blank=True, default="")
    tipo = serializers.ChoiceField(choices=Activity.TIPOS_ATIVIDADE)
    pontuada = serializers.BooleanField(required=False, default=True)
    peso = serializers.DecimalField(
        max_digits=4,
        decimal_places=2,
        required=False,
        allow_null=True,
    )
    data_inicio = serializers.DateField(required=False, allow_null=True)
    data_entrega = serializers.DateField(required=False, allow_null=True)
    max_revisoes = serializers.IntegerField(
        required=False,
        min_value=0,
        default=0,
    )
    quantidade_sorteio = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
    )
    modo_recuperacao = serializers.ChoiceField(
        choices=Activity.MODOS_RECUPERACAO,
        required=False,
        allow_null=True,
    )
    ativo = serializers.BooleanField(required=False, default=True)
    questoes = QuestionNestedSerializer(many=True)

    def validate_titulo(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(
                "O título da atividade é obrigatório.")
        return value

    def validate(self, attrs):
        tipo = attrs["tipo"]
        if tipo not in Activity.TIPOS_COM_QUESTOES:
            raise serializers.ValidationError(
                {"tipo": "Este tipo de atividade não utiliza questões."})
        if not attrs["questoes"]:
            raise serializers.ValidationError(
                {"questoes": "Informe ao menos uma questão."})
        if (
            attrs.get("quantidade_sorteio") is not None
            and attrs["quantidade_sorteio"] > len(attrs["questoes"])
        ):
            raise serializers.ValidationError(
                {"quantidade_sorteio":
                 "A quantidade sorteada não pode exceder o tamanho do pool."})
        return attrs

    def create(self, validated_data):
        turma = self.context.get("turma")
        if turma is None:
            raise serializers.ValidationError("Turma não informada.")

        modulo = validated_data.pop("modulo")
        dados_questoes = validated_data.pop("questoes")
        quantidade_sorteio = validated_data.get("quantidade_sorteio")

        try:
            with transaction.atomic(), traduzir_erros_de_dominio():
                atividade = criar_atividade(turma, modulo, validated_data)

                questoes_criadas = []
                for dados in dados_questoes:
                    dados["atividade_origem"] = atividade
                    if atividade.tipo == Activity.TIPO_LISTA:
                        dados["no_banco"] = True
                    else:
                        dados["no_banco"] = dados.get("no_banco", False)
                    questoes_criadas.append(
                        criar_questao(turma, modulo, dados))

                if quantidade_sorteio is None:
                    montar_questoes_fixas(
                        atividade,
                        questoes_criadas,
                    )
                else:
                    montar_pool_sorteio(
                        atividade,
                        questoes_criadas,
                        quantidade=quantidade_sorteio,
                    )
                return atividade
        except serializers.ValidationError:
            raise
