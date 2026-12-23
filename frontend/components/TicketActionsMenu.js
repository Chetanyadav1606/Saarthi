'use client'

import * as Menu from '@radix-ui/react-dropdown-menu'
import { MoreVertical } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

export default function TicketActionsMenu({ items, label = 'Ticket actions' }) {
  if (!items.length) return null
  return (
    <Menu.Root>
      <Menu.Trigger asChild>
        <Button size="icon-lg" variant="ghost" aria-label={label}><MoreVertical className="h-4 w-4" /></Button>
      </Menu.Trigger>
      <Menu.Portal>
        <Menu.Content align="end" sideOffset={4} className="z-50 min-w-[200px] rounded-xl border border-border bg-popover p-1.5 text-popover-foreground shadow-elevated">
          {items.map((item) => (
            <Menu.Item
              key={item.label}
              onSelect={item.onClick}
              className={cn(
                'flex min-h-[40px] cursor-pointer select-none items-center rounded-lg px-3 outline-none data-[highlighted]:bg-accent',
                item.danger && 'text-destructive data-[highlighted]:bg-destructive/10'
              )}
            >
              {item.label}
            </Menu.Item>
          ))}
        </Menu.Content>
      </Menu.Portal>
    </Menu.Root>
  )
}
