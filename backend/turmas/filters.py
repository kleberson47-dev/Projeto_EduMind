import django_filters

from .models import Activity, ClassroomMaterial, Module, Question


# Filtros explícitos de módulos; o módulo é referenciado pelo id para não consultar a tabela de módulos.
class ModuleFilter(django_filters.FilterSet):
    class Meta:
        model = Module
        fields = ["ativo"]


class ActivityFilter(django_filters.FilterSet):
    modulo = django_filters.NumberFilter(field_name="modulo_id")
    data_entrega_de = django_filters.DateFilter(
        field_name="data_entrega", lookup_expr="gte")
    data_entrega_ate = django_filters.DateFilter(
        field_name="data_entrega", lookup_expr="lte")

    class Meta:
        model = Activity
        fields = ["modulo", "tipo", "pontuada", "publicado", "ativo"]


class MaterialFilter(django_filters.FilterSet):
    modulo = django_filters.NumberFilter(field_name="modulo_id")

    class Meta:
        model = ClassroomMaterial
        fields = ["modulo", "ativo"]


# Filtros da listagem global do professor: os mesmos da turma, mais a escolha da turma.
class ActivityProfessorGlobalFilter(ActivityFilter):
    turma = django_filters.NumberFilter(field_name="turma_id")

    class Meta:
        model = Activity
        fields = ["turma", "modulo", "tipo", "pontuada", "publicado", "ativo"]


# Filtros da listagem global do aluno; o prazo usa a anotação `prazo_efetivo_calculado` da view, que considera o prazo individual.
class ActivityAlunoGlobalFilter(django_filters.FilterSet):
    turma = django_filters.NumberFilter(field_name="turma_id")
    prazo_de = django_filters.DateFilter(
        field_name="prazo_efetivo_calculado", lookup_expr="gte")
    prazo_ate = django_filters.DateFilter(
        field_name="prazo_efetivo_calculado", lookup_expr="lte")

    class Meta:
        model = Activity
        fields = ["turma", "tipo"]


class QuestionFilter(django_filters.FilterSet):
    modulo = django_filters.NumberFilter(field_name="modulo_id")
    busca = django_filters.CharFilter(
        field_name="enunciado",
        lookup_expr="icontains",
    )

    class Meta:
        model = Question
        fields = ["modulo", "dificuldade", "ativo", "no_banco"]


# Filtros da listagem global de questões do professor; inclui a turma.
class QuestionGlobalFilter(QuestionFilter):
    turma = django_filters.NumberFilter(field_name="turma_id")

    class Meta(QuestionFilter.Meta):
        fields = ["turma", *QuestionFilter.Meta.fields]
