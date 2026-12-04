from django.contrib.auth import get_user_model
from rest_framework import serializers

from ..models import Classroom, Enrollment
from ..services import criar_turma_para_professor
from .common_serializers import ProfessorResumoSerializer

User = get_user_model()


# Valida e cria uma nova turma pelo professor autenticado.
class ClassroomCreateSerializer(serializers.ModelSerializer):
    professor = ProfessorResumoSerializer(read_only=True)

    class Meta:
        model = Classroom
        fields = [
            "id",
            "nome",
            "descricao",
            "criterios_avaliacao",
            "regras",
            "codigo_acesso",
            "professor",
            "ativo",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "codigo_acesso",
            "professor",
            "ativo",
            "created_at",
        ]

    def create(self, validated_data):
        request = self.context.get("request")
        if request is None or request.user.is_anonymous:
            raise serializers.ValidationError("Autenticação necessária.")

        return criar_turma_para_professor(
            professor=request.user,
            nome=validated_data.get("nome", ""),
            descricao=validated_data.get("descricao", ""),
            criterios_avaliacao=validated_data.get("criterios_avaliacao", ""),
            regras=validated_data.get("regras", ""),
        )


# Lista as turmas em formato resumido para listagens do professor ou do aluno.
class ClassroomListSerializer(serializers.ModelSerializer):
    professor_nome = serializers.SerializerMethodField()

    class Meta:
        model = Classroom
        fields = [
            "id",
            "nome",
            "descricao",
            "codigo_acesso",
            "professor_nome",
            "ativo",
        ]
        read_only_fields = ["id", "codigo_acesso", "professor_nome", "ativo"]

    def get_professor_nome(self, obj):
        return obj.professor.nome


# Expõe os detalhes completos de uma turma para o aluno ou professor.
class ClassroomDetailSerializer(serializers.ModelSerializer):
    professor = ProfessorResumoSerializer(read_only=True)
    numero_alunos = serializers.SerializerMethodField()

    class Meta:
        model = Classroom
        fields = [
            "id",
            "nome",
            "descricao",
            "codigo_acesso",
            "criterios_avaliacao",
            "regras",
            "professor",
            "numero_alunos",
            "ativo",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "codigo_acesso",
            "professor",
            "numero_alunos",
            "ativo",
            "created_at",
            "updated_at",
        ]

    def get_numero_alunos(self, obj):
        return obj.enrollments.filter(ativo=True).count()


# Lista os alunos matriculados em uma turma para o professor.
class ClassroomAlunoSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source="aluno.id", read_only=True)
    nome = serializers.CharField(source="aluno.nome", read_only=True)
    email = serializers.EmailField(source="aluno.email", read_only=True)

    class Meta:
        model = Enrollment
        fields = [
            "id",
            "nome",
            "email",
            "ativo",
            "data_entrada",
        ]
        read_only_fields = fields


# Permite atualizar os dados básicos da turma pelo professor.
class ClassroomUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Classroom
        fields = [
            "nome",
            "descricao",
            "criterios_avaliacao",
            "regras",
            "ativo",
        ]

    def validate_nome(self, value):
        nome = value.strip()
        if not nome:
            raise serializers.ValidationError("O nome da turma é obrigatório.")
        return nome


# Valida o código de acesso usado para o aluno entrar em uma turma.
class JoinClassroomSerializer(serializers.Serializer):
    codigo_acesso = serializers.CharField(max_length=30)

    def validate_codigo_acesso(self, value):
        codigo = value.strip().upper()
        if not codigo:
            raise serializers.ValidationError("Código da turma é obrigatório.")
        return codigo
