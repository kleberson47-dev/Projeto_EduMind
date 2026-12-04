export interface ModuleAverage {
  modulo_id: number
  nome: string
  media: string | null
  parcial: boolean
}

export interface GradeSummary {
  media: string | null
  parcial: boolean
  modulos: ModuleAverage[]
}

export interface ClassroomActivitySummary {
  total: number
  publicadas: number
  pendentes_publicacao: number
  entregas: number
  entregas_concluidas: number
}

export interface UpcomingDeadline {
  atividade_id: number
  titulo: string
  prazo: string
}

export interface StudentActivitySummary {
  pendentes: number
  concluidas: number
  proximos_prazos: UpcomingDeadline[]
}

export interface StudentDashboardClassroom {
  turma_id: number
  nome: string
  resumo: StudentActivitySummary
  media: string | null
}

export interface StudentDashboardSummary {
  turmas: StudentDashboardClassroom[]
}

export interface ProfessorDashboardClassroom {
  turma_id: number
  nome: string
  resumo: ClassroomActivitySummary
}

export interface ProfessorDashboardSummary {
  turmas: ProfessorDashboardClassroom[]
}
