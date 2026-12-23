'use client'

import { useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import AuthLayout from '@/components/ui/AuthLayout'
import { Field, FormError, NewPassword, SubmitButton, passwordProblem, textLink } from '@/components/ui/AuthFields'
import { useAuth } from '@/lib/auth'
import { getDashboardByRole } from '@/lib/roles'
import { cn } from '@/lib/utils'

const ROLES = [
  { value: 'student', label: 'Student', hint: 'Applying for a seat' },
  { value: 'mentor', label: 'Mentor', hint: 'Guiding students' },
  { value: 'department_coordinator', label: 'Coordinator', hint: 'Screening for a department' },
]

export default function SignupPage() {
  const router = useRouter()
  const { register } = useAuth()
  const [role, setRole] = useState('student')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [agreed, setAgreed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const submit = async (e) => {
    e.preventDefault()
    const problem = passwordProblem(password, confirm) || (!agreed && 'Confirm that your details are correct.')
    if (problem) return setError(problem)
    setBusy(true)
    setError(null)
    try {
      const user = await register(email.trim(), password, name.trim(), role)
      router.push(getDashboardByRole(user?.role || role))
    } catch (err) {
      setError(err.message || 'Your account could not be created. Please try again.')
      setBusy(false)
    }
  }

  return (
    <AuthLayout title="Create your account" description={<>Already have one? <Link href="/login" className={textLink}>Sign in</Link></>}>
      <form onSubmit={submit} className="space-y-5">
        <fieldset>
          <legend className="mb-1.5 font-medium">I am a</legend>
          <div className="grid gap-2 sm:grid-cols-3">
            {ROLES.map((r) => (
              <label key={r.value} className={cn('cursor-pointer rounded-lg border p-3 focus-within:ring-2 focus-within:ring-ring', role === r.value ? 'border-primary bg-primary/10' : 'border-input bg-card hover:bg-accent')}>
                <input type="radio" name="role" value={r.value} className="sr-only" checked={role === r.value} onChange={() => setRole(r.value)} />
                <span className="block font-semibold">{r.label}</span>
                <span className="block text-sm text-muted-foreground">{r.hint}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <Field id="name" label="Full name" autoComplete="name" hint={role === 'student' ? 'As printed on your 10th marksheet' : undefined} value={name} onChange={(e) => setName(e.target.value)} />
        <Field id="email" label="Email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        <NewPassword password={password} confirm={confirm} onPassword={setPassword} onConfirm={setConfirm} />
        <label className="flex cursor-pointer items-start gap-3">
          <input type="checkbox" className="mt-1 h-4 w-4 shrink-0 accent-primary" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} />
          <span>My details are correct, and the college may check them against my documents.</span>
        </label>
        <FormError>{error}</FormError>
        <SubmitButton busy={busy}>Create account</SubmitButton>
      </form>
    </AuthLayout>
  )
}
