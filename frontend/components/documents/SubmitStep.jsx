'use client'

import React, { useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { motion } from 'framer-motion'
import {
  Send, Loader2, CheckCircle, Edit3, Download,
  AlertCircle, RefreshCw, ArrowLeft
} from 'lucide-react'

export default function SubmitStep({ profile, profileLoading, onPrevStep, onRegenerate }) {
  const [copied, setCopied] = useState(false)

  const handleCopy = () => {
    if (profile) {
      navigator.clipboard.writeText(JSON.stringify(profile.profile, null, 2))
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    }
  }

  const handleDownload = () => {
    if (profile) {
      const blob = new Blob([JSON.stringify(profile.profile, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = 'admission_profile.json'
      a.click()
      URL.revokeObjectURL(url)
    }
  }

  return (
    <div className="space-y-6">
      <Card className="bg-gradient-to-br from-emerald-50/30 to-teal-50/30 dark:from-emerald-950/20 dark:to-teal-950/20 border-emerald-200/50 dark:border-emerald-800/50">
        <CardContent className="p-5">
          <div className="flex items-center gap-3">
            <Send className="w-5 h-5 text-emerald-500" />
            <div>
              <h3 className="text-sm font-semibold text-foreground">Consolidated Admission Profile</h3>
              <p className="text-xs text-muted-foreground mt-0.5">
                Your extracted data has been compiled into a structured admission profile.
              </p>
            </div>
          </div>
        </CardContent>
      </Card>

      {profileLoading ? (
        <Card>
          <CardContent className="py-16 text-center">
            <Loader2 className="w-8 h-8 animate-spin text-indigo-500 mx-auto mb-3" />
            <p className="text-sm font-medium text-foreground">Generating profile...</p>
          </CardContent>
        </Card>
      ) : profile ? (
        <>
          {/* Completeness Indicator */}
          <Card>
            <CardContent className="p-5">
              <div className="flex items-center justify-between mb-3">
                <span className="text-sm font-semibold text-foreground">Profile Completeness</span>
                <span className={`text-sm font-bold ${profile.completeness >= 80 ? 'text-emerald-600' : profile.completeness >= 50 ? 'text-amber-600' : 'text-red-600'}`}>
                  {profile.completeness}%
                </span>
              </div>
              <div className="w-full h-3 rounded-full bg-accent overflow-hidden">
                <motion.div
                  className={`h-full rounded-full ${
                    profile.completeness >= 80 ? 'bg-gradient-to-r from-emerald-400 to-teal-400'
                    : profile.completeness >= 50 ? 'bg-gradient-to-r from-amber-400 to-orange-400'
                    : 'bg-gradient-to-r from-red-400 to-rose-400'
                  }`}
                  initial={{ width: 0 }}
                  animate={{ width: `${profile.completeness}%` }}
                  transition={{ duration: 0.8, ease: 'easeOut' }}
                />
              </div>
              {profile.missing_fields && profile.missing_fields.length > 0 && (
                <div className="mt-3">
                  <p className="text-[10px] font-medium text-muted-foreground mb-1">Missing Fields:</p>
                  <div className="flex flex-wrap gap-1">
                    {profile.missing_fields.map((f) => (
                      <span key={f} className="text-[9px] px-2 py-0.5 rounded-md bg-red-100 dark:bg-red-500/10 text-red-600 dark:text-red-400">
                        {f}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {/* JSON Preview */}
          <Card>
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <CardTitle className="text-base">Admission Profile JSON</CardTitle>
                <div className="flex gap-2">
                  <Button variant="outline" size="sm" onClick={handleCopy}>
                    {copied ? <CheckCircle className="w-3 h-3 mr-1 text-emerald-500" /> : <Edit3 className="w-3 h-3 mr-1" />}
                    {copied ? 'Copied!' : 'Copy'}
                  </Button>
                  <Button variant="outline" size="sm" onClick={handleDownload}>
                    <Download className="w-3 h-3 mr-1" />
                    Download
                  </Button>
                </div>
              </div>
            </CardHeader>
            <CardContent>
              <pre className="p-4 rounded-xl bg-slate-950 text-emerald-400 text-xs font-mono overflow-x-auto max-h-[400px] overflow-y-auto leading-relaxed">
                {JSON.stringify(profile.profile, null, 2)}
              </pre>
            </CardContent>
          </Card>
        </>
      ) : (
        <Card>
          <CardContent className="py-12 text-center">
            <AlertCircle className="w-12 h-12 text-muted-foreground/30 mx-auto mb-3" />
            <p className="text-sm font-medium">No profile generated yet</p>
            <Button variant="outline" className="mt-4" onClick={onRegenerate}>
              <RefreshCw className="w-4 h-4 mr-2" />
              Generate Profile
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Navigation */}
      <div className="flex justify-between items-center p-4 rounded-2xl bg-card border border-border">
        <Button variant="outline" onClick={onPrevStep}>
          <ArrowLeft className="w-4 h-4 mr-2" />
          Back to Review
        </Button>
        <div className="flex gap-2">
          <Button variant="outline" onClick={onRegenerate} disabled={profileLoading}>
            <RefreshCw className={`w-4 h-4 mr-2 ${profileLoading ? 'animate-spin' : ''}`} />
            Regenerate
          </Button>
          {profile && (
            <Button className="bg-gradient-to-r from-emerald-500 to-teal-500 text-white px-6" onClick={handleDownload}>
              <Download className="w-4 h-4 mr-2" />
              Download Profile
            </Button>
          )}
        </div>
      </div>
    </div>
  )
}
