'use client';

import AppShell from '@/components/AppShell';
import AdminDashboardClient from '@/components/AdminDashboardClient';
import { withAdminRoute } from '@/lib/protected-route';

function AdminPage() {
  return (
    <AppShell>
      <AdminDashboardClient />
    </AppShell>
  );
}

export default withAdminRoute(AdminPage);
