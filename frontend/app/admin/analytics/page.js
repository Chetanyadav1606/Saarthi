'use client'

import { useState, useEffect, useCallback } from 'react'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { RefreshCw, Loader2, Download, TrendingUp, Building2 } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { withAdminRoute } from '@/lib/protected-route'
import { admin as adminApi } from '@/lib/api'

function AdminAnalytics() {
  return <AppShell><AdminAnalyticsContent /></AppShell>
}

function AdminAnalyticsContent() {
  const [analytics, setAnalytics] = useState(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [exporting, setExporting] = useState(false)

  const loadData = useCallback(async () => {
    setRefreshing(true)
    try {
      setAnalytics(await adminApi.analytics())
    } catch (e) {
      console.error('Failed to load analytics', e)
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [])

  useEffect(() => {
    async function init() {
      await loadData()
    }
    init()
  }, [loadData])

  const handleExport = async () => {
    setExporting(true)
    try {
      const blob = await adminApi.exportBlob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = 'saarthi_students_export.csv'
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      URL.revokeObjectURL(url)
    } catch (e) {
      console.error('Export failed', e)
    } finally {
      setExporting(false)
    }
  }

  if (loading) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">System Analytics</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">Admission pipeline and performance metrics</p>
        </div>
        <div className="flex items-center justify-center py-20 text-slate-500">
          <Loader2 className="w-8 h-8 animate-spin" />
        </div>
      </div>
    )
  }

  const funnel = analytics?.funnel || {}
  const departments = analytics?.departments || []

  const funnelStages = [
    { stage: 'Applied', key: 'applied' },
    { stage: 'Documents Uploaded', key: 'documents_uploaded' },
    { stage: 'Verified', key: 'verified' },
    { stage: 'Approved', key: 'approved' },
    { stage: 'Enrolled', key: 'enrolled' },
  ]
  const maxFunnel = Math.max(...funnelStages.map(s => funnel[s.key]?.count || 0), 1)

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">System Analytics</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">Admission pipeline and performance metrics</p>
        </div>
        <div className="flex gap-2">
          <Button size="sm" variant="outline" onClick={handleExport} disabled={exporting}>
            {exporting ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <Download className="w-4 h-4 mr-2" />}
            Export CSV
          </Button>
          <Button size="sm" variant="default" className="bg-indigo-600 hover:bg-indigo-700 text-white" onClick={loadData} disabled={refreshing}>
            {refreshing ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <RefreshCw className="w-4 h-4 mr-2" />}
            Refresh
          </Button>
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-3">
        <Card className="md:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <TrendingUp className="w-5 h-5 text-indigo-600" />
              Admission Funnel
            </CardTitle>
            <CardDescription>Student progression through stages</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {funnelStages.map((item) => {
              const data = funnel[item.key] || { count: 0, pct: 0 }
              const widthPct = Math.max((data.count / maxFunnel) * 100, 2)
              return (
                <div key={item.key}>
                  <div className="flex justify-between text-sm mb-1">
                    <span className="text-slate-600 dark:text-slate-300">{item.stage}</span>
                    <span className="font-semibold text-slate-900 dark:text-white">{data.count} ({data.pct}%)</span>
                  </div>
                  <div className="h-2.5 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                    <div className="h-full rounded-full bg-indigo-500 transition-all" style={{ width: `${widthPct}%` }} />
                  </div>
                </div>
              )
            })}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Building2 className="w-5 h-5 text-emerald-500" />
              By Department
            </CardTitle>
            <CardDescription>Applications per program</CardDescription>
          </CardHeader>
          <CardContent>
            {departments.length === 0 ? (
              <div className="text-center py-12 text-slate-500">No application data yet.</div>
            ) : (
              <div className="w-full space-y-3">
                {departments.map((d) => (
                  <div key={d.dept} className="flex justify-between items-center text-sm border-t border-slate-100 dark:border-slate-800 pt-2 first:border-0 first:pt-0">
                    <span className="text-slate-600 dark:text-slate-300">{d.dept}</span>
                    <span className="font-semibold text-slate-900 dark:text-white">{d.count} ({d.pct}%)</span>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

export default withAdminRoute(AdminAnalytics)
