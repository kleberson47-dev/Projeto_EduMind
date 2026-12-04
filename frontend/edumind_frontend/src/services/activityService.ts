import type {
  Activity,
  CreateActivityRequest,
  DeleteActivityResponse,
  PaginatedResponse,
  ProfessorActivityFilters,
  ProfessorGlobalActivity,
  ProfessorGlobalActivityFilters,
  StudentActivityDetail,
  StudentActivityTabs,
  StudentGlobalActivity,
  StudentGlobalActivityFilters,
  UpdateActivityRequest,
} from '../models'
import { API_ENDPOINTS, buildQuery } from '../utils/api'
import { requestJson } from '../utils/requests'

export async function getProfessorActivities(
  classroomId: number,
  token: string,
  filters: ProfessorActivityFilters = {},
): Promise<PaginatedResponse<Activity>> {
  const path = API_ENDPOINTS.classrooms.professorActivities(classroomId)

  return requestJson<PaginatedResponse<Activity>>(`${path}${buildQuery(filters)}`, {
    method: 'GET',
    token,
  })
}

export async function getProfessorActivityDetail(
  classroomId: number,
  activityId: number,
  token: string,
): Promise<Activity> {
  return requestJson<Activity>(
    API_ENDPOINTS.classrooms.professorActivityDetail(classroomId, activityId),
    { method: 'GET', token },
  )
}

export async function createActivity(
  classroomId: number,
  payload: CreateActivityRequest,
  token: string,
): Promise<Activity> {
  return requestJson<Activity>(API_ENDPOINTS.classrooms.professorActivities(classroomId), {
    method: 'POST',
    body: payload,
    token,
  })
}

export async function updateActivity(
  classroomId: number,
  activityId: number,
  payload: UpdateActivityRequest,
  token: string,
): Promise<Activity> {
  return requestJson<Activity>(
    API_ENDPOINTS.classrooms.professorActivityDetail(classroomId, activityId),
    { method: 'PATCH', body: payload, token },
  )
}

// Sem histórico a atividade é excluída (204); com notas ela só é desativada e a API responde 200.
export async function deleteActivity(
  classroomId: number,
  activityId: number,
  token: string,
): Promise<DeleteActivityResponse | undefined> {
  return requestJson<DeleteActivityResponse | undefined>(
    API_ENDPOINTS.classrooms.professorActivityDetail(classroomId, activityId),
    { method: 'DELETE', token },
  )
}

export async function publishActivity(
  classroomId: number,
  activityId: number,
  token: string,
): Promise<Activity> {
  return requestJson<Activity>(
    API_ENDPOINTS.classrooms.activityPublish(classroomId, activityId),
    { method: 'POST', body: {}, token },
  )
}

export async function getStudentActivities(
  classroomId: number,
  token: string,
): Promise<Activity[]> {
  return requestJson<Activity[]>(API_ENDPOINTS.classrooms.studentActivities(classroomId), {
    method: 'GET',
    token,
  })
}

export async function getStudentActivityTabs(
  classroomId: number,
  token: string,
): Promise<StudentActivityTabs> {
  return requestJson<StudentActivityTabs>(
    API_ENDPOINTS.classrooms.studentActivityTabs(classroomId),
    { method: 'GET', token },
  )
}

export async function getStudentActivityDetail(
  classroomId: number,
  activityId: number,
  token: string,
): Promise<StudentActivityDetail> {
  return requestJson<StudentActivityDetail>(
    API_ENDPOINTS.classrooms.studentActivityDetail(classroomId, activityId),
    { method: 'GET', token },
  )
}

export async function getStudentGlobalActivities(
  token: string,
  filters: StudentGlobalActivityFilters = {},
): Promise<PaginatedResponse<StudentGlobalActivity>> {
  return requestJson<PaginatedResponse<StudentGlobalActivity>>(
    `${API_ENDPOINTS.student.activities}${buildQuery(filters)}`,
    { method: 'GET', token },
  )
}

export async function getProfessorGlobalActivities(
  token: string,
  filters: ProfessorGlobalActivityFilters = {},
): Promise<PaginatedResponse<ProfessorGlobalActivity>> {
  return requestJson<PaginatedResponse<ProfessorGlobalActivity>>(
    `${API_ENDPOINTS.professor.activities}${buildQuery(filters)}`,
    { method: 'GET', token },
  )
}
