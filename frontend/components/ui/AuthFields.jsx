'use client'

import { useState } from 'react'
import { AlertCircle, Check, Circle, Loader2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

const RULES = [
  ['8 to 16 characters', (p) => p.length >= 8 && p.length <= 16],
  ['One capital letter', (p) => /[A-Z]/.test(p)],
  ['One number', (p) => /[0-9]/.test(p)],
  ['One symbol, such as ! or @', (p) => /[^A-Za-z0-9]/.test(p)],
]

/** Returns what is wrong with a new password, or null. */
export function passwordProblem(password, confirm) {
  if (!RULES.every(([, test]) => test(password))) return 'Your password does not meet all the rules yet.'
  if (password !== confirm) return 'The two passwords are not the same.'
  return null
}

export function FormError({ children }) {
  if (!children) return null
  return (
    <p role="alert" className="flex items-start gap-2 rounded-lg border border-destructive/25 bg-destructive/5 p-3 text-destructive">
      <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" /> {children}
    </p>
  )
}

export function Field({ id, label, hint, aside, ...props }) {
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between gap-3"><label htmlFor={id} className="font-medium">{label}</label>{aside}</div>
      <Input id={id} name={id} required aria-describedby={hint ? `${id}-hint` : undefined} className="h-12 bg-card text-base" {...props} />
      {hint && <p id={`${id}-hint`} className="text-sm text-muted-foreground">{hint}</p>}
    </div>
  )
}

export function PasswordField({ id, label, aside, ...props }) {
  const [shown, setShown] = useState(false)
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between gap-3"><label htmlFor={id} className="font-medium">{label}</label>{aside}</div>
      <div className="relative">
        <Input id={id} name={id} required type={shown ? 'text' : 'password'} className="h-12 bg-card pr-20 text-base" {...props} />
        <button type="button" aria-pressed={shown} aria-label={`Show ${label.toLowerCase()}`} onClick={() => setShown(!shown)} className="absolute inset-y-0 right-0 rounded-lg px-4 font-medium text-primary hover:underline">
          {shown ? 'Hide' : 'Show'}
        </button>
      </div>
    </div>
  )
}

/** A new password, its rules, and the repeat field. */
export function NewPassword({ password, confirm, onPassword, onConfirm }) {
  return (
    <>
      <div className="space-y-2">
        <PasswordField id="password" label="Password" autoComplete="new-password" value={password} onChange={(e) => onPassword(e.target.value)} aria-describedby="password-rules" />
        <ul id="password-rules" className="grid gap-1 text-sm sm:grid-cols-2">
          {RULES.map(([name, test]) => {
            const ok = test(password)
            const Icon = ok ? Check : Circle
            return (
              <li key={name} className={ok ? 'flex items-center gap-2 text-success' : 'flex items-center gap-2 text-muted-foreground'}>
                <Icon className={ok ? 'h-4 w-4' : 'h-4 w-4 scale-50'} />{name}<span className="sr-only">{ok ? '(done)' : '(not yet)'}</span>
              </li>
            )
          })}
        </ul>
      </div>
      <PasswordField id="confirm" label="Repeat password" autoComplete="new-password" value={confirm} onChange={(e) => onConfirm(e.target.value)} />
    </>
  )
}

export function SubmitButton({ busy, children }) {
  return <Button type="submit" className="h-12 w-full text-base font-semibold" disabled={busy}>{busy && <Loader2 className="mr-2 h-5 w-5 animate-spin" />}{children}</Button>
}

export const textLink = 'font-medium text-primary underline-offset-4 hover:underline'
