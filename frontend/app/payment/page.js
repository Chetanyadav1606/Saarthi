'use client'

import { useCallback, useEffect, useState } from 'react'
import { Download, Loader2 } from 'lucide-react'
import AppShell from '@/components/AppShell'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useToast } from '@/components/ui/Toast'
import { ErrorState, ListSkeleton, PageHeader, Panel } from '@/components/shared'
import { payment as paymentApi } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { withStudentRoute } from '@/lib/protected-route'
import { formatDate } from '@/lib/time'
import { humanize } from '@/lib/status'

const rupees = (n) => `₹${Number(n || 0).toLocaleString('en-IN')}`
const PAYMENT_STATUS = {
  captured: ['Paid', 'success'],
  created: ['Not completed', 'secondary'],
  failed: ['Failed', 'destructive'],
  refunded: ['Refunded', 'info'],
}

function Fees() {
  const { user } = useAuth()
  const { addToast } = useToast()
  const [summary, setSummary] = useState(null)
  const [error, setError] = useState(null)
  const [paying, setPaying] = useState(null)
  const [message, setMessage] = useState(null)

  // Razorpay's own checkout script. It must be loaded from their domain.
  useEffect(() => {
    const script = document.createElement('script')
    script.src = 'https://checkout.razorpay.com/v1/checkout.js'
    script.async = true
    document.body.appendChild(script)
    return () => script.remove()
  }, [])

  const load = useCallback(async () => {
    setError(null)
    try {
      setSummary(await paymentApi.summary())
    } catch (e) {
      setError(e.message || 'Your fees could not be loaded.')
    }
  }, [])
  useEffect(() => { load() }, [load]) // eslint-disable-line react-hooks/set-state-in-effect

  const confirm = async (ids, method) => {
    const res = await paymentApi.verifyPayment({ ...ids, payment_method: method })
    setMessage({ ok: true, text: res.message || 'Your payment was recorded.' })
    await load()
  }

  const pay = async (amount, feeType) => {
    setPaying(feeType)
    setMessage(null)
    try {
      const order = await paymentApi.createOrder(amount, feeType)
      if (window.Razorpay && order.key_id) {
        new window.Razorpay({
          key: order.key_id,
          amount: order.amount_in_paise,
          currency: order.currency,
          name: 'Saarthi Admissions',
          description: feeType === 'admission_full' ? 'Admission fee' : 'Admission fee instalment',
          order_id: order.order_id,
          prefill: { name: user?.full_name || '', email: user?.email || '', contact: user?.phone || '' },
          theme: { color: '#0E555E' },
          modal: { ondismiss: () => setPaying(null) },
          handler: async (r) => {
            try {
              await confirm({
                razorpay_order_id: r.razorpay_order_id,
                razorpay_payment_id: r.razorpay_payment_id,
                razorpay_signature: r.razorpay_signature,
              }, 'razorpay_gateway')
            } catch (e) {
              setMessage({ ok: false, text: `We could not confirm your payment. ${e.message || ''} If money left your account, raise a ticket with payment ID ${r.razorpay_payment_id}.` })
            } finally {
              setPaying(null)
            }
          },
        }).open()
        return
      }
      // Test mode without the checkout script. The server accepts this signature only in development.
      await confirm({
        razorpay_order_id: order.order_id,
        razorpay_payment_id: `pay_mock_${Date.now()}`,
        razorpay_signature: 'test_signature',
      }, 'test_mode')
      setPaying(null)
    } catch (e) {
      setMessage({ ok: false, text: e.message || 'The payment could not be started.' })
      setPaying(null)
    }
  }

  const download = async (record) => {
    try {
      const url = URL.createObjectURL(await paymentApi.downloadReceiptPdf(record.id))
      const a = document.createElement('a')
      a.href = url
      a.download = `Fee_Receipt_${record.receipt_number || record.id}.pdf`
      a.click()
      URL.revokeObjectURL(url)
    } catch (e) {
      addToast(`The receipt could not be downloaded. ${e.message || ''}`, 'error')
    }
  }

  if (error) return <ErrorState message={error} onRetry={load} />
  if (!summary) return <ListSkeleton />

  const status = summary.admission_status
  const approved = ['APPROVED', 'ENROLLED'].includes(status)

  return (
    <>
      <PageHeader title="Fees" description="Pay your admission fee and download receipts." />

      {message && (
        <p role={message.ok ? 'status' : 'alert'} className={`mb-6 rounded-xl border p-4 ${message.ok ? 'border-success/30 bg-success/10' : 'border-destructive/30 bg-destructive/5'}`}>
          {message.text}
        </p>
      )}

      <div className="grid items-start gap-6 lg:grid-cols-3">
        <Panel className="lg:order-2" title={summary.is_fully_paid ? 'Paid in full' : 'Left to pay'}>
          <p className="font-display text-4xl font-bold tabular-nums">{rupees(summary.is_fully_paid ? summary.amount_paid : summary.amount_pending)}</p>
          {!summary.is_fully_paid && (
            <>
              <p className="mt-1 text-muted-foreground">{rupees(summary.amount_paid)} paid of {rupees(summary.total_due)}</p>
              {!approved && (
                <p className="mt-4 rounded-lg bg-warning/10 p-3">Your application is not approved yet. You can pay now, but you are enrolled only after approval.</p>
              )}
              <div className="mt-5 space-y-2">
                <Button className="h-11 w-full" disabled={!!paying} onClick={() => pay(summary.amount_pending, 'admission_full')}>
                  {paying === 'admission_full' && <Loader2 className="mr-2 h-4 w-4 animate-spin" />} Pay {rupees(summary.amount_pending)}
                </Button>
                {summary.available_installments?.length > 1 && (
                  <>
                    <p className="pt-3 font-medium">Or pay in parts</p>
                    {summary.available_installments.slice(1).map((part) => (
                      <Button key={part.fee_type} variant="outline" className="h-11 w-full justify-between" disabled={!!paying} onClick={() => pay(part.amount, part.fee_type)}>
                        <span>{part.label}</span><span className="tabular-nums">{rupees(part.amount)}</span>
                      </Button>
                    ))}
                  </>
                )}
              </div>
              <p className="mt-4 text-sm text-muted-foreground">Payments are handled by Razorpay: UPI, cards, net banking and wallets.</p>
            </>
          )}
        </Panel>

        <div className="space-y-6 lg:col-span-2">
          <Panel title="What the fee covers">
            <dl className="divide-y divide-border">
              {(summary.fee_breakdown || []).map((item) => (
                <div key={item.label} className="flex justify-between gap-4 py-3 first:pt-0">
                  <dt>{item.label}</dt>
                  <dd className="tabular-nums">{item.formatted_amount}</dd>
                </div>
              ))}
              <div className="flex justify-between gap-4 pt-3 text-lg font-semibold">
                <dt>Total</dt>
                <dd className="tabular-nums">{rupees(summary.total_due)}</dd>
              </div>
            </dl>
          </Panel>

          <Panel title="Payments">
            {summary.payment_history?.length ? (
              <ul className="divide-y divide-border">
                {summary.payment_history.map((r) => {
                  const [label, variant] = PAYMENT_STATUS[r.status] || [humanize(r.status), 'secondary']
                  return (
                    <li key={r.id} className="flex flex-col gap-3 py-4 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:justify-between">
                      <div className="min-w-0">
                        <p className="flex flex-wrap items-center gap-2 font-medium">
                          <span className="tabular-nums">{rupees(r.amount)}</span> <Badge variant={variant}>{label}</Badge>
                        </p>
                        <p className="break-words text-muted-foreground">
                          {[humanize(r.fee_type || 'Admission fee'), r.created_at && formatDate(r.created_at), r.receipt_number && `Receipt ${r.receipt_number}`].filter(Boolean).join(' · ')}
                        </p>
                      </div>
                      {r.status === 'captured' && (
                        <Button variant="outline" className="h-10 shrink-0" onClick={() => download(r)}><Download className="mr-2 h-4 w-4" /> Receipt</Button>
                      )}
                    </li>
                  )
                })}
              </ul>
            ) : <p className="text-muted-foreground">No payments yet.</p>}
          </Panel>
        </div>
      </div>
    </>
  )
}

function PaymentPage() {
  return <AppShell><Fees /></AppShell>
}

export default withStudentRoute(PaymentPage)
