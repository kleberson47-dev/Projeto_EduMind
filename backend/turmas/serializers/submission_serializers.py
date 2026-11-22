from django.contrib.auth import get_user_model
from rest_framework import serializers

from ..models import PrazoIndividual, Submission, SubmissionAnswer
from .common_serializers import validar_arquivo


MAX_SIZE_TRABALHO_MB = 20
EXTENSOES_TRABALHO = {
    "pdf",
    "doc",
    "docx",
    "xls",
    "xlsx",
    "ppt",
    "pptx",
    "txt",
    "png",
    "jpg",
    "jpeg",
}

User = get_user_model()


# Representa uma questão embaralhada exibida ao aluno ao iniciar uma tentativa.
class SubmissionAnswerIniciarSerializer(serializers.ModelSerializer):
    """Questão apresentada ao aluno, sem gabarito ou justificativa."""
    questao_id = serializers.IntegerField(source="questao.id", read_only=True)
    enunciado = serializers.CharField(source="questao.enunciado", read_only=True)
    alternativas = serializers.SerializerMethodField()

    class Meta:
        model = SubmissionAnswer
        fields = [
            "questao_id",
            "ordem",
            "enunciado",
            "alternativas",
            "resposta_marcada",
        ]
        read_only_fields = [
            "questao_id",
            "ordem",
            "enunciado",
            "alternativas",
        ]

    def get_alternativas(self, obj):
        question = obj.questao
        textos = {
            chr(ord("A") + indice): getattr(question, campo).strip()
            for indice, campo in enumerate(question.CAMPOS_ALTERNATIVAS)
            if getattr(question, campo, "").strip()
        }
        return [
            {"letra": letra, "texto": textos[letra]}
            for letra in obj.alternativas_ordem
            if letra in textos
        ]


# Representa os dados da tentativa iniciada, sem gabarito nem justificativa.
class SubmissionIniciarResponseSerializer(serializers.ModelSerializer):
    """Entrega iniciada com suas respostas em ordem embaralhada."""
    respostas = SubmissionAnswerIniciarSerializer(many=True, read_only=True)

    class Meta:
        model = Submission
        fields = [
            "id",
            "tentativa",
            "status",
            "iniciada_em",
            "entregue_em",
            "atrasada",
            "decisao_atraso",
            "respostas",
        ]
        read_only_fields = fields


# Representa uma única resposta enviada pelo aluno para uma questão.
class RespostaSalvarSerializer(serializers.Serializer):
    questao = serializers.IntegerField(required=False)
    questao_id = serializers.IntegerField(required=False)
    resposta = serializers.CharField(required=False, allow_blank=True)
    resposta_marcada = serializers.CharField(required=False, allow_blank=True)
    texto = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        if not attrs.get("questao") and not attrs.get("questao_id"):
            raise serializers.ValidationError(
                "Informe a questão da resposta.")
        if not any(
            campo in attrs
            for campo in ("resposta", "resposta_marcada", "texto")
        ):
            raise serializers.ValidationError(
                "Informe a alternativa marcada.")
        return attrs


# Representa o conjunto de respostas enviadas durante uma tentativa.
class SalvarRespostasSerializer(serializers.Serializer):
    respostas = RespostaSalvarSerializer(many=True, required=False)

    def to_internal_value(self, data):
        if isinstance(data, dict) and "respostas" not in data:
            respostas = [
                item
                for item in data.items()
                if str(item[0]).isdigit()
            ]
            if respostas:
                data = {
                    "respostas": [
                        {
                            "questao_id": questao_id,
                            "resposta": resposta,
                        }
                        for questao_id, resposta in respostas
                    ]
                }
        return super().to_internal_value(data)

    def validate(self, attrs):
        if not attrs.get("respostas"):
            raise serializers.ValidationError(
                {"respostas": "Informe ao menos uma resposta."})
        return attrs


# Valida o arquivo ou texto enviado como entrega de trabalho.
class TrabalhoEntregaSerializer(serializers.Serializer):
    arquivo = serializers.FileField(required=False, allow_null=True)
    texto = serializers.CharField(required=False, allow_blank=True)

    def validate_arquivo(self, value):
        if value is None:
            return value
        return validar_arquivo(
            value,
            EXTENSOES_TRABALHO,
            MAX_SIZE_TRABALHO_MB,
        )

    def validate(self, attrs):
        arquivo = attrs.get("arquivo")
        texto = (attrs.get("texto") or "").strip()
        if arquivo is None and not texto:
            raise serializers.ValidationError(
                "Envie um arquivo ou informe o texto do trabalho.")
        return attrs


# Exibe uma resposta corrigida com gabarito e justificativa.
class SubmissionReviewAnswerSerializer(serializers.ModelSerializer):
    questao_id = serializers.IntegerField(source="questao.id", read_only=True)
    enunciado = serializers.CharField(source="questao.enunciado", read_only=True)
    resposta_correta = serializers.CharField(
        source="questao.resposta_correta",
        read_only=True,
    )
    justificativa = serializers.CharField(
        source="questao.justificativa",
        read_only=True,
    )
    alternativas = serializers.SerializerMethodField()

    class Meta:
        model = SubmissionAnswer
        fields = [
            "questao_id",
            "ordem",
            "enunciado",
            "alternativas",
            "resposta_marcada",
            "resposta_correta",
            "justificativa",
            "correta",
        ]
        read_only_fields = fields

    def get_alternativas(self, obj):
        return obj.questao.alternativas()


# Representa a revisão completa de uma entrega depois que o gabarito é liberado.
class SubmissionRevisaoSerializer(serializers.ModelSerializer):
    respostas = SubmissionReviewAnswerSerializer(many=True, read_only=True)

    class Meta:
        model = Submission
        fields = [
            "id",
            "tentativa",
            "status",
            "entregue_em",
            "atrasada",
            "decisao_atraso",
            "texto",
            "arquivo",
            "feedback",
            "revisado_em",
            "respostas",
        ]
        read_only_fields = fields


# Lista as entregas de uma atividade para consulta do professor.
class SubmissionProfessorSerializer(serializers.ModelSerializer):
    aluno_id = serializers.IntegerField(source="aluno.id", read_only=True)
    aluno_nome = serializers.CharField(source="aluno.nome", read_only=True)
    aluno_email = serializers.EmailField(source="aluno.email", read_only=True)

    class Meta:
        model = Submission
        fields = [
            "id",
            "aluno_id",
            "aluno_nome",
            "aluno_email",
            "tentativa",
            "status",
            "iniciada_em",
            "entregue_em",
            "atrasada",
            "decisao_atraso",
            "texto",
            "arquivo",
            "revisao_solicitada",
            "feedback",
            "revisado_em",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


# Representa uma solicitação vazia de revisão feita pelo aluno.
class SolicitarRevisaoSerializer(serializers.Serializer):
    """Payload vazio; a solicitação é identificada pela entrega."""
    pass


# Recebe o feedback do professor para uma solicitação de revisão.
class ResponderRevisaoSerializer(serializers.Serializer):
    feedback = serializers.CharField()

    def validate_feedback(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(
                "Informe o feedback da revisão.")
        return value


# Recebe a decisão do professor sobre uma entrega atrasada.
class DecisaoAtrasoSerializer(serializers.Serializer):
    aceitar = serializers.BooleanField()


# Representa o prazo individual concedido pelo professor a um aluno.
class PrazoIndividualSerializer(serializers.ModelSerializer):
    aluno = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(role="aluno"))
    criado_por = serializers.PrimaryKeyRelatedField(read_only=True)
    atividade = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = PrazoIndividual
        fields = [
            "id",
            "atividade",
            "aluno",
            "nova_data_entrega",
            "criado_por",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "atividade",
            "criado_por",
            "created_at",
            "updated_at",
        ]
