'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { motion } from 'framer-motion'
import { useAuth } from '@/lib/auth'
import { useToast } from '@/components/ui/Toast'
import AuthLayout from '@/components/ui/AuthLayout'
import RoleSelector from '@/components/ui/RoleSelector'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Mail, Lock, User, Eye, EyeOff, Loader2, Check, ChevronLeft } from 'lucide-react'

function PasswordStrength({ password }) {
  const checks = [
    { label: '8-16 characters', pass: password.length >= 8 && password.length <= 16 },
    { label: 'One uppercase letter', pass: /[A-Z]/.test(password) },
    { label: 'One number', pass: /[0-9]/.test(password) },
    { label: 'One special symbol', pass: /[^A-Za-z0-9]/.test(password) },
  ]
  const score = checks.filter((c) => c.pass).length

  return (
    <div className="space-y-1.5 pt-1">
      <div className="flex gap-1">
        {[1, 2, 3, 4].map((i) => (
          <div
            key={i}
            className={`h-1 flex-1 rounded-full transition-colors duration-200 ${
              i <= score
                ? score <= 1
                  ? 'bg-destructive'
                  : score <= 2
                  ? 'bg-amber-500'
                  : score <= 3
                  ? 'bg-blue-500'
                  : 'bg-emerald-500'
                : 'bg-muted'
            }`}
          />
        ))}
      </div>
      <div className="grid grid-cols-2 gap-1">
        {checks.map((check) => (
          <div key={check.label} className="flex items-center gap-1.5">
            <div
              className={`w-1.5 h-1.5 rounded-full ${
                check.pass ? 'bg-emerald-500' : 'bg-muted-foreground/30'
              }`}
            />
            <span
              className={`text-[10px] ${
                check.pass ? 'text-foreground font-medium' : 'text-muted-foreground'
              }`}
            >
              {check.label}
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}

export default function SignupPage() {
  const router = useRouter()
  const { register } = useAuth()
  const { addToast } = useToast()
  const [step, setStep] = useState('role')
  const [role, setRole] = useState('student')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [agreed, setAgreed] = useState(false)

  const handleRoleSelect = (r) => {
    setRole(r)
    setStep('details')
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')

    if (password.length < 8 || password.length > 16) {
      setError('Password must be between 8 and 16 characters')
      return
    }
    if (!/[A-Z]/.test(password)) {
      setError('Password must contain at least one uppercase letter')
      return
    }
    if (!/[0-9]/.test(password)) {
      setError('Password must contain at least one number')
      return
    }
    if (!/[^A-Za-z0-9]/.test(password)) {
      setError('Password must contain at least one special character')
      return
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match')
      return
    }
    if (!agreed) {
      setError('Please acknowledge the statutory verification terms')
      return
    }

    setLoading(true)
    try {
      await register(email, password, name, role)
      addToast('Registration successful! Please sign in with your credentials.', 'success')
      router.push('/login')
    } catch (err) {
      setError(err.message || 'Registration failed. Please verify the entered information.')
      addToast(err.message || 'Registration failed', 'error')
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout
      title="Create Your Account"
      subtitle="Register as an applicant or faculty mentor to begin your document onboarding and verification."
    >
      <div className="space-y-6">
        {/* Header */}
        <div className="space-y-1">
          <h1 className="text-2xl font-bold font-display tracking-tight text-foreground">
            {step === 'role' ? 'Select Institutional Role' : 'Candidate Details'}
          </h1>
          <p className="text-xs text-muted-foreground">
            Already registered?{' '}
            <Link href="/login" className="text-primary font-medium hover:underline">
              Sign in to portal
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

        {/* Step Indicator */}
        <div className="flex items-center gap-2 pb-1 border-b border-border">
          <div className="flex items-center gap-2 flex-1">
            <div
              className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-semibold ${
                step === 'role'
                  ? 'bg-primary text-primary-foreground'
                  : 'bg-emerald-600 text-white'
              }`}
            >
              {step === 'details' ? <Check className="w-3.5 h-3.5" /> : '1'}
            </div>
            <span
              className={`text-xs ${
                step === 'role' ? 'font-semibold text-foreground' : 'text-muted-foreground'
              }`}
            >
              Role Selection
            </span>
          </div>

          <div className="w-8 h-px bg-border" />

          <div className="flex items-center gap-2 flex-1 justify-end">
            <div
              className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-semibold ${
                step === 'details'
                  ? 'bg-primary text-primary-foreground'
                  : 'bg-muted text-muted-foreground'
              }`}
            >
              2
            </div>
            <span
              className={`text-xs ${
                step === 'details' ? 'font-semibold text-foreground' : 'text-muted-foreground'
              }`}
            >
              Account Information
            </span>
          </div>
        </div>

        {/* Step 1: Role Selection */}
        {step === 'role' && (
          <div className="space-y-4">
            <RoleSelector selected={role} onChange={handleRoleSelect} />
            <Button
              type="button"
              onClick={() => setStep('details')}
              className="w-full h-10 text-sm font-semibold bg-primary hover:bg-primary/90 text-primary-foreground"
            >
              Continue with Selected Role
            </Button>
          </div>
        )}

        {/* Step 2: Account Details */}
        {step === 'details' && (
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-foreground">Full Legal Name</label>
              <div className="relative">
                <User className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
                <Input
                  type="text"
                  placeholder="As per SSC marksheet (e.g., Chavan Rahul Ramesh)"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="pl-9 h-10 text-sm"
                  required
                />
              </div>
              <p className="text-[10px] text-muted-foreground">
                Enter name matching your official 10th standard certificate.
              </p>
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-foreground">Email Address</label>
              <div className="relative">
                <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
                <Input
                  type="email"
                  placeholder="name@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="pl-9 h-10 text-sm"
                  required
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-foreground">Password</label>
              <div className="relative">
                <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
                <Input
                  type={showPassword ? 'text' : 'password'}
                  placeholder="8-16 characters, uppercase, number, symbol"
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
              {password && <PasswordStrength password={password} />}
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-foreground">Confirm Password</label>
              <div className="relative">
                <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
                <Input
                  type="password"
                  placeholder="Re-enter password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="pl-9 h-10 text-sm"
                  required
                  maxLength={16}
                />
              </div>
            </div>

            <div className="flex items-start gap-2 pt-1">
              <input
                type="checkbox"
                id="terms"
                checked={agreed}
                onChange={(e) => setAgreed(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-input text-primary focus:ring-primary"
              />
              <label htmlFor="terms" className="text-xs text-muted-foreground leading-tight">
                I declare that the information provided is accurate and subject to statutory verification under
                Maharashtra DTE admission regulations.
              </label>
            </div>

            <div className="flex gap-2.5 pt-2">
              <Button
                type="button"
                variant="outline"
                onClick={() => setStep('role')}
                className="h-10 px-3 text-xs font-semibold shrink-0"
              >
                <ChevronLeft className="w-4 h-4 mr-1" /> Back
              </Button>
              <Button
                type="submit"
                className="flex-1 h-10 text-sm font-semibold bg-primary hover:bg-primary/90 text-primary-foreground"
                disabled={loading}
              >
                {loading ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : null}
                {loading ? 'Creating Account...' : 'Complete Registration'}
              </Button>
            </div>
          </form>
        )}
      </div>
    </AuthLayout>
  )
}
