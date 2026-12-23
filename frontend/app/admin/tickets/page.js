'use client'

import AppShell from '@/components/AppShell'
import TicketsPage from '@/components/tickets/TicketsPage'
import { withAdminRoute } from '@/lib/protected-route'

function AdminTickets() {
  return <AppShell><TicketsPage role="admin" /></AppShell>
}

export default withAdminRoute(AdminTickets)
