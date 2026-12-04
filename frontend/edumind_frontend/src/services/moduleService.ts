import type {
  ClassroomModule,
  CreateModuleRequest,
  DefineDistributionRequest,
  ModuleFilters,
  PaginatedResponse,
  UpdateModuleRequest,
} from '../models'
import { API_ENDPOINTS, buildQuery } from '../utils/api'
import { requestJson } from '../utils/requests'

export async function getModules(
  classroomId: number,
  token: string,
  filters: ModuleFilters = {},
): Promise<PaginatedResponse<ClassroomModule>> {
  const path = API_ENDPOINTS.classrooms.modules(classroomId)

  return requestJson<PaginatedResponse<ClassroomModule>>(`${path}${buildQuery(filters)}`, {
    method: 'GET',
    token,
  })
}

export async function createModule(
  classroomId: number,
  payload: CreateModuleRequest,
  token: string,
): Promise<ClassroomModule> {
  return requestJson<ClassroomModule>(API_ENDPOINTS.classrooms.modules(classroomId), {
    method: 'POST',
    body: payload,
    token,
  })
}

export async function updateModule(
  classroomId: number,
  moduleId: number,
  payload: UpdateModuleRequest,
  token: string,
): Promise<ClassroomModule> {
  return requestJson<ClassroomModule>(
    API_ENDPOINTS.classrooms.moduleDetail(classroomId, moduleId),
    { method: 'PATCH', body: payload, token },
  )
}

// A exclusão é lógica: a API só desativa o módulo e recusa quando há atividades ativas.
export async function deactivateModule(
  classroomId: number,
  moduleId: number,
  token: string,
): Promise<void> {
  return requestJson<void>(
    API_ENDPOINTS.classrooms.moduleDetail(classroomId, moduleId),
    { method: 'DELETE', token },
  )
}

// O critério de distribuição só pode ser definido uma vez por módulo.
export async function defineModuleDistribution(
  classroomId: number,
  moduleId: number,
  payload: DefineDistributionRequest,
  token: string,
): Promise<ClassroomModule> {
  return requestJson<ClassroomModule>(
    API_ENDPOINTS.classrooms.moduleDistribution(classroomId, moduleId),
    { method: 'POST', body: payload, token },
  )
}
