'use client'

import { useEffect } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { motion } from 'framer-motion'
import { useAuth } from '@/lib/auth'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { ArrowRight, CheckCircle2, UploadCloud, ScanSearch, Flag, FileCheck2 } from 'lucide-react'

const CHECKLIST = [
  { label: 'Aadhaar Card', status: 'verified' },
  { label: 'SSC Marksheet (10th)', status: 'verified' },
  { label: 'HSC Marksheet (12th)', status: 'verified' },
  { label: 'Leaving Certificate', status: 'verified' },
  { label: 'Domicile Certificate', status: 'flagged', note: 'NAME DIFFERS BY ONE LETTER' },
  { label: 'Income Certificate', status: 'waiting' },
  { label: 'MHT-CET Scorecard', status: 'waiting' },
]

const HSC_DOCS = [
  'SSC Marksheet (10th)',
  'HSC Marksheet (12th)',
  'Leaving Certificate of last college',
  'Domicile Certificate',
  'MHT-CET or JEE Main scorecard',
  'Aadhaar Card',
  'Income Certificate (for EWS / fee waiver)',
  'EWS Certificate (only if claiming EWS)',
]

const DIPLOMA_DOCS = [
  'SSC Marksheet (10th)',
  'Diploma marksheets, all 6 semesters',
  'Diploma Passing Certificate',
  'Leaving Certificate of last polytechnic',
  'Domicile Certificate',
  'Aadhaar Card',
  'Income Certificate (for EWS / fee waiver)',
  'EWS Certificate (only if claiming EWS)',
]

const STEPS = [
  {
    title: 'Upload each paper once',
    body: 'Photograph each paper with your phone. Saarthi reads it on the spot and tells you immediately if the photo is too blurry to use, so you retake it now instead of discovering it weeks later.',
    Icon: UploadCloud,
  },
  {
    title: 'Saarthi reads every field',
    body: 'Name, date of birth, marks, percentages, certificate numbers — extracted automatically from SSC, HSC, diploma, leaving, domicile, income, EWS, Aadhaar and CET scorecards. Nothing to retype.',
    Icon: ScanSearch,
  },
  {
    title: 'Mismatches get flagged, not hidden',
    body: 'Your name, birth date, and category must read the same on every paper. Anything that disagrees is flagged in plain words and sent to a mentor or admin for human review — never silently accepted.',
    Icon: Flag,
  },
  {
    title: 'Your application fills itself in',
    body: 'Verified details flow into your CAP-ready application profile automatically, filling only the blanks and never overwriting anything you typed yourself. Your Aadhaar number stays masked.',
    Icon: FileCheck2,
  },
]

const ROLES = [
  {
    name: 'Student',
    body: 'One checklist, one progress percentage, plain-language flags. You always know exactly which paper is missing and why a paper was questioned.',
  },
  {
    name: 'Mentor',
    body: 'Sees every assigned student\u2019s checklist live, picks up flagged documents for review, and clears doubts over chat and notifications the moment something changes.',
  },
  {
    name: 'Admin',
    body: 'Verifies or rejects documents with full extraction context, watches the whole intake\u2019s completion, and exports verified application data for CAP reporting.',
  },
  {
    name: 'System admin',
    body: 'Manages users, roles, audit trails, and announcements. Every verification decision is logged against a name, so nothing is anonymous.',
  },
]

function Reveal({ children, delay = 0, className = '' }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: '-60px' }}
      transition={{ duration: 0.5, delay }}
      className={className}
    >
      {children}
    </motion.div>
  )
}

function SectionLabel({ children }) {
  return <p className="text-[11px] font-medium tracking-wide text-slate-500 mb-2">— {children}</p>
}

function TimelineDot() {
  return (
    <span className="absolute -left-[5px] top-1.5 w-2.5 h-2.5 rounded-full bg-[#f4f1ea] border-2 border-emerald-700" />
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
      <div className="flex items-center justify-center min-h-screen bg-background">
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
    <div className="min-h-screen bg-[#f4f1ea] text-slate-900 dark:bg-[#f4f1ea] dark:text-slate-900 [color-scheme:light]">
      {/* ── Top bar ── */}
      <header className="bg-[#f4f1ea] dark:bg-[#f4f1ea]">
        <div className="max-w-5xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/saarthi-icon.svg" alt="Saarthi Logo" className="w-8 h-8 rounded-lg object-contain shadow-sm" />
            <div className="flex items-baseline gap-2">
              <span className="font-bold text-lg dark:text-slate-900">Saarthi</span>
              <span className="text-xs text-slate-500 dark:text-slate-500 hidden sm:inline">An Agentic Onboarding Platform</span>
            </div>
          </div>
          <div className="flex items-center gap-4">
            <Link href="#how-verification-works" className="text-xs text-slate-600 dark:text-slate-600 hover:text-slate-900 underline underline-offset-4">
              How verification works
            </Link>
            <Link href="/login">
              <Button variant="outline" size="sm" className="bg-[#1e3a8a] border-[#1e3a8a] text-white hover:bg-[#172f6e] hover:text-white">Log in</Button>
            </Link>
          </div>
        </div>
      </header>

      {/* ── Hero ── */}
      <section className="relative overflow-hidden bg-[#16294d] text-white">
        <div
          className="pointer-events-none absolute inset-0 opacity-[0.15]"
          style={{
            backgroundImage: 'radial-gradient(circle at 20% 20%, #3b82f6 0, transparent 40%), radial-gradient(circle at 85% 15%, #10b981 0, transparent 35%)',
          }}
        />
        <div className="relative max-w-5xl mx-auto px-4 py-14 md:py-20 grid gap-10 md:grid-cols-2 items-start">
          <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }}>
            <Badge className="mb-4 bg-white/10 text-emerald-300 border-white/15 hover:bg-white/10">
              DTE CAP · DSE · Maharashtra engineering admissions
            </Badge>
            <h1 className="text-3xl md:text-[2.75rem] font-bold leading-[1.15]">
              Seven papers. Two pathways. One list that checks itself.
            </h1>
            <p className="mt-4 text-sm leading-relaxed text-slate-300">
              DTE CAP admission asks for 7 to 9 documents that must all agree with each other — and one missing or
              mismatched paper can cost you a seat. Saarthi turns that scramble into a single guided checklist:
              upload each paper once, get every mismatch flagged in plain words, and finish with a verified application.
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link href="/signup">
                <Button className="bg-emerald-600 hover:bg-emerald-700 text-white shadow-lg shadow-emerald-900/40">
                  Start your checklist <ArrowRight className="w-4 h-4 ml-1" />
                </Button>
              </Link>
              <Link href="#how-verification-works">
                <Button variant="outline" className="bg-[#1e3a8a] border-[#1e3a8a] text-white hover:bg-[#172f6e] hover:text-white">
                  See how verification works
                </Button>
              </Link>
            </div>
            <p className="mt-3 text-[11px] text-slate-400">
              Free for students. Takes about five minutes to create an account and upload paper one.
            </p>
          </motion.div>

          {/* Checklist (no card surface — sits directly on the hero) */}
          <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, delay: 0.15 }}>
            <div className="py-1">
              <div className="flex items-center justify-between mb-2">
                <p className="text-sm font-semibold text-white">Admission checklist</p>
                <p className="text-[11px] text-slate-300">HSC pathway · {verifiedCount} of {CHECKLIST.length} verified</p>
              </div>
              <div className="h-1.5 rounded-full bg-white/15 overflow-hidden mb-3">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-emerald-500 to-emerald-400 transition-all"
                  style={{ width: `${(verifiedCount / CHECKLIST.length) * 100}%` }}
                />
              </div>
              <div className="space-y-2">
                {CHECKLIST.map((item) => (
                  <div key={item.label} className="flex items-center justify-between border-b border-white/10 pb-2 last:border-0 last:pb-0">
                    <div className="flex items-center gap-2">
                      {item.status === 'verified' && <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 flex-shrink-0" />}
                      <div>
                        <p className="text-xs font-medium text-white">{item.label}</p>
                        {item.note && <p className="text-[10px] text-amber-300 font-medium">{item.note}</p>}
                      </div>
                    </div>
                    {item.status === 'verified' && (
                      <Badge variant="success" className="text-[9px]">VERIFIED</Badge>
                    )}
                    {item.status === 'flagged' && (
                      <Badge variant="warning" className="text-[9px]">REVIEW</Badge>
                    )}
                    {item.status === 'waiting' && (
                      <Badge variant="secondary" className="text-[9px]">WAITING FOR UPLOAD</Badge>
                    )}
                  </div>
                ))}
              </div>
              <p className="mt-3 text-[10px] text-slate-300">
                Flagged papers go to a mentor for human review — never auto-rejected.
              </p>
            </div>
          </motion.div>
        </div>
      </section>

      {/* ── Paperwork problem (timeline rail) ── */}
      <div className="max-w-5xl mx-auto px-4">
        <div className="relative pl-6 border-l border-emerald-900/20">
          <section className="relative py-12">
            <TimelineDot />
            <Reveal>
              <SectionLabel>The paperwork problem</SectionLabel>
              <h2 className="text-2xl font-bold max-w-xl">Two doors into the same college, and neither tells you the full list</h2>
              <p className="mt-3 text-sm text-slate-600 max-w-2xl">
                After 12th you enter through the HSC door; after 10th plus polytechnic, through the Diploma (DSE) door.
                The lists look almost the same — until they don&apos;t. Here is what each pathway actually demands:
              </p>
            </Reveal>
            <div className="mt-6 grid md:grid-cols-2 gap-6">
              {[
                { title: 'HSC pathway', sub: 'After 12th, through CAP rounds', docs: HSC_DOCS },
                { title: 'Diploma pathway', sub: 'Direct second year, through DSE CAP', docs: DIPLOMA_DOCS },
              ].map((col, i) => (
                <Reveal key={col.title} delay={i * 0.1}>
                  <div className="bg-white rounded-xl p-5 shadow-sm border border-slate-200">
                    <p className="text-sm font-semibold">{col.title}</p>
                    <p className="text-[11px] text-slate-500 mb-3">{col.sub}</p>
                    <ul className="space-y-2">
                      {col.docs.map((d) => (
                        <li key={d} className="flex items-start gap-2 text-xs text-slate-700 border-b border-slate-200 pb-2 last:border-0 last:pb-0">
                          <span className="mt-1 w-2.5 h-2.5 rounded-[3px] border border-slate-400 flex-shrink-0" />
                          {d}
                        </li>
                      ))}
                    </ul>
                  </div>
                </Reveal>
              ))}
            </div>

            <Reveal className="mt-6">
              <div className="border-l-4 border-amber-600 bg-amber-50 p-5 rounded-r-lg shadow-sm">
                <p className="text-sm font-semibold">The part that actually rejects applications</p>
                <p className="mt-2 text-xs leading-relaxed text-slate-700">
                  Collecting the papers is only half the work. Your name, birth date, and category must read{' '}
                  <em>identically</em> on every one of them. When Aadhaar says one spelling, the HSC marksheet says
                  another, and the domicile certificate a third, the application stalls at verification — often days
                  before a CAP deadline. Saarthi cross-checks these fields across documents the moment each paper is
                  uploaded, so a one-letter difference surfaces in May, not in July.
                </p>
              </div>
            </Reveal>
          </section>

          {/* ── How it works ── */}
          <section id="how-verification-works" className="relative py-10 scroll-mt-16">
            <TimelineDot />
            <Reveal>
              <SectionLabel>How Saarthi works</SectionLabel>
              <h2 className="text-2xl font-bold">From a pile of papers to a verified application</h2>
            </Reveal>
            <div className="mt-6 grid sm:grid-cols-2 gap-4">
              {STEPS.map((s, i) => (
                <Reveal key={s.title} delay={i * 0.08}>
                  <div className="bg-white rounded-xl p-5 shadow-sm border border-slate-200 transition-all duration-200 hover:shadow-md hover:-translate-y-1 hover:border-slate-300">
                    <div className="flex items-center gap-3 mb-2">
                      <span className="w-9 h-9 rounded-xl bg-emerald-700 text-white flex items-center justify-center flex-shrink-0">
                        <s.Icon className="w-4 h-4" />
                      </span>
                      <p className="text-[11px] font-semibold text-emerald-700 uppercase tracking-wide">Step {i + 1}</p>
                    </div>
                    <p className="text-sm font-semibold">{s.title}</p>
                    <p className="mt-1 text-xs leading-relaxed text-slate-600">{s.body}</p>
                  </div>
                </Reveal>
              ))}
            </div>
          </section>

          {/* ── Who checks your work ── */}
          <section className="relative py-10">
            <TimelineDot />
            <Reveal>
              <SectionLabel>Who checks your work</SectionLabel>
              <h2 className="text-2xl font-bold">Software does the reading. People make the calls.</h2>
              <p className="mt-3 text-sm text-slate-600 max-w-2xl">
                Anything Saarthi cannot verify on its own is routed to a human with full context — the document, what
                was extracted, and exactly what disagrees. You are notified the moment anything changes on your checklist.
              </p>
            </Reveal>
            <Reveal delay={0.1}>
              <div className="mt-6 bg-white rounded-xl p-5 shadow-sm border border-slate-200">
                {ROLES.map((r) => (
                  <div key={r.name} className="grid sm:grid-cols-[140px_1fr] gap-2 py-4 border-b border-slate-200 last:border-0">
                    <p className="text-xs font-bold">{r.name}</p>
                    <p className="text-xs leading-relaxed text-slate-600">{r.body}</p>
                  </div>
                ))}
              </div>
            </Reveal>
          </section>
        </div>
      </div>

      {/* ── CTA banner ── */}
      <section className="relative overflow-hidden bg-emerald-700 text-white">
        <div
          className="pointer-events-none absolute inset-0 opacity-20"
          style={{ backgroundImage: 'radial-gradient(circle at 80% 20%, #ffffff 0, transparent 35%)' }}
        />
        <Reveal className="relative max-w-5xl mx-auto px-4 py-14">
          <h2 className="text-2xl md:text-3xl font-bold max-w-xl">Bring your SSC marksheet. We will handle the rest of the list.</h2>
          <p className="mt-3 text-sm text-emerald-100 max-w-xl">
            Create a student account, upload your first document, and watch seven open boxes turn into seven green
            stamps — with a mentor on call for every flag along the way.
          </p>
          <Link href="/signup">
            <Button className="mt-6 bg-white text-emerald-800 hover:bg-emerald-50 shadow-lg">
              Start your checklist <ArrowRight className="w-4 h-4 ml-1" />
            </Button>
          </Link>
          <p className="mt-3 text-[11px] text-emerald-200">Free for students. Takes about five minutes to create an account and upload paper one.</p>
        </Reveal>
      </section>

      {/* ── Footer ── */}
      <footer className="bg-[#16294d] text-slate-300">
        <div className="max-w-5xl mx-auto px-4 py-10">
          <p className="font-bold text-white">Saarthi</p>
          <p className="mt-2 text-[11px] leading-relaxed max-w-xl text-slate-400">
            A guided admission checklist for Maharashtra engineering admissions through DTE CAP and DSE:
            document collection, verification with human review, and verified application assembly.
          </p>
          <div className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-[11px]">
            <Link href="/login" className="underline underline-offset-4 hover:text-white">Log in to Saarthi</Link>
            <Link href="/signup" className="underline underline-offset-4 hover:text-white">Create an account</Link>
            <Link href="#how-verification-works" className="underline underline-offset-4 hover:text-white">How verification works</Link>
            <span className="text-slate-500">Built for students, mentors, and college admin staff.</span>
          </div>
        </div>
      </footer>
    </div>
  )
}
