'use client'

import { useState, useEffect, useCallback } from 'react'
import AppShell from '@/components/AppShell'
import { useAuth } from '@/lib/auth'
import { payments as paymentsApi } from '@/lib/api'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { useToast } from '@/components/ui/Toast'
import {
  CreditCard, Download, Loader2, CheckCircle2, GraduationCap, BedDouble, Utensils,
  Banknote, Receipt as ReceiptIcon, ShieldCheck
} from 'lucide-react'

const FEE_TYPE_ICONS = {
  admission: GraduationCap,
  hostel: BedDouble,
  mess: Utensils,
}

const SEMESTERS = ['1', '2', '3', '4', '5', '6', '7', '8']

function formatAmount(paise) {
  const value = paise / 100
  return `₹${value.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

function formatDate(dateStr) {
  if (!dateStr) return '—'
  const d = new Date(dateStr)
  return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
}

export default function PaymentPage() {
  return <AppShell><PaymentContent /></AppShell>
}

function PaymentContent() {
  const { user } = useAuth()
  const { addToast } = useToast()
  const [feeStatus, setFeeStatus] = useState(null)
  const [history, setHistory] = useState([])
  const [loading, setLoading] = useState(true)
  const [semesterMap, setSemesterMap] = useState({})
  const [paying, setPaying] = useState(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [statusData, historyData] = await Promise.all([
        paymentsApi.feeStatus(),
        paymentsApi.history(),
      ])
      setFeeStatus(statusData.fee_types || [])
      setHistory(historyData.payments || [])
    } catch (e) {
      addToast(e.message || 'Failed to load fee status', 'error')
    } finally {
      setLoading(false)
    }
  }, [addToast])

  // Intentional mount-time fetch for the page's initial payment state.
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => { void load() }, [load])

  const handlePay = async (feeType) => {
    const semester = semesterMap[feeType] || null
    setPaying(feeType)
    try {
      const payment = await paymentsApi.pay(feeType, semester)
      addToast(
        feeType === 'admission'
          ? 'Admission fee paid — your admission is confirmed!'
          : `Payment successful (Receipt ${payment.receipt_number})`,
        'success'
      )
      await load()
    } catch (e) {
      addToast(e.message || 'Payment failed', 'error')
    } finally {
      setPaying(null)
    }
  }

  const handleDownload = async (paymentId) => {
    try {
      await paymentsApi.downloadReceipt(paymentId)
    } catch (e) {
      addToast(e.message || 'Download failed', 'error')
    }
  }

  const isSemesterPaid = (feeType, semester) => {
    const entries = feeStatus?.find(f => f.fee_type === feeType)?.paid_entries || []
    return entries.some(e => e.semester === semester)
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-foreground">Fee Payment</h1>
        <p className="text-sm text-muted-foreground">Pay your admission, hostel and mess fees</p>
      </div>

      {/* Admission status banner */}
      {user?.admission_status === 'ENROLLED' && (
        <Card className="border-emerald-200 dark:border-emerald-500/30 bg-emerald-50/60 dark:bg-emerald-500/5">
          <CardContent className="p-4 flex items-center gap-3">
            <ShieldCheck className="w-8 h-8 text-emerald-600 dark:text-emerald-400" />
            <div>
              <p className="text-sm font-semibold text-foreground">Admission Confirmed</p>
              <p className="text-xs text-muted-foreground">
                Your admission fee has been received. You are now enrolled.
              </p>
            </div>
          </CardContent>
        </Card>
      )}

      {loading ? (
        <div className="space-y-4">
          <Skeleton className="h-40 rounded-2xl" />
          <Skeleton className="h-40 rounded-2xl" />
          <Skeleton className="h-40 rounded-2xl" />
        </div>
      ) : (
        <div className="grid gap-6 md:grid-cols-3">
          {/* Fee types */}
          <div className="md:col-span-2 space-y-4">
            {feeStatus?.map((fee) => {
              const Icon = FEE_TYPE_ICONS[fee.fee_type] || Banknote
              const fullyPaid = fee.paid
              return (
                <Card key={fee.fee_type}>
                  <CardHeader className="pb-3">
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex items-center gap-3">
                        <div className="h-10 w-10 rounded-lg bg-primary/10 flex items-center justify-center">
                          <Icon className="w-5 h-5 text-primary" />
                        </div>
                        <div>
                          <CardTitle className="text-base">{fee.label}</CardTitle>
                          <CardDescription className="text-xs">
                            {fee.semester_based ? 'Per semester' : 'One-time payment'}
                          </CardDescription>
                        </div>
                      </div>
                      <div className="text-right">
                        <p className="text-lg font-bold text-foreground">{formatAmount(fee.amount)}</p>
                        <Badge variant={fullyPaid ? 'secondary' : 'default'} className="mt-1">
                          {fullyPaid ? 'Paid' : 'Unpaid'}
                        </Badge>
                      </div>
                    </div>
                  </CardHeader>

                  <CardContent className="space-y-3">
                    {fee.semester_based ? (
                      <>
                        <div className="flex flex-wrap gap-2">
                          {SEMESTERS.map((sem) => {
                            const paid = isSemesterPaid(fee.fee_type, sem)
                            return (
                              <button
                                key={sem}
                                onClick={() => setSemesterMap(prev => ({ ...prev, [fee.fee_type]: sem }))}
                                className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
                                  semesterMap[fee.fee_type] === sem
                                    ? 'bg-primary text-primary-foreground shadow-sm'
                                    : 'bg-accent text-muted-foreground hover:text-foreground'
                                } ${paid ? 'ring-1 ring-emerald-400/50' : ''}`}
                              >
                                Sem {sem}{paid ? ' ✓' : ''}
                              </button>
                            )
                          })}
                        </div>
                        <div className="flex items-center justify-between gap-3 flex-wrap">
                          <Button
                            size="sm"
                            onClick={() => handlePay(fee.fee_type)}
                            disabled={paying === fee.fee_type || !semesterMap[fee.fee_type] || isSemesterPaid(fee.fee_type, semesterMap[fee.fee_type])}
                          >
                            {paying === fee.fee_type ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : <CreditCard className="w-4 h-4 mr-2" />}
                            {paying === fee.fee_type ? 'Processing...' : `Pay Sem ${semesterMap[fee.fee_type] || '—'}`}
                          </Button>
                          {fee.paid_entries.length > 0 && (
                            <div className="flex flex-wrap gap-2">
                              {fee.paid_entries.map((entry) => (
                                <Button key={entry.payment_id} variant="outline" size="sm" onClick={() => handleDownload(entry.payment_id)}>
                                  <Download className="w-3.5 h-3.5 mr-1.5" />
                                  Receipt {entry.semester ? `Sem ${entry.semester}` : ''}
                                </Button>
                              ))}
                            </div>
                          )}
                        </div>
                      </>
                    ) : (
                      <div className="flex items-center justify-between gap-3 flex-wrap">
                        <div className="text-xs text-muted-foreground">
                          {fee.paid_entries[0] ? (
                            <span className="flex items-center gap-1.5 text-success">
                              <CheckCircle2 className="w-4 h-4" />
                              Paid {formatDate(fee.paid_entries[0].paid_at)}
                            </span>
                          ) : (
                            'Pay the admission fee to confirm your seat'
                          )}
                        </div>
                        {fee.paid_entries[0] ? (
                          <Button variant="outline" size="sm" onClick={() => handleDownload(fee.paid_entries[0].payment_id)}>
                            <Download className="w-3.5 h-3.5 mr-1.5" /> Download Receipt
                          </Button>
                        ) : (
                          <Button size="sm" onClick={() => handlePay(fee.fee_type)} disabled={paying === fee.fee_type}>
                            {paying === fee.fee_type ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : <CreditCard className="w-4 h-4 mr-2" />}
                            {paying === fee.fee_type ? 'Processing...' : 'Pay Now'}
                          </Button>
                        )}
                      </div>
                    )}
                  </CardContent>
                </Card>
              )
            })}
          </div>

          {/* Payment history */}
          <div className="space-y-4">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <ReceiptIcon className="w-4 h-4" /> Payment History
                </CardTitle>
              </CardHeader>
              <CardContent>
                {history.length === 0 ? (
                  <p className="text-sm text-muted-foreground py-6 text-center">No payments yet</p>
                ) : (
                  <div className="space-y-3">
                    {history.map((p) => {
                      const Icon = FEE_TYPE_ICONS[p.fee_type] || Banknote
                      return (
                        <div key={p.id} className="flex items-center justify-between gap-2 border-b border-border pb-3 last:border-0 last:pb-0">
                          <div className="flex items-center gap-2 min-w-0">
                            <div className="h-8 w-8 rounded-lg bg-accent flex items-center justify-center flex-shrink-0">
                              <Icon className="w-4 h-4 text-primary" />
                            </div>
                            <div className="min-w-0">
                              <p className="text-sm font-medium text-foreground capitalize truncate">{p.fee_type}</p>
                              <p className="text-xs text-muted-foreground">
                                {p.semester ? `Sem ${p.semester} · ` : ''}{formatDate(p.paid_at)}
                              </p>
                            </div>
                          </div>
                          <div className="flex items-center gap-2 flex-shrink-0">
                            <span className="text-sm font-semibold text-foreground">{formatAmount(p.amount)}</span>
                            <Button variant="ghost" size="sm" className="p-1.5" onClick={() => handleDownload(p.id)}>
                              <Download className="w-4 h-4" />
                            </Button>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </div>
  )
}
