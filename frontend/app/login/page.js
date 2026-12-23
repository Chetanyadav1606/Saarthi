'use client'

import { useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import AuthLayout from '@/components/ui/AuthLayout'
import { Field, FormError, PasswordField, SubmitButton, textLink } from '@/components/ui/AuthFields'
import { useAuth } from '@/lib/auth'
import { getDashboardByRole } from '@/lib/roles'

export default function LoginPage() {
  const router = useRouter()
  const { emailLogin } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const user = await emailLogin(email.trim(), password)
      router.push(getDashboardByRole(user?.role || 'student'))
    } catch (err) {
      setError(err.message || 'You could not be signed in. Check your email and password.')
      setBusy(false)
    }
  }

  return (
    <AuthLayout title="Sign in" description={<>New here? <Link href="/signup" className={textLink}>Create an account</Link></>}>
      <form onSubmit={submit} className="space-y-5">
        <FormError>{error}</FormError>
        <Field id="email" label="Email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        <PasswordField id="password" label="Password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} aside={<Link href="/forgot-password" className={textLink}>Forgot password?</Link>} />
        <SubmitButton busy={busy}>Sign in</SubmitButton>
      </form>
    </AuthLayout>
  )
}
