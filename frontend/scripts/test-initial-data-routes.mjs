import test from 'node:test'
import assert from 'node:assert/strict'

test('W4-05: /api/initial-data/admin route handler returns 401 without auth', async () => {
  const { GET } = await import('../app/api/initial-data/admin/route.js')
  const req = new Request('http://localhost:3000/api/initial-data/admin', {
    headers: {},
  })
  const response = await GET(req)
  assert.equal(response.status, 401)
  const data = await response.json()
  assert.ok(data.error || data.detail)
})

test('W4-05: /api/initial-data/admin proxies with valid Authorization header', async () => {
  const originalFetch = globalThis.fetch
  let proxiedUrl = ''
  let proxiedAuth = ''

  globalThis.fetch = async (url, options) => {
    proxiedUrl = String(url)
    proxiedAuth = options?.headers?.Authorization || options?.headers?.authorization || ''
    return {
      ok: true,
      status: 200,
      json: async () => ({
        users: { students: 42 },
        documents: { pending_verification: 5 },
      }),
    }
  }

  try {
    const { GET } = await import('../app/api/initial-data/admin/route.js')
    const req = new Request('http://localhost:3000/api/initial-data/admin', {
      headers: {
        Authorization: 'Bearer test-token-123',
      },
    })
    const response = await GET(req)
    assert.equal(response.status, 200)
    const data = await response.json()
    assert.equal(data.users.students, 42)
    assert.ok(proxiedUrl.includes('/api/v1/admin/dashboard'))
    assert.equal(proxiedAuth, 'Bearer test-token-123')
  } finally {
    globalThis.fetch = originalFetch
  }
})

test('W4-05: /api/initial-data/dashboard proxies with valid Authorization header', async () => {
  const originalFetch = globalThis.fetch
  let proxiedUrl = ''
  let proxiedAuth = ''

  globalThis.fetch = async (url, options) => {
    proxiedUrl = String(url)
    proxiedAuth = options?.headers?.Authorization || options?.headers?.authorization || ''
    return {
      ok: true,
      status: 200,
      json: async () => ({
        id: 'app-999',
        full_name: 'Test Student',
        status: 'draft',
      }),
    }
  }

  try {
    const { GET } = await import('../app/api/initial-data/dashboard/route.js')
    const req = new Request('http://localhost:3000/api/initial-data/dashboard', {
      headers: {
        Authorization: 'Bearer student-token-abc',
      },
    })
    const response = await GET(req)
    assert.equal(response.status, 200)
    const data = await response.json()
    assert.equal(data.full_name, 'Test Student')
    assert.ok(proxiedUrl.includes('/api/v1/admission/application'))
    assert.equal(proxiedAuth, 'Bearer student-token-abc')
  } finally {
    globalThis.fetch = originalFetch
  }
})
