import { ApiRequestError } from './requests'

function findFirstMessage(value: unknown): string | null {
  if (typeof value === 'string') {
    return value
  }

  if (Array.isArray(value)) {
    for (const item of value) {
      const message = findFirstMessage(item)
      if (message) {
        return message
      }
    }
    return null
  }

  if (value && typeof value === 'object') {
    for (const item of Object.values(value)) {
      const message = findFirstMessage(item)
      if (message) {
        return message
      }
    }
  }

  return null
}

// Devolve a primeira mensagem útil de um erro da API: `detail`, depois erros por campo, depois a mensagem padrão.
export function getApiErrorMessage(error: unknown, fallback: string): string {
  if (!(error instanceof ApiRequestError)) {
    return fallback
  }

  const details = error.details
  if (details && typeof details === 'object') {
    const detail = (details as { detail?: unknown }).detail
    if (typeof detail === 'string') {
      return detail
    }

    const fieldMessage = findFirstMessage(details)
    if (fieldMessage) {
      return fieldMessage
    }
  }

  return error.message || fallback
}
