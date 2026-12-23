'use client'

import { useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { Loader2, Moon, Sun } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useToast } from '@/components/ui/Toast'
import { ListSkeleton, PageHeader, Panel } from '@/components/shared'
import { users } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { withProtectedRoute } from '@/lib/protected-route'
import { ROLE_LABELS } from '@/lib/roles'
import { humanize, statusInfo } from '@/lib/status'
import { useTheme } from '@/lib/theme'
import { cn } from '@/lib/utils'

function Account() {
  const { user, refreshUser, logout } = useAuth()
  const { theme, setTheme } = useTheme()
  const { addToast } = useToast()
  const router = useRouter()
  const [edits, setEdits] = useState({})
  const [saving, setSaving] = useState(false)

  if (!user) return <ListSkeleton rows={4} />

  const form = { full_name: user.full_name || '', phone: user.phone || '', ...edits }
  const dirty = Object.keys(edits).length > 0

  const save = async (e) => {
    e.preventDefault()
    if (!form.full_name.trim()) return addToast('Enter your name.', 'error')
    setSaving(true)
    try {
      await users.update({ full_name: form.full_name.trim(), phone: form.phone.trim() || null })
      await refreshUser()
      setEdits({})
      addToast('Your details are saved.', 'success')
    } catch (err) {
      addToast(`Your details were not saved. ${err.message || ''}`, 'error')
    } finally {
      setSaving(false)
    }
  }

  // Values only the college can change.
  const facts = [
    ['Role', ROLE_LABELS[user.role] || humanize(user.role)],
    user.department && ['Department', user.department],
    ...(user.role === 'student' ? [
      ['Admission status', statusInfo(user.admission_status).label],
      user.admission_id && ['Admission ID', user.admission_id],
      user.fee_quota && ['Fee quota', humanize(user.fee_quota)],
      user.hostel_room_type && ['Hostel room', humanize(user.hostel_room_type)],
    ] : []),
  ].filter(Boolean)

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader title="Account" />

      <Panel title="Your details">
        <form onSubmit={save} className="space-y-5">
          <div className="grid gap-5 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label htmlFor="account-name" className="font-medium">Name</label>
              <Input id="account-name" autoComplete="name" className="h-11 text-base sm:text-sm" value={form.full_name} onChange={(e) => setEdits({ ...edits, full_name: e.target.value })} />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="account-phone" className="font-medium">Mobile number</label>
              <Input id="account-phone" type="tel" autoComplete="tel" className="h-11 text-base sm:text-sm" value={form.phone} onChange={(e) => setEdits({ ...edits, phone: e.target.value })} />
            </div>
          </div>
          <Button type="submit" className="h-10" disabled={!dirty || saving}>
            {saving && <Loader2 className="mr-2 h-4 w-4 animate-spin" />} Save changes
          </Button>
        </form>
        <dl className="mt-6 grid gap-x-8 gap-y-4 border-t border-border pt-5 sm:grid-cols-2">
          {facts.map(([label, value]) => (
            <div key={label}><dt className="text-muted-foreground">{label}</dt><dd className="font-medium">{value}</dd></div>
          ))}
        </dl>
      </Panel>

      <Panel title="Appearance">
        <div role="group" aria-label="Appearance" className="grid grid-cols-2 gap-3">
          {[['light', 'Light', Sun], ['dark', 'Dark', Moon]].map(([id, label, Icon]) => (
            <button
              key={id}
              type="button"
              aria-pressed={theme === id}
              onClick={() => setTheme(id)}
              className={cn('flex min-h-[52px] items-center gap-3 rounded-xl border px-4 font-medium transition-colors', theme === id ? 'border-primary bg-primary/5 text-primary' : 'border-border hover:bg-accent')}
            >
              <Icon className="h-5 w-5" /> {label}
            </button>
          ))}
        </div>
      </Panel>

      <Panel title="Sign-in">
        <p className="break-words">You sign in as <span className="font-medium">{user.email}</span>.</p>
        <p className="mt-1 text-muted-foreground">To change your password, we send a reset link to that address.</p>
        <div className="mt-4 flex flex-wrap gap-2">
          <Button asChild variant="outline" className="h-10"><Link href="/forgot-password">Change password</Link></Button>
          <Button variant="outline" className="h-10 text-destructive hover:text-destructive" onClick={() => { logout(); router.push('/login') }}>Sign out</Button>
        </div>
      </Panel>
    </div>
  )
}

function ProfilePage() {
  return <AppShell><Account /></AppShell>
}

export default withProtectedRoute(ProfilePage)
