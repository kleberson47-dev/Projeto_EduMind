from django.urls import path

from .views import (
    AlunoClassroomActivityListView,
    AlunoClassroomDetailView,
    AlunoClassroomGradeListView,
    AlunoClassroomLessonDetailView,
    AlunoClassroomLessonListView,
    AlunoClassroomListView,
    AlunoClassroomMaterialListView,
    AlunoLessonBlockListView,
    AlunoLessonSectionListView,
    ClassroomMaterialDownloadView,
    JoinClassroomView,
    ProfessorClassroomActivityDetailView,
    ProfessorClassroomActivityListCreateView,
    ProfessorClassroomActivityPublishView,
    ProfessorClassroomDetailView,
    ProfessorClassroomGradeListCreateView,
    ProfessorClassroomMaterialDetailView,
    ProfessorClassroomMaterialListCreateView,
    ProfessorClassroomModuleDetailView,
    ProfessorClassroomModuleDistributionView,
    ProfessorClassroomModuleListCreateView,
    ProfessorClassroomStudentListView,
    ProfessorLessonDetailUpdateView,
    ProfessorClassroomLessonListCreateView,
    ProfessorClassroomListCreateView,
    ProfessorLessonBlockDetailUpdateView,
    ProfessorLessonBlockListCreateView,
    ProfessorLessonSectionDetailUpdateView,
    ProfessorLessonSectionListCreateView,
    ProfessorActivityQuestionsView,
    ProfessorQuestionDetailView,
    ProfessorQuestionListCreateView,
    ProfessorQuestoesGlobaisView,
    AlunoActivityAttemptAnswersView,
    AlunoActivityAttemptStartView,
    AlunoActivityAttemptSubmitView,
    AlunoActivityDetailView,
    AlunoActivityStatusListView,
    AlunoActivitySubmissionDownloadView,
    AlunoActivitySubmissionRevisionView,
    AlunoActivityWorkSubmissionView,
    ProfessorActivityPrazoIndividualView,
    ProfessorActivityGradeAdjustView,
    ProfessorActivitySubmissionListView,
    ProfessorSubmissionCorrigirTrabalhoView,
    ProfessorSubmissionDecisaoAtrasoView,
    ProfessorSubmissionDownloadView,
    ProfessorSubmissionResponderRevisaoView,
    AlunoActivityTabsView,
    AlunoGradeSummaryView,
    ProfessorClassroomSummaryView,
    ProfessorSummaryView,
    StudentSummaryView,
    AlunoAtividadesGlobaisView,
    ProfessorAtividadesGlobaisView,
)

urlpatterns = [
    # Lista e cria turmas do professor; também expõe o endpoint de cadastro de turma.
    path("classrooms/", ProfessorClassroomListCreateView.as_view(),
         name="classrooms-list-create"),
    # Lista as turmas em que o aluno está matriculado.
    path("classrooms/me/", AlunoClassroomListView.as_view(),
         name="classrooms-student-list"),
    # Permite que um aluno entre em uma turma usando o código de acesso.
    path("classrooms/join/", JoinClassroomView.as_view(), name="classrooms-join"),
    # Detalha uma turma específica para consulta do aluno.
    path("classrooms/<int:id>/", AlunoClassroomDetailView.as_view(),
         name="classrooms-detail"),
    # Detalha e atualiza uma turma pertencente ao professor logado.
    path("classrooms/professor/<int:id>/",
         ProfessorClassroomDetailView.as_view(), name="classrooms-professor-detail"),
    # Lista e cria módulos (unidades) de uma turma do professor.
    path("classrooms/<int:id>/modules/",
         ProfessorClassroomModuleListCreateView.as_view(), name="classrooms-professor-modules"),
    # Detalha, renomeia e desativa um módulo específico.
    path("classrooms/<int:id>/modules/<int:module_id>/",
         ProfessorClassroomModuleDetailView.as_view(), name="classrooms-professor-module-detail"),
    # Define, uma única vez, o critério de distribuição de pontos do módulo.
    path("classrooms/<int:id>/modules/<int:module_id>/distribution/",
         ProfessorClassroomModuleDistributionView.as_view(), name="classrooms-professor-module-distribution"),
    # Lista e cria questões no banco da turma dentro de um módulo específico.
    path("classrooms/<int:id>/modules/<int:module_id>/questions/",
         ProfessorQuestionListCreateView.as_view(),
         name="classrooms-professor-module-questions"),
    # Detalha, atualiza ou desativa logicamente uma questão de um módulo.
    path("classrooms/<int:id>/modules/<int:module_id>/questions/<int:question_id>/",
         ProfessorQuestionDetailView.as_view(),
         name="classrooms-professor-module-question-detail"),
    # Lista os alunos ativos matriculados na turma do professor, com busca.
    path("classrooms/<int:id>/students/",
         ProfessorClassroomStudentListView.as_view(), name="classrooms-professor-students"),
    # Lista e cria atividades da turma do professor.
    path("classrooms/<int:id>/activities/",
         ProfessorClassroomActivityListCreateView.as_view(), name="classrooms-professor-activities"),
    # Lista as atividades publicadas e liberadas ao aluno dentro da turma.
    path("classrooms/<int:id>/activities/student/",
         AlunoClassroomActivityListView.as_view(), name="classrooms-student-activities"),
    # Agrupa as atividades do aluno em pendentes e concluídas.
    path("classrooms/<int:id>/activities/student/tabs/",
         AlunoActivityTabsView.as_view(),
         name="classrooms-student-activity-tabs"),
    # Exibe uma atividade publicada com a entrega atual do aluno.
    path("classrooms/<int:id>/activities/<int:activity_id>/student/",
         AlunoActivityDetailView.as_view(),
         name="classrooms-student-activity-detail"),
    # Inicia uma tentativa da atividade.
    path("classrooms/<int:id>/activities/<int:activity_id>/attempts/",
         AlunoActivityAttemptStartView.as_view(),
         name="classrooms-student-activity-attempt-start"),
    # Salva ou entrega uma tentativa existente.
    path("classrooms/<int:id>/activities/<int:activity_id>/attempts/<int:n>/answers/",
         AlunoActivityAttemptAnswersView.as_view(),
         name="classrooms-student-activity-attempt-answers"),
    path("classrooms/<int:id>/activities/<int:activity_id>/attempts/<int:n>/submit/",
         AlunoActivityAttemptSubmitView.as_view(),
         name="classrooms-student-activity-attempt-submit"),
    # Exibe o gabarito/liberação da tentativa concluída.
    path("classrooms/<int:id>/activities/<int:activity_id>/attempts/<int:n>/review/",
         AlunoActivitySubmissionRevisionView.as_view(),
         name="classrooms-student-activity-attempt-review"),
    # Envia uma entrega de trabalho.
    path("classrooms/<int:id>/activities/<int:activity_id>/submissions/",
         AlunoActivityWorkSubmissionView.as_view(),
         name="classrooms-student-activity-work-submission"),
    # Solicita revisão ou baixa a entrega de trabalho.
    path("classrooms/<int:id>/activities/<int:activity_id>/submissions/<int:sid>/revision/",
         AlunoActivitySubmissionRevisionView.as_view(),
         name="classrooms-student-activity-submission-revision"),
    path("classrooms/<int:id>/activities/<int:activity_id>/submissions/<int:sid>/download/",
         AlunoActivitySubmissionDownloadView.as_view(),
         name="classrooms-student-activity-submission-download"),
    # Lista as entregas de uma atividade para o professor.
    path("classrooms/<int:id>/activities/<int:activity_id>/submissions/professor/",
         ProfessorActivitySubmissionListView.as_view(),
         name="classrooms-professor-activity-submissions"),
    # Responde revisão, decide atraso ou baixa uma entrega como professor.
    path("classrooms/<int:id>/activities/<int:activity_id>/submissions/<int:sid>/feedback/",
         ProfessorSubmissionResponderRevisaoView.as_view(),
         name="classrooms-professor-submission-feedback"),
    path("classrooms/<int:id>/activities/<int:activity_id>/submissions/<int:sid>/late-decision/",
         ProfessorSubmissionDecisaoAtrasoView.as_view(),
         name="classrooms-professor-submission-late-decision"),
    # Corrige manualmente a nota de uma entrega de trabalho.
    path("classrooms/<int:id>/activities/<int:activity_id>/submissions/<int:sid>/grade/",
         ProfessorSubmissionCorrigirTrabalhoView.as_view(),
         name="classrooms-professor-submission-grade"),
    # Cria ou ajusta a nota de um aluno em uma atividade.
    path("classrooms/<int:id>/activities/<int:activity_id>/grades/adjust/",
         ProfessorActivityGradeAdjustView.as_view(),
         name="classrooms-professor-activity-grade-adjust"),
    # Concede prazo individual a um aluno.
    path("classrooms/<int:id>/activities/<int:activity_id>/extensions/",
         ProfessorActivityPrazoIndividualView.as_view(),
         name="classrooms-professor-activity-extension"),
    # Detalha, atualiza e remove (ou desativa) uma atividade do professor.
    path("classrooms/<int:id>/activities/<int:activity_id>/",
         ProfessorClassroomActivityDetailView.as_view(), name="classrooms-professor-activity-detail"),
    # Publica uma atividade para os alunos.
    path("classrooms/<int:id>/activities/<int:activity_id>/publish/",
         ProfessorClassroomActivityPublishView.as_view(), name="classrooms-professor-activity-publish"),
    # Lista, vincula e remove questões de uma atividade.
    path("classrooms/<int:id>/activities/<int:activity_id>/questions/",
         ProfessorActivityQuestionsView.as_view(),
         name="classrooms-professor-activity-questions"),
    # Lista e cadastra materiais complementares da turma do professor.
    path("classrooms/<int:id>/materials/",
         ProfessorClassroomMaterialListCreateView.as_view(), name="classrooms-professor-materials"),
    # Lista os materiais complementares disponíveis ao aluno.
    path("classrooms/<int:id>/materials/student/",
         AlunoClassroomMaterialListView.as_view(), name="classrooms-student-materials"),
    # Detalha, atualiza e remove um material do professor.
    path("classrooms/<int:id>/materials/<int:material_id>/",
         ProfessorClassroomMaterialDetailView.as_view(), name="classrooms-professor-material-detail"),
    # Baixa o arquivo privado do material (professor dono da turma ou aluno matriculado).
    path("classrooms/<int:id>/materials/<int:material_id>/download/",
         ClassroomMaterialDownloadView.as_view(), name="classrooms-material-download"),
    # Lista e cria aulas de uma turma do professor.
    path("classrooms/<int:id>/lessons/",
         ProfessorClassroomLessonListCreateView.as_view(), name="classrooms-professor-lessons"),
    # Detalha e atualiza uma aula específica do professor.
    path("classrooms/<int:id>/lessons/professor/<int:lesson_id>/",
         ProfessorLessonDetailUpdateView.as_view(), name="classrooms-professor-lesson-detail"),
    # Lista e cria seções dentro de uma aula do professor.
    path("classrooms/<int:id>/lessons/<int:lesson_id>/sections/",
         ProfessorLessonSectionListCreateView.as_view(), name="classrooms-professor-sections"),
    # Detalha e atualiza uma seção específica de uma aula do professor.
    path("classrooms/<int:id>/lessons/<int:lesson_id>/sections/<int:section_id>/",
         ProfessorLessonSectionDetailUpdateView.as_view(), name="classrooms-professor-section-detail"),
    # Lista e cria blocos de conteúdo dentro de uma seção do professor.
    path("classrooms/<int:id>/lessons/<int:lesson_id>/sections/<int:section_id>/blocks/",
         ProfessorLessonBlockListCreateView.as_view(), name="classrooms-professor-blocks"),
    # Detalha e atualiza um bloco de conteúdo específico do professor.
    path("classrooms/<int:id>/lessons/<int:lesson_id>/sections/<int:section_id>/blocks/<int:block_id>/",
         ProfessorLessonBlockDetailUpdateView.as_view(), name="classrooms-professor-block-detail"),
    # Lista as aulas disponíveis para o aluno dentro da turma.
    path("classrooms/<int:id>/lessons/student/",
         AlunoClassroomLessonListView.as_view(), name="classrooms-student-lessons"),
    # Lista as seções de uma aula para o aluno visualizar o conteúdo.
    path("classrooms/<int:id>/lessons/<int:lesson_id>/sections/student/",
         AlunoLessonSectionListView.as_view(), name="classrooms-student-sections"),
    # Lista os blocos de uma seção para o aluno consumir o material didático.
    path("classrooms/<int:id>/lessons/<int:lesson_id>/sections/<int:section_id>/blocks/student/",
         AlunoLessonBlockListView.as_view(), name="classrooms-student-blocks"),
    # Detalha uma aula específica para leitura pelo aluno.
    path("classrooms/<int:id>/lessons/<int:lesson_id>/",
         AlunoClassroomLessonDetailView.as_view(), name="classrooms-student-lesson-detail"),
    # Lista e registra notas de uma turma pelo professor.
    path("classrooms/<int:id>/grades/",
         ProfessorClassroomGradeListCreateView.as_view(), name="classrooms-professor-grades"),
    # Lista as notas do aluno dentro da turma.
    path("classrooms/<int:id>/grades/student/",
         AlunoClassroomGradeListView.as_view(), name="classrooms-student-grades"),
    # Exibe médias por unidade e média final da turma para o aluno.
    path("classrooms/<int:id>/grades/student/summary/",
         AlunoGradeSummaryView.as_view(),
         name="classrooms-student-grades-summary"),
    # Exibe o resumo geral da turma para o professor.
    path("classrooms/<int:id>/summary/",
         ProfessorClassroomSummaryView.as_view(),
         name="classrooms-professor-summary"),
    # Exibe o dashboard do aluno em todas as turmas.
    path("student/summary/",
         StudentSummaryView.as_view(),
         name="student-summary"),
    # Exibe o dashboard do professor em todas as turmas.
    path("professor/summary/",
         ProfessorSummaryView.as_view(),
         name="professor-summary"),
    # Lista as atividades do aluno em todas as turmas (filtros: turma, tipo, status, prazo_de, prazo_ate).
    path("student/activities/",
         AlunoAtividadesGlobaisView.as_view(),
         name="student-activities"),
    # Lista as questões de todas as turmas do professor (filtros: turma, modulo, dificuldade, ativo, no_banco, busca).
    path("professor/questions/",
         ProfessorQuestoesGlobaisView.as_view(),
         name="professor-questions"),
    # Lista as atividades de todas as turmas do professor (filtros: turma, modulo, tipo, publicado, ativo, data_entrega_de, data_entrega_ate).
    path("professor/activities/",
         ProfessorAtividadesGlobaisView.as_view(),
         name="professor-activities"),
]
