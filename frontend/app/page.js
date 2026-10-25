'use client'

import { useEffect } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { motion } from 'framer-motion'
import { useAuth } from '@/lib/auth'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import {
  CheckCircle2,
  AlertTriangle,
  Clock,
  UploadCloud,
  ScanSearch,
  Flag,
  FileCheck2,
  ShieldCheck,
  Users,
  FileText,
  Building2,
} from 'lucide-react'

const CHECKLIST = [
  { label: 'Aadhaar Card', status: 'verified', detail: 'Masked (XXXX-XXXX-4819)' },
  { label: 'SSC Marksheet (10th)', status: 'verified', detail: 'Maharashtra State Board' },
  { label: 'HSC Marksheet (12th)', status: 'verified', detail: 'PCM Aggregate: 84.67%' },
  { label: 'Leaving Certificate', status: 'verified', detail: 'Junior College of Science' },
  { label: 'Domicile Certificate', status: 'flagged', detail: 'Name variation: CHETAN vs CHETANKUMAR' },
  { label: 'Income Certificate', status: 'waiting', detail: 'Required for EWS / TFWS concession' },
  { label: 'MHT-CET Scorecard', status: 'waiting', detail: 'Percentile verification pending' },
]

const HSC_DOCS = [
  { name: 'SSC Marksheet (10th)', note: 'Proof of date of birth and secondary school record' },
  { name: 'HSC Marksheet (12th)', note: 'Qualifying exam score for PCM group criteria' },
  { name: 'College Leaving Certificate', note: 'Original LC / TC from previously attended institution' },
  { name: 'Domicile or Birth Certificate', note: 'Maharashtra state candidature proof' },
  { name: 'MHT-CET or JEE Main Scorecard', note: 'State merit rank determination' },
  { name: 'Aadhaar Card', note: 'National identity verification (auto-masked)' },
  { name: 'Income Certificate', note: 'Current financial year, for EWS or TFWS waiver' },
  { name: 'Caste & Validity Certificate', note: 'Required if claiming category reservation' },
]

const DIPLOMA_DOCS = [
  { name: 'SSC Marksheet (10th)', note: 'Secondary education verification' },
  { name: 'Diploma Marksheets (Sem 1 to 6)', note: 'All semester marksheets in sequence' },
  { name: 'Diploma Passing Certificate', note: 'Conferred by MSBTE or autonomous polytechnic' },
  { name: 'Polytechnic Leaving Certificate', note: 'Original transfer certificate' },
  { name: 'Domicile or Birth Certificate', note: 'State candidature eligibility' },
  { name: 'Aadhaar Card', note: 'Identity verification record' },
  { name: 'Income Certificate', note: 'Current financial year for fee concession' },
  { name: 'Non-Creamy Layer Certificate', note: 'Valid up to March 31 of academic year' },
]

const STEPS = [
  {
    step: '01',
    title: 'Guided Upload with Quality Analysis',
    body: 'Upload documents from your phone or scanner. Saarthi analyzes resolution, blur, and lighting immediately so you retake unreadable scans on the spot instead of discovering issues weeks later at the Facilitation Center.',
    Icon: UploadCloud,
  },
  {
    step: '02',
    title: 'Multi-Tier Structured Field Extraction',
    body: 'Candidate name, parental names, date of birth, category, aggregate marks, and certificate numbers are parsed automatically across Maharashtra educational formats without repetitive manual typing.',
    Icon: ScanSearch,
  },
  {
    step: '03',
    title: 'Cross-Document Discrepancy Engine',
    body: 'Spelling differences across Aadhaar and marksheet records, conflicting dates of birth, or missing endorsements are surfaced in plain language for human mentor review before submission.',
    Icon: Flag,
  },
  {
    step: '04',
    title: 'CAP-Ready Application Dossier',
    body: 'Verified fields populate your standardized admission profile under strict fill-if-empty protection, preserving manually entered choices while maintaining Aadhaar masking protocols.',
    Icon: FileCheck2,
  },
]

const ROLES = [
  {
    name: 'Student Candidate',
    role: 'Applicant',
    Icon: Users,
    summary: 'Single checklist with real-time status indicators and clear instructions on flagged documents.',
    details: 'Upload each paper once, track verification percentages, and collaborate directly with assigned mentors.',
  },
  {
    name: 'Faculty Mentor',
    role: 'First-Line Review',
    Icon: FileText,
    summary: 'Reviews flagged documents, compares extracted records against scans, and provides clear resolution notes.',
    details: 'Conducts primary scrutiny to help candidates resolve discrepancies before administrative cutoffs.',
  },
  {
    name: 'Verification Admin',
    role: 'Scrutiny Authority',
    Icon: ShieldCheck,
    summary: 'Official institutional authority to grant verified status or issue formal rejections with audit context.',
    details: 'Oversees college intake velocity, manages Facilitation Center filings, and exports certified CAP dossiers.',
  },
  {
    name: 'System Admin',
    role: 'Governance & Audit',
    Icon: Building2,
    summary: 'Manages user accounts, institutional permissions, and immutable audit logs for all verification decisions.',
    details: 'Ensures compliance with regulatory policies, logging every approval and rejection with user identity and timestamp.',
  },
]

function SectionLabel({ children }) {
  return (
    <p className="text-xs font-semibold tracking-wider text-primary uppercase mb-2">
      {children}
    </p>
  )
}

export default function Home() {
  const router = useRouter()
  const { user, loading } = useAuth()

  useEffect(() => {
    if (!loading && user) {
      const dashboards = {
        student: '/dashboard',
        admin: '/admin',
        mentor: '/mentor',
        system_admin: '/system-admin',
        department_coordinator: '/coordinator',
      }
      router.push(dashboards[user.role] || '/dashboard')
    }
  }, [user, loading, router])

  if (loading || user) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-background text-foreground">
        <div className="text-center space-y-4">
          <div className="relative mx-auto w-12 h-12">
            <div className="absolute inset-0 rounded-full border-2 border-primary/20" />
            <div className="absolute inset-0 rounded-lg bg-primary flex items-center justify-center">
              <span className="text-primary-foreground font-bold text-sm">S</span>
            </div>
            <div className="absolute -inset-1 rounded-full border-2 border-primary border-t-transparent animate-spin" />
          </div>
          <p className="text-sm text-muted-foreground font-medium">Loading Saarthi...</p>
        </div>
      </div>
    )
  }

  const verifiedCount = CHECKLIST.filter((c) => c.status === 'verified').length

  return (
    <div className="min-h-screen bg-background text-foreground selection:bg-primary/20 selection:text-primary">
      {/* ── Top Bar / Header ── */}
      <header className="sticky top-0 z-50 border-b border-border bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/80">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-3.5 flex items-center justify-between">
          <div className="flex items-center gap-3">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/saarthi-icon.svg"
              alt="Saarthi Logo"
              className="w-8 h-8 rounded-lg object-contain shadow-sm border border-border"
            />
            <div>
              <div className="flex items-center gap-2">
                <span className="font-bold text-lg tracking-tight font-display text-foreground">Saarthi</span>
                <Badge variant="outline" className="text-[10px] uppercase font-semibold text-primary border-primary/30 py-0 px-1.5 hidden sm:inline-flex">
                  DTE CAP Portal
                </Badge>
              </div>
              <p className="text-xs text-muted-foreground hidden md:block">
                Autonomous Engineering Onboarding & Verification
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3 sm:gap-4">
            <Link
              href="#pathway-comparison"
              className="text-xs font-medium text-muted-foreground hover:text-foreground transition-colors hidden sm:inline-block"
            >
              Pathway Requirements
            </Link>
            <Link
              href="#verification-workflow"
              className="text-xs font-medium text-muted-foreground hover:text-foreground transition-colors hidden sm:inline-block"
            >
              Verification Workflow
            </Link>
            <Link href="/login">
              <Button variant="outline" size="sm" className="font-medium text-xs">
                Log in
              </Button>
            </Link>
            <Link href="/signup">
              <Button size="sm" className="font-medium text-xs bg-primary hover:bg-primary/90 text-primary-foreground">
                Register
              </Button>
            </Link>
          </div>
        </div>
      </header>

      {/* ── Hero: Institutional Academic Navy ── */}
      <section className="relative overflow-hidden bg-[#0F1E36] text-white border-b border-slate-800">
        <div
          className="pointer-events-none absolute inset-0 opacity-[0.06]"
          style={{
            backgroundImage:
              'linear-gradient(to right, #ffffff 1px, transparent 1px), linear-gradient(to bottom, #ffffff 1px, transparent 1px)',
            backgroundSize: '40px 40px',
          }}
        />
        <div className="relative max-w-6xl mx-auto px-4 sm:px-6 py-14 sm:py-20 lg:py-24 grid gap-10 lg:grid-cols-12 items-center">
          {/* Left Column: Mission & Brief */}
          <motion.div
            className="lg:col-span-7 space-y-6"
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4 }}
          >
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-md bg-white/10 text-xs font-medium text-slate-200 border border-white/15">
              <span className="w-2 h-2 rounded-full bg-emerald-400" />
              <span>Maharashtra State Engineering Admissions (DTE CAP & DSE)</span>
            </div>

            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-display font-extrabold tracking-tight text-white leading-[1.12]">
              Seven documents. Two pathways. Zero unflagged discrepancies.
            </h1>

            <p className="text-sm sm:text-base leading-relaxed text-slate-300 max-w-xl">
              Maharashtra CAP scrutiny requires up to nine statutory certificates where candidate records must match
              identically. A single spelling difference between your Aadhaar and marksheet can cause disqualification at
              the Facilitation Center. Saarthi guides candidates through automated verification, highlights discrepancies
              immediately, and prepares a certified admission dossier.
            </p>

            <div className="pt-2 flex flex-wrap items-center gap-3">
              <Link href="/signup">
                <Button size="lg" className="bg-emerald-600 hover:bg-emerald-700 text-white font-medium shadow-sm px-6">
                  Start Document Checklist
                </Button>
              </Link>
              <Link href="#verification-workflow">
                <Button
                  size="lg"
                  variant="outline"
                  className="border-white/20 bg-white/5 hover:bg-white/10 text-white font-medium px-6"
                >
                  Explore Verification Workflow
                </Button>
              </Link>
            </div>

            <p className="text-xs text-slate-400">
              Free for prospective candidates. Account creation and first upload take under five minutes.
            </p>
          </motion.div>

          {/* Right Column: Interactive Checklist Demonstration */}
          <motion.div
            className="lg:col-span-5"
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, delay: 0.1 }}
          >
            <div className="bg-[#132238] border border-slate-700/80 rounded-xl p-5 shadow-2xl">
              <div className="flex items-center justify-between pb-3 border-b border-slate-700/60">
                <div>
                  <p className="text-xs font-semibold text-slate-200 uppercase tracking-wider">
                    Facilitation Center Checklist
                  </p>
                  <p className="text-xs text-slate-400">First Year Engineering (HSC Pathway)</p>
                </div>
                <Badge
                  variant="outline"
                  className="bg-emerald-500/10 text-emerald-400 border-emerald-500/30 text-xs font-medium"
                >
                  {verifiedCount} of {CHECKLIST.length} Verified
                </Badge>
              </div>

              <div className="mt-4 mb-4">
                <div className="flex items-center justify-between text-xs text-slate-300 mb-1.5">
                  <span>Verification Progress</span>
                  <span className="font-semibold text-white">
                    {Math.round((verifiedCount / CHECKLIST.length) * 100)}%
                  </span>
                </div>
                <div className="h-2 rounded-full bg-slate-800 overflow-hidden">
                  <div
                    className="h-full rounded-full bg-emerald-500 transition-all duration-300"
                    style={{ width: `${(verifiedCount / CHECKLIST.length) * 100}%` }}
                  />
                </div>
              </div>

              <div className="space-y-2">
                {CHECKLIST.map((item) => (
                  <div
                    key={item.label}
                    className="flex items-center justify-between p-2.5 rounded-lg bg-slate-900/60 border border-slate-800/80"
                  >
                    <div className="flex items-center gap-2.5 min-w-0 pr-2">
                      {item.status === 'verified' && (
                        <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                      )}
                      {item.status === 'flagged' && (
                        <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
                      )}
                      {item.status === 'waiting' && (
                        <Clock className="w-4 h-4 text-slate-500 shrink-0" />
                      )}
                      <div className="min-w-0">
                        <p className="text-xs font-medium text-white truncate">{item.label}</p>
                        <p
                          className={`text-[10px] truncate ${
                            item.status === 'flagged' ? 'text-amber-300 font-medium' : 'text-slate-400'
                          }`}
                        >
                          {item.detail}
                        </p>
                      </div>
                    </div>
                    <div className="shrink-0">
                      {item.status === 'verified' && (
                        <span className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                          VERIFIED
                        </span>
                      )}
                      {item.status === 'flagged' && (
                        <span className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-semibold bg-amber-500/15 text-amber-300 border border-amber-500/30">
                          REVIEW NEEDED
                        </span>
                      )}
                      {item.status === 'waiting' && (
                        <span className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-medium bg-slate-800 text-slate-400 border border-slate-700">
                          AWAITING UPLOAD
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>

              <div className="mt-4 pt-3 border-t border-slate-800 flex items-center justify-between text-[11px] text-slate-400">
                <span>Discrepancies assigned to mentor</span>
                <span className="text-emerald-400 font-medium">E-Scrutiny Ready</span>
              </div>
            </div>
          </motion.div>
        </div>
      </section>

      {/* ── Main Structured Content ── */}
      <main className="max-w-6xl mx-auto px-4 sm:px-6 py-16 space-y-20">
        {/* Section 1: Pathway Requirements Comparison */}
        <section id="pathway-comparison" className="scroll-mt-20">
          <SectionLabel>Statutory Requirements</SectionLabel>
          <div className="max-w-3xl">
            <h2 className="text-2xl sm:text-3xl font-display font-bold tracking-tight text-foreground">
              Two pathways to engineering admission in Maharashtra
            </h2>
            <p className="mt-2 text-sm text-muted-foreground leading-relaxed">
              First-year engineering candidates apply through the standard post-HSC CAP rounds, while polytechnic
              graduates enter directly into the second year through DSE CAP. Each route enforces specific document
              prerequisites verified at physical and online Facilitation Centers.
            </p>
          </div>

          <div className="mt-8 grid md:grid-cols-2 gap-6">
            {/* HSC Pathway Panel */}
            <div className="bg-card border border-border rounded-xl p-6 shadow-sm">
              <div className="flex items-center justify-between pb-3 border-b border-border">
                <div>
                  <h3 className="text-base font-semibold text-foreground">First Year Engineering (Post-HSC)</h3>
                  <p className="text-xs text-muted-foreground">Standard CAP rounds after 12th standard</p>
                </div>
                <Badge variant="secondary" className="text-xs font-semibold">
                  8 Documents
                </Badge>
              </div>
              <ul className="mt-4 space-y-3">
                {HSC_DOCS.map((doc) => (
                  <li key={doc.name} className="flex items-start gap-2.5 text-xs">
                    <span className="mt-0.5 w-1.5 h-1.5 rounded-full bg-primary shrink-0" />
                    <div>
                      <span className="font-medium text-foreground">{doc.name}</span>
                      <p className="text-[11px] text-muted-foreground">{doc.note}</p>
                    </div>
                  </li>
                ))}
              </ul>
            </div>

            {/* Diploma / DSE Pathway Panel */}
            <div className="bg-card border border-border rounded-xl p-6 shadow-sm">
              <div className="flex items-center justify-between pb-3 border-b border-border">
                <div>
                  <h3 className="text-base font-semibold text-foreground">Direct Second Year Engineering (DSE)</h3>
                  <p className="text-xs text-muted-foreground">Lateral entry for diploma polytechnic graduates</p>
                </div>
                <Badge variant="secondary" className="text-xs font-semibold">
                  8 Documents
                </Badge>
              </div>
              <ul className="mt-4 space-y-3">
                {DIPLOMA_DOCS.map((doc) => (
                  <li key={doc.name} className="flex items-start gap-2.5 text-xs">
                    <span className="mt-0.5 w-1.5 h-1.5 rounded-full bg-primary shrink-0" />
                    <div>
                      <span className="font-medium text-foreground">{doc.name}</span>
                      <p className="text-[11px] text-muted-foreground">{doc.note}</p>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          {/* Institutional Audit Callout */}
          <div className="audit-callout mt-8">
            <h4 className="text-sm font-semibold text-amber-900 dark:text-amber-200">
              The Primary Cause of CAP Application Rejections
            </h4>
            <p className="mt-1.5 text-xs text-amber-800 dark:text-amber-300 leading-relaxed">
              Collecting all documents is only the initial step. During physical or e-scrutiny at Facilitation Centers (FC),
              candidate name, parental names, date of birth, and category classifications must match identically across
              Aadhaar, Leaving Certificates, and marksheets. A one-character variation or missing endorsement can lead to
              disqualification from reserved seats or delayed seat allotment. Saarthi cross-verifies all extracted records
              instantly, catching discrepancies during document collection rather than during critical round allocation.
            </p>
          </div>
        </section>

        {/* Section 2: Verification Engine Architecture */}
        <section id="verification-workflow" className="scroll-mt-20">
          <SectionLabel>Verification Architecture</SectionLabel>
          <div className="max-w-3xl">
            <h2 className="text-2xl sm:text-3xl font-display font-bold tracking-tight text-foreground">
              From unorganized scans to a certified admission dossier
            </h2>
            <p className="mt-2 text-sm text-muted-foreground leading-relaxed">
              Saarthi replaces manual inspection with a deterministic processing pipeline specifically calibrated for
              Maharashtra State Board and MSBTE certificates.
            </p>
          </div>

          <div className="mt-8 grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {STEPS.map((s) => (
              <div
                key={s.title}
                className="bg-card border border-border rounded-xl p-5 shadow-sm flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between mb-4">
                    <span className="w-9 h-9 rounded-lg bg-primary/10 text-primary flex items-center justify-center shrink-0">
                      <s.Icon className="w-4 h-4" />
                    </span>
                    <span className="text-xs font-mono font-bold text-muted-foreground">{s.step}</span>
                  </div>
                  <h3 className="text-sm font-semibold text-foreground">{s.title}</h3>
                  <p className="mt-2 text-xs leading-relaxed text-muted-foreground">{s.body}</p>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Section 3: Governance & Review Hierarchy */}
        <section className="scroll-mt-20">
          <SectionLabel>Governance & Accountability</SectionLabel>
          <div className="max-w-3xl">
            <h2 className="text-2xl sm:text-3xl font-display font-bold tracking-tight text-foreground">
              Automated extraction governed by human accountability
            </h2>
            <p className="mt-2 text-sm text-muted-foreground leading-relaxed">
              Software parses documents and highlights conflicts; certified institutional personnel make all formal
              determinations. Every approval, rejection, and review note is tied to an authorized user and timestamped.
            </p>
          </div>

          <div className="mt-8 grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {ROLES.map((r) => (
              <div key={r.name} className="bg-card border border-border rounded-xl p-5 shadow-sm space-y-3">
                <div className="flex items-center gap-2.5">
                  <span className="w-8 h-8 rounded-lg bg-secondary text-secondary-foreground flex items-center justify-center shrink-0">
                    <r.Icon className="w-4 h-4" />
                  </span>
                  <div>
                    <h3 className="text-sm font-semibold text-foreground">{r.name}</h3>
                    <p className="text-[10px] uppercase font-semibold text-primary">{r.role}</p>
                  </div>
                </div>
                <p className="text-xs text-foreground font-medium">{r.summary}</p>
                <p className="text-xs text-muted-foreground leading-relaxed pt-1 border-t border-border">
                  {r.details}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* Section 4: Call to Action Banner */}
        <section className="bg-[#0F1E36] text-white rounded-2xl border border-slate-800 p-8 sm:p-12 text-center max-w-4xl mx-auto shadow-xl">
          <h2 className="text-2xl sm:text-3xl font-display font-bold text-white tracking-tight">
            Prepare your admission paperwork before registration opens
          </h2>
          <p className="mt-3 text-sm text-slate-300 max-w-xl mx-auto leading-relaxed">
            Create an account, upload your primary documents, and verify all personal records across every statutory
            certificate with dedicated mentor oversight.
          </p>
          <div className="mt-8 flex flex-wrap justify-center items-center gap-3">
            <Link href="/signup">
              <Button size="lg" className="bg-emerald-600 hover:bg-emerald-700 text-white font-medium px-6">
                Start Document Checklist
              </Button>
            </Link>
            <Link href="/login">
              <Button
                size="lg"
                variant="outline"
                className="border-slate-700 bg-white/5 hover:bg-white/10 text-white font-medium px-6"
              >
                Log in to Existing Account
              </Button>
            </Link>
          </div>
          <p className="mt-4 text-xs text-slate-400">
            Compliant with Maharashtra State Common Entrance Test Cell documentation standards.
          </p>
        </section>
      </main>

      {/* ── Institutional Footer ── */}
      <footer className="border-t border-border bg-slate-900 text-slate-300">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-12">
          <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-6 pb-8 border-b border-slate-800">
            <div>
              <div className="flex items-center gap-2.5">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src="/saarthi-icon.svg" alt="Saarthi Logo" className="w-6 h-6 rounded object-contain" />
                <span className="font-bold text-base text-white font-display">Saarthi</span>
              </div>
              <p className="mt-1 text-xs text-slate-400 max-w-md">
                Guided document onboarding and verification platform for Maharashtra engineering admissions (DTE CAP &
                DSE).
              </p>
            </div>
            <div className="flex flex-wrap gap-4 text-xs">
              <Link href="/login" className="text-slate-300 hover:text-white transition-colors">
                Candidate Login
              </Link>
              <Link href="/signup" className="text-slate-300 hover:text-white transition-colors">
                Registration
              </Link>
              <Link href="#pathway-comparison" className="text-slate-300 hover:text-white transition-colors">
                Pathway Guidelines
              </Link>
              <Link href="#verification-workflow" className="text-slate-300 hover:text-white transition-colors">
                Verification Architecture
              </Link>
            </div>
          </div>
          <div className="pt-6 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-slate-500">
            <p>&copy; {new Date().getFullYear()} Saarthi Admissions Portal. Built for candidates, mentors, and college administration.</p>
            <p>Designed for Maharashtra Technical Education Scrutiny</p>
          </div>
        </div>
      </footer>
    </div>
  )
}
