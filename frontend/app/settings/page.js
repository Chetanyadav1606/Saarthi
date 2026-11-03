'use client'

import Link from 'next/link'
import { useRouter } from 'next/navigation'
import AppShell from '@/components/AppShell'
import { withProtectedRoute } from '@/lib/protected-route'
import { useAuth } from '@/lib/auth'
import { useTheme } from '@/lib/theme'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Sun, Moon, LogOut, KeyRound } from 'lucide-react'
import { cn } from '@/lib/utils'

function SettingsPage() {
  const { user, logout } = useAuth()
  const { theme, setTheme } = useTheme()
  const router = useRouter()

  const handleSignOut = () => {
    logout()
    router.push('/login')
  }

  return (
    <AppShell>
      <div className="space-y-6 max-w-3xl">
        <div>
          <h1 className="text-2xl font-bold text-foreground">Settings</h1>
          <p className="text-sm text-muted-foreground">Manage your account preferences</p>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Appearance</CardTitle>
            <CardDescription>Choose how Saarthi looks on this device</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 gap-3">
              {[
                { id: 'light', label: 'Light', Icon: Sun },
                { id: 'dark', label: 'Dark', Icon: Moon },
              ].map(({ id, label, Icon }) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setTheme(id)}
                  className={cn(
                    'flex items-center gap-3 p-4 rounded-xl border text-left transition-all',
                    theme === id
                      ? 'border-primary/50 bg-primary/5 shadow-sm'
                      : 'border-border hover:border-muted-foreground/40'
                  )}
                >
                  <Icon className="w-5 h-5 text-muted-foreground" />
                  <span className="text-sm font-medium text-foreground">{label}</span>
                </button>
              ))}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Account</CardTitle>
            <CardDescription>Signed in as {user?.email || '—'}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <Link href="/profile">
              <Button variant="outline" className="w-full justify-start">Edit Profile</Button>
            </Link>
            <Link href="/forgot-password">
              <Button variant="outline" className="w-full justify-start gap-2">
                <KeyRound className="w-4 h-4" /> Change Password
              </Button>
            </Link>
            <p className="text-xs text-muted-foreground">
              Changing your password sends a secure reset link to your email.
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Session</CardTitle>
            <CardDescription>Sign out of this device</CardDescription>
          </CardHeader>
          <CardContent>
            <Button variant="destructive" onClick={handleSignOut} className="gap-2">
              <LogOut className="w-4 h-4" /> Sign Out
            </Button>
          </CardContent>
        </Card>
      </div>
    </AppShell>
  )
}

export default withProtectedRoute(SettingsPage)
