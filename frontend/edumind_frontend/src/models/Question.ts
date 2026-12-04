import type { PaginationParams } from './Pagination'

export type QuestionDifficulty = 'facil' | 'medio' | 'dificil'

export interface Question {
  id: number
  turma: number
  modulo: number
  enunciado: string
  alternativa_a: string
  alternativa_b: string
  alternativa_c: string
  alternativa_d: string
  alternativa_e: string
  resposta_correta: string
  justificativa: string
  dificuldade: QuestionDifficulty
  no_banco: boolean
  atividade_origem: number | null
  ativo: boolean
  created_at: string
  updated_at: string
}

export interface CreateQuestionRequest {
  enunciado: string
  alternativa_a: string
  alternativa_b: string
  alternativa_c?: string
  alternativa_d?: string
  alternativa_e?: string
  resposta_correta: string
  justificativa?: string
  dificuldade?: QuestionDifficulty
  no_banco?: boolean
  atividade_origem?: number | null
  ativo?: boolean
}

export type UpdateQuestionRequest = Partial<CreateQuestionRequest>

export interface QuestionFilters extends PaginationParams {
  dificuldade?: QuestionDifficulty
  ativo?: boolean
  no_banco?: boolean
  busca?: string
  search?: string
}

// Questão sem gabarito nem justificativa, como é listada dentro de uma atividade.
export interface ActivityQuestionPreview {
  id: number
  enunciado: string
  alternativa_a: string
  alternativa_b: string
  alternativa_c: string
  alternativa_d: string
  alternativa_e: string
  dificuldade: QuestionDifficulty
}

// O `id` do vínculo é o id da questão vinculada.
export interface ActivityQuestionLink {
  id: number
  ordem: number
  questao: ActivityQuestionPreview
}

export interface LinkActivityQuestionRequest {
  questao_id: number
  ordem?: number
}
