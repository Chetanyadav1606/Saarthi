'use client'

import { useCallback, useEffect, useState } from 'react'
import { Loader2 } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { useToast } from '@/components/ui/Toast'
import { EmptyState, ErrorState, FilterTabs, ListSkeleton, LoadMore, PageHeader, SearchField } from '@/components/shared'
import { sysadmin as sysadminApi } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { withSystemAdminRoute } from '@/lib/protected-route'
import { ROLE_LABELS } from '@/lib/roles'
import { usePaged } from '@/lib/use-paged'

const ROLES = Object.entries(ROLE_LABELS).map(([value, label]) => ({ value, label }))

function EditUser({ user, isMe, onClose, onSaved, onDeleted }) {
  const { addToast } = useToast()
  const [form, setForm] = useState({ full_name: user.full_name || '', phone: user.phone || '', department: user.department || '' })
  const [role, setRole] = useState(user.role)
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value })

  const save = async (e) => {
    e.preventDefault()
    if (!form.full_name.trim()) return setError('Enter a name.')
    setBusy(true)
    setError(null)
    const changes = Object.fromEntries(Object.entries(form).filter(([k, v]) => v.trim() !== (user[k] || '')).map(([k, v]) => [k, v.trim() || null]))
    let saved = user
    try {
      if (Object.keys(changes).length) {
        saved = await sysadminApi.updateUser(user.id, changes)
        onSaved(saved)
      }
      if (role !== user.role) {
        await sysadminApi.setUserRole(user.id, role)
        onSaved({ ...saved, role })
      }
      addToast('Changes saved.', 'success')
      onClose()
    } catch (err) {
      setError(err.message || 'The changes were not saved.')
      setBusy(false)
    }
  }
  const remove = async () => {
    setBusy(true)
    setError(null)
    try {
      await sysadminApi.deleteUser(user.id)
      addToast('Account deleted.', 'success')
      onDeleted(user)
    } catch (err) {
      setError(err.message || 'The account was not deleted.')
      setBusy(false)
      setConfirming(false)
    }
  }
  const field = (key, label, props) => (
    <div className="space-y-1.5"><label htmlFor={`user-${key}`} className="font-medium">{label}</label><Input id={`user-${key}`} className="h-11 text-base sm:text-sm" value={form[key]} onChange={set(key)} {...props} /></div>
  )

  return (
    <Dialog open onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto">
        <DialogHeader><DialogTitle>{confirming ? 'Delete this account?' : 'Edit user'}</DialogTitle><DialogDescription className="break-all">{user.email}</DialogDescription></DialogHeader>
        {confirming ? (
          <>
            <p>This removes {user.full_name || 'the person'} and cannot be undone.</p>
            <DialogFooter>
              <Button variant="outline" className="h-10" onClick={() => setConfirming(false)}>Keep account</Button>
              <Button variant="destructive" className="h-10" disabled={busy} onClick={remove}>{busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}Delete account</Button>
            </DialogFooter>
          </>
        ) : (
          <form onSubmit={save} className="space-y-4">
            {field('full_name', 'Name')}
            {field('phone', 'Phone', { type: 'tel' })}
            {field('department', 'Department', { placeholder: 'Needed for coordinators' })}
            <div className="space-y-1.5">
              <label htmlFor="user-role" className="font-medium">Role</label>
              <select id="user-role" disabled={isMe} className="h-11 w-full rounded-lg border border-input bg-background px-3 text-base disabled:opacity-60 sm:text-sm" value={role} onChange={(e) => setRole(e.target.value)}>
                {ROLES.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
              </select>
              <p className="text-sm text-muted-foreground">{isMe ? 'You cannot change your own role here.' : 'A new role changes what this person can see and do.'}</p>
            </div>
            {error && <p role="alert" className="text-destructive">{error}</p>}
            <DialogFooter className="gap-2 sm:justify-between">
              {!isMe && user.role !== 'system_admin' ? <Button type="button" variant="ghost" className="h-10 text-destructive hover:text-destructive" onClick={() => setConfirming(true)}>Delete account</Button> : <span />}
              <Button type="submit" className="h-10" disabled={busy}>{busy && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}Save</Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  )
}

function Users() {
  const { user: me } = useAuth()
  const [role, setRole] = useState('')
  const [search, setSearch] = useState('')
  const [term, setTerm] = useState('')
  const [editing, setEditing] = useState(null)
  useEffect(() => {
    const timer = setTimeout(() => setTerm(search.trim()), 300)
    return () => clearTimeout(timer)
  }, [search])
  const list = usePaged(useCallback((page) => sysadminApi.users({ role, search: term, ...page }), [role, term]))

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader title="Users" description="Everyone with a Saarthi account." />
      <div className="mb-4 flex flex-col gap-3 xl:flex-row xl:items-center xl:justify-between">
        <FilterTabs label="Role" value={role} onChange={setRole} options={[{ value: '', label: 'Everyone' }, ...ROLES]} />
        <SearchField label="Search by name or email" value={search} onChange={setSearch} />
      </div>
      {list.error && <ErrorState message={list.error} onRetry={list.reload} />}
      {list.loading && !list.items.length ? <ListSkeleton /> : !list.error && (
        <div className="rounded-xl border border-border bg-card">
          {!list.items.length ? <EmptyState title="No users match">Change the role or clear the search.</EmptyState> : (
            <ul className="divide-y divide-border">
              {list.items.map((u) => (
                <li key={u.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 sm:px-5">
                  <div className="min-w-0 flex-1 basis-48">
                    <p className="truncate font-medium">{u.full_name || u.email}{u.id === me?.id && <span className="font-normal text-muted-foreground"> (you)</span>}</p>
                    <p className="truncate text-muted-foreground">{[u.email, u.department].filter(Boolean).join(' · ')}</p>
                  </div>
                  <Badge variant="secondary">{ROLE_LABELS[u.role] || u.role}</Badge>
                  <Button variant="ghost" className="h-10" onClick={() => setEditing(u)} aria-label={`Edit ${u.full_name || u.email}`}>Edit</Button>
                </li>
              ))}
            </ul>
          )}
          <LoadMore list={list} />
        </div>
      )}
      {editing && (
        <EditUser
          user={editing}
          isMe={editing.id === me?.id}
          onClose={() => setEditing(null)}
          onSaved={(u) => list.setItems((items) => items.map((x) => (x.id === u.id ? { ...x, ...u } : x)))}
          onDeleted={(u) => { list.setItems((items) => items.filter((x) => x.id !== u.id)); setEditing(null) }}
        />
      )}
    </div>
  )
}

function UsersPage() {
  return <AppShell><Users /></AppShell>
}

export default withSystemAdminRoute(UsersPage)
