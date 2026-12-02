// Checks the frontend against contract/openapi.json, the API snapshot the backend
// tests keep up to date. A failure here means the frontend and backend disagree.
import { describe, expect, it } from 'vitest'
import contract from '../../../contract/openapi.json'
import analysisView from '../views/AnalysisView.vue?raw'
import authForm from '../components/AuthForm.vue?raw'
import useAuth from '../composables/useAuth.js?raw'
import session from '../state/session.js?raw'
import historyView from '../views/HistoryView.vue?raw'
import historyDetailView from '../views/HistoryDetailView.vue?raw'
import tabletDemoView from '../views/TabletDemoView.vue?raw'
import connectionTest from '../components/ConnectionTest.vue?raw'
import tabletReadingView from '../views/TabletReadingView.vue?raw'
import signCorrection from '../components/analysis/SignCorrection.vue?raw'
import reviewView from '../views/ReviewView.vue?raw'

// Every call the frontend makes: the snippet must still be in the source file,
// and the endpoint must exist in the contract.
const CALLS = [
  { method: 'post', path: '/users/register', source: authForm, snippet: '/api/users/${props.mode}' },
  { method: 'post', path: '/users/login', source: authForm, snippet: '/api/users/${props.mode}' },
  { method: 'post', path: '/users/register', source: useAuth, snippet: '/api/users/${mode}' },
  { method: 'post', path: '/users/login', source: useAuth, snippet: '/api/users/${mode}' },
  { method: 'get', path: '/users/me', source: session, snippet: '/api/users/me' },
  { method: 'post', path: '/users/logout', source: session, snippet: '/api/users/logout' },
  { method: 'get', path: '/users/me/analyses', source: historyView, snippet: '/api/users/me/analyses?limit=20' },
  { method: 'get', path: '/users/me/analyses/{analysis_id}', source: historyDetailView, snippet: '/api/users/me/analyses/${encodeURIComponent(' },
  { method: 'get', path: '/tablet-demo/ht13', source: tabletDemoView, snippet: '/api/tablet-demo/ht13?annotated=false' },
  { method: 'get', path: '/tablet-demo/ht13/predictions', source: tabletDemoView, snippet: '/api/tablet-demo/ht13/predictions' },
  { method: 'post', path: '/analysis', source: analysisView, snippet: "'/api/analysis'" },
  { method: 'get', path: '/health', source: connectionTest, snippet: "'/api/health'" },
  { method: 'get', path: '/tablets/{slug}/reading', source: tabletReadingView, snippet: '/api/tablets/${slug}/reading' },
  { method: 'get', path: '/tablets/{slug}/fraction-signs', source: tabletReadingView, snippet: '/api/tablets/${slug}/fraction-signs' },
  { method: 'get', path: '/tablet-demo/ht13', source: tabletReadingView, snippet: '/api/tablet-demo/ht13?annotated=false' },
  { method: 'get', path: '/corrections/catalogue', source: analysisView, snippet: "'/api/corrections/catalogue'" },
  { method: 'post', path: '/analysis/{analysis_id}/corrections', source: signCorrection, snippet: '/api/analysis/${props.analysisId}/corrections' },
  { method: 'get', path: '/corrections', source: reviewView, snippet: '/api/corrections?status=${STATUS.value}&limit=200' },
  { method: 'post', path: '/corrections/{correction_id}/review', source: reviewView, snippet: '/api/corrections/${item.id}/review' },
  { method: 'get', path: '/corrections/export', source: reviewView, snippet: "'/api/corrections/export'" },
  { method: 'get', path: '/corrections/catalogue', source: reviewView, snippet: "'/api/corrections/catalogue'" },
]

function resolve(schema) {
  const ref = schema?.$ref
  return ref ? contract.components.schemas[ref.split('/').pop()] : schema
}

function responseFields(method, path, status) {
  const schema = contract.paths[path][method].responses[status].content['application/json'].schema
  return Object.keys(resolve(schema).properties ?? {})
}

function requestFields(method, path) {
  const body = contract.paths[path][method].requestBody.content
  const schema = Object.values(body)[0].schema
  return Object.keys(resolve(schema).properties ?? {})
}

// Fields AnalysisView renders, read from its template: `ANALYSIS.<field>`. Only the
// template is scanned, because the script's `ANALYSIS.value` is the ref itself.
const ANALYSIS_TEMPLATE = analysisView.slice(analysisView.indexOf('<template>'))
const ANALYSIS_FIELDS = [...new Set([...ANALYSIS_TEMPLATE.matchAll(/ANALYSIS\.(\w+)/g)].map((m) => m[1]))]

describe('API contract', () => {
  it.each(CALLS)('$method $path is called by the frontend and exists in the API', ({ method, path, source, snippet }) => {
    expect(source).toContain(snippet)
    expect(contract.paths[path]?.[method]).toBeDefined()
  })

  it('register and login accept the fields the frontend sends', () => {
    expect(requestFields('post', '/users/register')).toEqual(expect.arrayContaining(['email', 'username', 'password']))
    expect(requestFields('post', '/users/login')).toEqual(expect.arrayContaining(['email', 'username', 'password']))
  })

  it('login returns the authenticated flag and user id and email the frontend reads', () => {
    expect(responseFields('post', '/users/login', '200')).toEqual(expect.arrayContaining(['authenticated', 'user']))
    const user = resolve(resolve(contract.components.schemas.LoginResponse).properties.user)
    expect(Object.keys(user.properties)).toEqual(expect.arrayContaining(['id', 'email', 'username']))
  })

  it('the session endpoint returns the CSRF token and the user the app reads', () => {
    expect(responseFields('get', '/users/me', '200')).toEqual(expect.arrayContaining(['csrf_token', 'user']))
    const user = resolve(resolve(contract.components.schemas.SessionUser).properties.user)
    expect(Object.keys(user.properties)).toEqual(expect.arrayContaining(['id', 'email', 'username']))
  })

  it('corrections accept what the correction form sends and return what it shows', () => {
    expect(requestFields('post', '/analysis/{analysis_id}/corrections')).toEqual(
      expect.arrayContaining(['sign_id', 'proposed_sign', 'uncertain', 'note']),
    )
    expect(responseFields('post', '/analysis/{analysis_id}/corrections', '201')).toContain('uncertain')
    expect(responseFields('post', '/analysis', '200')).toContain('analysis_id')
    expect(requestFields('post', '/corrections/{correction_id}/review')).toEqual(['decision'])
  })

  it('the session says whether the user reviews corrections', () => {
    expect(responseFields('get', '/users/me', '200')).toContain('reviewer')
    expect(responseFields('post', '/users/login', '200')).toContain('reviewer')
  })

  // Guards against #30 coming back: the page rendered a field the API never returned.
  it('AnalysisView renders only fields of AnalysisResult', () => {
    expect(ANALYSIS_FIELDS).toEqual(expect.arrayContaining(['summary', 'signs', 'formulas']))
    const returned = responseFields('post', '/analysis', '200')
    expect(ANALYSIS_FIELDS.filter((field) => !returned.includes(field))).toEqual([])
  })
})
