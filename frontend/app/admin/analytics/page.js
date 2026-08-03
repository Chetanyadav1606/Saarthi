'use client'

import { useState, useEffect, useCallback } from 'react'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { BarChart3, TrendingUp, Users, FileText, RefreshCw, Loader2 } from 'lucide-react'
import AppShell from '@/components/AppShell'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'

export default function AdminAnalytics() {
  return <AppShell><AdminAnalyticsContent /></AppShell>
}

function AdminAnalyticsContent() {
  const [analytics, setAnalytics] = useState(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)

  const loadData = useCallback(async () => {
    setRefreshing(true)
    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`${API_BASE}/admin/analytics`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.ok) setAnalytics(await res.json())
    } catch (e) {
      console.error('Failed to load analytics', e)
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [])

  useEffect(() => { loadData() }, [loadData]) // eslint-disable-line react-hooks/set-state-in-effect

  const funnel = analytics?.funnel || {}
  const departments = analytics?.departments || []

  const funnelStages = [
    { stage: 'Applied', key: 'applied' },
    { stage: 'Documents Uploaded', key: 'documents_uploaded' },
    { stage: 'Verified', key: 'verified' },
    { stage: 'Approved', key: 'approved' },
    { stage: 'Enrolled', key: 'enrolled' },
  ]

  if (loading) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Analytics</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">Admission pipeline and performance metrics</p>
        </div>
        <div className="text-center py-12 text-slate-500">Loading analytics...</div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Analytics</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">Admission pipeline and performance metrics</p>
        </div>
        <Button size="sm" variant="outline" onClick={loadData} disabled={refreshing}>
          {refreshing ? <Loader2 className="w-4 h-4 mr-1 animate-spin" /> : <RefreshCw className="w-4 h-4 mr-1" />}
          Refresh
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Admission Funnel</CardTitle>
            <CardDescription>Student progression through stages</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-4">
              {funnelStages.map((item) => {
                const data = funnel[item.key] || { count: 0, pct: 0 }
                return (
                  <div key={item.stage}>
                    <div className="flex items-center justify-between text-sm mb-1">
                      <span className="text-slate-700 dark:text-slate-300">{item.stage}</span>
                      <span className="text-slate-500 dark:text-slate-400">{data.count} ({data.pct}%)</span>
                    </div>
                    <div className="h-2 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden">
                      <div className="h-full bg-indigo-600 rounded-full transition-all" style={{ width: `${data.pct}%` }} />
                    </div>
                  </div>
                )
              })}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Department Distribution</CardTitle>
            <CardDescription>Applications by department</CardDescription>
          </CardHeader>
          <CardContent>
            {departments.length === 0 ? (
              <div className="text-center py-8 text-slate-500">No department data available yet</div>
            ) : (
              <div className="space-y-3">
                {departments.map((item) => (
                  <div key={item.dept} className="flex items-center gap-3">
                    <div className="flex-1">
                      <div className="flex items-center justify-between text-sm mb-1">
                        <span className="text-slate-700 dark:text-slate-300">{item.dept}</span>
                        <span className="text-slate-500 text-xs">{item.count}</span>
                      </div>
                      <div className="h-1.5 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden">
                        <div className="h-full bg-emerald-500 rounded-full" style={{ width: `${item.pct}%` }} />
                      </div>
                    </div>
                    <span className="text-xs font-medium text-slate-500 w-8 text-right">{item.pct}%</span>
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
