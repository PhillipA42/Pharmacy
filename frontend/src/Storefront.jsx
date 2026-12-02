import { useEffect, useMemo, useState } from 'react'
import { Activity, ArrowRight, Minus, Plus, Search, ShoppingBag, Store, X } from 'lucide-react'
import { apiRequest } from './api.js'

export default function Storefront({ slug }) {
  const [store, setStore] = useState(null)
  const [products, setProducts] = useState([])
  const [categories, setCategories] = useState([])
  const [category, setCategory] = useState('')
  const [query, setQuery] = useState('')
  const [cart, setCart] = useState([])
  const [checkoutOpen, setCheckoutOpen] = useState(false)
  const [accountOpen, setAccountOpen] = useState(false)
  const [customerAccount, setCustomerAccount] = useState(() => {
    try { return JSON.parse(localStorage.getItem(`pharmora.customer.${slug}`) || 'null') } catch { return null }
  })
  const [prescriptions, setPrescriptions] = useState([])
  const [selectedPrescription, setSelectedPrescription] = useState('')
  const [prescriptionMessage, setPrescriptionMessage] = useState('')
  const [order, setOrder] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [customer, setCustomer] = useState({ full_name: '', email: '', phone_number: '', fulfillment: 'PICKUP', delivery_address: '', payment_method: 'CASH' })

  useEffect(() => {
    let active = true
    setLoading(true)
    Promise.all([
      apiRequest(`/api/storefront/${slug}/`, { anonymous: true }),
      apiRequest(`/api/storefront/${slug}/products/`, { anonymous: true }),
      apiRequest(`/api/storefront/${slug}/categories/`, { anonymous: true }),
    ]).then(([storeData, productsData, categoriesData]) => {
      if (!active) return
      setStore(storeData)
      setProducts(Array.isArray(productsData) ? productsData : productsData.results || [])
      setCategories(Array.isArray(categoriesData) ? categoriesData : categoriesData.results || [])
      setError('')
    }).catch((requestError) => { if (active) setError(requestError.message) }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [slug])

  useEffect(() => {
    if (!customerAccount?.access) { setPrescriptions([]); return }
    apiRequest(`/api/storefront/${slug}/prescriptions/`, { anonymous: true, token: customerAccount.access })
      .then((data) => setPrescriptions(Array.isArray(data) ? data : []))
      .catch(() => setPrescriptions([]))
  }, [customerAccount?.access, slug])

  const visibleProducts = useMemo(() => products.filter((product) => {
    const matchCategory = !category || product.category_name === category || product.category === Number(category)
    const matchSearch = !query || [product.name, product.brand_name, product.generic_name].filter(Boolean).some((text) => text.toLowerCase().includes(query.toLowerCase()))
    return matchCategory && matchSearch
  }), [products, category, query])

  async function submitOrder(event) {
    event.preventDefault()
    try {
      const result = await apiRequest(`/api/storefront/${slug}/orders/`, {
        anonymous: true,
        token: customerAccount?.access,
        method: 'POST',
        body: JSON.stringify({ ...customer, prescription: selectedPrescription || null, items: cart.map(({ product, quantity }) => ({ medication: product.id, quantity })) }),
      })
      setOrder(result)
      setCart([])
      setCheckoutOpen(false)
    } catch (requestError) { setError(requestError.message) }
  }

  function handleCustomerAccount(account) {
    localStorage.setItem(`pharmora.customer.${slug}`, JSON.stringify(account))
    setCustomerAccount(account)
    setCustomer((old) => ({
      ...old,
      full_name: account.user?.first_name ? `${account.user.first_name} ${account.user.last_name || ''}`.trim() : old.full_name,
      email: account.user?.email || old.email,
    }))
    setAccountOpen(false)
  }

  function updateQuantity(product, delta) {
    setCart((items) => {
      const existing = items.find((item) => item.product.id === product.id)
      if (!existing && delta > 0) return [...items, { product, quantity: 1 }]
      return items.map((item) => item.product.id === product.id ? { ...item, quantity: item.quantity + delta } : item).filter((item) => item.quantity > 0)
    })
  }

  const total = cart.reduce((sum, item) => sum + Number(item.product.unit_price) * item.quantity, 0)
  const requiresPrescription = cart.some(({ product }) => product.requires_prescription)
  const formatter = (value) => {
    try { return new Intl.NumberFormat(undefined, { style: 'currency', currency: store?.currency || 'KES', maximumFractionDigits: 0 }).format(Number(value) || 0) }
    catch { return new Intl.NumberFormat().format(Number(value) || 0) }
  }

  async function uploadPrescription(file) {
    if (!customerAccount?.access || !file) {
      setPrescriptionMessage('Sign in to upload a prescription.')
      return
    }
    const data = new FormData()
    data.append('document', file)
    try {
      const uploaded = await apiRequest(`/api/storefront/${slug}/prescriptions/`, { anonymous: true, token: customerAccount.access, method: 'POST', body: data })
      setPrescriptions((items) => [uploaded, ...items])
      setPrescriptionMessage('Prescription uploaded for pharmacy review. Prescription items can be ordered after approval.')
    } catch (requestError) { setPrescriptionMessage(requestError.message) }
  }

  if (loading && !store) return <div className="store-loading">Loading pharmacy storefront…</div>
  if (error && !store) return <div className="store-error"><a className="brand" href="/"><span className="brand-mark"><Activity size={20} /></span><span>pharmora<span className="brand-dot">.</span></span></a><h1>Store unavailable</h1><p>{error}</p><a href="/">Visit Pharmora</a></div>

  return <div className="storefront" style={{ '--store-primary': store?.primary_color || '#176B57', '--store-accent': store?.accent_color || '#F3B33D' }}>
    <header className="store-header"><a className="store-brand" href={`/store/${slug}`}>{store?.logo ? <img src={store.logo} alt="" /> : <span className="store-brand-icon"><Store size={20} /></span>}<strong>{store?.name}</strong></a><span className="store-location">{[store?.city, store?.county].filter(Boolean).join(', ')}</span><button className="store-account" onClick={() => setAccountOpen(true)}>{customerAccount?.user ? customerAccount.user.first_name || customerAccount.user.email : 'Sign in / create account'}</button><button className="store-cart" onClick={() => setCheckoutOpen(true)}><ShoppingBag size={18} /><span>Cart</span><b>{cart.reduce((sum, item) => sum + item.quantity, 0)}</b></button></header>
    <main>
      <section className="store-hero" style={store?.banner ? { backgroundImage: `linear-gradient(90deg, #112c25df, #112c2533), url(${store.banner})` } : undefined}><div><span className="store-kicker">{store?.tagline || 'YOUR LOCAL PHARMACY, ONLINE'}</span><h1>{store?.name}</h1><p>{store?.description || 'Browse our available products and place an order for pickup or delivery.'}</p><span className="store-fulfillment">{store?.accepts_pickup && 'Pickup'}{store?.accepts_pickup && store?.accepts_delivery && ' · '}{store?.accepts_delivery && 'Delivery'}</span></div></section>
      {error && <div className="store-inline-error">{error}</div>}
      {order && <section className="store-order-success"><span>Your order has been placed</span><strong>{order.order_number}</strong><p>Order status: {order.status}. Save this tracking code to follow your purchase.</p><a href={`/api/storefront/${slug}/orders/track/${order.tracking_token}/`} target="_blank" rel="noreferrer">Track order <ArrowRight size={15} /></a></section>}
      <section className="store-catalog"><div className="store-catalog-heading"><div><span className="store-kicker">SHOP THE PHARMACY</span><h2>Available products</h2></div><label className="store-search"><Search size={17} /><input placeholder="Search products" value={query} onChange={(event) => setQuery(event.target.value)} /></label></div><div className="store-filters"><button className={!category ? 'selected' : ''} onClick={() => setCategory('')}>All products</button>{categories.map((item) => <button className={category === item.name ? 'selected' : ''} key={item.slug} onClick={() => setCategory(item.name)}>{item.name}</button>)}</div><div className="store-product-grid">{visibleProducts.map((product) => <article className="store-product" key={product.id}><div className="store-product-image">{product.image ? <img src={product.image} alt={product.name} /> : <ShoppingBag size={28} />}{product.requires_prescription && <span>Prescription required</span>}</div><div className="store-product-info"><small>{product.category_name || product.brand_name}</small><h3>{product.name}</h3>{product.strength && <p>{product.strength}</p>}<div><strong>{formatter(product.unit_price)}</strong><span>{product.available_stock > 0 ? 'In stock' : 'Out of stock'}</span></div><button disabled={product.available_stock < 1} onClick={() => updateQuantity(product, 1)}><Plus size={15} /> Add to cart</button></div></article>)}{!loading && visibleProducts.length === 0 && <div className="store-empty">No available products match this selection.</div>}</div></section>
      <section className="store-contact"><div><h2>Visit {store?.name}</h2><p>{store?.address}{store?.city ? `, ${store.city}` : ''}</p></div><div>{store?.phone_number && <a href={`tel:${store.phone_number}`}>{store.phone_number}</a>}{store?.email && <a href={`mailto:${store.email}`}>{store.email}</a>}</div></section>
    </main><footer className="store-footer"><a className="brand" href="/"><span className="brand-mark"><Activity size={18} /></span><span>pharmora<span className="brand-dot">.</span></span></a><span>Online store powered by Pharmora</span></footer>
    {checkoutOpen && <div className="modal-backdrop" onClick={() => setCheckoutOpen(false)}><section className="checkout-modal" role="dialog" aria-modal="true" onClick={(event) => event.stopPropagation()}><button className="modal-close" onClick={() => setCheckoutOpen(false)} aria-label="Close checkout"><X /></button><span className="store-kicker">CHECKOUT</span><h2>Your order</h2>{cart.map(({ product, quantity }) => <div className="cart-line" key={product.id}><span><b>{product.name}</b><small>{quantity} × {formatter(product.unit_price)}</small></span><div><button onClick={() => updateQuantity(product, -1)} aria-label="Remove one"><Minus size={14} /></button><strong>{formatter(Number(product.unit_price) * quantity)}</strong></div></div>)}<div className="cart-total"><span>Total</span><strong>{formatter(total)}</strong></div>{requiresPrescription && <div className="prescription-checkout"><label>Approved prescription<select value={selectedPrescription} onChange={(event) => setSelectedPrescription(event.target.value)}><option value="">Select an approved prescription</option>{prescriptions.filter((item) => item.status === 'APPROVED').map((item) => <option key={item.id} value={item.id}>Prescription #{item.id}</option>)}</select></label><label>Upload prescription<input type="file" accept=".jpg,.jpeg,.png,.webp,.pdf" onChange={(event) => uploadPrescription(event.target.files?.[0])} /></label>{prescriptionMessage && <p>{prescriptionMessage}</p>}</div>}<form onSubmit={submitOrder} className="checkout-form"><label>Full name<input required value={customer.full_name} onChange={(event) => setCustomer({ ...customer, full_name: event.target.value })} /></label><label>Email<input type="email" value={customer.email} onChange={(event) => setCustomer({ ...customer, email: event.target.value })} /></label><label>Phone number<input required value={customer.phone_number} onChange={(event) => setCustomer({ ...customer, phone_number: event.target.value })} /></label><label>Fulfillment<select value={customer.fulfillment} onChange={(event) => setCustomer({ ...customer, fulfillment: event.target.value, payment_method: event.target.value === 'DELIVERY' ? 'CASH_ON_DELIVERY' : 'CASH' })}><option value="PICKUP" disabled={!store?.accepts_pickup}>Pickup</option><option value="DELIVERY" disabled={!store?.accepts_delivery}>Delivery</option></select></label>{customer.fulfillment === 'DELIVERY' && <label>Delivery address<input required value={customer.delivery_address} onChange={(event) => setCustomer({ ...customer, delivery_address: event.target.value })} /></label>}<button className="primary-button" type="submit" disabled={requiresPrescription && !selectedPrescription}>Place order · {formatter(total)} <ArrowRight size={16} /></button></form></section></div>}
    {accountOpen && <CustomerAccountDialog slug={slug} onClose={() => setAccountOpen(false)} onSuccess={handleCustomerAccount} />}
  </div>
}

function CustomerAccountDialog({ slug, onClose, onSuccess }) {
  const [mode, setMode] = useState('login')
  const [form, setForm] = useState({ email: '', password: '', first_name: '', last_name: '', phone_number: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      if (mode === 'register') {
        await apiRequest('/api/auth/register/', { anonymous: true, method: 'POST', body: JSON.stringify(form) })
      }
      const result = await apiRequest('/api/auth/customer/token/', { anonymous: true, method: 'POST', body: JSON.stringify({ email: form.email, password: form.password }) })
      onSuccess({ access: result.access, refresh: result.refresh, user: result.user })
    } catch (requestError) { setError(requestError.message) }
    finally { setBusy(false) }
  }

  return <div className="modal-backdrop" onClick={onClose}><form className="checkout-modal customer-account-modal" onSubmit={submit} onClick={(event) => event.stopPropagation()}><button type="button" className="modal-close" onClick={onClose} aria-label="Close account dialog"><X /></button><span className="store-kicker">CUSTOMER ACCOUNT</span><h2>{mode === 'login' ? 'Sign in' : 'Create an account'}</h2><div className="account-tabs"><button type="button" className={mode === 'login' ? 'selected' : ''} onClick={() => setMode('login')}>Sign in</button><button type="button" className={mode === 'register' ? 'selected' : ''} onClick={() => setMode('register')}>Create account</button></div>{mode === 'register' && <><label>First name<input required value={form.first_name} onChange={(event) => setForm({ ...form, first_name: event.target.value })} /></label><label>Last name<input required value={form.last_name} onChange={(event) => setForm({ ...form, last_name: event.target.value })} /></label><label>Phone number<input value={form.phone_number} onChange={(event) => setForm({ ...form, phone_number: event.target.value })} /></label></>}<label>Email<input type="email" required value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></label><label>Password<input type="password" required value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} /></label>{error && <div className="api-error" role="alert">{error}</div>}<button className="primary-button" disabled={busy}>{busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'} <ArrowRight size={15} /></button></form></div>
}
