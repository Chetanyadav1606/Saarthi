'use client'

import { useState, useEffect, useCallback } from 'react'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { RefreshCw, Loader2, FileCheck2, UserPlus, TrendingUp } from 'lucide-react'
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
      if (res.ok) {
        setAnalytics(await res.json())
      }
    } catch (e) {
      console.error('Failed to load analytics', e)
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [])

  useEffect(() => { loadData() }, [loadData])

  if (loading) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">System Analytics</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">Deep dive into registration trends and processing</p>
        </div>
        <div className="flex items-center justify-center py-20 text-slate-500">
          <Loader2 className="w-8 h-8 animate-spin" />
        </div>
      </div>
    )
  }

  const registrations = analytics?.registrations_last_30_days || []
  const docStats = analytics?.document_processing || { breakdown: {}, success_rate: 0 }
  
  // Calculate max count for scaling the bar chart
  const maxRegistrations = Math.max(...registrations.map(r => r.count), 1)

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">System Analytics</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">Deep dive into registration trends and document processing</p>
        </div>
        <div className="flex gap-2">
          <Button size="sm" variant="outline" onClick={() => window.open(`${API_BASE}/admin/export?token=${localStorage.getItem('token')}`, '_blank')}>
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
              Student Registrations (Last 30 Days)
            </CardTitle>
            <CardDescription>Daily new user signups</CardDescription>
          </CardHeader>
          <CardContent>
            {registrations.length === 0 ? (
              <div className="text-center py-12 text-slate-500">No registration data available.</div>
            ) : (
              <div className="h-64 flex items-end gap-1 px-2 pt-4 border-b border-slate-100 dark:border-slate-800">
                {registrations.map((item, i) => {
                  const heightPct = (item.count / maxRegistrations) * 100
                  return (
                    <div key={i} className="flex-1 flex flex-col justify-end items-center group relative">
                      {/* Tooltip on hover */}
                      <div className="absolute bottom-full mb-2 hidden group-hover:block z-10 bg-slate-800 text-white text-xs rounded py-1 px-2 whitespace-nowrap">
                        {item.date}: {item.count} users
                      </div>
                      <div 
                        className="w-full bg-indigo-200 dark:bg-indigo-900/40 rounded-t-sm group-hover:bg-indigo-500 transition-all duration-300 relative"
                        style={{ height: `${Math.max(heightPct, 2)}%` }}
                      >
                        {item.count > 0 && (
                          <div className="absolute top-0 left-0 w-full h-1 bg-indigo-500 rounded-t-sm" />
                        )}
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
            <div className="flex justify-between mt-2 text-xs text-slate-400">
              <span>{registrations[0]?.date || 'Start'}</span>
              <span>{registrations[registrations.length - 1]?.date || 'End'}</span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <FileCheck2 className="w-5 h-5 text-emerald-500" />
              Document Processing
            </CardTitle>
            <CardDescription>OCR & Verification Health</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex flex-col items-center justify-center py-6">
              <div className="relative w-32 h-32 flex items-center justify-center rounded-full border-8 border-slate-100 dark:border-slate-800 mb-6">
                <svg className="absolute top-0 left-0 w-full h-full -rotate-90">
                  <circle 
                    cx="50%" 
                    cy="50%" 
                    r="46%" 
                    fill="none" 
                    stroke="currentColor" 
                    strokeWidth="8" 
                    className="text-emerald-500"
                    strokeDasharray={`${docStats.success_rate * 2.9} 300`} 
                  />
                </svg>
                <div className="text-center">
                  <span className="text-3xl font-bold text-slate-800 dark:text-white">{docStats.success_rate}%</span>
                </div>
              </div>
              <h3 className="text-sm font-medium text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-4">
                Success Rate
              </h3>
              
              <div className="w-full space-y-3 mt-4">
                {Object.entries(docStats.breakdown).map(([status, count]) => (
                  <div key={status} className="flex justify-between items-center text-sm border-t border-slate-100 dark:border-slate-800 pt-2">
                    <span className="capitalize text-slate-600 dark:text-slate-300">{status.replace(/_/g, ' ')}</span>
                    <span className="font-semibold text-slate-900 dark:text-white">{count}</span>
                  </div>
                ))}
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
