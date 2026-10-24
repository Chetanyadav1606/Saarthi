import test from 'node:test'
import assert from 'node:assert/strict'

// Create a mock window and localStorage environment for Node
globalThis.window = {
  location: { href: '' }
}
const storage = new Map()
globalThis.localStorage = {
  getItem: (key) => storage.get(key) || null,
  setItem: (key, val) => storage.set(key, String(val)),
  removeItem: (key) => storage.delete(key),
  clear: () => storage.clear(),
}

// We will import lib/api.js dynamically after mocking fetch
test('W4-01: lib/api.js deduplicates concurrent GET requests', async () => {
  let fetchCallCount = 0
  const originalFetch = globalThis.fetch

  globalThis.fetch = async (url, options) => {
    fetchCallCount++
    // Simulate network delay
    await new Promise((r) => setTimeout(r, 20))
    return {
      ok: true,
      status: 200,
      json: async () => ({ message: 'success', url }),
    }
  }

  try {
    const { api } = await import('../lib/api.js')

    // Issue two concurrent GET requests to the exact same endpoint
    const p1 = api.get('/admin/dashboard')
    const p2 = api.get('/admin/dashboard')

    const [res1, res2] = await Promise.all([p1, p2])

    assert.deepEqual(res1, res2)
    assert.equal(res1.message, 'success')
    // Both callers must share the exact same single network fetch
    assert.equal(fetchCallCount, 1, `Expected exactly 1 fetch call for concurrent requests, got ${fetchCallCount}`)

    // A subsequent request after settlement should issue a new request
    await new Promise((r) => setTimeout(r, 30))
    const res3 = await api.get('/admin/dashboard')
    assert.equal(res3.message, 'success')
    assert.equal(fetchCallCount, 2, `Expected second fetch call after settlement, got ${fetchCallCount}`)
  } finally {
    globalThis.fetch = originalFetch
  }
})

test('W4-01: lib/api.js preserves single-flight token refresh (B-F11)', async () => {
  let refreshCallCount = 0
  let protectedCallCount = 0
  const originalFetch = globalThis.fetch

  localStorage.setItem('token', 'expired-token')
  localStorage.setItem('refresh_token', 'valid-refresh-token')

  globalThis.fetch = async (url, options) => {
    if (url.includes('/auth/refresh')) {
      refreshCallCount++
      await new Promise((r) => setTimeout(r, 25))
      return {
        ok: true,
        status: 200,
        json: async () => ({ access_token: 'new-token', refresh_token: 'new-refresh-token' }),
      }
    }

    if (url.includes('/protected')) {
      protectedCallCount++
      const auth = options?.headers?.Authorization || ''
      if (auth.includes('expired-token')) {
        return {
          ok: false,
          status: 401,
          json: async () => ({ detail: 'Token expired' }),
        }
      }
      return {
        ok: true,
        status: 200,
        json: async () => ({ data: 'authenticated-data' }),
      }
    }

    return {
      ok: true,
      status: 200,
      json: async () => ({}),
    }
  }

  try {
    const { api } = await import('../lib/api.js')

    // Issue two concurrent calls with expired token to different endpoints to bypass GET dedup
    const p1 = api.get('/protected-1')
    const p2 = api.get('/protected-2')

    const [r1, r2] = await Promise.all([p1, p2])

    assert.equal(r1.data, 'authenticated-data')
    assert.equal(r2.data, 'authenticated-data')
    // Only 1 refresh call should have occurred
    assert.equal(refreshCallCount, 1, `Expected exactly 1 refresh call, got ${refreshCallCount}`)
    assert.equal(localStorage.getItem('token'), 'new-token')
  } finally {
    globalThis.fetch = originalFetch
  }
})

test('W4-01: SWR hooks, fetcher, and CACHE_KEYS are exported and configured', async () => {
  const apiModule = await import('../lib/api.js')
  assert.ok(apiModule.useSWR, 'useSWR must be exported')
  assert.ok(apiModule.useApi, 'useApi must be exported')
  assert.ok(apiModule.mutate, 'mutate must be exported')
  assert.ok(apiModule.CACHE_KEYS, 'CACHE_KEYS must be exported')
  assert.ok(apiModule.CACHE_KEYS.adminDashboard, 'CACHE_KEYS.adminDashboard must exist')
  assert.ok(apiModule.CACHE_KEYS.myDocuments, 'CACHE_KEYS.myDocuments must exist')
  assert.ok(apiModule.CACHE_KEYS.mentorStats, 'CACHE_KEYS.mentorStats must exist')
})
