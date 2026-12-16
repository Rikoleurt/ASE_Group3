// The messages shown when a request to the backend fails, in one place.

export const UNREACHABLE = "Couldn't reach the server. Check your connection and try again."

/** The message for a failed request: a network failure (TypeError), or the error the caller threw. */
export function failureMessage(failure, unreachable = UNREACHABLE) {
  return failure instanceof TypeError ? unreachable : failure.message
}

/** The server's `detail` when it is a sentence, otherwise the fallback. */
export function detailOr(body, fallback) {
  return typeof body?.detail === 'string' ? body.detail : fallback
}

/** The message of a failed response, including a validation error's list of messages. */
export async function responseDetail(response, fallback) {
  const body = await response.json().catch(() => null)
  if (Array.isArray(body?.detail))
    return body.detail.map((item) => item.msg?.replace(/^Value error, /, '')).join(' ')
  return detailOr(body, fallback)
}
