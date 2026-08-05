'use client'

import { useState, useEffect } from 'react'
import { useSearchParams } from 'next/navigation'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import AppShell from '@/components/AppShell'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'

export default function CoordinatorStudents() {
  const searchParams = useSearchParams()
  const [students, setStudents] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    async function load() {
      try {
        const token = localStorage.getItem('token')
        const statusFilter = searchParams.get('status')
        const url = new URL(`${API_BASE}/coordinator/students`)
        if (statusFilter) {
          url.searchParams.append('status', statusFilter)
        }
        const res = await fetch(url.toString(), { headers: { Authorization: `Bearer ${token}` } })
        if (res.ok) {
          setStudents(await res.json())
        } else {
          setError('Failed to load students')
        }
      } catch (e) { 
        console.error(e)
        setError('Network error occurred')
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [searchParams])

  const statusMap = { pending: 'warning', approved: 'success', rejected: 'destructive', enrolled: 'info' }

  return (
    <AppShell>
      <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Department Students</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">Students assigned to your department</p>
      </div>
      <Card>
        <CardHeader><CardTitle>All Students</CardTitle></CardHeader>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b bg-slate-50 dark:bg-slate-800/50">
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Name</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Email</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Status</th>
                  <th className="text-left py-3 px-4 font-medium text-slate-500">Stage</th>
                </tr>
              </thead>
              <tbody>
                {loading && (
                  <tr>
                    <td colSpan={4} className="py-6 px-4">
                      <div className="space-y-3">
                        <Skeleton className="h-6 w-full" />
                        <Skeleton className="h-6 w-full" />
                        <Skeleton className="h-6 w-full" />
                      </div>
                    </td>
                  </tr>
                )}
                {error && (
                  <tr>
                    <td colSpan={4} className="py-8 text-center text-red-500">{error}</td>
                  </tr>
                )}
                {!loading && !error && students.map((s) => (
                  <tr key={s.id} className="border-b border-slate-100 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800/50">
                    <td className="py-3 px-4 text-slate-900 dark:text-white font-medium">{s.full_name || s.name}</td>
                    <td className="py-3 px-4 text-slate-600 dark:text-slate-400">{s.email}</td>
                    <td className="py-3 px-4">
                      <Badge variant={statusMap[s.status] || 'secondary'}>{s.status}</Badge>
                    </td>
                    <td className="py-3 px-4 text-slate-600 dark:text-slate-400 capitalize">{s.stage || '-'}</td>
                  </tr>
                ))}
                {!loading && !error && students.length === 0 && <tr><td colSpan={4} className="py-8 text-center text-slate-500">No students found</td></tr>}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
    </AppShell>
  )
}
