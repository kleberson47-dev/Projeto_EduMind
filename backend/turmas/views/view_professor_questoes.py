from django.core.exceptions import ValidationError
from django.utils.functional import cached_property
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import generics, permissions, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.filters import SearchFilter
from rest_framework.response import Response

from ..filters import QuestionFilter, QuestionGlobalFilter
from ..models import Activity, Classroom, Module, Question
from ..pagination import PaginacaoPadrao
from ..serializers.question_serializers import (
    QuestionGlobalSerializer,
    QuestionParaResponderSerializer,
    QuestionSerializer,
)
from ..services_questoes import (
    adicionar_questao_atividade,
    desativar_questao,
    remover_questao_atividade,
)


def _resposta_de_regra(exc):
    return Response(
        {"detail": " ".join(exc.messages)},
        status=status.HTTP_400_BAD_REQUEST,
    )


# Lista as questões de todas as turmas do professor, com filtros por turma, módulo e busca.
class ProfessorQuestoesGlobaisView(generics.ListAPIView):
    serializer_class = QuestionGlobalSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = PaginacaoPadrao
    filter_backends = [DjangoFilterBackend, SearchFilter]
    filterset_class = QuestionGlobalFilter
    search_fields = ["enunciado", "alternativa_a", "alternativa_b",
                     "alternativa_c", "alternativa_d", "alternativa_e"]

    def get_queryset(self):
        usuario = self.request.user
        if getattr(usuario, "role", None) != "professor":
            raise PermissionDenied("Apenas professores podem consultar o banco de questões.")

        return Question.objects.filter(
            turma__professor=usuario,
            turma__ativo=True,
        ).select_related("turma", "modulo").order_by("-created_at")


class TurmaDoProfessorQuestoesMixin:
    @cached_property
    def turma(self):
        usuario = self.request.user
        if getattr(usuario, "role", None) != "professor":
            raise PermissionDenied(
                "Apenas professores podem gerenciar o banco de questões.")

        turma = Classroom.objects.filter(
            id=self.kwargs.get("id"),
            professor=usuario,
        ).first()
        if turma is None:
            raise NotFound(
                "Turma não encontrada ou não pertence ao professor.")
        return turma

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["turma"] = self.turma
        return context

    @cached_property
    def modulo(self):
        modulo = Module.objects.filter(
            pk=self.kwargs.get("module_id"),
            turma=self.turma,
            ativo=True,
        ).first()
        if modulo is None:
            raise NotFound("Módulo não encontrado nesta turma.")
        return modulo


class ProfessorQuestionListCreateView(
    TurmaDoProfessorQuestoesMixin,
    generics.ListCreateAPIView,
):
    serializer_class = QuestionSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = PaginacaoPadrao
    filter_backends = [DjangoFilterBackend, SearchFilter]
    filterset_class = QuestionFilter
    search_fields = ["enunciado", "alternativa_a", "alternativa_b",
                     "alternativa_c", "alternativa_d", "alternativa_e"]

    def get_queryset(self):
        return Question.objects.filter(
            turma=self.turma,
            modulo=self.modulo,
        ).select_related("modulo", "atividade_origem").order_by("-created_at")

    def perform_create(self, serializer):
        serializer.save(modulo=self.modulo)


class ProfessorQuestionDetailView(
    TurmaDoProfessorQuestoesMixin,
    generics.RetrieveUpdateDestroyAPIView,
):
    serializer_class = QuestionSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_url_kwarg = "question_id"

    def get_queryset(self):
        return Question.objects.filter(
            turma=self.turma,
            modulo=self.modulo,
        ).select_related("modulo", "atividade_origem")

    def destroy(self, request, *args, **kwargs):
        questao = self.get_object()
        try:
            desativar_questao(questao)
        except ValidationError as exc:
            return _resposta_de_regra(exc)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProfessorActivityQuestionsView(
    TurmaDoProfessorQuestoesMixin,
    generics.GenericAPIView,
):
    permission_classes = [permissions.IsAuthenticated]

    def get_atividade(self):
        atividade = Activity.objects.select_related("modulo").filter(
            pk=self.kwargs.get("activity_id"),
            turma=self.turma,
        ).first()
        if atividade is None:
            raise NotFound("Atividade não encontrada ou não pertence à turma.")
        return atividade

    def get(self, request, *args, **kwargs):
        atividade = self.get_atividade()
        vinculos = atividade.atividade_questoes.select_related(
            "questao",
        ).order_by("ordem", "created_at")
        resposta = [
            {
                "id": vinculo.questao_id,
                "ordem": vinculo.ordem,
                "questao": QuestionParaResponderSerializer(
                    vinculo.questao,
                    context=self.get_serializer_context(),
                ).data,
            }
            for vinculo in vinculos
        ]
        return Response(resposta)

    def post(self, request, *args, **kwargs):
        atividade = self.get_atividade()
        questao_id = (
            request.data.get("questao_id")
            or request.data.get("question_id")
        )
        if questao_id is None:
            return Response(
                {"questao_id": "Informe a questão a vincular."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        questao = Question.objects.filter(
            pk=questao_id,
            turma=self.turma,
        ).first()
        if questao is None:
            return Response(
                {"questao_id": "Questão não encontrada nesta turma."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            vinculo = adicionar_questao_atividade(
                atividade,
                questao,
                request.data.get("ordem"),
            )
        except ValidationError as exc:
            return _resposta_de_regra(exc)

        return Response(
            {
                "id": vinculo.questao_id,
                "ordem": vinculo.ordem,
                "questao": QuestionParaResponderSerializer(
                    vinculo.questao,
                    context=self.get_serializer_context(),
                ).data,
            },
            status=status.HTTP_201_CREATED,
        )

    def delete(self, request, *args, **kwargs):
        atividade = self.get_atividade()
        questao_id = (
            request.data.get("questao_id")
            or request.data.get("question_id")
            or request.query_params.get("questao_id")
            or request.query_params.get("question_id")
        )
        if questao_id is None:
            return Response(
                {"questao_id": "Informe a questão a remover."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        questao = Question.objects.filter(
            pk=questao_id,
            turma=self.turma,
        ).first()
        if questao is None:
            return Response(
                {"questao_id": "Questão não encontrada nesta turma."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            remover_questao_atividade(atividade, questao)
        except ValidationError as exc:
            return _resposta_de_regra(exc)
        return Response(status=status.HTTP_204_NO_CONTENT)
