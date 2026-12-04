import type { DownloadedFile } from '../models/Submission'
import { buildApiUrl } from './api'

type HttpMethod = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'

interface RequestOptions {
	method?: HttpMethod
	body?: unknown
	token?: string
	headers?: Record<string, string>
	fallbackMessage?: string
}

export const DEFAULT_ERROR_MESSAGE = 'Não foi possível concluir a requisição. Tente novamente.'

export class ApiRequestError extends Error {
	status: number
	details: unknown

	constructor(message: string, status: number, details: unknown) {
		super(message)
		this.name = 'ApiRequestError'
		this.status = status
		this.details = details
	}
}

// Usa o `detail` enviado pela API; sem ele, cai na mensagem padrão da chamada.
function buildRequestError(
	response: Response,
	responseData: unknown,
	fallbackMessage: string,
): ApiRequestError {
	const detail = (responseData as { detail?: unknown } | null)?.detail
	const message = typeof detail === 'string' ? detail : fallbackMessage

	return new ApiRequestError(message, response.status, responseData)
}

export async function requestJson<T>(
	path: string,
	{
		method = 'GET',
		body,
		token,
		headers = {},
		fallbackMessage = DEFAULT_ERROR_MESSAGE,
	}: RequestOptions = {},
): Promise<T> {
	const isFormData = body instanceof FormData
	const requestHeaders: Record<string, string> = {
		Accept: 'application/json',
		...headers,
	}

	if (!isFormData) {
		requestHeaders['Content-Type'] = 'application/json'
	}

	if (token) {
		requestHeaders.Authorization = `Bearer ${token}`
	}

	const response = await fetch(buildApiUrl(path), {
		method,
		headers: requestHeaders,
		body: body == null ? undefined : isFormData ? body : JSON.stringify(body),
	})

	if (response.status === 204) {
		return undefined as T
	}

	const responseData = await response.json().catch(() => null)

	if (!response.ok) {
		throw buildRequestError(response, responseData, fallbackMessage)
	}

	return responseData as T
}

function getFilenameFromDisposition(disposition: string | null): string | null {
	if (!disposition) {
		return null
	}

	const encodedMatch = /filename\*=UTF-8''([^;]+)/i.exec(disposition)
	if (encodedMatch?.[1]) {
		return decodeURIComponent(encodedMatch[1])
	}

	const plainMatch = /filename="?([^";]+)"?/i.exec(disposition)
	return plainMatch?.[1] ?? null
}

// Baixa um arquivo privado: o JWT vai no header, então não dá para usar um link direto.
export async function requestBlob(
	path: string,
	{ token, fallbackMessage = DEFAULT_ERROR_MESSAGE }: Pick<RequestOptions, 'token' | 'fallbackMessage'> = {},
): Promise<DownloadedFile> {
	const requestHeaders: Record<string, string> = {}

	if (token) {
		requestHeaders.Authorization = `Bearer ${token}`
	}

	const response = await fetch(buildApiUrl(path), {
		method: 'GET',
		headers: requestHeaders,
	})

	if (!response.ok) {
		const responseData = await response.json().catch(() => null)
		throw buildRequestError(response, responseData, fallbackMessage)
	}

	const blob = await response.blob()
	const filename =
		getFilenameFromDisposition(response.headers.get('Content-Disposition')) ?? 'arquivo'

	return { blob, filename }
}
