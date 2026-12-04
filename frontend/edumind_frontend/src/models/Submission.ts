import type { PaginationParams } from './Pagination'

export type SubmissionStatus = 'em_andamento' | 'entregue'

export type LateDecision = 'pendente' | 'aceita' | 'recusada'

export interface AnswerOption {
  letra: string
  texto: string
}

// Questão exibida ao aluno durante a tentativa: sem gabarito e com as alternativas já embaralhadas.
export interface AttemptAnswer {
  questao_id: number
  ordem: number
  enunciado: string
  alternativas: AnswerOption[]
  resposta_marcada: string
}

export interface Attempt {
  id: number
  tentativa: number
  status: SubmissionStatus
  iniciada_em: string
  entregue_em: string | null
  atrasada: boolean
  decisao_atraso: LateDecision | null
  respostas: AttemptAnswer[]
}

export interface MarkedAnswer {
  questao_id: number
  resposta: string
}

export interface SaveAnswersRequest {
  respostas: MarkedAnswer[]
}

export interface SaveAnswersResponse {
  detail: string
}

export interface ReviewAnswer {
  questao_id: number
  ordem: number
  enunciado: string
  alternativas: string[]
  resposta_marcada: string
  resposta_correta: string
  justificativa: string
  correta: boolean | null
}

// Revisão completa; só é liberada depois que o gabarito estiver disponível.
export interface SubmissionReview {
  id: number
  tentativa: number
  status: SubmissionStatus
  entregue_em: string | null
  atrasada: boolean
  decisao_atraso: LateDecision | null
  texto: string
  arquivo: string | null
  feedback: string
  revisado_em: string | null
  respostas: ReviewAnswer[]
}

export interface WorkSubmissionRequest {
  arquivo?: File | null
  texto?: string
}

export interface ProfessorSubmission {
  id: number
  aluno_id: number
  aluno_nome: string
  aluno_email: string
  tentativa: number
  status: SubmissionStatus
  iniciada_em: string
  entregue_em: string | null
  atrasada: boolean
  decisao_atraso: LateDecision | null
  texto: string
  arquivo: string | null
  revisao_solicitada: boolean
  feedback: string
  revisado_em: string | null
  created_at: string
  updated_at: string
}

export type SubmissionFilters = PaginationParams

export interface ReviewFeedbackRequest {
  feedback: string
}

export interface LateDecisionRequest {
  aceitar: boolean
}

export interface IndividualDeadline {
  id: number
  atividade: number
  aluno: number
  nova_data_entrega: string
  criado_por: number
  created_at: string
  updated_at: string
}

export interface CreateIndividualDeadlineRequest {
  aluno: number
  nova_data_entrega: string
}

export interface DownloadedFile {
  blob: Blob
  filename: string
}
