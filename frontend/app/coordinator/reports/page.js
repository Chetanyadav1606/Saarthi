'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { BarChart3, Download } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import AppShell from '@/components/AppShell'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'

export default function CoordinatorReports() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function load() {
      try {
        const token = localStorage.getItem('token')
        const res = await fetch(`${API_BASE}/coordinator/dashboard`, { headers: { Authorization: `Bearer ${token}` } })
        if (res.ok) setData(await res.json())
      } catch (e) { console.error(e) } finally { setLoading(false) }
    }
    load()
  }, [])

  const stats = [
    { label: 'Total Applications', value: data?.total_applicants || 0 },
    { label: 'Pending Review', value: data?.pending_review || 0 },
    { label: 'Approved', value: data?.approved || 0 },
    { label: 'Enrolled', value: data?.enrolled || 0 },
  ]

  return (
    <AppShell>
      <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Reports</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">Department admission reports and analytics</p>
        </div>
        <Button variant="outline" size="sm"><Download className="w-4 h-4 mr-1" /> Export</Button>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {loading ? [...Array(4)].map((_, i) => <Skeleton key={i} className="h-[104px] rounded-xl" />) : stats.map((s) => (
          <Card key={s.label}>
            <CardContent className="p-6 text-center">
              <p className="text-3xl font-bold text-slate-900 dark:text-white">{s.value}</p>
              <p className="text-sm text-slate-500 mt-1">{s.label}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Admission Trends</CardTitle>
          <CardDescription>Weekly application trends for your department</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-center h-48 text-slate-400">
            <BarChart3 className="w-8 h-8 mr-2" />
            <span>Chart visualization available in full dashboard</span>
          </div>
        </CardContent>
      </Card>
    </div>
    </AppShell>
  )
}
