import { describe, expect, it } from 'vitest'
import { detailOr, failureMessage, responseDetail, UNREACHABLE } from '../api'

describe('api messages', () => {
  it('tells a network failure from an error the caller threw', () => {
    expect(failureMessage(new TypeError('Failed to fetch'))).toBe(UNREACHABLE)
    expect(failureMessage(new TypeError('Failed to fetch'), 'Offline.')).toBe('Offline.')
    expect(failureMessage(new Error('Tablet not found.'))).toBe('Tablet not found.')
  })

  it("uses the server's detail only when it is a sentence", () => {
    expect(detailOr({ detail: 'Not yours.' }, 'Failed.')).toBe('Not yours.')
    expect(detailOr({ detail: [{ msg: 'x' }] }, 'Failed.')).toBe('Failed.')
    expect(detailOr(null, 'Failed.')).toBe('Failed.')
  })

  it('reads a validation error from a response', async () => {
    const invalid = new Response(
      JSON.stringify({ detail: [{ msg: 'Value error, Give a reason.' }, { msg: 'Too long.' }] }),
    )
    expect(await responseDetail(invalid, 'Failed.')).toBe('Give a reason. Too long.')
    expect(await responseDetail(new Response('not json'), 'Failed.')).toBe('Failed.')
  })
})
