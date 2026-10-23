'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { BarChart3, Download } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import AppShell from '@/components/AppShell'
import { withCoordinatorRoute } from '@/lib/protected-route'
import { coordinator as coordinatorApi } from '@/lib/api'

function CoordinatorReports() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    async function load() {
      try {
        // Guardrail: shared api client handles auth + 401 refresh.
        const dashboard = await coordinatorApi.dashboard()
        setData(dashboard)
      } catch (e) {
        console.error(e)
        setError(e.message || 'Failed to load reports')
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  const stats = [
    { label: 'Total Applications', value: data?.total_applicants || 0 },
    { label: 'Pending Review', value: data?.pending_review || 0 },
    { label: 'Approved', value: data?.approved || 0 },
    { label: 'Enrolled', value: data?.enrolled || 0 },
  ]

  const handleExport = () => {
    const rows = [['Metric', 'Value'], ...stats.map((s) => [s.label, String(s.value)])]
    const csv = rows.map((r) => r.map((c) => `"${c.replace(/"/g, '""')}"`).join(',')).join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `coordinator-report-${new Date().toISOString().slice(0, 10)}.csv`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  return (
    <AppShell>
      <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Reports</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">Department admission reports and analytics</p>
        </div>
        <Button variant="outline" size="sm" onClick={handleExport} disabled={loading || !!error}><Download className="w-4 h-4 mr-1" /> Export</Button>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-destructive/10 border border-destructive/20">
          <p className="text-sm text-destructive">{error}</p>
        </div>
      )}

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

export default withCoordinatorRoute(CoordinatorReports)
