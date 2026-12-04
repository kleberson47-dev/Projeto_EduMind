from django.db.models import DateField, F, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied, ValidationError

from ..filters import ActivityAlunoGlobalFilter, ActivityProfessorGlobalFilter
from ..models import Activity, PrazoIndividual
from ..pagination import PaginacaoPadrao
from ..serializers.activity_serializers import (
    ActivityAlunoGlobalSerializer,
    ActivityProfessorGlobalSerializer,
)
from ..services_atividades import (
    STATUS_ATIVIDADE_ALUNO,
    calcular_status_lote,
    contar_entregas_por_atividade,
    filtrar_atividades_por_status,
)


# Lista as atividades do aluno em todas as turmas, com status e nota calculados em lote.
class AlunoAtividadesGlobaisView(generics.ListAPIView):
    serializer_class = ActivityAlunoGlobalSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = PaginacaoPadrao
    filter_backends = [DjangoFilterBackend]
    filterset_class = ActivityAlunoGlobalFilter

    def get_queryset(self):
        usuario = self.request.user
        if getattr(usuario, "role", None) != "aluno":
            raise PermissionDenied("Apenas alunos podem consultar suas atividades.")

        prazo_individual = PrazoIndividual.objects.filter(
            atividade=OuterRef("pk"),
            aluno=usuario,
        ).values("nova_data_entrega")[:1]

        return (
            Activity.objects.filter(
                Q(data_inicio__isnull=True)
                | Q(data_inicio__lte=timezone.localdate()),
                turma__enrollments__aluno=usuario,
                turma__enrollments__ativo=True,
                turma__ativo=True,
                ativo=True,
                publicado=True,
            )
            .select_related("turma", "modulo")
            .annotate(
                prazo_efetivo_calculado=Coalesce(
                    Subquery(prazo_individual),
                    F("data_entrega"),
                    output_field=DateField(),
                )
            )
            .order_by(
                F("prazo_efetivo_calculado").asc(nulls_last=True),
                "-created_at",
            )
        )

    def list(self, request, *args, **kwargs):
        status_filtro = request.query_params.get("status")
        if status_filtro and status_filtro not in STATUS_ATIVIDADE_ALUNO:
            raise ValidationError({"status": "Status de atividade inválido."})

        # O status é calculado em Python, então precisa ser aplicado antes da paginação.
        atividades = list(self.filter_queryset(self.get_queryset()))
        dados_status = calcular_status_lote(atividades, request.user)
        if status_filtro:
            atividades = filtrar_atividades_por_status(
                atividades,
                dados_status,
                status_filtro,
            )

        pagina = self.paginate_queryset(atividades)
        serializer = self.get_serializer(
            pagina,
            many=True,
            context={
                **self.get_serializer_context(),
                "status_atividades": dados_status,
            },
        )
        return self.get_paginated_response(serializer.data)


# Lista as atividades de todas as turmas do professor, com as contagens de entregas da página.
class ProfessorAtividadesGlobaisView(generics.ListAPIView):
    serializer_class = ActivityProfessorGlobalSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = PaginacaoPadrao
    filter_backends = [DjangoFilterBackend]
    filterset_class = ActivityProfessorGlobalFilter

    def get_queryset(self):
        usuario = self.request.user
        if getattr(usuario, "role", None) != "professor":
            raise PermissionDenied("Apenas professores podem consultar estas atividades.")

        atividades = Activity.objects.filter(
            turma__professor=usuario,
            turma__ativo=True,
        ).select_related("turma", "modulo")

        # Atividades desativadas só aparecem quando o filtro `ativo` é informado.
        if "ativo" not in self.request.query_params:
            atividades = atividades.filter(ativo=True)

        return atividades.order_by(
            F("data_entrega").asc(nulls_last=True),
            "-created_at",
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        pagina = self.paginate_queryset(queryset)
        contagens = contar_entregas_por_atividade(
            [atividade.pk for atividade in pagina]
        )
        serializer = self.get_serializer(
            pagina,
            many=True,
            context={
                **self.get_serializer_context(),
                "contagens_entregas": contagens,
            },
        )
        return self.get_paginated_response(serializer.data)
