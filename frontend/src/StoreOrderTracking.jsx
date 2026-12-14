import { useEffect, useState } from 'react'
import { ArrowLeft, Check, Clock3, MapPin, Package, RefreshCw, ShieldCheck, Truck } from 'lucide-react'
import { apiRequest } from './api.js'

const terminalOrderStatuses = new Set(['DELIVERED', 'COMPLETED', 'CANCELLED'])

function formatCurrency(value, currency) {
  try {
    return new Intl.NumberFormat(undefined, {
      style: 'currency',
      currency: currency || 'KES',
      maximumFractionDigits: 0,
    }).format(Number(value) || 0)
  } catch {
    return `${currency || 'KES'} ${Number(value) || 0}`
  }
}

function readableStatus(value) {
  return (value || 'PENDING').toLowerCase().replaceAll('_', ' ')
}

export default function StoreOrderTracking({ slug, token }) {
  const [order, setOrder] = useState(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    document.body.classList.add('storefront-active')
    let active = true
    let timer
    const url = `/api/storefront/${slug}/orders/track/${token}/`

    async function refresh() {
      try {
        const result = await apiRequest(url, { anonymous: true })
        if (!active) return
        setOrder(result)
        setError('')
        if (!terminalOrderStatuses.has(result.status)) {
          timer = window.setTimeout(refresh, 12000)
        }
      } catch (requestError) {
        if (!active) return
        setError(requestError.message)
      } finally {
        if (active) setLoading(false)
      }
    }

    refresh()
    return () => {
      active = false
      window.clearTimeout(timer)
      document.body.classList.remove('storefront-active')
    }
  }, [slug, token])

  async function retryMpesa() {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const result = await apiRequest(
        `/api/storefront/${slug}/orders/track/${token}/mpesa/`,
        { anonymous: true, method: 'POST' },
      )
      setNotice(result.payment_message || 'Check your phone for the M-Pesa prompt.')
      const updated = await apiRequest(
        `/api/storefront/${slug}/orders/track/${token}/`,
        { anonymous: true },
      )
      setOrder(updated)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setBusy(false)
    }
  }

  async function cancelOrder() {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const updated = await apiRequest(
        `/api/storefront/${slug}/orders/track/${token}/`,
        { anonymous: true, method: 'POST' },
      )
      setOrder(updated)
      setNotice('Your order has been cancelled.')
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setBusy(false)
    }
  }

  if (loading && !order) {
    return <main className="store-tracking-page"><p>Loading your order…</p></main>
  }

  if (!order) {
    return <main className="store-tracking-page"><section className="store-tracking-card"><h1>Order not found</h1><p>{error || 'This tracking link is invalid or has expired.'}</p><a href={`/store/${slug}`}><ArrowLeft size={15} /> Return to pharmacy</a></section></main>
  }

  const canCancel = order.status === 'PENDING' && !(
    order.payment_method === 'MPESA' && order.payment_status === 'PENDING'
  )

  return <main className="store-tracking-page">
    <header className="store-tracking-header">
      <a href={`/store/${slug}`}><ArrowLeft size={16} /> {order.pharmacy_name}</a>
      <span><ShieldCheck size={15} /> Private order tracking</span>
    </header>
    <section className="store-tracking-card">
      <span className="store-tracking-kicker">ORDER TRACKING</span>
      <h1>{order.order_number}</h1>
      <p className="store-tracking-intro">We’ll refresh this page while your order is being processed.</p>
      <div className="store-tracking-status-grid">
        <article><span><Package size={18} /></span><small>Order status</small><strong>{readableStatus(order.status)}</strong></article>
        <article><span>{order.fulfillment === 'DELIVERY' ? <Truck size={18} /> : <MapPin size={18} />}</span><small>Fulfillment</small><strong>{order.fulfillment === 'DELIVERY' ? 'Local delivery' : 'Pharmacy pickup'}</strong></article>
        <article><span><Clock3 size={18} /></span><small>Payment</small><strong>{order.payment_status ? readableStatus(order.payment_status) : 'Not required'}</strong></article>
      </div>
      {order.payment_method === 'MPESA' && order.payment_status === 'PENDING' && <p className="store-tracking-message"><Clock3 size={16} />{order.payment_message || 'Approve the M-Pesa request on your phone. This page will update when payment is confirmed.'}</p>}
      {error && <p className="store-tracking-error" role="alert">{error}</p>}
      {notice && <p className="store-tracking-message" role="status"><Check size={16} />{notice}</p>}
      <div className="store-tracking-items">
        <h2>Items</h2>
        {order.items.map((item, index) => <div key={`${item.name}-${index}`}><span>{item.name}<small>Qty {item.quantity} · {formatCurrency(item.unit_price, order.currency)} each</small></span><strong>{formatCurrency(item.line_total, order.currency)}</strong></div>)}
        <div className="store-tracking-total"><span>Total</span><strong>{formatCurrency(order.total_amount, order.currency)}</strong></div>
      </div>
      <div className="store-tracking-actions">
        {order.payment_method === 'MPESA' && order.payment_status === 'FAILED' && <button type="button" className="primary-button" disabled={busy} onClick={retryMpesa}><RefreshCw size={15} />{busy ? 'Sending…' : 'Retry M-Pesa'}</button>}
        {canCancel && <button type="button" className="outline-button" disabled={busy} onClick={cancelOrder}>{busy ? 'Please wait…' : 'Cancel order'}</button>}
        <a href={`/store/${slug}`}>Continue shopping <ArrowLeft size={15} /></a>
      </div>
    </section>
  </main>
}
