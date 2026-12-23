import Link from 'next/link'

export function Brand({ className = '' }) {
  return (
    <Link href="/" className={`inline-flex min-h-[44px] items-center gap-3 ${className}`}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src="/saarthi-icon.svg" alt="" className="h-9 w-9 rounded-lg" />
      <span className="font-display text-xl font-bold">Saarthi</span>
    </Link>
  )
}

const STEPS = [
  ['Upload your documents', 'Saarthi reads them and fills in your form.'],
  ['Check your details', 'Fix anything that was read wrongly.'],
  ['Get approved and pay', 'Your college reviews everything, then confirms your seat.'],
]

/** Shared frame for sign in, sign up and password pages. */
export default function AuthLayout({ title, description, children }) {
  return (
    <div className="flex min-h-dvh bg-background">
      <aside className="hidden w-[42%] max-w-xl flex-col justify-between bg-sidebar p-12 text-sidebar-foreground lg:flex">
        <Brand />
        <div>
          <p className="max-w-[16ch] font-display text-4xl font-bold leading-tight">Your engineering admission, step by step.</p>
          <ol className="mt-10 space-y-6">
            {STEPS.map(([name, text], i) => (
              <li key={name} className="flex gap-4">
                <span aria-hidden="true" className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-highlight font-semibold text-highlight-foreground">{i + 1}</span>
                <span><span className="block font-semibold">{name}</span><span className="block text-sidebar-muted">{text}</span></span>
              </li>
            ))}
          </ol>
        </div>
        <p className="text-sm text-sidebar-muted">For students, mentors and college staff</p>
      </aside>
      <main className="flex flex-1 flex-col justify-center px-5 py-10 sm:px-8">
        <div className="mx-auto w-full max-w-md">
          <Brand className="mb-8 lg:hidden" />
          <h1 className="text-3xl font-bold tracking-tight">{title}</h1>
          {description && <p className="mt-2 text-muted-foreground">{description}</p>}
          <div className="mt-8">{children}</div>
        </div>
      </main>
    </div>
  )
}
