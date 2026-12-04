import type {
  ClassroomActivitySummary,
  GradeSummary,
  ProfessorDashboardSummary,
  StudentDashboardSummary,
} from '../models'
import { API_ENDPOINTS } from '../utils/api'
import { requestJson } from '../utils/requests'

export async function getStudentGradeSummary(
  classroomId: number,
  token: string,
): Promise<GradeSummary> {
  return requestJson<GradeSummary>(API_ENDPOINTS.classrooms.studentGradeSummary(classroomId), {
    method: 'GET',
    token,
  })
}

export async function getClassroomSummary(
  classroomId: number,
  token: string,
): Promise<ClassroomActivitySummary> {
  return requestJson<ClassroomActivitySummary>(
    API_ENDPOINTS.classrooms.professorSummary(classroomId),
    { method: 'GET', token },
  )
}

export async function getStudentDashboardSummary(
  token: string,
): Promise<StudentDashboardSummary> {
  return requestJson<StudentDashboardSummary>(API_ENDPOINTS.student.summary, {
    method: 'GET',
    token,
  })
}

export async function getProfessorDashboardSummary(
  token: string,
): Promise<ProfessorDashboardSummary> {
  return requestJson<ProfessorDashboardSummary>(API_ENDPOINTS.professor.summary, {
    method: 'GET',
    token,
  })
}
