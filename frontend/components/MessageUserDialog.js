'use client'

import { useState } from 'react'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { Loader2 } from 'lucide-react'
import { useToast } from '@/components/ui/Toast'
import { messages as messagesApi } from '@/lib/api'

export default function MessageUserDialog({ open, onOpenChange, receiverId, receiverName }) {
  const { addToast } = useToast()
  const [content, setContent] = useState('')
  const [sending, setSending] = useState(false)

  async function handleSend() {
    if (!receiverId || !content.trim()) return
    setSending(true)
    try {
      await messagesApi.send(receiverId, content.trim())
      addToast({
        title: 'Message sent',
        message: `Your message was sent to ${receiverName || 'the user'}.`,
        type: 'success',
      })
      setContent('')
      onOpenChange(false)
    } catch (e) {
      addToast({ title: 'Failed to send message', message: e.message || 'Something went wrong', type: 'error' })
    } finally {
      setSending(false)
    }
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) setContent('')
        onOpenChange(o)
      }}
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Message {receiverName || 'User'}</DialogTitle>
        </DialogHeader>
        <div className="space-y-4 py-4">
          <label className="text-sm font-medium mb-1 block">Message</label>
          <Textarea
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="Type your message..."
            rows={4}
          />
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button onClick={handleSend} disabled={sending || !content.trim()}>
            {sending && <Loader2 className="w-4 h-4 mr-1 animate-spin" />}
            Send
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
