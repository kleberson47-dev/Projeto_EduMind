from .activity_serializers import (
    ActivityAlunoGlobalSerializer,
    ActivityAlunoSerializer,
    ActivityProfessorGlobalSerializer,
    ActivitySerializer,
    ResumoAlunoSerializer,
    ResumoMediaSerializer,
    ResumoTurmaSerializer,
)
from .classroom_serializers import (
    ClassroomCreateSerializer,
    ClassroomDetailSerializer,
    ClassroomListSerializer,
    ClassroomUpdateSerializer,
    JoinClassroomSerializer,
)
from .common_serializers import ProfessorResumoSerializer
from .grade_serializers import GradeSerializer
from .lesson_serializers import LessonBlockSerializer, LessonSectionSerializer, LessonSerializer
from .material_serializers import ClassroomMaterialSerializer
from .module_serializers import DefinirModoDistribuicaoSerializer, ModuleSerializer
from .question_serializers import (
    ActivityCreateComQuestoesSerializer,
    QuestionNestedSerializer,
    QuestionParaResponderSerializer,
    QuestionSerializer,
)
from .submission_serializers import (
    DecisaoAtrasoSerializer,
    PrazoIndividualSerializer,
    ResponderRevisaoSerializer,
    SalvarRespostasSerializer,
    SolicitarRevisaoSerializer,
    SubmissionIniciarResponseSerializer,
    SubmissionProfessorSerializer,
    SubmissionRevisaoSerializer,
    TrabalhoEntregaSerializer,
)

__all__ = [
    "ActivitySerializer",
    "ActivityAlunoSerializer",
    "ActivityAlunoGlobalSerializer",
    "ActivityProfessorGlobalSerializer",
    "ClassroomCreateSerializer",
    "ClassroomDetailSerializer",
    "ClassroomListSerializer",
    "ClassroomMaterialSerializer",
    "ClassroomUpdateSerializer",
    "DefinirModoDistribuicaoSerializer",
    "GradeSerializer",
    "JoinClassroomSerializer",
    "LessonBlockSerializer",
    "LessonSectionSerializer",
    "LessonSerializer",
    "ModuleSerializer",
    "ProfessorResumoSerializer",
    "ActivityCreateComQuestoesSerializer",
    "QuestionNestedSerializer",
    "QuestionParaResponderSerializer",
    "QuestionSerializer",
    "DecisaoAtrasoSerializer",
    "PrazoIndividualSerializer",
    "ResponderRevisaoSerializer",
    "SalvarRespostasSerializer",
    "SolicitarRevisaoSerializer",
    "SubmissionIniciarResponseSerializer",
    "SubmissionProfessorSerializer",
    "SubmissionRevisaoSerializer",
    "TrabalhoEntregaSerializer",
    "ResumoAlunoSerializer",
    "ResumoMediaSerializer",
    "ResumoTurmaSerializer",
]
