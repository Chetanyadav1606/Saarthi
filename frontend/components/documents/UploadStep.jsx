'use client'

import React from 'react'
import { Card, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { motion } from 'framer-motion'
import { Sparkles, Zap, ArrowRight, Loader2 } from 'lucide-react'
import { REQUIRED_DOCS } from './constants'
import DocumentCard from './DocumentCard'

export default function UploadStep({
  getDocForType,
  getDocStatus,
  uploading,
  extracting,
  extractionResults,
  allDocsUploaded,
  uploadedCount,
  handleUpload,
  handleStartExtraction,
  handleView,
  handleDelete,
  setChangeTypeModal,
  onNextStep,
  allDocsExtracted,
}) {
  return (
    <div className="space-y-6">
      {/* Progress Bar */}
      <Card className="border-dashed border-2 border-indigo-200 dark:border-indigo-800/50 bg-gradient-to-br from-indigo-50/30 to-purple-50/30 dark:from-indigo-950/20 dark:to-purple-950/20">
        <CardContent className="p-5">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-indigo-500" />
              <span className="text-sm font-semibold text-foreground">Upload Progress</span>
            </div>
            <span className="text-sm font-bold text-indigo-600 dark:text-indigo-400">
              {uploadedCount} / {REQUIRED_DOCS.length}
            </span>
          </div>
          <div className="w-full h-3 rounded-full bg-indigo-100 dark:bg-indigo-900/30 overflow-hidden">
            <motion.div
              className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-purple-500"
              initial={{ width: 0 }}
              animate={{ width: `${(uploadedCount / REQUIRED_DOCS.length) * 100}%` }}
              transition={{ duration: 0.5, ease: 'easeOut' }}
            />
          </div>
          <p className="text-xs text-muted-foreground mt-2">
            {allDocsUploaded
              ? 'All documents uploaded! Click "Start Extraction" to begin OCR processing.'
              : `Upload all ${REQUIRED_DOCS.length} required documents to proceed.`}
          </p>
        </CardContent>
      </Card>

      {/* Document Cards Grid */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {REQUIRED_DOCS.map((docDef, idx) => {
          const uploadedDoc = getDocForType(docDef.key)
          const status = getDocStatus(docDef.key)

          return (
            <DocumentCard
              key={docDef.key}
              docDef={docDef}
              index={idx}
              uploadedDoc={uploadedDoc}
              status={status}
              isUploading={uploading === docDef.key}
              handleUpload={handleUpload}
              handleView={handleView}
              handleDelete={handleDelete}
              setChangeTypeModal={setChangeTypeModal}
            />
          )
        })}
      </div>

      {/* Start Extraction Button */}
      <div className="flex flex-col sm:flex-row items-center justify-between gap-4 p-5 rounded-2xl bg-card border border-border">
        <div className="flex items-center gap-3">
          <Zap className={`w-5 h-5 ${allDocsUploaded ? 'text-indigo-500' : 'text-muted-foreground'}`} />
          <div>
            <p className="text-sm font-semibold text-foreground">
              {allDocsExtracted ? 'Extraction Complete!' : allDocsUploaded ? 'Ready to Extract' : 'Upload All Documents First'}
            </p>
            <p className="text-xs text-muted-foreground">
              {allDocsExtracted
                ? 'All documents have been processed. Proceed to review.'
                : allDocsUploaded
                  ? 'Click to start AI-powered OCR extraction on all documents.'
                  : `${REQUIRED_DOCS.length - uploadedCount} document(s) still missing.`}
            </p>
          </div>
        </div>
        <div className="flex gap-2">
          {!allDocsExtracted && (
            <Button
              onClick={handleStartExtraction}
              disabled={!allDocsUploaded || extracting}
              className="bg-gradient-to-r from-indigo-500 to-purple-500 hover:from-indigo-600 hover:to-purple-600 text-white px-6 shadow-lg shadow-indigo-500/20"
            >
              {extracting ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : <Zap className="w-4 h-4 mr-2" />}
              {extracting ? 'Processing...' : 'Start Extraction'}
            </Button>
          )}
          {allDocsExtracted && (
            <Button onClick={onNextStep} className="bg-gradient-to-r from-emerald-500 to-teal-500 text-white px-6">
              <ArrowRight className="w-4 h-4 mr-2" />
              Review & Verify
            </Button>
          )}
        </div>
      </div>

      {/* Extraction Results */}
      {extractionResults && (
        <Card className="border-indigo-200 dark:border-indigo-800/50">
          <CardContent className="p-4">
            <div className="flex items-center gap-2 mb-3">
              <Sparkles className="w-4 h-4 text-indigo-500" />
              <span className="text-sm font-semibold">Extraction Results</span>
            </div>
            <div className="grid grid-cols-3 gap-3 text-center">
              <div className="p-2 rounded-lg bg-blue-50 dark:bg-blue-950/20">
                <p className="text-lg font-bold text-blue-600">{extractionResults.total_processed}</p>
                <p className="text-[10px] text-muted-foreground">Total</p>
              </div>
              <div className="p-2 rounded-lg bg-emerald-50 dark:bg-emerald-950/20">
                <p className="text-lg font-bold text-emerald-600">{extractionResults.successful}</p>
                <p className="text-[10px] text-muted-foreground">Successful</p>
              </div>
              <div className="p-2 rounded-lg bg-red-50 dark:bg-red-950/20">
                <p className="text-lg font-bold text-red-600">{extractionResults.failed}</p>
                <p className="text-[10px] text-muted-foreground">Failed</p>
              </div>
            </div>
            {extractionResults.results && extractionResults.results.some(r => r.ocr_engine) && (
              <div className="mt-3 flex items-center justify-between text-xs px-3 py-2 rounded-lg bg-muted/40 border border-border">
                <span className="text-muted-foreground">Extraction Engine:</span>
                <span className="font-semibold text-foreground">
                  {extractionResults.results.find(r => r.ocr_engine)?.ocr_engine}
                </span>
              </div>
            )}
            {/* Per-document errors */}
            {extractionResults.results && extractionResults.results.filter(r => r.error).length > 0 && (
              <div className="mt-3 space-y-1.5">
                <p className="text-xs font-medium text-red-600 dark:text-red-400">Errors:</p>
                {extractionResults.results.filter(r => r.error).map((r, i) => (
                  <div key={i} className="p-2 rounded bg-red-50 dark:bg-red-950/20 border border-red-200 dark:border-red-800/50">
                    <p className="text-xs font-medium text-red-700 dark:text-red-300">
                      {r.document_type_display || r.document_type || 'Document'}:
                    </p>
                    <p className="text-[11px] text-red-600 dark:text-red-400 mt-0.5">{r.error}</p>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  )
}
