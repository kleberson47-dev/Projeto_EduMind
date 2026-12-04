export const API_BASE_URL = 'http://localhost:8000/api/v1'

export const API_ENDPOINTS = {
	accounts: {
		token: '/accounts/token/',
		refreshToken: '/accounts/token/refresh/',
		me: '/accounts/me/',
		criarUsuario: '/accounts/criar_usuario/',
		editarUsuario: (id: number) => `/accounts/${id}/editar_usuario/`,
		excluirUsuario: (id: number) => `/accounts/${id}/excluir_usuario/`,
	},
	classrooms: {
		listCreate: '/classrooms/',
		studentList: '/classrooms/me/',
		join: '/classrooms/join/',
		studentDetail: (id: number) => `/classrooms/${id}/`,
		professorDetail: (id: number) => `/classrooms/professor/${id}/`,
		professorActivities: (id: number) => `/classrooms/${id}/activities/`,
		studentActivities: (id: number) => `/classrooms/${id}/activities/student/`,
		professorGrades: (id: number) => `/classrooms/${id}/grades/`,
		studentGrades: (id: number) => `/classrooms/${id}/grades/student/`,
		professorLessons: (id: number) => `/classrooms/${id}/lessons/`,
		professorLessonDetail: (id: number, lessonId: number) =>
			`/classrooms/${id}/lessons/professor/${lessonId}/`,
		studentLessons: (id: number) => `/classrooms/${id}/lessons/student/`,
		studentLessonDetail: (id: number, lessonId: number) =>
			`/classrooms/${id}/lessons/${lessonId}/`,
		professorSections: (id: number, lessonId: number) =>
			`/classrooms/${id}/lessons/${lessonId}/sections/`,
		professorSectionDetail: (id: number, lessonId: number, sectionId: number) =>
			`/classrooms/${id}/lessons/${lessonId}/sections/${sectionId}/`,
		studentSections: (id: number, lessonId: number) =>
			`/classrooms/${id}/lessons/${lessonId}/sections/student/`,
		professorBlocks: (id: number, lessonId: number, sectionId: number) =>
			`/classrooms/${id}/lessons/${lessonId}/sections/${sectionId}/blocks/`,
		professorBlockDetail: (
			id: number,
			lessonId: number,
			sectionId: number,
			blockId: number,
		) =>
			`/classrooms/${id}/lessons/${lessonId}/sections/${sectionId}/blocks/${blockId}/`,
		studentBlocks: (id: number, lessonId: number, sectionId: number) =>
			`/classrooms/${id}/lessons/${lessonId}/sections/${sectionId}/blocks/student/`,
		modules: (id: number) => `/classrooms/${id}/modules/`,
		moduleDetail: (id: number, moduleId: number) =>
			`/classrooms/${id}/modules/${moduleId}/`,
		moduleDistribution: (id: number, moduleId: number) =>
			`/classrooms/${id}/modules/${moduleId}/distribution/`,
		moduleQuestions: (id: number, moduleId: number) =>
			`/classrooms/${id}/modules/${moduleId}/questions/`,
		moduleQuestionDetail: (id: number, moduleId: number, questionId: number) =>
			`/classrooms/${id}/modules/${moduleId}/questions/${questionId}/`,
		professorActivityDetail: (id: number, activityId: number) =>
			`/classrooms/${id}/activities/${activityId}/`,
		activityPublish: (id: number, activityId: number) =>
			`/classrooms/${id}/activities/${activityId}/publish/`,
		activityQuestions: (id: number, activityId: number) =>
			`/classrooms/${id}/activities/${activityId}/questions/`,
		activityExtensions: (id: number, activityId: number) =>
			`/classrooms/${id}/activities/${activityId}/extensions/`,
		studentActivityTabs: (id: number) => `/classrooms/${id}/activities/student/tabs/`,
		studentActivityDetail: (id: number, activityId: number) =>
			`/classrooms/${id}/activities/${activityId}/student/`,
		attemptStart: (id: number, activityId: number) =>
			`/classrooms/${id}/activities/${activityId}/attempts/`,
		attemptAnswers: (id: number, activityId: number, attempt: number) =>
			`/classrooms/${id}/activities/${activityId}/attempts/${attempt}/answers/`,
		attemptSubmit: (id: number, activityId: number, attempt: number) =>
			`/classrooms/${id}/activities/${activityId}/attempts/${attempt}/submit/`,
		attemptReview: (id: number, activityId: number, attempt: number) =>
			`/classrooms/${id}/activities/${activityId}/attempts/${attempt}/review/`,
		workSubmission: (id: number, activityId: number) =>
			`/classrooms/${id}/activities/${activityId}/submissions/`,
		submissionRevision: (id: number, activityId: number, submissionId: number) =>
			`/classrooms/${id}/activities/${activityId}/submissions/${submissionId}/revision/`,
		submissionDownload: (id: number, activityId: number, submissionId: number) =>
			`/classrooms/${id}/activities/${activityId}/submissions/${submissionId}/download/`,
		professorSubmissions: (id: number, activityId: number) =>
			`/classrooms/${id}/activities/${activityId}/submissions/professor/`,
		submissionFeedback: (id: number, activityId: number, submissionId: number) =>
			`/classrooms/${id}/activities/${activityId}/submissions/${submissionId}/feedback/`,
		submissionLateDecision: (id: number, activityId: number, submissionId: number) =>
			`/classrooms/${id}/activities/${activityId}/submissions/${submissionId}/late-decision/`,
		studentGradeSummary: (id: number) => `/classrooms/${id}/grades/student/summary/`,
		professorSummary: (id: number) => `/classrooms/${id}/summary/`,
	},
	student: {
		activities: '/student/activities/',
		summary: '/student/summary/',
	},
	professor: {
		activities: '/professor/activities/',
		summary: '/professor/summary/',
	},
}

// Monta a query string ignorando valores vazios; booleanos viram 'true' ou 'false'.
export function buildQuery<T extends object>(params: T): string {
	const searchParams = new URLSearchParams()

	Object.entries(params).forEach(([key, value]) => {
		if (typeof value === 'string' && value !== '') {
			searchParams.append(key, value)
		} else if (typeof value === 'number' || typeof value === 'boolean') {
			searchParams.append(key, String(value))
		}
	})

	const query = searchParams.toString()
	return query === '' ? '' : `?${query}`
}

export function buildApiUrl(path: string): string {
	return `${API_BASE_URL}${path}`
}
