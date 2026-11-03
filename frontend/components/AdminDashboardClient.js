"use client";

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/lib/auth';
import { api, useApi, CACHE_KEYS } from '@/lib/api';
import {
  Users,
  FileText,
  CheckSquare,
  Ticket,
  TrendingUp,
  AlertCircle,
  ArrowUp,
  ArrowDown,
  RefreshCw,
  GraduationCap,
  UserPlus,
  ClipboardCheck,
  ChevronRight,
  BarChart3,
  School,
  Shield,
  Activity,
  Download,
  Filter,
  Search,
  Clock,
  CheckCircle2,
  XCircle,
  Eye,
  UserCheck,
  AlertTriangle,
  DollarSign,
  BookOpen
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import { MetricCard } from '@/components/MetricCard';

export default function AdminDashboardClient({ initialData = null }) {
  return <AdminDashboardContent initialData={initialData} />;
}

function AdminDashboardContent({ initialData = null }) {
  const { user, loading: authLoading } = useAuth();
  const router = useRouter();
  const { data: stats, isLoading: dataLoading } = useApi(
    user ? CACHE_KEYS.adminDashboard : null,
    { fallbackData: initialData }
  );

  useEffect(() => {
    if (!authLoading && !user) {
      router.push('/login');
    }
  }, [user, authLoading, router]);

  const loading = !stats && dataLoading;

  if (authLoading || !user) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <div className="text-muted-foreground">Redirecting to login...</div>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-48" />
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {[...Array(4)].map((_, i) => (
            <Skeleton key={i} className="h-28 rounded-xl" />
          ))}
        </div>
      </div>
    );
  }

  const pendingDocs = stats?.documents?.pending_verification || 0;
  const activeTickets = stats?.tickets?.open || 0;
  const completionRate = stats?.tasks?.completion_rate || 0;
  const totalStudents = stats?.users?.students || 0;
  const enrolledCount = stats?.admissions?.enrolled || 0;

  const colors = {
    indigo: 'bg-indigo-100 dark:bg-indigo-500/10 text-indigo-600 dark:text-indigo-400',
    emerald: 'bg-emerald-100 dark:bg-emerald-500/10 text-emerald-600 dark:text-emerald-400',
    amber: 'bg-amber-100 dark:bg-amber-500/10 text-amber-600 dark:text-amber-400',
    rose: 'bg-rose-100 dark:bg-rose-500/10 text-rose-600 dark:text-rose-400',
    blue: 'bg-blue-100 dark:bg-blue-500/10 text-blue-600 dark:text-blue-400',
    purple: 'bg-purple-100 dark:bg-purple-500/10 text-purple-600 dark:text-purple-400',
  };

  return (
    <div className="space-y-8 animate-in fade-in duration-300">
      {/* Institutional Operational Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-border/60">
        <div>
          <div className="flex items-center gap-2.5 mb-1">
            <div className="h-8 w-8 rounded-lg bg-primary flex items-center justify-center shadow-sm">
              <Shield className="w-4 h-4 text-primary-foreground" />
            </div>
            <h1 className="text-2xl sm:text-3xl font-display font-bold tracking-tight text-foreground">
              Centralized Scrutiny & Verification Operations
            </h1>
          </div>
          <p className="text-sm text-muted-foreground font-sans">
            Institutional admission management, document scrutiny queue, and candidate enrollment operations
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => router.push('/admin/analytics')} className="h-9">
            <BarChart3 className="w-3.5 h-3.5 mr-1.5" /> Analytics
          </Button>
          <Button variant="ghost" size="sm" onClick={() => window.location.reload()} className="h-9">
            <RefreshCw className="w-3.5 h-3.5 mr-1.5" /> Refresh
          </Button>
        </div>
      </div>

      {/* Key Metrics Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Total Students" value={totalStudents} icon={Users} change={12} color="primary" onClick={() => router.push('/admin/students')} />
        <MetricCard label="Pending Documents" value={pendingDocs} icon={FileText} change={-5} color="flag" onClick={() => router.push('/admin/documents')} />
        <MetricCard label="Active Tickets" value={activeTickets} icon={Ticket} change={3} color="destructive" onClick={() => router.push('/admin/tickets')} />
        <MetricCard label="Completion Rate" value={`${completionRate}%`} icon={TrendingUp} change={8} color="verified" />
      </div>

      {/* Verification Queue + Pipeline */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h2 className="text-base font-display font-semibold text-foreground tracking-tight">Admission Pipeline</h2>
              <p className="text-xs text-muted-foreground">Standardized CAP dossier progression lifecycle</p>
            </div>
          </div>
          <Card className="border-border shadow-sm">
            <CardContent className="p-5">
              <div className="grid gap-4 sm:grid-cols-5">
                {[
                  { label: 'Applied', value: stats?.admissions?.applied || 0, color: 'bg-primary', pct: 35, icon: FileText, href: '/admin/applications?status=applied' },
                  { label: 'Docs Uploaded', value: stats?.admissions?.documents_uploaded || 0, color: 'bg-amber-500', pct: 28, icon: FileText, href: '/admin/applications?status=documents_uploaded' },
                  { label: 'Verified', value: stats?.admissions?.verified || 0, color: 'bg-emerald-600', pct: 20, icon: ClipboardCheck, href: '/admin/applications?status=documents_verified' },
                  { label: 'Approved', value: stats?.admissions?.approved || 0, color: 'bg-emerald-700', pct: 12, icon: CheckCircle2, href: '/admin/applications?status=approved' },
                  { label: 'Enrolled', value: enrolledCount, color: 'bg-slate-700 dark:bg-slate-400', pct: 8, icon: GraduationCap, href: '/admin/applications?status=enrolled' },
                ].map((stage) => (
                  <div 
                    key={stage.label} 
                    className="text-center p-3 rounded-xl bg-accent/40 hover:bg-accent/70 border border-border/40 hover:border-primary/30 transition-all cursor-pointer"
                    onClick={() => router.push(stage.href)}
                  >
                    <div className="h-1.5 w-full bg-muted rounded-full mb-3 overflow-hidden">
                      <div className={`h-full rounded-full ${stage.color} opacity-80`} style={{ width: `${stage.pct}%` }} />
                    </div>
                    <p className="text-xl font-display font-bold text-foreground">{stage.value}</p>
                    <p className="text-xs font-medium text-muted-foreground mt-0.5">{stage.label}</p>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>

        <div>
          <Card className="h-full border-border shadow-sm flex flex-col justify-between">
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle className="text-base font-display font-semibold">Scrutiny Queue</CardTitle>
                  <CardDescription className="text-xs">Documents awaiting admin sign-off</CardDescription>
                </div>
                <Badge variant={pendingDocs > 0 ? 'warning' : 'success'} className="text-xs font-medium">{pendingDocs} pending</Badge>
              </div>
            </CardHeader>
            <CardContent className="pt-0">
              {pendingDocs > 0 ? (
                <div className="space-y-3">
                  <div className="flex items-start gap-3 p-3 rounded-lg bg-amber-500/10 border border-amber-500/20">
                    <AlertCircle className="w-5 h-5 text-amber-600 dark:text-amber-400 flex-shrink-0 mt-0.5" />
                    <div>
                      <p className="text-xs font-semibold text-foreground">{pendingDocs} document(s) require verification</p>
                      <p className="text-[11px] text-muted-foreground mt-0.5">Multi-tier OCR and mentor recommendations ready for review</p>
                    </div>
                  </div>
                  <Button onClick={() => router.push('/admin/documents')} className="w-full gap-1.5 text-xs font-medium">
                    <Eye className="w-3.5 h-3.5" /> Review Scrutiny Desk
                  </Button>
                </div>
              ) : (
                <div className="flex flex-col items-center gap-2 py-6 text-center">
                  <div className="h-10 w-10 rounded-full bg-emerald-500/10 flex items-center justify-center">
                    <ClipboardCheck className="w-5 h-5 text-emerald-600 dark:text-emerald-400" />
                  </div>
                  <p className="text-xs font-semibold text-emerald-700 dark:text-emerald-400">All Queues Cleared</p>
                  <p className="text-[11px] text-muted-foreground">No pending documents require administrative scrutiny</p>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Quick Actions + Recent Activity */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div>
          <Card className="border-border shadow-sm">
            <CardHeader className="pb-3">
              <CardTitle className="text-base font-display font-semibold">Administrative Actions</CardTitle>
              <CardDescription className="text-xs">Institutional management operations</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid gap-2.5 sm:grid-cols-2">
                {[
                  { label: 'Manage Candidates', href: '/admin/students', icon: Users, desc: 'View applicant registry & status' },
                  { label: 'Assign Mentors', href: '/admin/mentors', icon: UserPlus, desc: 'Allocate faculty scrutinizers' },
                  { label: 'Scrutinize Applications', href: '/admin/applications', icon: GraduationCap, desc: 'Review submitted dossiers' },
                  { label: 'Knowledge Base', href: '/admin/knowledge', icon: BookOpen, desc: 'Update admission rules & FAQs' },
                ].map((action) => {
                  const Icon = action.icon;
                  return (
                    <button
                      key={action.label}
                      onClick={() => router.push(action.href)}
                      className="flex items-center gap-3 p-3 rounded-lg border border-border hover:border-primary/40 hover:bg-accent/40 transition-all text-left group"
                    >
                      <div className="h-9 w-9 rounded-lg bg-primary/10 border border-primary/20 flex items-center justify-center flex-shrink-0 group-hover:bg-primary group-hover:text-primary-foreground transition-colors">
                        <Icon className="w-4 h-4 text-primary group-hover:text-primary-foreground transition-colors" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-xs font-semibold text-foreground">{action.label}</p>
                        <p className="text-[11px] text-muted-foreground truncate">{action.desc}</p>
                      </div>
                    </button>
                  );
                })}
              </div>
            </CardContent>
          </Card>
        </div>

        <div>
          <Card className="border-border shadow-sm">
            <CardHeader className="pb-3">
              <CardTitle className="text-base font-display font-semibold">Operational Audit Log</CardTitle>
              <CardDescription className="text-xs">Latest administrative actions & dossier updates</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {[
                  { action: 'New candidate registered: Priya Sharma', time: '5 min ago', icon: UserPlus, color: 'text-primary' },
                  { action: 'Document verified for Rahul S.', time: '15 min ago', icon: ClipboardCheck, color: 'text-emerald-600' },
                  { action: 'Application approved for Amit K.', time: '1 hour ago', icon: CheckCircle2, color: 'text-emerald-600' },
                  { action: 'Support grievance ticket #1024 opened', time: '2 hours ago', icon: Ticket, color: 'text-destructive' },
                  { action: 'Mentor assigned to 3 candidates', time: '3 hours ago', icon: UserPlus, color: 'text-primary' },
                  { action: 'Seat acceptance fee acknowledged from Sneha M.', time: '4 hours ago', icon: DollarSign, color: 'text-emerald-600' },
                ].map((activity, i) => {
                  const Icon = activity.icon;
                  return (
                    <div key={i} className="flex items-center gap-3 text-xs">
                      <div className="h-7 w-7 rounded-lg bg-muted flex items-center justify-center flex-shrink-0">
                        <Icon className={`w-3.5 h-3.5 ${activity.color}`} />
                      </div>
                      <span className="text-foreground flex-1 font-medium truncate">{activity.action}</span>
                      <span className="text-muted-foreground text-[11px] whitespace-nowrap">{activity.time}</span>
                    </div>
                  );
                })}
              </div>
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Multi-Tier OCR Scrutiny System Summary */}
      <div>
        <Card className="border-border shadow-sm bg-card/90">
          <CardContent className="p-5">
            <div className="flex flex-col sm:flex-row items-start gap-4">
              <div className="h-11 w-11 rounded-xl bg-primary/10 border border-primary/20 flex items-center justify-center flex-shrink-0">
                <Activity className="w-5 h-5 text-primary" />
              </div>
              <div className="flex-1">
                <div className="flex items-center gap-2">
                  <h3 className="text-sm font-display font-bold text-foreground">Multi-Tier Document Scrutiny Pipeline</h3>
                  <Badge variant="outline" className="text-[10px] uppercase font-mono">Tier 0 - Tier 2</Badge>
                </div>
                <p className="text-xs text-muted-foreground mt-1 leading-relaxed">
                  High-accuracy document perception pipeline combining PyMuPDF digital text extraction, GLM-OCR perception, and layout-aware PaddleOCR. Per institutional guidelines, OCR and faculty mentor reviews provide recommendations; certified status is granted solely upon administrative verification.
                </p>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-4 pt-3 border-t border-border/50">
                  {[
                    { label: 'Dossiers Processed', value: stats?.ai_processed || 0 },
                    { label: 'Certified Verified', value: stats?.auto_verified || stats?.documents?.verified || 0 },
                    { label: 'Flagged for Review', value: pendingDocs },
                    { label: 'Mean Model Confidence', value: '89.4%' },
                  ].map((item) => (
                    <div key={item.label} className="p-2.5 rounded-lg bg-muted/40 border border-border/30">
                      <p className="text-lg font-display font-bold text-foreground">{item.value}</p>
                      <p className="text-[11px] text-muted-foreground font-medium">{item.label}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
