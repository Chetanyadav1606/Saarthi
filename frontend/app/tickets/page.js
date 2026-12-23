'use client'

import AppShell from '@/components/AppShell'
import TicketsPage from '@/components/tickets/TicketsPage'
import { withStudentRoute } from '@/lib/protected-route'

function StudentTickets() {
  return <AppShell><TicketsPage role="student" /></AppShell>
}

export default withStudentRoute(StudentTickets)
