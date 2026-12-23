'use client'

import { useState } from 'react'
import Link from 'next/link'
import AuthLayout from '@/components/ui/AuthLayout'
import { Field, FormError, SubmitButton, textLink } from '@/components/ui/AuthFields'
import { useAuth } from '@/lib/auth'

export default function ForgotPasswordPage() {
  const { forgotPassword } = useAuth()
  const [email, setEmail] = useState('')
  const [busy, setBusy] = useState(false)
  const [sent, setSent] = useState(false)
  const [error, setError] = useState(null)

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await forgotPassword(email.trim())
      setSent(true)
    } catch (err) {
      setError(err.message || 'The link could not be sent. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  if (sent) {
    return (
      <AuthLayout title="Check your email">
        <div role="status" className="space-y-4">
          <p>If <strong className="break-all">{email}</strong> has an account, a link to set a new password is on its way.</p>
          <p className="text-muted-foreground">Nothing after a few minutes? Look in your spam folder, or <button type="button" className={textLink} onClick={() => setSent(false)}>try another email</button>.</p>
          <p><Link href="/login" className={textLink}>Back to sign in</Link></p>
        </div>
      </AuthLayout>
    )
  }
  return (
    <AuthLayout title="Forgot your password?" description="Enter your email and we will send you a link to set a new one.">
      <form onSubmit={submit} className="space-y-5">
        <FormError>{error}</FormError>
        <Field id="email" label="Email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        <SubmitButton busy={busy}>Send link</SubmitButton>
        <p><Link href="/login" className={textLink}>Back to sign in</Link></p>
      </form>
    </AuthLayout>
  )
}
