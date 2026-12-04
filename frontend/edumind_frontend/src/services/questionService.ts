import type {
  ActivityQuestionLink,
  CreateQuestionRequest,
  LinkActivityQuestionRequest,
  PaginatedResponse,
  Question,
  QuestionFilters,
  UpdateQuestionRequest,
} from '../models'
import { API_ENDPOINTS, buildQuery } from '../utils/api'
import { requestJson } from '../utils/requests'

export async function getModuleQuestions(
  classroomId: number,
  moduleId: number,
  token: string,
  filters: QuestionFilters = {},
): Promise<PaginatedResponse<Question>> {
  const path = API_ENDPOINTS.classrooms.moduleQuestions(classroomId, moduleId)

  return requestJson<PaginatedResponse<Question>>(`${path}${buildQuery(filters)}`, {
    method: 'GET',
    token,
  })
}

export async function getQuestionDetail(
  classroomId: number,
  moduleId: number,
  questionId: number,
  token: string,
): Promise<Question> {
  return requestJson<Question>(
    API_ENDPOINTS.classrooms.moduleQuestionDetail(classroomId, moduleId, questionId),
    { method: 'GET', token },
  )
}

export async function createQuestion(
  classroomId: number,
  moduleId: number,
  payload: CreateQuestionRequest,
  token: string,
): Promise<Question> {
  return requestJson<Question>(API_ENDPOINTS.classrooms.moduleQuestions(classroomId, moduleId), {
    method: 'POST',
    body: payload,
    token,
  })
}

export async function updateQuestion(
  classroomId: number,
  moduleId: number,
  questionId: number,
  payload: UpdateQuestionRequest,
  token: string,
): Promise<Question> {
  return requestJson<Question>(
    API_ENDPOINTS.classrooms.moduleQuestionDetail(classroomId, moduleId, questionId),
    { method: 'PATCH', body: payload, token },
  )
}

// A exclusão é lógica: a questão fica inativa, mas continua no histórico das atividades.
export async function deactivateQuestion(
  classroomId: number,
  moduleId: number,
  questionId: number,
  token: string,
): Promise<void> {
  return requestJson<void>(
    API_ENDPOINTS.classrooms.moduleQuestionDetail(classroomId, moduleId, questionId),
    { method: 'DELETE', token },
  )
}

export async function getActivityQuestions(
  classroomId: number,
  activityId: number,
  token: string,
): Promise<ActivityQuestionLink[]> {
  return requestJson<ActivityQuestionLink[]>(
    API_ENDPOINTS.classrooms.activityQuestions(classroomId, activityId),
    { method: 'GET', token },
  )
}

export async function linkQuestionToActivity(
  classroomId: number,
  activityId: number,
  payload: LinkActivityQuestionRequest,
  token: string,
): Promise<ActivityQuestionLink> {
  return requestJson<ActivityQuestionLink>(
    API_ENDPOINTS.classrooms.activityQuestions(classroomId, activityId),
    { method: 'POST', body: payload, token },
  )
}

export async function unlinkQuestionFromActivity(
  classroomId: number,
  activityId: number,
  questionId: number,
  token: string,
): Promise<void> {
  return requestJson<void>(
    API_ENDPOINTS.classrooms.activityQuestions(classroomId, activityId),
    { method: 'DELETE', body: { questao_id: questionId }, token },
  )
}
