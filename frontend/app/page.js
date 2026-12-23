'use client'

import { useEffect } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { FileText } from 'lucide-react'
import { DOCUMENTS } from '@/components/application/fields'
import { Brand } from '@/components/ui/AuthLayout'
import { useAuth } from '@/lib/auth'
import { getDashboardByRole } from '@/lib/roles'

const STEPS = [
  ['Upload', 'Add five documents from your phone or computer. Saarthi reads them for you.'],
  ['Check', 'Your form is filled in from what was read. Correct anything that is wrong.'],
  ['Get reviewed', 'A mentor looks first and an admin verifies. If something needs fixing, you are told what and why.'],
  ['Join', 'Once you are approved, pay your fees online and work through your joining tasks.'],
]

const PEOPLE = [
  ['Students', 'One place for documents, form, fees and questions.'],
  ['Mentors', 'See your own students, check their documents and write to them.'],
  ['Coordinators', 'Screen applications for your department and plan interviews.'],
  ['Admins', 'Verify documents, approve applications and answer tickets.'],
]

const primary = 'inline-flex min-h-[48px] items-center justify-center rounded-lg px-6 font-semibold transition-opacity hover:opacity-90'

export default function Home() {
  const router = useRouter()
  const { user, loading } = useAuth()

  useEffect(() => {
    if (!loading && user) router.replace(getDashboardByRole(user.role))
  }, [user, loading, router])

  if (loading || user) return <div role="status" aria-label="Loading" className="min-h-dvh bg-background" />

  return (
    <div className="min-h-dvh bg-background">
      <div className="bg-sidebar text-sidebar-foreground">
        <header className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-4 sm:px-8">
          <Brand />
          <Link href="/login" className="inline-flex min-h-[44px] items-center rounded-lg px-4 font-semibold hover:bg-sidebar-accent">Sign in</Link>
        </header>
        <div className="mx-auto grid max-w-6xl items-center gap-12 px-5 pb-20 pt-12 sm:px-8 lg:grid-cols-[1.1fr_1fr] lg:pb-28 lg:pt-20">
          <div>
            <h1 className="max-w-[14ch] text-4xl font-bold leading-[1.05] tracking-tight sm:text-6xl">Get into engineering college without the paperwork maze.</h1>
            <p className="mt-6 max-w-[50ch] text-lg text-sidebar-muted">Upload your documents once. Saarthi fills in your form, shows what is missing and tells you what to do next.</p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link href="/signup" className={`${primary} bg-highlight text-highlight-foreground`}>Start your application</Link>
              <Link href="#how" className={`${primary} border border-sidebar-muted/40`}>See how it works</Link>
            </div>
          </div>
          <section aria-labelledby="need" className="rounded-xl bg-card p-6 text-card-foreground sm:p-8">
            <h2 id="need" className="text-xl font-bold">Keep these five ready</h2>
            <ul className="mt-4 divide-y divide-border">
              {DOCUMENTS.map((d) => (
                <li key={d.key} className="flex items-center gap-3 py-3"><FileText className="h-5 w-5 shrink-0 text-primary" /><span className="font-medium">{d.label}</span></li>
              ))}
            </ul>
            <p className="mt-4 text-muted-foreground">A clear photo or a PDF works.</p>
          </section>
        </div>
      </div>

      <main className="mx-auto max-w-6xl px-5 sm:px-8">
        <section id="how" className="scroll-mt-8 py-16 lg:py-24">
          <h2 className="text-3xl font-bold tracking-tight">How it works</h2>
          <ol className="mt-10 grid gap-x-10 gap-y-8 sm:grid-cols-2 lg:grid-cols-4">
            {STEPS.map(([name, text], i) => (
              <li key={name} className="border-t-2 border-primary pt-4">
                <h3 className="text-xl font-semibold"><span className="mr-2 text-primary">{i + 1}</span>{name}</h3>
                <p className="mt-2 text-muted-foreground">{text}</p>
              </li>
            ))}
          </ol>
        </section>
        <section className="grid gap-8 border-t border-border py-16 lg:grid-cols-[1fr_2fr] lg:py-24">
          <div>
            <h2 className="text-3xl font-bold tracking-tight">People make the decisions</h2>
            <p className="mt-3 max-w-[45ch] text-muted-foreground">Saarthi reads documents and points out differences. Your college checks them and decides.</p>
          </div>
          <dl className="grid gap-x-10 gap-y-6 sm:grid-cols-2">
            {PEOPLE.map(([who, what]) => <div key={who}><dt className="text-lg font-semibold">{who}</dt><dd className="mt-1 text-muted-foreground">{what}</dd></div>)}
          </dl>
        </section>
      </main>

      <footer className="border-t border-border">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-8 text-muted-foreground sm:px-8">
          <p>&copy; {new Date().getFullYear()} Saarthi</p>
          <nav aria-label="Footer" className="flex gap-6">
            <Link href="/signup" className="inline-flex min-h-[44px] items-center hover:text-foreground">Create an account</Link>
            <Link href="/login" className="inline-flex min-h-[44px] items-center hover:text-foreground">Sign in</Link>
          </nav>
        </div>
      </footer>
    </div>
  )
}
