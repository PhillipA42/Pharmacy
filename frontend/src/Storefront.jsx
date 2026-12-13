import { useEffect, useMemo, useState } from 'react'
import { Activity, ArrowRight, MapPin, Minus, Package, Phone, Plus, Search, ShoppingBag, Store, Truck, UserRound, X } from 'lucide-react'
import { apiRequest } from './api.js'

export default function Storefront({ slug }) {
  const [store, setStore] = useState(null)
  const [products, setProducts] = useState([])
  const [categories, setCategories] = useState([])
  const [category, setCategory] = useState('')
  const [query, setQuery] = useState('')
  const [sortBy, setSortBy] = useState('name')
  const [inStockOnly, setInStockOnly] = useState(false)
  const [prescriptionOnly, setPrescriptionOnly] = useState(false)
  const [cart, setCart] = useState([])
  const [selectedProduct, setSelectedProduct] = useState(null)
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
      apiRequest(`/api/storefront/${slug}/products/?in_stock=false`, { anonymous: true }),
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

  const visibleProducts = useMemo(() => {
    const searchTerm = query.trim().toLowerCase()
    const matches = products.filter((product) => {
      const matchCategory = !category || product.category_name === category || product.category === Number(category)
      const matchSearch = !searchTerm || [product.name, product.brand_name, product.generic_name, product.manufacturer].filter(Boolean).some((text) => text.toLowerCase().includes(searchTerm))
      const matchStock = !inStockOnly || Number(product.available_stock) > 0
      const matchPrescription = !prescriptionOnly || product.requires_prescription
      return matchCategory && matchSearch && matchStock && matchPrescription
    })

    if (sortBy === 'name') return matches.sort((first, second) => first.name.localeCompare(second.name))
    if (sortBy === 'price-low') return matches.sort((first, second) => Number(first.unit_price) - Number(second.unit_price))
    if (sortBy === 'price-high') return matches.sort((first, second) => Number(second.unit_price) - Number(first.unit_price))
    return matches
  }, [products, category, query, inStockOnly, prescriptionOnly, sortBy])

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
      if (delta > 0) {
        const available = Number(product.available_stock) || 0
        if (available < 1 || (existing && existing.quantity >= available)) return items
        if (!existing) return [...items, { product, quantity: 1 }]
      }
      return items.map((item) => item.product.id === product.id ? { ...item, quantity: item.quantity + delta } : item).filter((item) => item.quantity > 0)
    })
  }

  const total = cart.reduce((sum, item) => sum + Number(item.product.unit_price) * item.quantity, 0)
  const requiresPrescription = cart.some(({ product }) => product.requires_prescription)
  const theme = ['care', 'wellness', 'clinical'].includes(store?.theme) ? store.theme : 'care'
  const sections = store?.sections || {}
  const formatter = (value) => {
    try { return new Intl.NumberFormat(undefined, { style: 'currency', currency: store?.currency || 'KES', maximumFractionDigits: 0 }).format(Number(value) || 0) }
    catch { return new Intl.NumberFormat().format(Number(value) || 0) }
  }

  function chooseCategory(value) {
    setCategory(value)
    document.getElementById('shop')?.scrollIntoView({ behavior: 'smooth' })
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

  return <div className={`storefront storefront-theme-${theme}`} style={{ '--store-primary': store?.primary_color || '#176B57', '--store-accent': store?.accent_color || '#F3B33D' }}>
    <header className="store-header">
      <a className="store-brand" href={`/store/${slug}`}>
        {store?.logo ? <img src={store.logo} alt="" /> : <span className="store-brand-icon"><Store size={20} /></span>}
        <strong>{store?.name}</strong>
      </a>
      <span className="store-header-location"><MapPin size={15} />{[store?.city, store?.county].filter(Boolean).join(', ')}</span>
      <label className="store-search store-header-search"><Search size={17} /><input aria-label="Search products" placeholder="Search medicines and health products" value={query} onChange={(event) => setQuery(event.target.value)} /></label>
      <button className="store-account" onClick={() => setAccountOpen(true)}><UserRound size={17} /><span>{customerAccount?.user ? customerAccount.user.first_name || customerAccount.user.email : 'Sign in'}</span></button>
      <button className="store-cart" onClick={() => setCheckoutOpen(true)} disabled={!cart.length}><ShoppingBag size={18} /><span>Cart</span><b>{cart.reduce((sum, item) => sum + item.quantity, 0)}</b></button>
    </header>
    <nav className="store-navigation" aria-label="Store navigation">
      <a href="#shop">Shop all</a>
      {sections.categories !== false && categories.length > 0 && <a href="#categories">Shop by category</a>}
      <a href="#contact">Visit {store?.name}</a>
      <span>{store?.accepts_pickup && 'Pickup available'}{store?.accepts_pickup && store?.accepts_delivery && ' · '}{store?.accepts_delivery && 'Local delivery'}</span>
    </nav>
    <main className="storefront-main">
      <section className={`store-hero store-hero-${theme}`}>
        <div className="store-hero-copy">
          <span className="store-kicker">{store?.tagline || 'YOUR LOCAL PHARMACY, ONLINE'}</span>
          <h1>{store?.accepts_delivery ? 'Healthcare delivered to your doorstep' : 'Your local pharmacy, made easy'}</h1>
          <p>{store?.description || 'Shop trusted pharmacy essentials and get the care you need, close to home.'}</p>
          <div className="store-hero-actions">
            <a className="store-hero-primary" href="#shop">Shop products <ArrowRight size={16} /></a>
            {store?.phone_number && <a className="store-hero-secondary" href={`tel:${store.phone_number}`}><Phone size={15} /> Contact pharmacy</a>}
          </div>
          <div className="store-hero-fulfillment">
            {store?.accepts_pickup && <span><Package size={14} /> Pharmacy pickup</span>}
            {store?.accepts_delivery && <span><Truck size={14} /> Local delivery</span>}
          </div>
        </div>
        <div className="store-hero-visual">
          {store?.banner ? <img className="store-hero-image" src={store.banner} alt={`${store.name} storefront`} /> : products[0]?.image ? <img className="store-hero-image" src={products[0].image} alt="" /> : <div className="store-hero-art"><Store size={68} /><span>Care close to home</span></div>}
          <div className="store-hero-float"><span><ShoppingBag size={17} /></span><div><b>Browse the store</b><small>Products and services from {store?.name}</small></div></div>
        </div>
      </section>
      {error && <div className="store-inline-error">{error}</div>}
      {order && <section className="store-order-success"><span>Your order has been placed</span><strong>{order.order_number}</strong><p>Order status: {order.status}. Save this tracking code to follow your purchase.</p><a href={`/api/storefront/${slug}/orders/track/${order.tracking_token}/`} target="_blank" rel="noreferrer">Track order <ArrowRight size={15} /></a></section>}
      {sections.services !== false && <section className="store-service-strip" aria-label="Pharmacy services">
        <article className="store-service-card">
          <span className="store-service-icon"><Truck size={20} /></span>
          <div><small>ORDER OPTIONS</small><h3>Choose what works for you</h3><p>{store?.accepts_pickup && store?.accepts_delivery ? 'Choose pharmacy pickup or local delivery at checkout.' : store?.accepts_pickup ? 'Pharmacy pickup is available at checkout.' : store?.accepts_delivery ? 'Local delivery is available at checkout.' : 'Contact the pharmacy for ordering options.'}</p></div>
        </article>
        <article className="store-service-card store-service-contact">
          <span className="store-service-icon"><Phone size={20} /></span>
          <div><small>LOCAL PHARMACY</small><h3>Need a hand?</h3><p>Get in touch with {store?.name} for help with your order.</p><a href={store?.phone_number ? `tel:${store.phone_number}` : `mailto:${store?.email || ''}`}>{store?.phone_number || store?.email || 'View contact details'}</a></div>
        </article>
      </section>}
      <section className="store-catalog" id="shop">
        <div className="store-catalog-heading">
          <div><span className="store-kicker">SHOP THE PHARMACY</span><h2>Shop products</h2><p>{products.length} {products.length === 1 ? 'product' : 'products'} in this pharmacy catalog</p></div>
          <span className="store-live-count">{visibleProducts.length} shown</span>
        </div>
        {sections.categories !== false && categories.length > 0 && <section className="store-category-showcase" id="categories">
          <div className="store-section-heading"><div><span className="store-kicker">FIND WHAT YOU NEED</span><h2>Shop by category</h2></div><button type="button" onClick={() => chooseCategory('')}>View all products <ArrowRight size={14} /></button></div>
          <div className="store-category-grid">
            <button type="button" className={`store-category-card ${!category ? 'selected' : ''}`} onClick={() => chooseCategory('')} aria-pressed={!category}><span className="store-category-art"><Package size={23} /></span><b>All products</b></button>
            {categories.map((item, index) => <button type="button" className={`store-category-card tone-${index % 4} ${category === item.name ? 'selected' : ''}`} key={item.slug} onClick={() => chooseCategory(item.name)} aria-pressed={category === item.name}><span className="store-category-art">{item.name.slice(0, 1).toUpperCase()}</span><b>{item.name}</b></button>)}
          </div>
        </section>}
        <div className="store-shop-toolbar">
          <div className="store-shop-toggles" aria-label="Product filters">
            <button type="button" className={!inStockOnly && !prescriptionOnly ? 'selected' : ''} onClick={() => { setInStockOnly(false); setPrescriptionOnly(false) }}>All items</button>
            <button type="button" className={inStockOnly ? 'selected' : ''} onClick={() => setInStockOnly(!inStockOnly)}>In stock</button>
            <button type="button" className={prescriptionOnly ? 'selected' : ''} onClick={() => setPrescriptionOnly(!prescriptionOnly)}>Prescription</button>
          </div>
          <label className="store-sort">Sort by<select value={sortBy} onChange={(event) => setSortBy(event.target.value)}><option value="name">Name</option><option value="price-low">Price: low to high</option><option value="price-high">Price: high to low</option></select></label>
          <span className="store-result-count">{visibleProducts.length} shown</span>
        </div>
        <div className="store-product-grid">
          {visibleProducts.map((product) => <article className="store-product" key={product.id}>
            <div className="store-product-image">{product.image ? <img src={product.image} alt={product.name} /> : <ShoppingBag size={28} />}{product.requires_prescription && <span>Prescription required</span>}{Number(product.available_stock) < 1 && <span className="store-stock-badge">Out of stock</span>}</div>
            <div className="store-product-info">
              <small>{product.category_name || product.brand_name || 'Pharmacy product'}</small>
              <h3>{product.name}</h3>
              {product.strength && <p>{product.strength}{product.pack_size ? ` · ${product.pack_size}` : ''}</p>}
              <div><strong>{formatter(product.unit_price)}</strong><span>{Number(product.available_stock) > 0 ? `${product.available_stock} in stock` : 'Currently unavailable'}</span></div>
              <button type="button" className="store-product-details" onClick={() => setSelectedProduct(product)}>View details</button>
              <button type="button" disabled={Number(product.available_stock) < 1} onClick={() => updateQuantity(product, 1)}><Plus size={15} /> Add to cart</button>
            </div>
          </article>)}
          {!loading && visibleProducts.length === 0 && <div className="store-empty-state">
            <span><Store size={23} /></span>
            <h3>{products.length === 0 ? 'Products are coming soon' : 'No products match these filters'}</h3>
            <p>{products.length === 0 ? 'This pharmacy has not listed products for online ordering yet. Please check back soon.' : 'Try another search or clear your filters to see more products.'}</p>
            {products.length > 0 && <button type="button" onClick={() => { setCategory(''); setQuery(''); setInStockOnly(false); setPrescriptionOnly(false) }}>Clear filters</button>}
          </div>}
        </div>
      </section>
      <section className="store-contact" id="contact"><div><h2>Visit {store?.name}</h2><p>{store?.address}{store?.city ? `, ${store.city}` : ''}</p></div><div>{store?.phone_number && <a href={`tel:${store.phone_number}`}>{store.phone_number}</a>}{store?.email && <a href={`mailto:${store.email}`}>{store.email}</a>}</div></section>
    </main><footer className="store-footer"><a className="brand" href="/"><span className="brand-mark"><Activity size={18} /></span><span>pharmora<span className="brand-dot">.</span></span></a><span>Online store powered by Pharmora</span></footer>
    {selectedProduct && <div className="modal-backdrop" onClick={() => setSelectedProduct(null)}><section className="store-product-modal" role="dialog" aria-modal="true" aria-label={`${selectedProduct.name} details`} onClick={(event) => event.stopPropagation()}><button type="button" className="modal-close" onClick={() => setSelectedProduct(null)} aria-label="Close product details"><X /></button><div className="store-product-modal-image">{selectedProduct.image ? <img src={selectedProduct.image} alt={selectedProduct.name} /> : <ShoppingBag size={42} />}</div><span className="store-kicker">{selectedProduct.category_name || selectedProduct.brand_name || 'PHARMACY PRODUCT'}</span><h2>{selectedProduct.name}</h2>{selectedProduct.strength && <p className="store-product-modal-strength">{selectedProduct.strength}{selectedProduct.pack_size ? ` · ${selectedProduct.pack_size}` : ''}</p>}<p className="store-product-modal-description">{selectedProduct.description || 'Contact the pharmacy for more information about this product.'}</p><dl>{selectedProduct.manufacturer && <div><dt>Manufacturer</dt><dd>{selectedProduct.manufacturer}</dd></div>}{selectedProduct.dosage_form && <div><dt>Form</dt><dd>{selectedProduct.dosage_form.toLowerCase()}</dd></div>}<div><dt>Availability</dt><dd>{Number(selectedProduct.available_stock) > 0 ? `${selectedProduct.available_stock} in stock` : 'Currently unavailable'}</dd></div></dl>{selectedProduct.requires_prescription && <p className="store-product-rx-note">This product requires a prescription. Sign in to upload or select an approved prescription during checkout.</p>}<div className="store-product-modal-footer"><strong>{formatter(selectedProduct.unit_price)}</strong><button className="primary-button" type="button" disabled={Number(selectedProduct.available_stock) < 1} onClick={() => { updateQuantity(selectedProduct, 1); setSelectedProduct(null) }}><Plus size={15} /> Add to cart</button></div></section></div>}
    {checkoutOpen && <div className="modal-backdrop" onClick={() => setCheckoutOpen(false)}><section className="checkout-modal" role="dialog" aria-modal="true" onClick={(event) => event.stopPropagation()}><button className="modal-close" onClick={() => setCheckoutOpen(false)} aria-label="Close checkout"><X /></button><span className="store-kicker">CHECKOUT</span><h2>Your order</h2>{cart.map(({ product, quantity }) => <div className="cart-line" key={product.id}><span><b>{product.name}</b><small>{quantity} × {formatter(product.unit_price)}</small></span><div><button onClick={() => updateQuantity(product, -1)} aria-label={`Remove one ${product.name}`}><Minus size={14} /></button><strong>{formatter(Number(product.unit_price) * quantity)}</strong></div></div>)}<div className="cart-total"><span>Total</span><strong>{formatter(total)}</strong></div>{requiresPrescription && <div className="prescription-checkout"><label>Approved prescription<select value={selectedPrescription} onChange={(event) => setSelectedPrescription(event.target.value)}><option value="">Select an approved prescription</option>{prescriptions.filter((item) => item.status === 'APPROVED').map((item) => <option key={item.id} value={item.id}>Prescription #{item.id}</option>)}</select></label><label>Upload prescription<input type="file" accept=".jpg,.jpeg,.png,.webp,.pdf" onChange={(event) => uploadPrescription(event.target.files?.[0])} /></label>{prescriptionMessage && <p>{prescriptionMessage}</p>}</div>}<form onSubmit={submitOrder} className="checkout-form"><label>Full name<input required value={customer.full_name} onChange={(event) => setCustomer({ ...customer, full_name: event.target.value })} /></label><label>Email<input type="email" value={customer.email} onChange={(event) => setCustomer({ ...customer, email: event.target.value })} /></label><label>Phone number<input required value={customer.phone_number} onChange={(event) => setCustomer({ ...customer, phone_number: event.target.value })} /></label><label>Fulfillment<select value={customer.fulfillment} onChange={(event) => setCustomer({ ...customer, fulfillment: event.target.value, payment_method: event.target.value === 'DELIVERY' ? 'CASH_ON_DELIVERY' : 'CASH' })}><option value="PICKUP" disabled={!store?.accepts_pickup}>Pickup</option><option value="DELIVERY" disabled={!store?.accepts_delivery}>Delivery</option></select></label>{customer.fulfillment === 'DELIVERY' && <label>Delivery address<input required value={customer.delivery_address} onChange={(event) => setCustomer({ ...customer, delivery_address: event.target.value })} /></label>}<button className="primary-button" type="submit" disabled={!cart.length || (requiresPrescription && !selectedPrescription)}>Place order · {formatter(total)} <ArrowRight size={16} /></button></form></section></div>}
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
