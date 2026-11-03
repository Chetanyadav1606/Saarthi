'use client'

import { useState, useEffect } from 'react'
import AppShell from '@/components/AppShell'
import { withProtectedRoute } from '@/lib/protected-route'
import { useAuth } from '@/lib/auth'
import { users } from '@/lib/api'
import { useToast } from '@/components/ui/Toast'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { Loader2 } from 'lucide-react'

function ProfilePage() {
  const { refreshUser } = useAuth()
  const { addToast } = useToast()
  const [profile, setProfile] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState({ full_name: '', phone: '' })

  useEffect(() => {
    async function load() {
      try {
        const data = await users.me()
        setProfile(data)
        setForm({ full_name: data.full_name || '', phone: data.phone || '' })
      } catch (e) {
        setError(e.message || 'Failed to load profile')
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  const handleSave = async (e) => {
    e.preventDefault()
    setSaving(true)
    try {
      const updated = await users.update({ full_name: form.full_name, phone: form.phone || null })
      setProfile(updated)
      await refreshUser()
      addToast('Profile updated successfully', 'success')
    } catch (err) {
      addToast(err.message || 'Failed to update profile', 'error')
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <AppShell>
        <div className="space-y-4">
          <Skeleton className="h-8 w-56" />
          <Skeleton className="h-64 rounded-xl" />
        </div>
      </AppShell>
    )
  }

  if (error) {
    return (
      <AppShell>
        <div className="p-6 rounded-xl bg-destructive/10 border border-destructive/20 text-center">
          <p className="text-sm text-destructive">{error}</p>
        </div>
      </AppShell>
    )
  }

  return (
    <AppShell>
      <div className="space-y-6 max-w-3xl">
        <div>
          <h1 className="text-2xl font-bold text-foreground">Profile</h1>
          <p className="text-sm text-muted-foreground">View and manage your personal information</p>
        </div>

        <Card>
          <CardContent className="pt-6">
            <div className="flex items-center gap-4">
              <div className="w-16 h-16 rounded-full bg-primary flex items-center justify-center text-primary-foreground font-bold text-xl flex-shrink-0">
                {profile?.full_name?.[0] || profile?.email?.[0] || '?'}
              </div>
              <div>
                <p className="text-lg font-semibold text-foreground">{profile?.full_name || 'User'}</p>
                <p className="text-sm text-muted-foreground">{profile?.email}</p>
                <div className="flex gap-2 mt-2">
                  <Badge variant="outline" className="capitalize">{profile?.role?.replace(/_/g, ' ')}</Badge>
                  {profile?.admission_status && (
                    <Badge variant="secondary">{profile.admission_status.replace(/_/g, ' ')}</Badge>
                  )}
                </div>
              </div>
            </div>
            <div className="grid sm:grid-cols-2 gap-3 mt-6 text-sm">
              {[
                ['Phone', profile?.phone || '—'],
                ['Admission ID', profile?.admission_id || '—'],
                ['Stage', profile?.stage ? profile.stage.replace(/_/g, ' ') : '—'],
                ['Member since', profile?.created_at ? profile.created_at.slice(0, 10) : '—'],
                ['Fee quota', profile?.fee_quota || '—'],
                ['Hostel room', profile?.hostel_room_type || '—'],
              ].map(([label, value]) => (
                <div key={label} className="flex justify-between py-2 border-b border-border last:border-0">
                  <span className="text-muted-foreground">{label}</span>
                  <span className="font-medium text-foreground capitalize">{value}</span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Edit Profile</CardTitle>
            <CardDescription>Update your name and phone number</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSave} className="space-y-4">
              <div className="space-y-2">
                <label className="text-sm font-medium text-foreground">Full Name</label>
                <Input
                  value={form.full_name}
                  onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                  placeholder="Your full name"
                  required
                  className="h-11"
                />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium text-foreground">Phone</label>
                <Input
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                  placeholder="Your phone number"
                  className="h-11"
                />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium text-foreground">Email</label>
                <Input value={profile?.email || ''} disabled className="h-11 opacity-60" />
                <p className="text-xs text-muted-foreground">Email cannot be changed. Contact support for help.</p>
              </div>
              <Button type="submit" disabled={saving}>
                {saving ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : null}
                {saving ? 'Saving…' : 'Save Changes'}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </AppShell>
  )
}

export default withProtectedRoute(ProfilePage)
