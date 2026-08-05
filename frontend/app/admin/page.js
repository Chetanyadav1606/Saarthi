export const metadata = {
  title: 'Saarthi — Admin | Dashboard',
  description: 'Admin dashboard for managing admissions and documents.'
};

import AppShell from '@/components/AppShell';
import AdminDashboardClient from '@/components/AdminDashboardClient';

export default function AdminPage() {
  return (
    <AppShell>
      <AdminDashboardClient />
    </AppShell>
  );
}
