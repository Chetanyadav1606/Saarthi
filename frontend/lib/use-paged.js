'use client'

import { useCallback, useEffect, useRef, useState } from 'react'

const PAGE = 50

/**
 * Loads a skip/limit list a page at a time. `fetchPage({ skip, limit })` must
 * be memoised; when it changes (a new filter or search) the list restarts.
 */
export function usePaged(fetchPage) {
  const [state, setState] = useState({ items: [], loading: true, more: false, error: null })
  const run = useRef(0)

  const load = useCallback(async (skip) => {
    const id = skip ? run.current : ++run.current
    setState((s) => ({ ...s, loading: true, error: null }))
    try {
      const page = (await fetchPage({ skip, limit: PAGE })) || []
      if (id !== run.current) return
      setState((s) => ({
        items: skip ? [...s.items, ...page] : page,
        loading: false,
        more: page.length === PAGE,
        error: null,
      }))
    } catch (e) {
      if (id !== run.current) return
      setState((s) => ({ ...s, items: skip ? s.items : [], loading: false, error: e.message || 'Something went wrong' }))
    }
  }, [fetchPage])

  useEffect(() => { load(0) }, [load])

  return {
    ...state,
    reload: () => load(0),
    loadMore: () => load(state.items.length),
    setItems: (update) => setState((s) => ({ ...s, items: update(s.items) })),
  }
}
