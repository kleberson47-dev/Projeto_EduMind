import os

from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import FileResponse
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response

from ..models import Activity, Classroom, Grade, Submission
from ..pagination import PaginacaoPadrao
from ..serializers.activity_serializers import ActivitySerializer
from ..serializers.submission_serializers import (
    SalvarRespostasSerializer,
    SubmissionIniciarResponseSerializer,
    SubmissionRevisaoSerializer,
    TrabalhoEntregaSerializer,
)
from ..services_entregas import (
    entregar_tentativa,
    entregar_trabalho,
    finalizar_tentativa_expirada_do_aluno,
    gabarito_liberado,
    iniciar_tentativa,
    salvar_respostas,
    solicitar_revisao,
)


def _resposta_de_regra(exc):
    return Response(
        {"detail": " ".join(exc.messages)},
        status=status.HTTP_400_BAD_REQUEST,
    )


# Restringe as operações do aluno às turmas em que ele está matriculado e ativo.
class TurmaDoAlunoAtividadesMixin:
    def get_turma(self):
        usuario = self.request.user
        if getattr(usuario, "role", None) != "aluno":
            raise PermissionDenied("Apenas alunos podem acessar suas entregas.")

        turma = Classroom.objects.filter(
            pk=self.kwargs.get("id"),
            enrollments__aluno=usuario,
            enrollments__ativo=True,
            ativo=True,
        ).distinct().first()
        if turma is None:
            raise NotFound("Turma não encontrada ou matrícula inativa.")
        return turma

    def get_atividade(self):
        atividade = Activity.objects.select_related("modulo").filter(
            pk=self.kwargs.get("activity_id"),
            turma=self.get_turma(),
            ativo=True,
            publicado=True,
        ).first()
        if atividade is None:
            raise NotFound("Atividade não encontrada ou não publicada.")
        return atividade


# Lista as atividades do aluno com a nota atual e o status da entrega.
class AlunoActivityStatusListView(
    TurmaDoAlunoAtividadesMixin,
    generics.ListAPIView,
):
    serializer_class = ActivitySerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = PaginacaoPadrao

    def get_queryset(self):
        turma = self.get_turma()
        return Activity.objects.filter(
            Q(data_inicio__isnull=True)
            | Q(data_inicio__lte=timezone.localdate()),
            turma=turma,
            ativo=True,
            publicado=True,
        ).distinct().order_by("data_entrega", "-created_at")

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        atividades = page if page is not None else queryset

        resposta = []
        for atividade in atividades:
            grade = Grade.objects.filter(
                turma=atividade.turma,
                atividade=atividade,
                aluno=request.user,
                ativo=True,
            ).first()
            entrega = Submission.objects.filter(
                atividade=atividade,
                aluno=request.user,
            ).order_by("-tentativa").first()
            status_entrega = (
                entrega.status
                if entrega is not None
                else "nao_iniciada"
            )
            dados = ActivitySerializer(
                atividade,
                context=self.get_serializer_context(),
            ).data
            dados["status_entrega"] = status_entrega
            dados["tentativa"] = entrega.tentativa if entrega else None
            dados["nota"] = str(grade.valor) if grade is not None else None
            resposta.append(dados)

        if page is not None:
            return self.get_paginated_response(resposta)
        return Response(resposta)


# Exibe uma atividade publicada e os dados da entrega do aluno.
class AlunoActivityDetailView(
    TurmaDoAlunoAtividadesMixin,
    generics.RetrieveAPIView,
):
    serializer_class = ActivitySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        atividade = self.get_atividade()
        if (
            atividade.data_inicio is not None
            and timezone.localdate() < atividade.data_inicio
        ):
            raise NotFound("A atividade ainda não foi liberada.")
        return atividade

    def retrieve(self, request, *args, **kwargs):
        atividade = self.get_object()
        finalizar_tentativa_expirada_do_aluno(atividade, request.user)
        dados = ActivitySerializer(
            atividade,
            context=self.get_serializer_context(),
        ).data

        entrega = Submission.objects.filter(
            atividade=atividade,
            aluno=request.user,
        ).order_by("-tentativa").first()
        grade = Grade.objects.filter(
            turma=atividade.turma,
            atividade=atividade,
            aluno=request.user,
            ativo=True,
        ).first()
        dados["entrega"] = (
            SubmissionIniciarResponseSerializer(entrega).data
            if entrega is not None
            else None
        )
        dados["nota"] = str(grade.valor) if grade is not None else None
        return Response(dados)


# Inicia uma tentativa de prova, teste ou lista com questões.
class AlunoActivityAttemptStartView(
    TurmaDoAlunoAtividadesMixin,
    generics.GenericAPIView,
):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        atividade = self.get_atividade()
        try:
            submission = iniciar_tentativa(atividade, request.user)
        except ValidationError as exc:
            return _resposta_de_regra(exc)
        return Response(
            SubmissionIniciarResponseSerializer(submission).data,
            status=status.HTTP_200_OK,
        )


# Salva as respostas marcadas em uma tentativa em andamento.
class AlunoActivityAttemptAnswersView(
    TurmaDoAlunoAtividadesMixin,
    generics.GenericAPIView,
):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, *args, **kwargs):
        submission = self._get_submission(request)
        serializer = SalvarRespostasSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            salvar_respostas(submission, serializer.validated_data)
        except ValidationError as exc:
            return _resposta_de_regra(exc)
        return Response({"detail": "Respostas salvas."})

    def _get_submission(self, request):
        atividade = self.get_atividade()
        submission = Submission.objects.filter(
            atividade=atividade,
            aluno=request.user,
            tentativa=kwargs_tentativa(self.kwargs),
        ).first()
        if submission is None:
            raise NotFound("Tentativa não encontrada.")
        return submission


# Corrige e entrega uma tentativa em andamento.
class AlunoActivityAttemptSubmitView(
    TurmaDoAlunoAtividadesMixin,
    generics.GenericAPIView,
):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        atividade = self.get_atividade()
        submission = Submission.objects.filter(
            atividade=atividade,
            aluno=request.user,
            tentativa=kwargs_tentativa(self.kwargs),
        ).first()
        if submission is None:
            raise NotFound("Tentativa não encontrada.")
        try:
            submission = entregar_tentativa(submission)
        except ValidationError as exc:
            return _resposta_de_regra(exc)
        return Response(
            SubmissionIniciarResponseSerializer(submission).data,
        )


def kwargs_tentativa(kwargs):
    return kwargs.get("n") or kwargs.get("tentativa")


# Envia um trabalho como arquivo ou texto em uma nova tentativa.
class AlunoActivityWorkSubmissionView(
    TurmaDoAlunoAtividadesMixin,
    generics.GenericAPIView,
):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        atividade = self.get_atividade()
        serializer = TrabalhoEntregaSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        try:
            submission = entregar_trabalho(
                atividade,
                request.user,
                arquivo=serializer.validated_data.get("arquivo"),
                texto=serializer.validated_data.get("texto", ""),
            )
        except ValidationError as exc:
            return _resposta_de_regra(exc)
        return Response(
            SubmissionRevisaoSerializer(submission).data,
            status=status.HTTP_201_CREATED,
        )


# Solicita revisão de uma entrega de trabalho.
class AlunoActivitySubmissionRevisionView(
    TurmaDoAlunoAtividadesMixin,
    generics.GenericAPIView,
):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        submission = self._get_submission(request)
        try:
            submission = solicitar_revisao(submission)
        except ValidationError as exc:
            return _resposta_de_regra(exc)
        return Response(
            SubmissionRevisaoSerializer(submission).data,
        )

    def get(self, request, *args, **kwargs):
        submission = self._get_submission(request)
        if not gabarito_liberado(submission):
            raise PermissionDenied("O gabarito ainda não foi liberado.")
        return Response(
            SubmissionRevisaoSerializer(submission).data,
        )

    def _get_submission(self, request):
        atividade = self.get_atividade()
        tentativa = kwargs_tentativa(self.kwargs)
        if tentativa is not None:
            submission = Submission.objects.filter(
                atividade=atividade,
                aluno=request.user,
                tentativa=tentativa,
            ).first()
            if submission is not None:
                return submission

        submission = Submission.objects.filter(
            pk=kwargs_submission_id(self.kwargs),
            atividade=atividade,
            aluno=request.user,
        ).first()
        if submission is None:
            raise NotFound("Entrega não encontrada.")
        return submission


def kwargs_submission_id(kwargs):
    return kwargs.get("sid") or kwargs.get("submission_id")


# Entrega o próprio arquivo ao aluno dono ou bloqueia outros usuários.
class AlunoActivitySubmissionDownloadView(
    TurmaDoAlunoAtividadesMixin,
    generics.GenericAPIView,
):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        if getattr(request.user, "role", None) == "professor":
            atividade = Activity.objects.filter(
                pk=self.kwargs.get("activity_id"),
                turma_id=self.kwargs.get("id"),
                turma__professor=request.user,
            ).first()
            if atividade is None:
                raise NotFound("Atividade não encontrada ou não pertence ao professor.")
            submission = Submission.objects.filter(
                pk=kwargs_submission_id(self.kwargs),
                atividade=atividade,
            ).first()
            if submission is None or not submission.arquivo:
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

        atividade = self.get_atividade()
        submission = Submission.objects.filter(
            pk=kwargs_submission_id(self.kwargs),
            atividade=atividade,
            aluno=request.user,
        ).first()
        if submission is None or not submission.arquivo:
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
