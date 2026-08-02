'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Ticket, CheckCircle } from 'lucide-react'

const TICKET_DATA = [
  { id: 'TKT-1024', subject: 'Document upload issue', dept: 'Technical', priority: 'high', status: 'open' },
  { id: 'TKT-1023', subject: 'Fee payment query', dept: 'Accounts', priority: 'medium', status: 'in_progress' },
  { id: 'TKT-1022', subject: 'Change of branch request', dept: 'Admissions', priority: 'low', status: 'resolved' },
]

function getPriorityBadge(p) {
  return p === 'high' ? 'destructive' : p === 'medium' ? 'warning' : 'secondary'
}

function getStatusBadge(s) {
  return s === 'resolved' ? 'success' : s === 'in_progress' ? 'info' : 'warning'
}

function TicketCard({ t }) {
  return (
    <Card key={t.id}>
      <CardContent className="p-4">
        <div className="flex items-start justify-between mb-2">
          <span className="text-xs font-mono text-muted-foreground">{t.id}</span>
          <Badge variant={getPriorityBadge(t.priority)} className="text-[10px]">{t.priority}</Badge>
        </div>
        <p className="text-sm font-medium text-foreground">{t.subject}</p>
        <div className="flex items-center justify-between mt-2">
          <span className="text-xs text-muted-foreground">{t.dept}</span>
          <Badge variant={getStatusBadge(t.status)} className="text-[10px]">{t.status.replace('_', ' ')}</Badge>
        </div>
      </CardContent>
    </Card>
  )
}

function TicketTableRow({ t }) {
  return (
    <tr key={t.id} className="border-b border-border">
      <td className="py-3 px-4 text-foreground font-medium">{t.id}</td>
      <td className="py-3 px-4 text-muted-foreground">{t.subject}</td>
      <td className="py-3 px-4 text-muted-foreground">{t.dept}</td>
      <td className="py-3 px-4"><Badge variant={getPriorityBadge(t.priority)}>{t.priority}</Badge></td>
      <td className="py-3 px-4"><Badge variant={getStatusBadge(t.status)}>{t.status.replace('_', ' ')}</Badge></td>
    </tr>
  )
}

export default function AdminTickets() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-foreground">Support Tickets</h1>
        <p className="text-sm text-muted-foreground">Manage student support requests</p>
      </div>

      <div className="grid gap-4 grid-cols-1 sm:grid-cols-3">
        <Card><CardContent className="p-6 text-center">
          <p className="text-3xl font-bold text-warning">12</p>
          <p className="text-sm text-muted-foreground mt-1">Open</p>
        </CardContent></Card>
        <Card><CardContent className="p-6 text-center">
          <p className="text-3xl font-bold text-info">8</p>
          <p className="text-sm text-muted-foreground mt-1">In Progress</p>
        </CardContent></Card>
        <Card><CardContent className="p-6 text-center">
          <p className="text-3xl font-bold text-success">45</p>
          <p className="text-sm text-muted-foreground mt-1">Resolved</p>
        </CardContent></Card>
      </div>

      {/* Mobile card list */}
      <div className="md:hidden space-y-3">
        {TICKET_DATA.map(t => <TicketCard key={t.id} t={t} />)}
      </div>

      {/* Desktop table */}
      <Card className="hidden md:block">
        <CardHeader><CardTitle>Recent Tickets</CardTitle></CardHeader>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border bg-muted/50">
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">ID</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Subject</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Department</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Priority</th>
                  <th className="text-left py-3 px-4 font-medium text-muted-foreground text-xs uppercase tracking-wider">Status</th>
                </tr>
              </thead>
              <tbody>{TICKET_DATA.map(t => <TicketTableRow key={t.id} t={t} />)}</tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
