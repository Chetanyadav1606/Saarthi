'use client'

import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Calendar } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { withMentorRoute } from '@/lib/protected-route'

function MentorSchedule() {
  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Schedule</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">Manage mentoring sessions</p>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Meeting scheduling is coming soon</CardTitle>
            <CardDescription>This page is a placeholder for the meetings feature.</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex flex-col items-center justify-center py-10 text-center">
              <Calendar className="w-10 h-10 text-muted-foreground/40 mb-3" />
              <p className="font-medium text-slate-900 dark:text-white">No meetings scheduled</p>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-1 max-w-md">
                Meeting scheduling will be enabled when the meetings model is available.
                The dashboard count stays at 0 for now.
              </p>
            </div>
          </CardContent>
        </Card>
      </div>
    </AppShell>
  )
}

export default withMentorRoute(MentorSchedule)
