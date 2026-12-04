import type { PaginationParams } from './Pagination'
import type { Attempt } from './Submission'

export type ActivityType = 'trabalho' | 'prova' | 'teste' | 'lista' | 'recuperacao'

export type RecoveryMode = 'prova' | 'unidade'

export type StudentActivityStatus =
  | 'pendente'
  | 'em_andamento'
  | 'entregue'
  | 'atraso'
  | 'atrasada_aguardando_decisao'
  | 'concluida'

export interface Activity {
  id: number
  turma: number
  modulo: number
  titulo: string
  descricao: string
  tipo: ActivityType
  pontuada: boolean
  peso: string | null
  data_inicio: string | null
  data_entrega: string | null
  publicado: boolean
  max_revisoes: number
  quantidade_sorteio: number | null
  modo_recuperacao: RecoveryMode | null
  ativo: boolean
  created_at: string
  updated_at: string
}

export interface CreateActivityRequest {
  modulo: number
  titulo: string
  descricao?: string
  tipo: ActivityType
  pontuada?: boolean
  peso?: string | number | null
  data_inicio?: string | null
  data_entrega?: string | null
  max_revisoes?: number
  quantidade_sorteio?: number | null
  modo_recuperacao?: RecoveryMode | null
  ativo?: boolean
}

// O tipo e o módulo de uma atividade não podem ser alterados depois de criada.
export type UpdateActivityRequest = Partial<Omit<CreateActivityRequest, 'modulo' | 'tipo'>>

export interface DeleteActivityResponse {
  detail: string
  resultado: 'excluida' | 'desativada'
}

export interface ProfessorActivityFilters extends PaginationParams {
  modulo?: number
  tipo?: ActivityType
  pontuada?: boolean
  publicado?: boolean
  ativo?: boolean
  data_entrega_de?: string
  data_entrega_ate?: string
}

export interface ProfessorGlobalActivityFilters extends ProfessorActivityFilters {
  turma?: number
}

export interface StudentActivity {
  id: number
  titulo: string
  descricao: string
  tipo: ActivityType
  pontuada: boolean
  peso: string | null
  data_inicio: string | null
  data_entrega: string | null
  prazo_efetivo: string | null
  status: StudentActivityStatus
  nota: string | null
  modulo: number
  ativo: boolean
}

export interface StudentGlobalActivity extends StudentActivity {
  turma: number
  turma_nome: string
  modulo_nome: string
}

export interface StudentActivityTabs {
  pendentes: StudentActivity[]
  concluidas: StudentActivity[]
}

export interface StudentActivityDetail extends Activity {
  entrega: Attempt | null
  nota: string | null
}

export interface StudentGlobalActivityFilters extends PaginationParams {
  turma?: number
  tipo?: ActivityType
  status?: StudentActivityStatus
  prazo_de?: string
  prazo_ate?: string
}

export interface ProfessorGlobalActivity {
  id: number
  titulo: string
  tipo: ActivityType
  pontuada: boolean
  peso: string | null
  data_inicio: string | null
  data_entrega: string | null
  publicado: boolean
  ativo: boolean
  turma: number
  turma_nome: string
  modulo: number
  modulo_nome: string
  total_entregas: number
  entregas_a_corrigir: number
}
