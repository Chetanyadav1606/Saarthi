'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import * as Menu from '@radix-ui/react-dropdown-menu'
import { ChevronRight, LogOut, Menu as MenuIcon, Moon, Sun, UserRound } from 'lucide-react'
import { useAuth } from '@/lib/auth'
import { useTheme } from '@/lib/theme'
import { useSidebar } from '@/lib/sidebar-context'
import { activeItem } from '@/lib/nav'
import CommandPalette from '@/components/CommandPalette'
import NotificationDropdown from '@/components/NotificationDropdown'

const MENU_ITEM = 'flex min-h-[40px] w-full cursor-pointer items-center gap-3 rounded-md px-3 text-sm outline-none data-[highlighted]:bg-accent data-[highlighted]:text-accent-foreground'

function ProfileMenu() {
  const { user, logout } = useAuth()
  const { theme, toggleTheme } = useTheme()
  const name = user?.full_name || user?.email || 'Account'
  const initials = name.split(/\s+/).map((n) => n[0]).join('').toUpperCase().slice(0, 2)

  return (
    <Menu.Root>
      <Menu.Trigger
        aria-label="Account menu"
        className="flex h-10 w-10 items-center justify-center rounded-full bg-primary text-sm font-semibold text-primary-foreground"
      >
        {initials}
      </Menu.Trigger>
      <Menu.Portal>
        <Menu.Content align="end" sideOffset={8} className="z-50 w-64 rounded-xl border border-border bg-popover p-1.5 text-popover-foreground shadow-modal">
          <div className="border-b border-border px-3 pb-2.5 pt-1.5">
            <p className="truncate font-medium">{name}</p>
            <p className="truncate text-sm text-muted-foreground">{user?.email}</p>
          </div>
          <div className="pt-1.5">
            <Menu.Item asChild><Link href="/profile" className={MENU_ITEM}><UserRound className="h-4 w-4" /> Account</Link></Menu.Item>
            <Menu.Item onSelect={toggleTheme} className={MENU_ITEM}>
              {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
              {theme === 'dark' ? 'Light theme' : 'Dark theme'}
            </Menu.Item>
            <Menu.Item onSelect={logout} className={MENU_ITEM}><LogOut className="h-4 w-4" /> Sign out</Menu.Item>
          </div>
        </Menu.Content>
      </Menu.Portal>
    </Menu.Root>
  )
}

export default function TopNavbar() {
  const pathname = usePathname()
  const { user } = useAuth()
  const { openMobile } = useSidebar()
  const section = activeItem(user?.role, pathname)
  const isDetail = section && pathname !== section.href

  return (
    <header className="z-30 flex h-16 shrink-0 items-center gap-2 border-b border-border bg-card px-4 lg:px-8">
      <button
        type="button"
        onClick={openMobile}
        aria-label="Open menu"
        className="-ml-2 flex h-11 w-11 items-center justify-center rounded-lg hover:bg-accent md:hidden"
      >
        <MenuIcon className="h-5 w-5" />
      </button>

      <nav aria-label="Breadcrumb" className="flex min-w-0 flex-1 items-center gap-1.5 text-[15px]">
        {isDetail ? (
          <>
            <Link href={section.href} className="truncate text-muted-foreground hover:text-foreground">{section.label}</Link>
            <ChevronRight className="h-4 w-4 shrink-0 text-muted-foreground" />
            <span aria-current="page" className="font-medium">Details</span>
          </>
        ) : (
          <span aria-current="page" className="truncate font-medium">{section?.label}</span>
        )}
      </nav>

      <CommandPalette role={user?.role} />
      <NotificationDropdown />
      <ProfileMenu />
    </header>
  )
}
