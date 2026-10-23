'use client'

import React from 'react'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { FileCheck, AlertCircle, ArrowLeft, Send, FileText } from 'lucide-react'
import { REQUIRED_DOCS } from './constants'

export default function ReviewStep({ docs, editedFields, handleFieldChange, onPrevStep, onNextStep }) {
  const extractedDocs = docs.filter(d =>
    d.extracted_fields && Object.keys(d.extracted_fields).length > 0 &&
    (d.status === 'extraction_completed' || d.status === 'verified')
  )

  return (
    <div className="space-y-6">
      <Card className="bg-gradient-to-br from-indigo-50/30 to-purple-50/30 dark:from-indigo-950/20 dark:to-purple-950/20 border-indigo-200/50 dark:border-indigo-800/50">
        <CardContent className="p-5">
          <div className="flex items-center gap-3">
            <FileCheck className="w-5 h-5 text-indigo-500" />
            <div>
              <h3 className="text-sm font-semibold text-foreground">Review Extracted Information</h3>
              <p className="text-xs text-muted-foreground mt-0.5">
                Verify and correct any OCR mistakes before final submission. Confidence scores are shown beside each field.
              </p>
            </div>
          </div>
        </CardContent>
      </Card>

      {extractedDocs.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center">
            <AlertCircle className="w-12 h-12 text-muted-foreground/30 mx-auto mb-3" />
            <p className="text-sm font-medium text-foreground">No extracted data found</p>
            <p className="text-xs text-muted-foreground mt-1">Go back and run extraction first.</p>
            <Button variant="outline" className="mt-4" onClick={onPrevStep}>
              <ArrowLeft className="w-4 h-4 mr-2" />
              Back to Upload
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {extractedDocs.map(doc => {
            const docDef = REQUIRED_DOCS.find(rd => rd.key === doc.document_type)
            const DocIcon = docDef?.icon || FileText
            const rawExtracted = doc.extracted_fields || {}
            const fields = rawExtracted.fields || rawExtracted
            const edits = editedFields[doc.id] || {}

            return (
              <Card key={doc.id} className="overflow-hidden">
                <div className="h-1 bg-gradient-to-r from-indigo-400 to-purple-400" />
                <CardHeader className="pb-3">
                  <div className="flex items-center gap-3">
                    <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-indigo-100 to-purple-100 dark:from-indigo-900/30 dark:to-purple-900/30 flex items-center justify-center">
                      <DocIcon className="w-4.5 h-4.5 text-indigo-600 dark:text-indigo-400" />
                    </div>
                    <div>
                      <CardTitle className="text-base">{docDef?.label || doc.document_type_display || doc.document_type}</CardTitle>
                      <CardDescription className="text-[10px]">{doc.original_filename}</CardDescription>
                    </div>
                    <div className="ml-auto flex items-center gap-2">
                      {doc.ocr_engine && (
                        <span className="text-[10px] font-medium px-2 py-0.5 rounded-md bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800">
                          {doc.ocr_engine}
                        </span>
                      )}
                      {doc.ocr_confidence != null && (
                        <Badge variant="info" className="text-[10px]">
                          OCR: {(doc.ocr_confidence * 100).toFixed(0)}%
                        </Badge>
                      )}
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3">
                  {Object.entries(fields).map(([key, val]) => {
                    const isStructured = typeof val === 'object' && val?.value !== undefined
                    const displayVal = isStructured ? val.value : val
                    const confidence = isStructured ? val.confidence : null
                    const editedVal = edits[key]

                    if (displayVal == null && editedVal == null) return null

                    return (
                      <div key={key} className="flex items-center gap-3">
                        <label className="text-xs font-medium text-muted-foreground capitalize w-36 flex-shrink-0">
                          {key.replace(/_/g, ' ')}
                        </label>
                        <div className="flex-1 relative">
                          <input
                            type="text"
                            value={editedVal !== undefined ? editedVal : (displayVal || '')}
                            onChange={(e) => handleFieldChange(doc.id, key, e.target.value)}
                            className="w-full px-3 py-2 text-sm rounded-lg border border-border bg-background focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-400 transition-all"
                          />
                        </div>
                        {confidence != null && confidence > 0 && (
                          <span className={`text-[10px] font-bold px-2 py-1 rounded-md flex-shrink-0 ${
                            confidence >= 0.9 ? 'text-emerald-700 bg-emerald-100 dark:bg-emerald-500/10 dark:text-emerald-400'
                            : confidence >= 0.7 ? 'text-amber-700 bg-amber-100 dark:bg-amber-500/10 dark:text-amber-400'
                            : 'text-red-700 bg-red-100 dark:bg-red-500/10 dark:text-red-400'
                          }`}>
                            {(confidence * 100).toFixed(0)}%
                          </span>
                        )}
                      </div>
                    )
                  })}
                </CardContent>
              </Card>
            )
          })}
        </div>
      )}

      {/* Navigation */}
      <div className="flex justify-between items-center p-4 rounded-2xl bg-card border border-border">
        <Button variant="outline" onClick={onPrevStep}>
          <ArrowLeft className="w-4 h-4 mr-2" />
          Back to Upload
        </Button>
        <Button
          onClick={onNextStep}
          disabled={extractedDocs.length === 0}
          className="bg-gradient-to-r from-indigo-500 to-purple-500 text-white px-6"
        >
          <Send className="w-4 h-4 mr-2" />
          Submit Draft
        </Button>
      </div>
    </div>
  )
}
