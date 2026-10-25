'use client'

import { useState, useEffect, useCallback } from 'react'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import AppShell from '@/components/AppShell'
import { useAuth } from '@/lib/auth'
import { withStudentRoute } from '@/lib/protected-route'
import { payment as paymentApi } from '@/lib/api'
import {
  CreditCard, Download, CheckCircle2, AlertCircle, ShieldCheck,
  Receipt, ArrowRight, RefreshCw, Sparkles, Building, Landmark,
  Smartphone, Wallet
} from 'lucide-react'

function PaymentPage() {
  const { user } = useAuth()
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(true)
  const [paying, setPaying] = useState(null)
  const [message, setMessage] = useState(null)
  const [razorpayReady, setRazorpayReady] = useState(false)

  // Load Razorpay Checkout.js dynamically
  useEffect(() => {
    const script = document.createElement('script')
    script.src = 'https://checkout.razorpay.com/v1/checkout.js'
    script.async = true
    script.onload = () => setRazorpayReady(true)
    document.body.appendChild(script)
    return () => {
      if (document.body.contains(script)) {
        document.body.removeChild(script)
      }
    }
  }, [])

  const loadSummary = useCallback(async () => {
    setLoading(true)
    try {
      const data = await paymentApi.summary()
      setSummary(data)
    } catch (e) {
      console.error('Failed to load fee summary', e)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    loadSummary()
  }, [loadSummary])

  const handlePay = async (amount, feeType) => {
    setPaying(feeType)
    setMessage(null)
    try {
      const order = await paymentApi.createOrder(amount, feeType)

      if (typeof window !== 'undefined' && window.Razorpay && order.key_id) {
        const options = {
          key: order.key_id,
          amount: order.amount_in_paise,
          currency: order.currency,
          name: 'Saarthi Admissions',
          description: feeType === 'admission_full' ? 'Full Admission Fee' : 'Admission Fee Installment',
          order_id: order.order_id,
          handler: async function (response) {
            try {
              const res = await paymentApi.verifyPayment({
                razorpay_order_id: response.razorpay_order_id,
                razorpay_payment_id: response.razorpay_payment_id,
                razorpay_signature: response.razorpay_signature,
                payment_method: 'razorpay_gateway',
              })
              setMessage({
                type: 'success',
                text: res.message || 'Payment recorded successfully.',
                receiptNumber: res.receipt_number,
              })
              await loadSummary()
            } catch (err) {
              setMessage({ type: 'error', text: err.message || 'Payment verification failed' })
            }
          },
          prefill: {
            name: user?.full_name || '',
            email: user?.email || '',
            contact: user?.phone || '',
          },
          theme: {
            color: '#4f46e5',
          },
          modal: {
            ondismiss: function () {
              setPaying(null)
            },
          },
        }

        const rzp = new window.Razorpay(options)
        rzp.open()
      } else {
        // Fallback simulation for test environment without live checkout script
        const mockPaymentId = `pay_mock_${Date.now()}`
        const res = await paymentApi.verifyPayment({
          razorpay_order_id: order.order_id,
          razorpay_payment_id: mockPaymentId,
          razorpay_signature: 'test_signature',
          payment_method: 'test_mode',
        })
        setMessage({
          type: 'success',
          text: res.message || 'Test payment recorded successfully.',
          receiptNumber: res.receipt_number,
        })
        await loadSummary()
      }
    } catch (e) {
      setMessage({ type: 'error', text: e.message || 'Order creation failed' })
    } finally {
      setPaying(null)
    }
  }

  const handleDownloadReceipt = (paymentId) => {
    const url = paymentApi.getReceiptUrl(paymentId)
    window.open(url, '_blank')
  }

  const handleDownloadPdf = async (paymentId, receiptNumber) => {
    try {
      const blob = await paymentApi.downloadReceiptPdf(paymentId)
      const blobUrl = window.URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = blobUrl
      link.download = `Fee_Receipt_${receiptNumber || paymentId}.pdf`
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      window.URL.revokeObjectURL(blobUrl)
    } catch {
      const pdfUrl = paymentApi.getReceiptPdfUrl(paymentId)
      window.open(pdfUrl, '_blank')
    }
  }

  if (loading) {
    return (
      <AppShell>
        <div className="space-y-6">
          <Skeleton className="h-10 w-64" />
          <div className="grid gap-6 md:grid-cols-3">
            <Skeleton className="md:col-span-2 h-96 rounded-xl" />
            <Skeleton className="h-96 rounded-xl" />
          </div>
        </div>
      </AppShell>
    )
  }

  // A paid fee is not the same as enrollment; only the server-set status counts.
  const isEnrolled = summary?.admission_status === 'ENROLLED'
  const latestPayment = summary?.payment_history?.find(p => p.status === 'captured')

  return (
    <AppShell>
      <div className="space-y-6">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Admission Fee Payment</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Manage fee payments, view installment schedules, and download official receipts
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Badge variant="outline" className="px-3 py-1 font-semibold">
              Status: {summary?.admission_status?.replace(/_/g, ' ')}
            </Badge>
            <Button variant="ghost" size="sm" onClick={loadSummary}>
              <RefreshCw className="w-3.5 h-3.5 mr-1" /> Refresh
            </Button>
          </div>
        </div>

        {/* Status Message Alert */}
        {message && (
          <div
            className={`p-4 rounded-xl border flex items-center justify-between gap-3 ${
              message.type === 'success'
                ? 'bg-emerald-50 dark:bg-emerald-950/20 border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-300'
                : 'bg-red-50 dark:bg-red-950/20 border-red-200 dark:border-red-800 text-red-800 dark:text-red-300'
            }`}
          >
            <div className="flex items-center gap-2.5">
              {message.type === 'success' ? (
                <CheckCircle2 className="w-5 h-5 text-emerald-600 dark:text-emerald-400 flex-shrink-0" />
              ) : (
                <AlertCircle className="w-5 h-5 text-red-600 dark:text-red-400 flex-shrink-0" />
              )}
              <span className="text-sm font-medium">{message.text}</span>
            </div>
            {message.receiptNumber && latestPayment && (
              <Button
                size="sm"
                variant="outline"
                className="gap-1.5 h-8 text-xs border-emerald-300 text-emerald-700 hover:bg-emerald-100 dark:border-emerald-700 dark:text-emerald-300"
                onClick={() => handleDownloadReceipt(latestPayment.id)}
              >
                <Receipt className="w-3.5 h-3.5" /> View Receipt
              </Button>
            )}
          </div>
        )}

        {/* Enrollment Celebration Banner */}
        {isEnrolled && (
          <div className="p-5 rounded-2xl bg-gradient-to-r from-emerald-500/10 via-teal-500/10 to-indigo-500/10 border border-emerald-300 dark:border-emerald-800 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-center gap-3.5">
              <div className="w-12 h-12 rounded-xl bg-emerald-600 text-white flex items-center justify-center shadow-lg shadow-emerald-500/20 flex-shrink-0">
                <Sparkles className="w-6 h-6" />
              </div>
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  Admission Formally Confirmed & Enrolled!
                </h3>
                <p className="text-xs text-slate-600 dark:text-slate-400">
                  Your admission fee has been recorded. Next step: complete orientation tasks and ID generation.
                </p>
              </div>
            </div>
            {latestPayment && (
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  className="gap-1.5 border-emerald-400 text-emerald-800 dark:text-emerald-200 hover:bg-emerald-50 dark:hover:bg-emerald-950/40"
                  onClick={() => handleDownloadReceipt(latestPayment.id)}
                >
                  <Receipt className="w-4 h-4" /> View HTML
                </Button>
                <Button
                  size="sm"
                  className="gap-2 bg-emerald-600 hover:bg-emerald-700 text-white shadow-sm"
                  onClick={() => handleDownloadPdf(latestPayment.id, latestPayment.receipt_number)}
                >
                  <Download className="w-4 h-4" /> Download PDF Receipt
                </Button>
              </div>
            )}
          </div>
        )}

        <div className="grid gap-6 md:grid-cols-3">
          {/* Fee Structure Table */}
          <div className="md:col-span-2 space-y-4">
            <Card>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <div>
                    <CardTitle className="text-lg">Fee Structure Breakdown</CardTitle>
                    <CardDescription>Academic Year 2026–2027 Engineering Admission</CardDescription>
                  </div>
                  <Badge variant="secondary" className="text-xs">
                    Fixed Institutional Schedule
                  </Badge>
                </div>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  {(summary?.fee_breakdown || []).map((item) => (
                    <div
                      key={item.label}
                      className="flex items-center justify-between py-2 border-b border-slate-100 dark:border-slate-800 last:border-0"
                    >
                      <span className="text-sm text-slate-700 dark:text-slate-300">{item.label}</span>
                      <span className="text-sm font-semibold text-slate-900 dark:text-white">
                        {item.formatted_amount}
                      </span>
                    </div>
                  ))}
                  <div className="flex items-center justify-between pt-3 border-t-2 border-slate-200 dark:border-slate-700">
                    <span className="text-base font-bold text-slate-900 dark:text-white">Total Institutional Fee</span>
                    <span className="text-lg font-bold text-indigo-600 dark:text-indigo-400">
                      ₹{summary?.total_due?.toLocaleString()}
                    </span>
                  </div>
                </div>
              </CardContent>
            </Card>

            {/* Payment History & E-Receipts */}
            {summary?.payment_history?.length > 0 && (
              <Card>
                <CardHeader className="pb-3">
                  <div className="flex items-center gap-2">
                    <Receipt className="w-4 h-4 text-primary" />
                    <CardTitle className="text-base">Payment History & E-Receipts</CardTitle>
                  </div>
                </CardHeader>
                <CardContent>
                  <div className="space-y-3">
                    {summary.payment_history.map((record) => {
                      const formattedDate = record.created_at
                        ? new Date(record.created_at).toLocaleDateString('en-IN', {
                            day: 'numeric',
                            month: 'short',
                            year: 'numeric',
                            hour: '2-digit',
                            minute: '2-digit',
                          })
                        : null

                      const feeLabel = record.fee_type
                        ? record.fee_type.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
                        : 'Admission Fee'

                      return (
                        <div
                          key={record.id}
                          className="p-3.5 rounded-xl border border-border bg-accent/20 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                        >
                          <div className="space-y-1">
                            <div className="flex items-center gap-2 flex-wrap">
                              <span className="text-sm font-bold text-foreground">
                                ₹{record.amount?.toLocaleString()}
                              </span>
                              <Badge variant={record.status === 'captured' ? 'default' : 'secondary'} className="text-[10px]">
                                {record.status}
                              </Badge>
                              <Badge variant="outline" className="text-[10px] text-muted-foreground">
                                {feeLabel}
                              </Badge>
                            </div>
                            <p className="text-xs text-muted-foreground">
                              Receipt: <span className="font-mono font-medium text-foreground">{record.receipt_number}</span> · Ref: {record.payment_id || record.order_id}
                            </p>
                            {formattedDate && (
                              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                                Paid on {formattedDate}
                              </p>
                            )}
                          </div>
                          {record.status === 'captured' && (
                            <div className="flex items-center gap-1.5 flex-shrink-0">
                              <Button
                                size="sm"
                                variant="ghost"
                                className="text-xs h-8 px-2.5 gap-1.5"
                                onClick={() => handleDownloadReceipt(record.id)}
                              >
                                <Receipt className="w-3.5 h-3.5" /> HTML
                              </Button>
                              <Button
                                size="sm"
                                variant="outline"
                                className="text-xs h-8 px-2.5 gap-1.5 border-primary/30 text-primary hover:bg-primary/5"
                                onClick={() => handleDownloadPdf(record.id, record.receipt_number)}
                              >
                                <Download className="w-3.5 h-3.5" /> PDF
                              </Button>
                            </div>
                          )}
                        </div>
                      )
                    })}
                  </div>
                </CardContent>
              </Card>
            )}

            {/* Supported Payment Channels */}
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-base">Payment Methods Supported</CardTitle>
                <CardDescription className="text-xs">
                  Processed securely via Razorpay with 256-bit SSL encryption
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
                  {[
                    { icon: Smartphone, label: 'UPI / QR', desc: 'GPay, PhonePe, Paytm' },
                    { icon: Landmark, label: 'Net Banking', desc: '50+ Indian Banks' },
                    { icon: CreditCard, label: 'Cards', desc: 'Visa, Master, RuPay' },
                    { icon: Wallet, label: 'Wallets', desc: 'Instant confirmation' },
                  ].map((chan) => (
                    <div key={chan.label} className="p-3 rounded-xl bg-accent/30 border border-border/50">
                      <chan.icon className="w-5 h-5 mx-auto text-primary mb-1.5" />
                      <p className="text-xs font-semibold text-foreground">{chan.label}</p>
                      <p className="text-[10px] text-muted-foreground">{chan.desc}</p>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Right Column: Checkout & Balance Summary */}
          <div className="space-y-4">
            <Card className="border-indigo-200 dark:border-indigo-900/50 shadow-md">
              <CardHeader className="pb-2">
                <CardTitle className="text-base">Payment Summary</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="p-4 rounded-xl bg-indigo-50 dark:bg-indigo-950/30 text-center border border-indigo-100 dark:border-indigo-900/40">
                  <p className="text-xs text-indigo-600 dark:text-indigo-400 font-semibold uppercase tracking-wider">
                    Balance Pending
                  </p>
                  <p className="text-3xl font-extrabold text-indigo-700 dark:text-indigo-300 mt-1">
                    ₹{summary?.amount_pending?.toLocaleString()}
                  </p>
                </div>

                <div className="space-y-2 text-xs">
                  <div className="flex justify-between py-1 border-b border-border/50">
                    <span className="text-muted-foreground">Total Fee</span>
                    <span className="font-semibold text-foreground">₹{summary?.total_due?.toLocaleString()}</span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-border/50">
                    <span className="text-muted-foreground">Amount Paid</span>
                    <span className="font-semibold text-emerald-600 dark:text-emerald-400">
                      ₹{summary?.amount_paid?.toLocaleString()}
                    </span>
                  </div>
                  <div className="flex justify-between py-1 border-b border-border/50">
                    <span className="text-muted-foreground">Gateway Mode</span>
                    <span className="font-medium text-foreground">Razorpay (Test Gateway)</span>
                  </div>
                  <div className="flex justify-between py-1">
                    <span className="text-muted-foreground">Due Date</span>
                    <span className="font-semibold text-foreground">Prior to Orientation</span>
                  </div>
                </div>

                {/* Payment Action Buttons */}
                {!summary?.is_fully_paid ? (
                  <div className="space-y-2 pt-2">
                    <Button
                      className="w-full gap-2 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold"
                      disabled={paying !== null}
                      onClick={() => handlePay(summary?.amount_pending, 'admission_full')}
                    >
                      <CreditCard className="w-4 h-4" />
                      {paying === 'admission_full'
                        ? 'Opening Gateway...'
                        : `Pay Full Balance (₹${summary?.amount_pending?.toLocaleString()})`}
                    </Button>

                    {summary?.available_installments?.length > 1 && (
                      <div className="space-y-2 pt-2">
                        <p className="text-[11px] font-semibold text-muted-foreground uppercase tracking-wider">
                          Or Pay in Installments:
                        </p>
                        {summary.available_installments.slice(1).map((inst) => (
                          <Button
                            key={inst.fee_type}
                            variant="outline"
                            className="w-full justify-between text-xs h-9"
                            disabled={paying !== null}
                            onClick={() => handlePay(inst.amount, inst.fee_type)}
                          >
                            <span>{inst.label}</span>
                            <span className="font-bold">₹{inst.amount?.toLocaleString()}</span>
                          </Button>
                        ))}
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="p-3 rounded-lg bg-emerald-50 dark:bg-emerald-950/20 text-center text-emerald-700 dark:text-emerald-400 text-xs font-semibold">
                    ✓ All admission fees have been cleared in full.
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Security Assurance */}
            <Card className="bg-slate-50 dark:bg-slate-900/50 border-dashed">
              <CardContent className="p-4 space-y-2 text-xs text-muted-foreground">
                <div className="flex items-center gap-2 text-foreground font-semibold">
                  <ShieldCheck className="w-4 h-4 text-emerald-600" />
                  RBI & NPCI Compliant
                </div>
                <p className="text-[11px] leading-relaxed">
                  Transactions are processed securely through certified banking gateways. Official receipts are issued instantly with digital verification stamps.
                </p>
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </AppShell>
  )
}

export default withStudentRoute(PaymentPage)
