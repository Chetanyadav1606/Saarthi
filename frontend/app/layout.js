import './globals.css'
import { Bricolage_Grotesque, Figtree } from 'next/font/google'
import { AuthProvider } from '@/lib/auth'
import { ThemeProvider } from '@/lib/theme'
import { ToastProvider } from '@/components/ui/Toast'
import { SocketProvider } from '@/lib/socket'
import { NotificationsProvider } from '@/lib/notifications'

const figtree = Figtree({ subsets: ['latin'], variable: '--font-figtree', display: 'swap' })
const bricolage = Bricolage_Grotesque({ subsets: ['latin'], variable: '--font-bricolage', display: 'swap' })

export const metadata = {
  title: 'Saarthi — An Agentic Onboarding Platform',
  description: 'Enterprise-grade AI-native admission ecosystem for engineering colleges. Smart application processing, document verification, and student onboarding.',
  keywords: 'engineering admission, AI admission, CET, JEE, college admission, student onboarding',
  icons: { icon: '/saarthi-icon.svg', apple: '/saarthi-icon.svg' },
  openGraph: {
    title: 'Saarthi — AI-Powered Institute Onboarding Platform',
    description: 'Enterprise AI-native admission ecosystem for engineering colleges.',
    type: 'website',
  },
  robots: { index: true, follow: true },
}

export const viewport = {
  width: 'device-width',
  initialScale: 1,
}

export default function RootLayout({ children }) {
  return (
    <html lang="en" className={`${figtree.variable} ${bricolage.variable}`} suppressHydrationWarning>
      <head>
        <meta charSet="utf-8" />
        <meta name="theme-color" content="#0E555E" />
        <meta name="apple-mobile-web-app-capable" content="yes" />
        <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent" />
      </head>
      <body className="antialiased bg-background text-foreground min-h-screen">
        <ThemeProvider>
          <ToastProvider>
            <AuthProvider>
              <SocketProvider>
                <NotificationsProvider>
                  {children}
                </NotificationsProvider>
              </SocketProvider>
            </AuthProvider>
          </ToastProvider>
        </ThemeProvider>
      </body>
    </html>
  )
}
