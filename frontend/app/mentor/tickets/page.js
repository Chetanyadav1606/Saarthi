'use client'

import AppShell from '@/components/AppShell'
import TicketsPage from '@/components/tickets/TicketsPage'
import { withMentorRoute } from '@/lib/protected-route'

function MentorTickets() {
  return <AppShell><TicketsPage role="mentor" /></AppShell>
}

export default withMentorRoute(MentorTickets)
