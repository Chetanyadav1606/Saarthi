'use client'
import { withStudentRoute } from '@/lib/protected-route'

import { useState, useEffect } from 'react'
import AppShell from '@/components/AppShell'
import { tasks as tasksApi } from '@/lib/api'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { Progress } from '@/components/ui/progress'
import { motion } from 'framer-motion'
import { CheckCircle, Clock, AlertCircle, Loader2, ArrowRight, ListTodo, Sparkles } from 'lucide-react'

const STATUS_MAP = {
  pending: { label: 'Pending', color: 'bg-amber-100 dark:bg-amber-500/10 text-amber-600 dark:text-amber-400' },
  in_progress: { label: 'In Progress', color: 'bg-blue-100 dark:bg-blue-500/10 text-blue-600 dark:text-blue-400' },
  completed: { label: 'Completed', color: 'bg-emerald-100 dark:bg-emerald-500/10 text-emerald-600 dark:text-emerald-400' },
  overdue: { label: 'Overdue', color: 'bg-red-100 dark:bg-red-500/10 text-red-600 dark:text-red-400' },
}

function TasksPage() {
  return <AppShell><TasksContent /></AppShell>
}

function TasksContent() {
  const [tasks, setTasks] = useState([])
  const [progress, setProgress] = useState(null)
  const [loading, setLoading] = useState(true)
  const [updating, setUpdating] = useState(null)

  useEffect(() => {
    Promise.all([
      tasksApi.list().catch(() => []),
      tasksApi.progress().catch(() => null),
    ]).then(([tasksData, progressData]) => {
      setTasks(tasksData)
      setProgress(progressData)
    }).finally(() => setLoading(false))
  }, [])

  const handleUpdate = async (taskId, status) => {
    setUpdating(taskId)
    try {
      await tasksApi.update(taskId, { status })
      const updated = await tasksApi.list()
      setTasks(updated)
      const p = await tasksApi.progress()
      setProgress(p)
    } catch (e) {
      console.error(e)
    } finally {
      setUpdating(null)
    }
  }

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-4 w-64" />
        <div className="space-y-3">
          {[...Array(4)].map((_, i) => <Skeleton key={i} className="h-20 rounded-xl" />)}
        </div>
      </div>
    )
  }

  const completed = tasks.filter((t) => t.status === 'completed').length
  const overdue = tasks.filter((t) => t.status === 'overdue').length
  const total = tasks.length
  const pct = progress?.percentage || (total > 0 ? Math.round((completed / total) * 100) : 0)

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-6">
      <div>
        <div className="flex items-center gap-2.5 mb-1">
          <div className="h-8 w-8 rounded-lg bg-primary flex items-center justify-center">
            <ListTodo className="w-4 h-4 text-primary-foreground" />
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold text-foreground">Onboarding Tasks</h1>
        </div>
        <p className="text-muted-foreground">Complete these tasks to finish your admission process</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="stats-card">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-xl bg-emerald-100 dark:bg-emerald-500/10 flex items-center justify-center">
              <CheckCircle className="w-5 h-5 text-emerald-600 dark:text-emerald-400" />
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Completed</p>
              <p className="text-xl font-bold text-foreground">{completed}</p>
            </div>
          </div>
        </div>
        <div className="stats-card">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-xl bg-blue-100 dark:bg-blue-500/10 flex items-center justify-center">
              <Clock className="w-5 h-5 text-blue-600 dark:text-blue-400" />
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Pending</p>
              <p className="text-xl font-bold text-foreground">{total - completed}</p>
            </div>
          </div>
        </div>
        <div className="stats-card">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-xl bg-amber-100 dark:bg-amber-500/10 flex items-center justify-center">
              <Sparkles className="w-5 h-5 text-amber-600 dark:text-amber-400" />
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Overall Progress</p>
              <p className="text-xl font-bold text-foreground">{pct}%</p>
            </div>
          </div>
        </div>
      </div>

      <Progress value={pct} className="h-2" />

      {overdue > 0 && (
        <div className="flex items-center gap-3 p-3 rounded-lg bg-red-50 dark:bg-red-500/5 border border-red-200/50 dark:border-red-800/50">
          <AlertCircle className="w-5 h-5 text-red-600 dark:text-red-400 flex-shrink-0" />
          <p className="text-sm text-red-800 dark:text-red-300">{overdue} overdue task(s) - complete them as soon as possible</p>
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle>All Tasks</CardTitle>
          <CardDescription>Your admission onboarding checklist</CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          <div className="divide-y divide-border">
            {tasks.length === 0 ? (
              <div className="py-12 text-center">
                <ListTodo className="w-10 h-10 text-muted-foreground/30 mx-auto mb-2" />
                <p className="text-sm text-muted-foreground">No tasks assigned yet</p>
              </div>
            ) : (
              tasks.map((task) => {
                const st = STATUS_MAP[task.status] || STATUS_MAP.pending
                const isUpdating = updating === task.id
                return (
                  <div key={task.id} className="flex items-center gap-4 p-4 hover:bg-accent/30 transition-colors">
                    <div className={`h-9 w-9 rounded-full flex items-center justify-center flex-shrink-0 ${st.color}`}>
                      {task.status === 'completed' ? <CheckCircle className="w-5 h-5" /> : <span className="text-sm font-bold">{String(tasks.indexOf(task) + 1).padStart(2, '0')}</span>}
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className={`text-sm font-medium ${task.status === 'completed' ? 'text-muted-foreground line-through' : 'text-foreground'}`}>
                        {task.title || task.task_name || `Task ${task.id}`}
                      </p>
                      {task.description && (
                        <p className="text-xs text-muted-foreground mt-0.5">{task.description}</p>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <span className={`inline-flex items-center px-2 py-1 rounded-full text-[10px] font-medium ${st.color}`}>
                        {STATUS_MAP[task.status]?.label || task.status}
                      </span>
                      {task.status !== 'completed' && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => handleUpdate(task.id, 'completed')}
                          disabled={isUpdating}
                        >
                          {isUpdating ? <Loader2 className="w-3 h-3 animate-spin" /> : <CheckCircle className="w-3 h-3 mr-1" />}
                          Mark Done
                        </Button>
                      )}
                    </div>
                  </div>
                )
              })
            )}
          </div>
        </CardContent>
      </Card>
    </motion.div>
  )
}

export default withStudentRoute(TasksPage)
