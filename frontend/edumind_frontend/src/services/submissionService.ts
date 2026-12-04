import type {
  Attempt,
  CreateIndividualDeadlineRequest,
  DownloadedFile,
  IndividualDeadline,
  LateDecisionRequest,
  PaginatedResponse,
  ProfessorSubmission,
  ReviewFeedbackRequest,
  SaveAnswersRequest,
  SaveAnswersResponse,
  SubmissionFilters,
  SubmissionReview,
  WorkSubmissionRequest,
} from '../models'
import { API_ENDPOINTS, buildQuery } from '../utils/api'
import { requestBlob, requestJson } from '../utils/requests'

export async function startAttempt(
  classroomId: number,
  activityId: number,
  token: string,
): Promise<Attempt> {
  return requestJson<Attempt>(API_ENDPOINTS.classrooms.attemptStart(classroomId, activityId), {
    method: 'POST',
    body: {},
    token,
  })
}

export async function saveAnswers(
  classroomId: number,
  activityId: number,
  attempt: number,
  payload: SaveAnswersRequest,
  token: string,
): Promise<SaveAnswersResponse> {
  return requestJson<SaveAnswersResponse>(
    API_ENDPOINTS.classrooms.attemptAnswers(classroomId, activityId, attempt),
    { method: 'PATCH', body: payload, token },
  )
}

export async function submitAttempt(
  classroomId: number,
  activityId: number,
  attempt: number,
  token: string,
): Promise<Attempt> {
  return requestJson<Attempt>(
    API_ENDPOINTS.classrooms.attemptSubmit(classroomId, activityId, attempt),
    { method: 'POST', body: {}, token },
  )
}

// A API recusa (403) enquanto o gabarito não for liberado.
export async function getAttemptReview(
  classroomId: number,
  activityId: number,
  attempt: number,
  token: string,
): Promise<SubmissionReview> {
  return requestJson<SubmissionReview>(
    API_ENDPOINTS.classrooms.attemptReview(classroomId, activityId, attempt),
    { method: 'GET', token },
  )
}

// Usa multipart porque o trabalho pode incluir arquivo.
function buildWorkFormData(payload: WorkSubmissionRequest): FormData {
  const formData = new FormData()

  if (payload.arquivo instanceof File) {
    formData.append('arquivo', payload.arquivo)
  }

  if (payload.texto !== undefined) {
    formData.append('texto', payload.texto)
  }

  return formData
}

export async function submitWork(
  classroomId: number,
  activityId: number,
  payload: WorkSubmissionRequest,
  token: string,
): Promise<SubmissionReview> {
  return requestJson<SubmissionReview>(
    API_ENDPOINTS.classrooms.workSubmission(classroomId, activityId),
    { method: 'POST', body: buildWorkFormData(payload), token },
  )
}

export async function requestRevision(
  classroomId: number,
  activityId: number,
  submissionId: number,
  token: string,
): Promise<SubmissionReview> {
  return requestJson<SubmissionReview>(
    API_ENDPOINTS.classrooms.submissionRevision(classroomId, activityId, submissionId),
    { method: 'POST', body: {}, token },
  )
}

// Serve tanto o aluno dono da entrega quanto o professor da turma; a API decide o acesso.
export async function downloadSubmission(
  classroomId: number,
  activityId: number,
  submissionId: number,
  token: string,
): Promise<DownloadedFile> {
  return requestBlob(
    API_ENDPOINTS.classrooms.submissionDownload(classroomId, activityId, submissionId),
    { token },
  )
}

export async function getProfessorSubmissions(
  classroomId: number,
  activityId: number,
  token: string,
  filters: SubmissionFilters = {},
): Promise<PaginatedResponse<ProfessorSubmission>> {
  const path = API_ENDPOINTS.classrooms.professorSubmissions(classroomId, activityId)

  return requestJson<PaginatedResponse<ProfessorSubmission>>(`${path}${buildQuery(filters)}`, {
    method: 'GET',
    token,
  })
}

export async function sendRevisionFeedback(
  classroomId: number,
  activityId: number,
  submissionId: number,
  payload: ReviewFeedbackRequest,
  token: string,
): Promise<ProfessorSubmission> {
  return requestJson<ProfessorSubmission>(
    API_ENDPOINTS.classrooms.submissionFeedback(classroomId, activityId, submissionId),
    { method: 'POST', body: payload, token },
  )
}

export async function decideLateSubmission(
  classroomId: number,
  activityId: number,
  submissionId: number,
  payload: LateDecisionRequest,
  token: string,
): Promise<ProfessorSubmission> {
  return requestJson<ProfessorSubmission>(
    API_ENDPOINTS.classrooms.submissionLateDecision(classroomId, activityId, submissionId),
    { method: 'POST', body: payload, token },
  )
}

export async function grantIndividualDeadline(
  classroomId: number,
  activityId: number,
  payload: CreateIndividualDeadlineRequest,
  token: string,
): Promise<IndividualDeadline> {
  return requestJson<IndividualDeadline>(
    API_ENDPOINTS.classrooms.activityExtensions(classroomId, activityId),
    { method: 'POST', body: payload, token },
  )
}
