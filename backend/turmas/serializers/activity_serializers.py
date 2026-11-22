from rest_framework import serializers

from ..models import Activity
from ..services_atividades import atualizar_atividade, criar_atividade
from .common_serializers import ModuloDaTurmaField, traduzir_erros_de_dominio


# Serializa as atividades da turma; peso, publicação e regras de criação ficam sob responsabilidade dos services.
class ActivitySerializer(serializers.ModelSerializer):
    turma = serializers.PrimaryKeyRelatedField(read_only=True)
    modulo = ModuloDaTurmaField()

    class Meta:
        model = Activity
        fields = [
            "id",
            "turma",
            "modulo",
            "titulo",
            "descricao",
            "tipo",
            "pontuada",
            "peso",
            "data_inicio",
            "data_entrega",
            "publicado",
            "max_revisoes",
            "quantidade_sorteio",
            "modo_recuperacao",
            "ativo",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "turma",
            "publicado",
            "created_at",
            "updated_at",
        ]

    def validate_titulo(self, value):
        titulo = value.strip()
        if not titulo:
            raise serializers.ValidationError(
                "O título da atividade é obrigatório."
            )
        return titulo

    def validate(self, attrs):
        modulo = attrs.get("modulo")
        if (
            self.instance is not None
            and modulo is not None
            and modulo.pk != self.instance.modulo_id
        ):
            raise serializers.ValidationError(
                {"modulo": "O módulo da atividade não pode ser alterado."}
            )
        return attrs

    def create(self, validated_data):
        turma = self.context.get("turma")
        if turma is None:
            raise serializers.ValidationError("Turma não informada.")

        modulo = validated_data.pop("modulo")
        with traduzir_erros_de_dominio():
            return criar_atividade(turma, modulo, validated_data)

    def update(self, instance, validated_data):
        validated_data.pop("modulo", None)
        with traduzir_erros_de_dominio():
            return atualizar_atividade(instance, validated_data)


# Serializa uma atividade para o aluno com status e nota calculados em lote.
class ActivityAlunoSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    nota = serializers.SerializerMethodField()
    prazo_efetivo = serializers.SerializerMethodField()

    class Meta:
        model = Activity
        fields = [
            "id",
            "titulo",
            "descricao",
            "tipo",
            "pontuada",
            "peso",
            "data_inicio",
            "data_entrega",
            "prazo_efetivo",
            "status",
            "nota",
            "modulo",
            "ativo",
        ]
        read_only_fields = fields

    def _dados_lote(self, obj):
        dados = self.context.get("status_atividades")
        if dados is not None:
            return dados.get(obj.pk, {})
        return {}

    def get_status(self, obj):
        return self._dados_lote(obj).get("status", "pendente")

    def get_nota(self, obj):
        nota = self._dados_lote(obj).get("nota")
        return str(nota) if nota is not None else None

    def get_prazo_efetivo(self, obj):
        prazo = self._dados_lote(obj).get("prazo_efetivo")
        return prazo


# Representa a média de uma unidade e sua situação parcial.
class ResumoMediaSerializer(serializers.Serializer):
    modulo_id = serializers.IntegerField(required=False)
    nome = serializers.CharField(required=False)
    media = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        allow_null=True,
    )
    parcial = serializers.BooleanField()


# Representa os totais de atividades e entregas da turma para o professor.
class ResumoTurmaSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    publicadas = serializers.IntegerField()
    pendentes_publicacao = serializers.IntegerField()
    entregas = serializers.IntegerField()
    entregas_concluidas = serializers.IntegerField()


# Representa o resumo de pendências e prazos de um aluno.
class ResumoAlunoSerializer(serializers.Serializer):
    pendentes = serializers.IntegerField()
    concluidas = serializers.IntegerField()
    proximos_prazos = serializers.ListField(child=serializers.DictField())
