'use client'

import { useState } from 'react'
import { Loader2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Textarea } from '@/components/ui/textarea'
import { useToast } from '@/components/ui/Toast'
import { messages as messagesApi } from '@/lib/api'

/** Writes to one person, or, with `everyone`, to all of a mentor's students. */
export default function MessageUserDialog({ open, onOpenChange, receiverId, receiverName, everyone }) {
  const { addToast } = useToast()
  const [content, setContent] = useState('')
  const [sending, setSending] = useState(false)
  const name = everyone ? 'all your students' : receiverName || 'this person'

  const send = async (e) => {
    e.preventDefault()
    if (!content.trim()) return
    setSending(true)
    try {
      if (everyone) await messagesApi.sendBatch(content.trim())
      else await messagesApi.send(receiverId, content.trim())
      addToast(`Message sent to ${name}.`, 'success')
      setContent('')
      onOpenChange(false)
    } catch (err) {
      addToast(`Your message was not sent. ${err.message || ''}`, 'error')
    } finally {
      setSending(false)
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Message {name}</DialogTitle>
          <DialogDescription>{everyone ? 'Each student gets this as a private message.' : 'Replies arrive in Messages.'}</DialogDescription>
        </DialogHeader>
        <form onSubmit={send} className="space-y-4">
          <Textarea aria-label="Message" rows={5} className="text-base sm:text-sm" value={content} onChange={(e) => setContent(e.target.value)} />
          <DialogFooter>
            <Button type="button" variant="outline" className="h-10" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button type="submit" className="h-10" disabled={sending || !content.trim()}>{sending && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}Send</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
