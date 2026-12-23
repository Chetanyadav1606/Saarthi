'use client'

import { useState } from 'react'
import { Loader2 } from 'lucide-react'
import { ErrorState, Panel } from '@/components/shared'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { useToast } from '@/components/ui/Toast'
import { admin as adminApi, useApi } from '@/lib/api'

const SELECT = 'mt-1.5 h-11 w-full rounded-lg border border-input bg-card px-3 text-base sm:h-10 sm:text-sm'

/** Quota and hostel room, which decide what the student is charged. */
export default function FeeProfile({ userId }) {
  const { data: user, error, mutate } = useApi(`/admin/users/${userId}`)
  return (
    <Panel title="Fee profile">
      {error ? <ErrorState message="Could not load the fee profile." onRetry={() => mutate()} />
        : !user ? <Skeleton className="h-32" />
        : <FeeForm key={`${user.fee_quota}-${user.hostel_room_type}`} user={user} onSaved={mutate} />}
    </Panel>
  )
}

function FeeForm({ user, onSaved }) {
  const { addToast } = useToast()
  const [quota, setQuota] = useState(user.fee_quota || '')
  const [room, setRoom] = useState(user.hostel_room_type || '')
  const [saving, setSaving] = useState(false)
  const changed = quota !== (user.fee_quota || '') || room !== (user.hostel_room_type || '')

  const save = async (e) => {
    e.preventDefault()
    setSaving(true)
    try {
      await adminApi.updateUser(user.id, { fee_quota: quota || null, hostel_room_type: room || null })
      await onSaved()
      addToast('Fee profile saved', 'success')
    } catch (err) {
      addToast(err.message || 'Could not save the fee profile', 'error')
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={save} className="space-y-4">
      <label className="block text-sm font-medium">
        Admission quota
        <select className={SELECT} value={quota} onChange={(e) => setQuota(e.target.value)}>
          <option value="">Default (Merit)</option>
          <option value="merit">Merit</option>
          <option value="management">Management</option>
        </select>
      </label>
      <label className="block text-sm font-medium">
        Hostel room
        <select className={SELECT} value={room} onChange={(e) => setRoom(e.target.value)}>
          <option value="">Default (Double)</option>
          <option value="single">Single</option>
          <option value="double">Double</option>
          <option value="triple">Triple</option>
        </select>
      </label>
      <Button type="submit" disabled={!changed || saving}>
        {saving && <Loader2 className="mr-2 h-4 w-4 animate-spin" />} Save fee profile
      </Button>
    </form>
  )
}
