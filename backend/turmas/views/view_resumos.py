from django.db.models import Q
from django.utils import timezone
from django.utils.functional import cached_property
from rest_framework import generics, permissions
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response

from ..models import Activity, Classroom
from ..serializers.activity_serializers import (
    ActivityAlunoSerializer,
    ResumoAlunoSerializer,
    ResumoMediaSerializer,
    ResumoTurmaSerializer,
)
from ..services_atividades import (
    agrupar_atividades_por_abas,
    calcular_status_lote,
    obter_resumo_aluno,
    obter_resumo_atividades_turma,
)
from ..services_notas import calcular_media_final


# Restringe os resumos de turma ao professor proprietário.
class TurmaDoProfessorResumoMixin:
    @cached_property
    def turma(self):
        usuario = self.request.user
        if getattr(usuario, "role", None) != "professor":
            raise PermissionDenied("Apenas professores podem consultar este resumo.")
        turma = Classroom.objects.filter(
            pk=self.kwargs.get("id"),
            professor=usuario,
        ).first()
        if turma is None:
            raise NotFound("Turma não encontrada ou não pertence ao professor.")
        return turma


# Restringe os resumos e abas às turmas em que o aluno está matriculado.
class TurmaDoAlunoResumoMixin:
    def get_turma(self):
        usuario = self.request.user
        if getattr(usuario, "role", None) != "aluno":
            raise PermissionDenied("Apenas alunos podem consultar este resumo.")
        turma = Classroom.objects.filter(
            pk=self.kwargs.get("id"),
            enrollments__aluno=usuario,
            enrollments__ativo=True,
            ativo=True,
        ).distinct().first()
        if turma is None:
            raise NotFound("Turma não encontrada ou matrícula inativa.")
        return turma


# Agrupa as atividades da turma em pendentes e concluídas para o aluno.
class AlunoActivityTabsView(
    TurmaDoAlunoResumoMixin,
    generics.GenericAPIView,
):
    serializer_class = ActivityAlunoSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        turma = self.get_turma()
        atividades = list(
            Activity.objects.filter(
                Q(data_inicio__isnull=True)
                | Q(data_inicio__lte=timezone.localdate()),
                turma=turma,
                ativo=True,
                publicado=True,
            ).select_related("modulo").order_by(
                "data_entrega",
                "-created_at",
            )
        )
        status_atividades = calcular_status_lote(atividades, request.user)
        abas = agrupar_atividades_por_abas(atividades, request.user)
        context = {
            "request": request,
            "status_atividades": status_atividades,
        }
        return Response({
            "pendentes": ActivityAlunoSerializer(
                abas["pendentes"],
                many=True,
                context=context,
            ).data,
            "concluidas": ActivityAlunoSerializer(
                abas["concluidas"],
                many=True,
                context=context,
            ).data,
        })


# Exibe as médias das unidades e a média final da turma para o aluno.
class AlunoGradeSummaryView(
    TurmaDoAlunoResumoMixin,
    generics.GenericAPIView,
):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        turma = self.get_turma()
        resumo = calcular_media_final(request.user, turma)
        modulos = ResumoMediaSerializer(
            resumo["modulos"],
            many=True,
        )
        return Response({
            "media": resumo["media"],
            "parcial": resumo["parcial"],
            "modulos": modulos.data,
        })


# Exibe os totais da turma para o professor.
class ProfessorClassroomSummaryView(
    TurmaDoProfessorResumoMixin,
    generics.GenericAPIView,
):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        resumo = obter_resumo_atividades_turma(self.turma)
        return Response(ResumoTurmaSerializer(resumo).data)


# Exibe o dashboard do aluno em todas as turmas matriculadas.
class StudentSummaryView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        if getattr(request.user, "role", None) != "aluno":
            raise PermissionDenied("Apenas alunos podem consultar este resumo.")

        turmas = Classroom.objects.filter(
            enrollments__aluno=request.user,
            enrollments__ativo=True,
            ativo=True,
        ).distinct().order_by("nome")

        resultados = []
        media_total = []
        for turma in turmas:
            resumo = obter_resumo_aluno(request.user, turma)
            media = calcular_media_final(request.user, turma)["media"]
            if media is not None:
                media_total.append(media)
            resultados.append({
                "turma_id": turma.pk,
                "nome": turma.nome,
                "resumo": ResumoAlunoSerializer(resumo).data,
                "media": media,
            })

        return Response({
            "turmas": resultados,
        })


# Exibe o dashboard do professor em todas as turmas que possui.
class ProfessorSummaryView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        if getattr(request.user, "role", None) != "professor":
            raise PermissionDenied("Apenas professores podem consultar este resumo.")

        turmas = Classroom.objects.filter(
            professor=request.user,
            ativo=True,
        ).order_by("nome")
        resultados = []
        for turma in turmas:
            resumo = obter_resumo_atividades_turma(turma)
            resultados.append({
                "turma_id": turma.pk,
                "nome": turma.nome,
                "resumo": ResumoTurmaSerializer(resumo).data,
            })
        return Response({
            "turmas": resultados,
        })
