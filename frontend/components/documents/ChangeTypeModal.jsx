'use client'

import React from 'react'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from '@/components/ui/dialog'
import { DOC_TYPE_OPTIONS } from './constants'

export default function ChangeTypeModal({ changeTypeModal, onClose, onChangeType }) {
  return (
    <Dialog open={!!changeTypeModal} onOpenChange={onClose}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Change Document Type</DialogTitle>
          <DialogDescription>Select the correct document type for this file.</DialogDescription>
        </DialogHeader>
        <div className="space-y-2 mt-2">
          {DOC_TYPE_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              className="w-full text-left p-3 rounded-lg border border-border hover:bg-accent/50 hover:border-primary/30 transition-all text-sm font-medium"
              onClick={() => onChangeType(changeTypeModal, opt.value)}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </DialogContent>
    </Dialog>
  )
}
