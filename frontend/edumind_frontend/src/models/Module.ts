import type { PaginationParams } from './Pagination'

export type DistributionMode = 'media' | 'livre'

export interface ClassroomModule {
  id: number
  turma: number
  nome: string
  ordem: number
  modo_distribuicao: DistributionMode | null
  pesos_distribuidos: string
  ativo: boolean
  created_at: string
  updated_at: string
}

export interface CreateModuleRequest {
  nome: string
}

export type UpdateModuleRequest = Partial<CreateModuleRequest>

export interface DefineDistributionRequest {
  modo: DistributionMode
}

export interface ModuleFilters extends PaginationParams {
  ativo?: boolean
}
