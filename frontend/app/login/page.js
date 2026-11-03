'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { motion } from 'framer-motion'
import { useAuth } from '@/lib/auth'
import { useToast } from '@/components/ui/Toast'
import AuthLayout from '@/components/ui/AuthLayout'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { getDashboardByRole } from '@/lib/roles'
import { Eye, EyeOff, Mail, Lock, Loader2, ShieldCheck } from 'lucide-react'

export default function LoginPage() {
  const router = useRouter()
  const { emailLogin } = useAuth()
  const { addToast } = useToast()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')

    if (password.length < 8 || password.length > 16) {
      setError('Password must be between 8 and 16 characters')
      return
    }

    setLoading(true)
    try {
      const user = await emailLogin(email, password)
      addToast('Welcome back! Redirecting to your dashboard...', 'success')
      const targetDashboard = getDashboardByRole(user?.role || 'student')
      router.push(targetDashboard)
    } catch (err) {
      setError(err.message || 'Invalid credentials. Please verify your email and password.')
      addToast(err.message || 'Login failed', 'error')
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout
      title="Portal Sign In"
      subtitle="Access your Centralized Admission Process (CAP) checklist or institutional verification queue."
    >
      <div className="space-y-6">
        {/* Header */}
        <div className="space-y-1">
          <h1 className="text-2xl font-bold font-display tracking-tight text-foreground">
            Sign in to Saarthi
          </h1>
          <p className="text-xs text-muted-foreground">
            New candidate or mentor?{' '}
            <Link href="/signup" className="text-primary font-medium hover:underline">
              Register for an account
            </Link>
          </p>
        </div>

        {/* Error Alert */}
        {error && (
          <motion.div
            initial={{ opacity: 0, y: -4 }}
            animate={{ opacity: 1, y: 0 }}
            className="p-3 rounded-lg bg-destructive/10 border border-destructive/20"
          >
            <p className="text-xs font-medium text-destructive">{error}</p>
          </motion.div>
        )}

        {/* Login Form */}
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-foreground">Email Address</label>
            <div className="relative">
              <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
              <Input
                type="email"
                placeholder="candidate@university.edu"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="pl-9 h-10 text-sm"
                required
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label className="text-xs font-semibold text-foreground">Password</label>
              <Link href="/forgot-password" className="text-xs text-primary hover:underline">
                Forgot password?
              </Link>
            </div>
            <div className="relative">
              <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
              <Input
                type={showPassword ? 'text' : 'password'}
                placeholder="Enter your password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="pl-9 pr-9 h-10 text-sm"
                required
                minLength={8}
                maxLength={16}
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </div>

          <Button
            type="submit"
            className="w-full h-10 text-sm font-semibold bg-primary hover:bg-primary/90 text-primary-foreground"
            disabled={loading}
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : null}
            {loading ? 'Authenticating...' : 'Sign In'}
          </Button>
        </form>

        {/* Security & Access Notice */}
        <div className="p-3.5 rounded-lg bg-muted/40 border border-border space-y-1.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-foreground">
            <ShieldCheck className="w-4 h-4 text-primary shrink-0" />
            <span>Authorized Institutional Access</span>
          </div>
          <p className="text-[11px] text-muted-foreground leading-relaxed">
            This portal is restricted to authorized candidates, faculty mentors, department coordinators, and college
            administrators. All verification actions are logged for audit compliance.
          </p>
        </div>

        <p className="text-[11px] text-center text-muted-foreground">
          By signing in, you agree to statutory scrutiny procedures under the Maharashtra Centralized Admission Process.
        </p>
      </div>
    </AuthLayout>
  )
}
