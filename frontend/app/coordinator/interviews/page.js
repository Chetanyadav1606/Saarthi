'use client'

import { useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Calendar, Clock, User, Check, X, Plus } from 'lucide-react'

export default function CoordinatorInterviews() {
  const [interviews, setInterviews] = useState([
    { id: 1, student: 'Rahul Sharma', program: 'Computer Engineering', date: '2026-05-20', time: '10:00 AM', status: 'scheduled', panel: 'Dr. Mehta, Prof. Singh' },
    { id: 2, student: 'Priya Patel', program: 'Information Technology', date: '2026-05-20', time: '11:30 AM', status: 'scheduled', panel: 'Prof. Joshi, Dr. Kulkarni' },
    { id: 3, student: 'Amit Verma', program: 'Electronics', date: '2026-05-21', time: '9:00 AM', status: 'pending', panel: 'TBD' },
    { id: 4, student: 'Sneha Gupta', program: 'Computer Engineering', date: '2026-05-21', time: '2:00 PM', status: 'completed', panel: 'Dr. Mehta, Prof. Singh' },
  ])

  const handleStatus = (id, status) => {
    setInterviews(prev => prev.map(i => i.id === id ? { ...i, status } : i))
  }

  const statusMap = { scheduled: 'info', pending: 'warning', completed: 'success', cancelled: 'destructive' }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-foreground">Interview Management</h1>
          <p className="text-sm text-muted-foreground">Schedule and manage admission interviews</p>
        </div>
        <Button size="sm"><Plus className="w-4 h-4 mr-1" /> Schedule Interview</Button>
      </div>

      <div className="grid gap-4 sm:grid-cols-4">
        {[
          { label: 'Total Scheduled', value: interviews.filter(i => i.status === 'scheduled' || i.status === 'pending').length, color: 'text-blue-600' },
          { label: 'Today', value: interviews.filter(i => i.date === '2026-05-20').length, color: 'text-amber-600' },
          { label: 'Completed', value: interviews.filter(i => i.status === 'completed').length, color: 'text-emerald-600' },
          { label: 'Pending Review', value: interviews.filter(i => i.status === 'pending').length, color: 'text-purple-600' },
        ].map((s) => (
          <Card key={s.label}>
            <CardContent className="p-4 text-center">
              <p className={`text-2xl font-bold ${s.color}`}>{s.value}</p>
              <p className="text-xs text-muted-foreground mt-0.5">{s.label}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      <Card>
        <CardHeader>
          <CardTitle>All Interviews</CardTitle>
          <CardDescription>Upcoming and past interview sessions</CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b bg-accent/50">
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground">Student</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground">Program</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground">Date</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground">Time</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground">Panel</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground">Status</th>
                  <th className="text-right py-3 px-4 font-medium text-muted-foreground">Actions</th>
                </tr>
              </thead>
              <tbody>
                {interviews.map((iv) => (
                  <tr key={iv.id} className="border-b hover:bg-accent/30 transition-colors">
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-2">
                        <User className="w-4 h-4 text-muted-foreground" />
                        <span className="font-medium text-foreground">{iv.student}</span>
                      </div>
                    </td>
                    <td className="py-3 px-4 text-muted-foreground">{iv.program}</td>
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-1.5 text-muted-foreground">
                        <Calendar className="w-3.5 h-3.5" />
                        {iv.date}
                      </div>
                    </td>
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-1.5 text-muted-foreground">
                        <Clock className="w-3.5 h-3.5" />
                        {iv.time}
                      </div>
                    </td>
                    <td className="py-3 px-4 text-muted-foreground">{iv.panel}</td>
                    <td className="py-3 px-4">
                      <Badge variant={statusMap[iv.status] || 'secondary'}>{iv.status}</Badge>
                    </td>
                    <td className="py-3 px-4 text-right">
                      {iv.status === 'scheduled' && (
                        <div className="flex justify-end gap-1">
                          <Button size="sm" variant="ghost" className="text-emerald-600 h-8 w-8 p-0" onClick={() => handleStatus(iv.id, 'completed')} title="Mark completed"><Check className="w-4 h-4" /></Button>
                          <Button size="sm" variant="ghost" className="text-red-600 h-8 w-8 p-0" onClick={() => handleStatus(iv.id, 'cancelled')} title="Cancel"><X className="w-4 h-4" /></Button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
                {interviews.length === 0 && (
                  <tr><td colSpan={7} className="py-12 text-center text-muted-foreground">No interviews scheduled</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
