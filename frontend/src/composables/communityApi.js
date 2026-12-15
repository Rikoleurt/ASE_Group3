import { sessionFetch } from '../state/session'
import { detailOr } from '../api'

export async function communityApi(path, options = {}) {
  const response = options.method
    ? await sessionFetch(`/api/community${path}`, options)
    : await fetch(`/api/community${path}`, { ...options, cache: 'no-store' })
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const error = new Error(detailOr(body, 'The community could not be reached. Please try again.'))
    error.status = response.status
    throw error
  }
  return body
}
