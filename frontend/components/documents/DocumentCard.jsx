'use client'

import React from 'react'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { motion } from 'framer-motion'
import {
  Sparkles, Loader2, Upload, Eye, Trash2, RefreshCw, RotateCcw,
  ShieldCheck, AlertTriangle, CheckCircle2
} from 'lucide-react'
import { STATUS_CONFIG } from './constants'

export default function DocumentCard({
  docDef,
  index = 0,
  uploadedDoc,
  status = 'waiting_for_upload',
  isUploading = false,
  handleUpload,
  handleView,
  handleDelete,
  setChangeTypeModal,
}) {
  const statusCfg = STATUS_CONFIG[status] || STATUS_CONFIG.waiting_for_upload
  const StatusIcon = statusCfg.icon
  const DocIcon = docDef.icon

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.05 }}
    >
      <Card className={`relative overflow-hidden transition-all duration-300 hover:shadow-lg hover:shadow-indigo-500/5 group ${
        uploadedDoc ? 'border-emerald-200 dark:border-emerald-800/50' : 'border-border hover:border-indigo-300 dark:hover:border-indigo-700'
      }`}>
        {/* Gradient accent at top */}
        <div className={`h-1 ${uploadedDoc
          ? status === 'extraction_completed' ? 'bg-gradient-to-r from-emerald-400 to-teal-400' : 'bg-gradient-to-r from-blue-400 to-cyan-400'
          : 'bg-gradient-to-r from-slate-200 to-slate-300 dark:from-slate-700 dark:to-slate-800'
        }`} />

        <CardContent className="p-5 space-y-4">
          {/* Header */}
          <div className="flex items-start justify-between">
            <div className="flex items-center gap-3">
              <div className={`h-10 w-10 rounded-xl flex items-center justify-center ${
                uploadedDoc
                  ? 'bg-gradient-to-br from-emerald-100 to-teal-100 dark:from-emerald-900/30 dark:to-teal-900/30'
                  : 'bg-gradient-to-br from-slate-100 to-slate-200 dark:from-slate-800 dark:to-slate-900'
              }`}>
                <DocIcon className={`w-5 h-5 ${uploadedDoc ? 'text-emerald-600 dark:text-emerald-400' : 'text-muted-foreground'}`} />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-foreground">{docDef.label}</h3>
                <p className="text-[10px] text-muted-foreground mt-0.5">{docDef.description}</p>
              </div>
            </div>
            {docDef.mandatory && (
              <Badge className="text-[9px] bg-red-100 text-red-700 dark:bg-red-500/10 dark:text-red-400 border-0 font-bold tracking-wider">
                MANDATORY
              </Badge>
            )}
          </div>

          {/* Status & Pre-flight Gate Badges */}
          <div className="flex flex-wrap items-center gap-1.5">
            <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-medium ${statusCfg.color}`}>
              <StatusIcon className={`w-3 h-3 ${statusCfg.pulse ? 'animate-spin' : ''}`} />
              {statusCfg.label}
            </span>

            {/* Quality Score Badge */}
            {uploadedDoc?.image_quality_score != null && (
              <span
                className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-medium ${
                  uploadedDoc.image_quality_score >= 0.8
                    ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800'
                    : uploadedDoc.image_quality_score >= 0.5
                    ? 'bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300 border border-amber-200 dark:border-amber-800'
                    : 'bg-red-50 text-red-700 dark:bg-red-950/40 dark:text-red-300 border border-red-200 dark:border-red-800'
                }`}
                title={`Quality Score: ${Math.round(uploadedDoc.image_quality_score * 100)}%`}
              >
                <ShieldCheck className="w-2.5 h-2.5" />
                Quality: {Math.round(uploadedDoc.image_quality_score * 100)}%
              </span>
            )}

            {/* Document Type Confidence Badge */}
            {uploadedDoc?.classification_confidence != null && (
              <span
                className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-medium ${
                  uploadedDoc.classification_confidence >= 0.85
                    ? 'bg-blue-50 text-blue-700 dark:bg-blue-950/40 dark:text-blue-300 border border-blue-200 dark:border-blue-800'
                    : uploadedDoc.classification_confidence >= 0.60
                    ? 'bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300 border border-amber-200 dark:border-amber-800'
                    : 'bg-rose-50 text-rose-700 dark:bg-rose-950/40 dark:text-rose-300 border border-rose-200 dark:border-rose-800'
                }`}
                title={`Type Match Confidence: ${Math.round(uploadedDoc.classification_confidence * 100)}%`}
              >
                Match: {Math.round(uploadedDoc.classification_confidence * 100)}%
              </span>
            )}

            {/* Duplicate Flag */}
            {uploadedDoc?.duplicate_of && (
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-medium bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300 border border-red-300">
                <AlertTriangle className="w-2.5 h-2.5" />
                Duplicate Match
              </span>
            )}
          </div>

          {/* Quality Issues Warning */}
          {uploadedDoc?.quality_issues && uploadedDoc.quality_issues.length > 0 && (
            <div className="flex items-center gap-1 text-[10px] text-amber-600 dark:text-amber-400 bg-amber-50 dark:bg-amber-950/30 p-1.5 rounded-md border border-amber-200 dark:border-amber-800">
              <AlertTriangle className="w-3 h-3 flex-shrink-0" />
              <span>Noted: {uploadedDoc.quality_issues.join(', ').replace(/_/g, ' ').toLowerCase()}</span>
            </div>
          )}

          {/* Failure reason */}
          {uploadedDoc && (uploadedDoc.rejection_reason || uploadedDoc.verification_errors || (status === 'failed' && uploadedDoc.error)) && (
            <div className="p-2 rounded bg-red-50 dark:bg-red-950/20 border border-red-200 dark:border-red-800/50">
              <p className="text-[10px] font-medium text-red-600 dark:text-red-400">
                {uploadedDoc.rejection_reason || (uploadedDoc.verification_errors && uploadedDoc.verification_errors.reason) || uploadedDoc.error}
              </p>
              {uploadedDoc.verification_errors?.errors && Object.keys(uploadedDoc.verification_errors.errors).length > 0 && (
                <ul className="mt-1 list-disc list-inside text-[9px] text-red-500">
                  {Object.entries(uploadedDoc.verification_errors.errors).map(([k, v]) => (
                    <li key={k}>{k}: {typeof v === 'string' ? v : JSON.stringify(v)}</li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {/* Extracted Fields Preview */}
          <div className="space-y-1">
            <p className="text-[10px] font-medium text-muted-foreground uppercase tracking-wider">Extracted Fields</p>
            <div className="flex flex-wrap gap-1">
              {docDef.extractedFields.map((f) => (
                <span key={f} className="text-[10px] px-2 py-0.5 rounded-md bg-accent/50 text-muted-foreground">
                  {f}
                </span>
              ))}
            </div>
          </div>

          {/* Extracted Data (after OCR) */}
          {uploadedDoc && uploadedDoc.extracted_fields && Object.keys(uploadedDoc.extracted_fields).length > 0 && (() => {
            const actualFields = uploadedDoc.extracted_fields.fields || uploadedDoc.extracted_fields
            return (
              <div className="p-3 rounded-lg bg-emerald-50/50 dark:bg-emerald-950/20 border border-emerald-200/50 dark:border-emerald-800/30 space-y-1.5">
                <div className="flex items-center justify-between">
                  <p className="text-[10px] font-bold text-emerald-700 dark:text-emerald-400 flex items-center gap-1">
                    <Sparkles className="w-3 h-3" /> OCR Successfully Parsed
                  </p>
                  {uploadedDoc.ocr_engine && (
                    <span className="text-[9px] font-medium px-1.5 py-0.5 rounded bg-emerald-100 dark:bg-emerald-950/60 text-emerald-800 dark:text-emerald-300 border border-emerald-300/60 dark:border-emerald-800">
                      {uploadedDoc.ocr_engine}
                    </span>
                  )}
                </div>
                {Object.entries(actualFields).map(([key, val]) => {
                  if (['schemaVersion', 'documentMatch', 'confidence'].includes(key)) return null
                  let displayVal = typeof val === 'object' && val?.value !== undefined ? val.value : val
                  if (displayVal == null || displayVal === '') return null
                  if (typeof displayVal === 'object' && !Array.isArray(displayVal)) {
                    displayVal = Object.values(displayVal).filter(Boolean).join(' ')
                  } else if (Array.isArray(displayVal)) {
                    displayVal = `${displayVal.length} items`
                  }
                  if (!displayVal) return null
                  return (
                    <div key={key} className="flex justify-between text-[11px]">
                      <span className="text-muted-foreground capitalize">{key.replace(/([A-Z])/g, ' $1').replace(/_/g, ' ')}</span>
                      <span className="text-foreground font-medium truncate ml-2 max-w-[60%] text-right">{String(displayVal)}</span>
                    </div>
                  )
                })}
              </div>
            )
          })()}

          {/* Action Buttons */}
          <div className="flex items-center gap-2 pt-1">
            {!uploadedDoc ? (
              <>
                <input
                  id={`upload-${docDef.key}`}
                  type="file"
                  className="hidden"
                  accept=".pdf,.jpg,.jpeg,.png,.webp,.tiff"
                  onChange={(e) => handleUpload(e, docDef.key)}
                  disabled={isUploading}
                />
                <Button
                  className="flex-1 bg-gradient-to-r from-indigo-500 to-purple-500 hover:from-indigo-600 hover:to-purple-600 text-white shadow-md shadow-indigo-500/20"
                  size="sm"
                  onClick={() => document.getElementById(`upload-${docDef.key}`).click()}
                  disabled={isUploading}
                >
                  {isUploading ? <Loader2 className="w-3.5 h-3.5 animate-spin mr-1.5" /> : <Upload className="w-3.5 h-3.5 mr-1.5" />}
                  {isUploading ? 'Uploading...' : 'Upload Document'}
                </Button>
              </>
            ) : (
              <>
                <Button variant="ghost" size="icon" className="h-8 w-8" onClick={() => handleView(uploadedDoc.id)} title="View">
                  <Eye className="w-3.5 h-3.5 text-slate-500" />
                </Button>
                {uploadedDoc.status !== 'verified' && (
                  <Button variant="ghost" size="icon" className="h-8 w-8" onClick={() => handleDelete(uploadedDoc.id)} title="Delete">
                    <Trash2 className="w-3.5 h-3.5 text-red-500" />
                  </Button>
                )}
                {uploadedDoc.classification_confidence != null && uploadedDoc.classification_confidence < 0.8 && (
                  <Button
                    variant="outline"
                    size="sm"
                    className="text-[10px]"
                    onClick={() => setChangeTypeModal(uploadedDoc.id)}
                  >
                    <RefreshCw className="w-3 h-3 mr-1" />
                    Change Type
                  </Button>
                )}
                {/* Re-upload */}
                {uploadedDoc.status !== 'verified' && (
                  <>
                    <input
                      id={`reupload-${docDef.key}`}
                      type="file"
                      className="hidden"
                      accept=".pdf,.jpg,.jpeg,.png,.webp,.tiff"
                      onChange={async (e) => {
                        await handleDelete(uploadedDoc.id)
                        handleUpload(e, docDef.key)
                      }}
                      disabled={isUploading}
                    />
                    <Button
                      variant="outline"
                      size="sm"
                      className="text-[10px]"
                      onClick={() => document.getElementById(`reupload-${docDef.key}`).click()}
                      disabled={isUploading}
                    >
                      <RotateCcw className="w-3 h-3 mr-1" />
                      Re-upload
                    </Button>
                  </>
                )}
              </>
            )}
          </div>
        </CardContent>
      </Card>
    </motion.div>
  )
}
