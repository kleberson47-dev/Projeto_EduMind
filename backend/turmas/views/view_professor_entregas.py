import os

from django.core.exceptions import ValidationError
from django.http import FileResponse
from django.utils.functional import cached_property
from rest_framework import generics, permissions, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response

from ..models import Activity, Classroom, Grade, Submission
from ..pagination import PaginacaoPadrao
from ..serializers.grade_serializers import GradeSerializer
from ..serializers.submission_serializers import (
    DecisaoAtrasoSerializer,
    PrazoIndividualSerializer,
    ResponderRevisaoSerializer,
    SubmissionProfessorSerializer,
)
from ..services_entregas import (
    conceder_prazo,
    corrigir_trabalho,
    decidir_atraso,
    responder_revisao,
)


def _resposta_de_regra(exc):
    return Response(
        {"detail": " ".join(exc.messages)},
        status=status.HTTP_400_BAD_REQUEST,
    )


# Restringe a gestão de entregas ao professor proprietário da turma.
class TurmaDoProfessorEntregasMixin:
    @cached_property
    def turma(self):
        usuario = self.request.user
        if getattr(usuario, "role", None) != "professor":
            raise PermissionDenied(
                "Apenas professores podem gerenciar entregas.")
        turma = Classroom.objects.filter(
            pk=self.kwargs.get("id"),
            professor=usuario,
        ).first()
        if turma is None:
            raise NotFound(
                "Turma não encontrada ou não pertence ao professor.")
        return turma

    def get_atividade(self):
        atividade = Activity.objects.select_related("modulo").filter(
            pk=self.kwargs.get("activity_id"),
            turma=self.turma,
        ).first()
        if atividade is None:
            raise NotFound("Atividade não encontrada na turma.")
        return atividade

    def get_submission(self, request):
        submission = Submission.objects.select_related(
            "atividade",
            "aluno",
        ).filter(
            pk=self.kwargs.get("sid"),
            atividade=self.get_atividade(),
        ).first()
        if submission is None:
            raise NotFound("Entrega não encontrada.")
        return submission

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["turma"] = self.turma
        return context


# Lista todas as entregas de uma atividade para o professor.
class ProfessorActivitySubmissionListView(
    TurmaDoProfessorEntregasMixin,
    generics.ListAPIView,
):
    serializer_class = SubmissionProfessorSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = PaginacaoPadrao

    def get_queryset(self):
        return Submission.objects.filter(
            atividade=self.get_atividade(),
        ).select_related("aluno", "atividade").order_by("-iniciada_em")


# Corrige manualmente uma entrega de trabalho.
class ProfessorSubmissionCorrigirTrabalhoView(
    TurmaDoProfessorEntregasMixin,
    generics.GenericAPIView,
):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        submission = self.get_submission(request)
        valor = request.data.get("valor")
        if valor is None:
            return Response(
                {"valor": "Informe a nota da entrega."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            grade = corrigir_trabalho(submission, valor)
        except ValidationError as exc:
            return _resposta_de_regra(exc)
        serializer = GradeSerializer(
            grade,
            context=self.get_serializer_context(),
        )
        return Response(serializer.data)


# Responde uma solicitação de revisão aberta.
class ProfessorSubmissionResponderRevisaoView(
    TurmaDoProfessorEntregasMixin,
    generics.GenericAPIView,
):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        submission = self.get_submission(request)
        serializer = ResponderRevisaoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            submission = responder_revisao(
                submission,
                serializer.validated_data["feedback"],
            )
        except ValidationError as exc:
            return _resposta_de_regra(exc)
        return Response(
            SubmissionProfessorSerializer(
                submission,
                context=self.get_serializer_context(),
            ).data
        )


# Aceita ou recusa uma entrega atrasada.
class ProfessorSubmissionDecisaoAtrasoView(
    TurmaDoProfessorEntregasMixin,
    generics.GenericAPIView,
):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        submission = self.get_submission(request)
        serializer = DecisaoAtrasoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            submission = decidir_atraso(
                submission,
                serializer.validated_data["aceitar"],
            )
        except ValidationError as exc:
            return _resposta_de_regra(exc)
        return Response(
            SubmissionProfessorSerializer(
                submission,
                context=self.get_serializer_context(),
            ).data
        )


# Concede ou atualiza um prazo individual para o aluno.
class ProfessorActivityPrazoIndividualView(
    TurmaDoProfessorEntregasMixin,
    generics.GenericAPIView,
):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        atividade = self.get_atividade()
        serializer = PrazoIndividualSerializer(
            data=request.data,
            context=self.get_serializer_context(),
        )
        serializer.is_valid(raise_exception=True)
        try:
            prazo = conceder_prazo(
                atividade,
                serializer.validated_data["aluno"],
                serializer.validated_data["nova_data_entrega"],
                request.user,
            )
        except ValidationError as exc:
            return _resposta_de_regra(exc)
        serializer = PrazoIndividualSerializer(
            prazo,
            context=self.get_serializer_context(),
        )
        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED,
        )


# Ajusta uma nota existente ou cria a nota manual para o aluno.
class ProfessorActivityGradeAdjustView(
    TurmaDoProfessorEntregasMixin,
    generics.GenericAPIView,
):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        atividade = self.get_atividade()
        aluno_id = request.data.get("aluno") or request.data.get("aluno_id")
        if aluno_id is None:
            return Response(
                {"aluno": "Informe o aluno."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        grade = Grade.objects.filter(
            atividade=atividade,
            turma=self.turma,
            aluno_id=aluno_id,
        ).first()
        dados = dict(request.data)
        dados.pop("aluno_id", None)

        if grade is None:
            dados["aluno"] = aluno_id
            dados["atividade"] = atividade.pk
            serializer = GradeSerializer(
                data=dados,
                context=self.get_serializer_context(),
            )
            serializer.is_valid(raise_exception=True)
            grade = serializer.save(turma=self.turma)
            if "valor" in request.data:
                if grade.valor_automatico is None:
                    grade.valor_automatico = grade.valor
                grade.origem = "manual"
                grade.save(update_fields=[
                    "valor",
                    "valor_automatico",
                    "origem",
                    "updated_at",
                ])
            return Response(
                GradeSerializer(
                    grade,
                    context=self.get_serializer_context(),
                ).data,
                status=status.HTTP_201_CREATED,
            )

        serializer = GradeSerializer(
            grade,
            data=dados,
            partial=True,
            context=self.get_serializer_context(),
        )
        serializer.is_valid(raise_exception=True)
        grade = serializer.save()
        return Response(
            GradeSerializer(
                grade,
                context=self.get_serializer_context(),
            ).data
        )


# Permite ao professor dono da turma baixar o arquivo da entrega.
class ProfessorSubmissionDownloadView(
    TurmaDoProfessorEntregasMixin,
    generics.GenericAPIView,
):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        submission = self.get_submission(request)
        if not submission.arquivo:
            raise NotFound("Arquivo não encontrado.")
        try:
            arquivo = submission.arquivo.open("rb")
        except FileNotFoundError as exc:
            raise NotFound("Arquivo não encontrado.") from exc

        return FileResponse(
            arquivo,
            as_attachment=True,
            filename=os.path.basename(submission.arquivo.name),
            headers={"X-Content-Type-Options": "nosniff"},
        )
