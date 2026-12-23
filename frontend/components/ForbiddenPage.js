import Link from 'next/link'

export default function ForbiddenPage() {
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-3 bg-background p-6 text-center">
      <h1 className="text-2xl font-bold">This page is not for your account</h1>
      <p className="max-w-[45ch] text-muted-foreground">It belongs to a different role. If you think you should see it, ask your college admin.</p>
      <Link href="/" className="inline-flex min-h-[44px] items-center font-medium text-primary underline-offset-4 hover:underline">Go to your home page</Link>
    </main>
  )
}
