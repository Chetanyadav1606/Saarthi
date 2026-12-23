'use client'

import { Suspense, useState } from 'react'
import Link from 'next/link'
import { useRouter, useSearchParams } from 'next/navigation'
import AuthLayout from '@/components/ui/AuthLayout'
import { FormError, NewPassword, SubmitButton, passwordProblem, textLink } from '@/components/ui/AuthFields'
import { useToast } from '@/components/ui/Toast'
import { useAuth } from '@/lib/auth'

function ResetForm() {
  const router = useRouter()
  const token = useSearchParams().get('token')
  const { resetPassword } = useAuth()
  const { addToast } = useToast()
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  if (!token) {
    return (
      <AuthLayout title="This link does not work" description="It may be incomplete. Open the link from your email again, or ask for a new one.">
        <Link href="/forgot-password" className={textLink}>Send me a new link</Link>
      </AuthLayout>
    )
  }

  const submit = async (e) => {
    e.preventDefault()
    const problem = passwordProblem(password, confirm)
    if (problem) return setError(problem)
    setBusy(true)
    setError(null)
    try {
      await resetPassword(token, password)
      addToast('Password changed. Sign in with your new password.', 'success')
      router.push('/login')
    } catch (err) {
      setError(err.message || 'Your password was not changed. Please try again.')
      setBusy(false)
    }
  }

  return (
    <AuthLayout title="Set a new password">
      <form onSubmit={submit} className="space-y-5">
        <NewPassword password={password} confirm={confirm} onPassword={setPassword} onConfirm={setConfirm} />
        <FormError>{error}</FormError>
        <SubmitButton busy={busy}>Save password</SubmitButton>
        <p><Link href="/login" className={textLink}>Back to sign in</Link></p>
      </form>
    </AuthLayout>
  )
}

export default function ResetPasswordPage() {
  return <Suspense fallback={<AuthLayout title="Set a new password" />}><ResetForm /></Suspense>
}
