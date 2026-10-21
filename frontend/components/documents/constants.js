import {
  Upload, FileCheck, Send, Fingerprint, BookOpen,
  Building2, Award, GraduationCap, Clock, CheckCircle,
  Loader2, FileText, Sparkles, XCircle
} from 'lucide-react'

export const STEPS = [
  { id: 1, label: 'Upload Documents', icon: Upload, description: 'Upload your admission PDFs' },
  { id: 2, label: 'Review & Verify', icon: FileCheck, description: 'Check extracted data' },
  { id: 3, label: 'Submit Draft', icon: Send, description: 'Finalize your profile' },
]

export const REQUIRED_DOCS = [
  {
    key: 'aadhaar',
    label: 'Aadhaar Card',
    description: 'Government issued identity proof',
    icon: Fingerprint,
    mandatory: true,
    extractedFields: ['Name', 'Gender', 'Address', 'Date of Birth'],
  },
  {
    key: 'ssc_leaving_certificate',
    label: 'School Leaving Certificate',
    description: 'School LC / Transfer Certificate from last school',
    icon: BookOpen,
    mandatory: true,
    extractedFields: ["Mother's Name", 'Caste', 'Last School Attended'],
  },
  {
    key: 'hsc_leaving_certificate',
    label: 'College Leaving Certificate',
    description: 'Junior College / HSC Leaving Certificate',
    icon: Building2,
    mandatory: true,
    extractedFields: ['Last School Attended'],
  },
  {
    key: 'ssc_marksheet',
    label: 'SSC Result',
    description: '10th Board Examination Result',
    icon: Award,
    mandatory: true,
    extractedFields: ['Percentage', 'Total Marks', 'Exam Year'],
  },
  {
    key: 'hsc_marksheet',
    label: 'HSC Result',
    description: '12th Board Examination Result',
    icon: GraduationCap,
    mandatory: true,
    extractedFields: ['Percentage', 'Total Marks', 'Exam Year'],
  },
]

export const STATUS_CONFIG = {
  waiting_for_upload: { label: 'Waiting For Upload', color: 'text-slate-500 bg-slate-100 dark:bg-slate-500/10', icon: Clock, pulse: false },
  uploaded: { label: 'Uploaded', color: 'text-blue-600 bg-blue-100 dark:bg-blue-500/10', icon: Upload, pulse: false },
  ready: { label: 'Ready', color: 'text-cyan-600 bg-cyan-100 dark:bg-cyan-500/10', icon: CheckCircle, pulse: false },
  processing: { label: 'Processing', color: 'text-amber-600 bg-amber-100 dark:bg-amber-500/10', icon: Loader2, pulse: true },
  ocr_completed: { label: 'OCR Completed', color: 'text-indigo-600 bg-indigo-100 dark:bg-indigo-500/10', icon: FileText, pulse: false },
  extraction_completed: { label: 'Extraction Completed', color: 'text-emerald-600 bg-emerald-100 dark:bg-emerald-500/10', icon: Sparkles, pulse: false },
  failed: { label: 'Failed', color: 'text-red-600 bg-red-100 dark:bg-red-500/10', icon: XCircle, pulse: false },
  verified: { label: 'Verified', color: 'text-emerald-600 bg-emerald-100 dark:bg-emerald-500/10', icon: CheckCircle, pulse: false },
  rejected: { label: 'Rejected', color: 'text-red-600 bg-red-100 dark:bg-red-500/10', icon: XCircle, pulse: false },
}

export const DOC_TYPE_OPTIONS = [
  { value: 'aadhaar', label: 'Aadhaar Card' },
  { value: 'ssc_leaving_certificate', label: 'School Leaving Certificate' },
  { value: 'hsc_leaving_certificate', label: 'College Leaving Certificate' },
  { value: 'ssc_marksheet', label: 'SSC Result' },
  { value: 'hsc_marksheet', label: 'HSC Result' },
]
