import { useEffect, useMemo, useRef, useState } from 'react'
import { Activity, ArrowRight, ClipboardCheck, Facebook, FileText, HeartPulse, Instagram, MapPin, Menu, Minus, Package, Phone, Plus, Search, ShieldCheck, ShoppingBag, Store, Stethoscope, Truck, UserRound, X } from 'lucide-react'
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
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const prescriptionInput = useRef(null)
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
    document.body.classList.add('storefront-active')
    return () => document.body.classList.remove('storefront-active')
  }, [])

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
    if (!store) return
    setCustomer((current) => {
      const fulfillment = current.fulfillment === 'PICKUP' && store.accepts_pickup
        ? 'PICKUP'
        : current.fulfillment === 'DELIVERY' && store.accepts_delivery
          ? 'DELIVERY'
          : store.accepts_pickup
            ? 'PICKUP'
            : store.accepts_delivery
              ? 'DELIVERY'
              : current.fulfillment
      return {
        ...current,
        fulfillment,
        payment_method: current.payment_method === 'MPESA'
          ? 'MPESA'
          : fulfillment === 'DELIVERY' ? 'CASH_ON_DELIVERY' : 'CASH',
      }
    })
  }, [store?.accepts_delivery, store?.accepts_pickup])

  useEffect(() => {
    if (!store) return
    const previousTitle = document.title
    let descriptionMeta = document.querySelector('meta[name="description"]')
    const createdDescriptionMeta = !descriptionMeta
    const previousDescription = descriptionMeta?.getAttribute('content')
    if (!descriptionMeta) {
      descriptionMeta = document.createElement('meta')
      descriptionMeta.name = 'description'
      document.head.appendChild(descriptionMeta)
    }

    document.title = `${store.name} | Online Pharmacy & Healthcare`
    descriptionMeta.content = (store.description || `Shop pharmacy products and services from ${store.name}.`).slice(0, 160)

    return () => {
      document.title = previousTitle
      if (createdDescriptionMeta) descriptionMeta.remove()
      else if (previousDescription === null) descriptionMeta.removeAttribute('content')
      else descriptionMeta.content = previousDescription
    }
  }, [store?.name, store?.description])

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
      if (delta > 0 && !store?.accepts_delivery && !store?.accepts_pickup) return items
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
  const orderingEnabled = Boolean(store?.accepts_delivery || store?.accepts_pickup)
  const theme = ['professional', 'luxury', 'care', 'wellness', 'clinical', 'clinical_care', 'digital_pharmacy', 'simple'].includes(store?.theme) ? store.theme : 'professional'
  const isProfessional = theme === 'professional'
  const isLuxury = theme === 'luxury'
  const isClinicalCare = theme === 'clinical_care'
  const isDigitalPharmacy = theme === 'digital_pharmacy'
  const isCare = theme === 'care'
  const isWellness = theme === 'wellness'
  const isCleanClinical = theme === 'clinical'
  const isSimple = theme === 'simple'
  const hasExpandedFooter = isProfessional || isLuxury || isClinicalCare || isDigitalPharmacy || isWellness || isCleanClinical
  const sections = store?.sections || {}
  const configuredClinicalServices = Array.isArray(store?.details?.clinical_services) ? store.details.clinical_services.filter((service) => typeof service === 'string') : []
  const hasMedicalSupplyCategory = categories.some((item) => /medical|equipment|suppl(y|ies)/i.test(item.name))
  const clinicalServices = [
    { title: 'Prescription management', description: 'Submit prescriptions securely for review by pharmacy staff.', icon: ClipboardCheck, href: '#prescriptions' },
    { title: 'Medication guidance', description: 'Contact the pharmacy team for help with medication questions.', icon: HeartPulse, href: '#contact' },
    ...(hasMedicalSupplyCategory ? [{ title: 'Medical supplies', description: 'Browse medical equipment and supplies available in the pharmacy catalog.', icon: Package, href: '#categories' }] : []),
  ]
  const clinicalServiceNames = new Set(clinicalServices.map(({ title }) => title.toLowerCase()))
  for (const title of configuredClinicalServices) {
    const normalizedTitle = title.trim().toLowerCase()
    if (!normalizedTitle || clinicalServiceNames.has(normalizedTitle)) continue
    clinicalServiceNames.add(normalizedTitle)
    clinicalServices.push({ title, description: 'Contact the pharmacy to learn more about this service.', icon: Stethoscope, href: '#contact' })
  }
  const featuredBrands = [...new Set(products.flatMap((product) => [product.brand_name, product.manufacturer]).filter(Boolean))].slice(0, 8)
  const hasEditorial = Boolean(store?.details?.editorial_title || store?.details?.editorial_description)
  const featuredProducts = products.filter((product) => Number(product.available_stock) > 0).slice(0, 4)
  const bestsellerProducts = products
    .filter((product) => Number(product.available_stock) > 0 && Number(product.orders_count) > 0)
    .sort((first, second) => Number(second.orders_count) - Number(first.orders_count))
    .slice(0, 4)
  const formatter = (value) => {
    if (isProfessional && (store?.currency || 'KES').toUpperCase() === 'KES') {
      return `KSh ${new Intl.NumberFormat('en-KE', { maximumFractionDigits: 0 }).format(Number(value) || 0)}`
    }
    try { return new Intl.NumberFormat(isProfessional ? 'en-KE' : undefined, { style: 'currency', currency: store?.currency || 'KES', currencyDisplay: isProfessional ? 'narrowSymbol' : 'symbol', maximumFractionDigits: 0 }).format(Number(value) || 0) }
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

  function beginPrescriptionUpload() {
    if (!customerAccount?.access) {
      setPrescriptionMessage('Sign in or create a customer account to securely upload a prescription.')
      setAccountOpen(true)
      return
    }
    prescriptionInput.current?.click()
  }

  if (loading && !store) return <div className="store-loading">Loading pharmacy storefront…</div>
  if (error && !store) return <div className="store-error"><a className="brand" href="/"><span className="brand-mark"><Activity size={20} /></span><span>pharmora<span className="brand-dot">.</span></span></a><h1>Store unavailable</h1><p>{error}</p><p className="store-error-help">A pharmacy storefront is visible after its owner publishes it. If you manage this pharmacy, <a href="/dashboard">sign in to check its publishing status.</a></p><a href="/">Visit Pharmora</a></div>

  return <div className={`storefront storefront-theme-${theme}`} style={{ '--store-primary': store?.primary_color || (isProfessional ? '#087F5B' : isLuxury ? '#163D32' : isClinicalCare ? '#1976D2' : isDigitalPharmacy ? '#0F9D9A' : '#176B57'), '--store-accent': store?.accent_color || (isProfessional ? '#D1FAE5' : isLuxury ? '#C5A46D' : isClinicalCare ? '#14B8A6' : isDigitalPharmacy ? '#8B5CF6' : '#F3B33D'), '--store-secondary': isLuxury ? '#C5A46D' : isClinicalCare ? '#12345B' : isDigitalPharmacy ? '#172554' : '#064E3B' }}>
    <header className="store-header">
      <a className="store-brand" href={`/store/${slug}`}>
        {store?.logo ? <img src={store.logo} alt="" /> : <span className="store-brand-icon"><Store size={20} /></span>}
        <strong>{store?.name}</strong>
      </a>
      <span className="store-header-location"><MapPin size={15} />{[store?.city, store?.county].filter(Boolean).join(', ')}</span>
      <label className="store-search store-header-search"><Search size={17} /><input aria-label="Search products" placeholder="Search medicines and health products" value={query} onChange={(event) => setQuery(event.target.value)} /></label>
      <button className="store-account" aria-label="Customer account" onClick={() => setAccountOpen(true)}><UserRound size={17} /><span>{customerAccount?.user ? customerAccount.user.first_name || customerAccount.user.email : 'Sign in'}</span></button>
      <button className="store-cart" aria-label={`Shopping bag, ${cart.reduce((sum, item) => sum + item.quantity, 0)} items`} onClick={() => setCheckoutOpen(true)} disabled={!cart.length}><ShoppingBag size={18} /><span>Cart</span><b>{cart.reduce((sum, item) => sum + item.quantity, 0)}</b></button>
      <button className="store-menu-toggle" type="button" aria-label={mobileMenuOpen ? 'Close navigation' : 'Open navigation'} aria-expanded={mobileMenuOpen} onClick={() => setMobileMenuOpen((open) => !open)}><Menu size={19} /></button>
    </header>
    <nav className={`store-navigation ${mobileMenuOpen ? 'is-open' : ''}`} aria-label="Store navigation">
      <a href={`/store/${slug}`} onClick={() => setMobileMenuOpen(false)}>Home</a>
      <a href="#shop" onClick={() => setMobileMenuOpen(false)}>Shop</a>
      {isDigitalPharmacy
        ? <>
          {sections.services !== false && <a href="#digital-services" onClick={() => setMobileMenuOpen(false)}>Services</a>}
          <a href="#prescriptions" onClick={() => setMobileMenuOpen(false)}>Prescriptions</a>
          {sections.categories !== false && categories.length > 0 && <a href="#digital-collections" onClick={() => setMobileMenuOpen(false)}>Collections</a>}
          <a href="#how-it-works" onClick={() => setMobileMenuOpen(false)}>How it works</a>
          <a href="#about" onClick={() => setMobileMenuOpen(false)}>About</a>
        </>
        : isClinicalCare
        ? <>
          <a href="#health-services" onClick={() => setMobileMenuOpen(false)}>Health Services</a>
          <a href="#prescriptions" onClick={() => setMobileMenuOpen(false)}>Prescription Services</a>
          {sections.categories !== false && categories.length > 0 && <a href="#categories" onClick={() => setMobileMenuOpen(false)}>Categories</a>}
          <a href="#about" onClick={() => setMobileMenuOpen(false)}>About Us</a>
        </>
        : <>
          {sections.categories !== false && categories.length > 0 && <a href="#categories" onClick={() => setMobileMenuOpen(false)}>Categories</a>}
          <a href={isLuxury ? '#brand-story' : '#about'} onClick={() => setMobileMenuOpen(false)}>About</a>
        </>}
      <a href="#contact" onClick={() => setMobileMenuOpen(false)}>Contact</a>
      <span>{store?.accepts_pickup && 'Pickup available'}{store?.accepts_pickup && store?.accepts_delivery && ' · '}{store?.accepts_delivery && 'Local delivery'}</span>
    </nav>
    <main className="storefront-main">
      <section className={`store-hero store-hero-${theme}`} id={isLuxury || isClinicalCare || isDigitalPharmacy || isWellness ? undefined : 'about'}>
        <div className="store-hero-copy">
          <span className="store-kicker">{store?.tagline || 'YOUR LOCAL PHARMACY, ONLINE'}</span>
          <h1>{isLuxury ? 'Elevating Your Everyday Wellness.' : isClinicalCare ? 'Healthcare You Can Trust. Care You Deserve.' : isDigitalPharmacy ? <>Healthcare, <em>Reimagined for You.</em></> : isProfessional ? 'Your Health, Our Priority.' : isCare ? 'Care close to home.' : isWellness ? 'Wellness, thoughtfully made simple.' : isCleanClinical ? 'Clear care for the whole family.' : isSimple ? 'Your pharmacy, simply online.' : store?.accepts_delivery ? 'Healthcare delivered to your doorstep' : 'Your local pharmacy, made easy'}</h1>
          <p>{store?.description || (isLuxury ? 'Discover carefully selected healthcare and wellness essentials from your trusted pharmacy.' : isClinicalCare ? 'Explore healthcare essentials, submit prescriptions securely, and contact your pharmacy team for support.' : isDigitalPharmacy ? 'Discover healthcare essentials, manage prescriptions, and order with convenient digital pharmacy services.' : 'Shop trusted pharmacy essentials and get the care you need, close to home.')}</p>
          <div className="store-hero-actions">
            <a className="store-hero-primary" href="#shop">{isLuxury ? 'Explore Collection' : isClinicalCare ? 'Shop Healthcare Products' : isDigitalPharmacy ? 'Explore the pharmacy' : isProfessional ? 'Shop Now' : isSimple ? 'Browse products' : isWellness ? 'Explore wellness' : isCare ? 'Shop local essentials' : isCleanClinical ? 'Browse healthcare' : 'Shop products'} <ArrowRight size={16} /></a>
            {isDigitalPharmacy
              ? <a className="store-hero-secondary" href={sections.services !== false ? '#digital-services' : '#prescriptions'}>{sections.services !== false ? 'Discover digital services' : 'Prescription services'}</a>
              : isClinicalCare
              ? <a className="store-hero-secondary" href="#prescriptions"><FileText size={15} /> Prescription Services</a>
              : isLuxury
              ? <a className="store-hero-secondary" href="#brand-story">Discover Our Pharmacy</a>
              : (isProfessional || isWellness || isCleanClinical || isSimple) && sections.categories !== false && categories.length > 0
              ? <a className="store-hero-secondary" href="#categories">Explore Categories <ArrowRight size={15} /></a>
              : store?.phone_number && <a className="store-hero-secondary" href={`tel:${store.phone_number}`}><Phone size={15} /> Contact pharmacy</a>}
          </div>
          <div className="store-hero-fulfillment">
            {store?.accepts_pickup && <span><Package size={14} /> Pharmacy pickup</span>}
            {store?.accepts_delivery && <span><Truck size={14} /> Local delivery</span>}
          </div>
        </div>
        <div className="store-hero-visual">
          {isDigitalPharmacy
            ? <div className="store-digital-visual">
              {store?.banner || products[0]?.image
                ? <img className="store-digital-photo" src={store?.banner || products[0].image} alt={store?.banner ? `${store.name} pharmacy` : products[0].name} />
                : <div className="store-digital-illustration" aria-hidden="true">
                  <div className="store-digital-orbit store-digital-orbit-one"><HeartPulse size={27} /></div>
                  <div className="store-digital-orbit store-digital-orbit-two"><Package size={23} /></div>
                  <div className="store-digital-main-card"><span>PHARMACY, CONNECTED</span><strong>Care that moves with you.</strong><small>Explore products and services in one place.</small><i><ArrowRight size={17} /></i></div>
                  <div className="store-digital-float store-digital-float-one"><ShieldCheck size={16} /> Trusted care</div>
                  <div className="store-digital-float store-digital-float-two"><Truck size={16} /> Order tracking</div>
                </div>}
            </div>
            : store?.banner ? <img className="store-hero-image" src={store.banner} alt={`${store.name} storefront`} /> : products[0]?.image ? <img className="store-hero-image" src={products[0].image} alt="" /> : <div className="store-hero-art"><Store size={68} /><span>{isLuxury ? 'Thoughtfully selected wellness' : isClinicalCare ? 'Healthcare services and pharmacy essentials' : 'Care close to home'}</span></div>}
          {isProfessional && <span className="store-hero-badge"><Activity size={13} /> Trusted local pharmacy</span>}
          <div className="store-hero-float"><span><ShoppingBag size={17} /></span><div><b>{isProfessional ? 'Shop with confidence' : isLuxury ? 'Thoughtfully selected' : 'Browse the store'}</b><small>Products and services from {store?.name}</small></div></div>
        </div>
      </section>
      {isCare && sections.services !== false && <section className="store-care-home" aria-labelledby="care-home-heading">
        <div className="store-care-home-intro">
          <span className="store-kicker">YOUR NEIGHBORHOOD PHARMACY</span>
          <h2 id="care-home-heading">Everyday care, right around the corner.</h2>
          <p>Shop your local pharmacy’s catalog and choose the order option that works for you.</p>
        </div>
        <div className="store-care-home-options">
          {store?.accepts_pickup && <a href="#shop"><span><Package size={18} /></span><b>Pick up in store</b><small>Order online and collect from {store?.name}.</small><ArrowRight size={15} /></a>}
          {store?.accepts_delivery && <a href="#shop"><span><Truck size={18} /></span><b>Local delivery</b><small>Choose delivery for your pharmacy essentials.</small><ArrowRight size={15} /></a>}
          {(store?.phone_number || store?.email) && <a href={store?.phone_number ? `tel:${store.phone_number}` : `mailto:${store.email}`}><span><Phone size={18} /></span><b>Talk to the team</b><small>Get help from your neighborhood pharmacy.</small><ArrowRight size={15} /></a>}
        </div>
      </section>}
      {isWellness && <section className="store-wellness-home" id="about" aria-labelledby="wellness-home-heading">
        <div className="store-wellness-story">
          <span className="store-kicker">WELLNESS, AT YOUR PACE</span>
          <h2 id="wellness-home-heading">Small choices. Better everyday routines.</h2>
          <p>{store?.description || 'Explore wellness essentials and thoughtful pharmacy care, selected for everyday life.'}</p>
          <a href={sections.categories !== false && categories.length > 0 ? '#categories' : '#shop'}>{sections.categories !== false && categories.length > 0 ? 'Explore collections' : 'Shop essentials'} <ArrowRight size={15} /></a>
        </div>
        <div className="store-wellness-visual">
          {store?.banner || products.find((product) => product.image)?.image
            ? <img src={store?.banner || products.find((product) => product.image)?.image} alt={store?.banner ? `${store.name} wellness collection` : 'Featured pharmacy product'} />
            : <div className="store-wellness-art" aria-hidden="true"><span>wellbeing</span><i /><i /><i /></div>}
          <span className="store-wellness-image-caption">Thoughtful essentials from {store?.name}</span>
        </div>
      </section>}
      {isWellness && sections.categories !== false && categories.length > 0 && <section className="store-wellness-collections" id="categories" aria-labelledby="wellness-collections-heading">
        <div className="store-section-heading"><div><span className="store-kicker">SHOP BY ROUTINE</span><h2 id="wellness-collections-heading">Find your everyday essentials</h2></div><button type="button" onClick={() => chooseCategory('')}>View all products <ArrowRight size={14} /></button></div>
        <div className="store-wellness-collection-grid">
          {categories.slice(0, 4).map((item, index) => {
            const image = products.find((product) => product.category_name === item.name && product.image)?.image
            return <button type="button" className={`store-wellness-collection tone-${index % 4}`} key={item.slug} onClick={() => chooseCategory(item.name)} aria-pressed={category === item.name}>
              <span>{image ? <img src={image} alt="" /> : <i>{item.name.slice(0, 1).toUpperCase()}</i>}</span>
              <b>{item.name}</b>
              <small>Explore collection <ArrowRight size={13} /></small>
            </button>
          })}
        </div>
      </section>}
      {isCleanClinical && <section className="store-family-care-layout" id="categories" aria-labelledby="family-care-heading">
        <div className="store-family-care-copy">
          <span className="store-kicker">A CLEARER WAY TO SHOP</span>
          <h2 id="family-care-heading">Find what you need, with pharmacy support close by.</h2>
          <p>Browse the pharmacy catalog, check availability, and get in touch with the team when you need help.</p>
          {(store?.phone_number || store?.email) && <a href={store?.phone_number ? `tel:${store.phone_number}` : `mailto:${store.email}`}><Phone size={15} /> Contact the pharmacy</a>}
        </div>
        <div className="store-family-care-links">
          {sections.categories !== false && categories.slice(0, 4).map((item, index) => <button type="button" key={item.slug} onClick={() => chooseCategory(item.name)}><span>{String(index + 1).padStart(2, '0')}</span><b>{item.name}</b><ArrowRight size={15} /></button>)}
          {(store?.accepts_pickup || store?.accepts_delivery) && <div><Truck size={17} /><span><b>Order options</b><small>{store?.accepts_pickup && store?.accepts_delivery ? 'Pickup and local delivery' : store?.accepts_pickup ? 'Pharmacy pickup' : 'Local delivery'}</small></span></div>}
        </div>
      </section>}
      {isSimple && sections.categories !== false && categories.length > 0 && <section className="store-simple-shortcuts" id="categories" aria-labelledby="simple-shortcuts-heading">
        <div><span className="store-kicker">START HERE</span><h2 id="simple-shortcuts-heading">What are you looking for?</h2></div>
        <div className="store-simple-shortcut-list">
          {categories.slice(0, 5).map((item) => <button type="button" key={item.slug} onClick={() => chooseCategory(item.name)}>{item.name}<ArrowRight size={14} /></button>)}
          <button type="button" onClick={() => chooseCategory('')}>Browse everything<ArrowRight size={14} /></button>
        </div>
      </section>}
      {error && <div className="store-inline-error">{error}</div>}
      {!orderingEnabled && <div className="store-inline-error">This pharmacy is not accepting online orders right now. Contact the pharmacy for current ordering options.</div>}
      {order && <section className="store-order-success"><span>Your order has been placed</span><strong>{order.order_number}</strong><p>Order status: {order.status}. {order.payment_method === 'MPESA' ? order.payment_message || 'Approve the M-Pesa request on your phone, then track your payment status.' : 'Save your tracking link to follow your purchase.'}</p><a href={`/store/${slug}/track/${order.tracking_token}`}>Track order <ArrowRight size={15} /></a></section>}
      {isDigitalPharmacy && sections.services !== false && <section className="store-digital-services" id="digital-services" aria-labelledby="digital-services-heading">
        <div className="store-section-heading"><div><span className="store-kicker">EVERYTHING IN ONE PLACE</span><h2 id="digital-services-heading">Digital pharmacy services</h2></div></div>
        <div className="store-digital-service-grid">
          <a href="#shop"><span><ShoppingBag size={20} /></span><b>Online ordering</b><small>Browse the pharmacy catalog and order online.</small></a>
          <a href="#prescriptions"><span><FileText size={20} /></span><b>Prescription submissions</b><small>Submit prescriptions securely for pharmacy review.</small></a>
          <a href="#how-it-works"><span><Activity size={20} /></span><b>Order tracking</b><small>Get a private tracking link after placing your order.</small></a>
          {(store?.accepts_delivery || store?.accepts_pickup) && <a href="#how-it-works"><span><Truck size={20} /></span><b>Delivery & pickup</b><small>{store?.accepts_delivery && store?.accepts_pickup ? 'Choose delivery or pickup at checkout.' : store?.accepts_delivery ? 'Local delivery is available at checkout.' : 'Pharmacy pickup is available at checkout.'}</small></a>}
          <button type="button" onClick={() => setAccountOpen(true)}><span><UserRound size={20} /></span><b>Customer account</b><small>Sign in or create an account for customer services.</small></button>
        </div>
      </section>}
      {isDigitalPharmacy && sections.categories !== false && categories.length > 0 && <section className="store-digital-discovery" aria-labelledby="digital-discovery-heading">
        <div className="store-section-heading"><div><span className="store-kicker">FIND YOUR NEXT ESSENTIAL</span><h2 id="digital-discovery-heading">Product discovery</h2><p>Search products or jump into a pharmacy category.</p></div><a href="#shop">Browse all products <ArrowRight size={14} /></a></div>
        <div className="store-digital-category-pills">
          {categories.slice(0, 6).map((item) => <button key={item.slug} type="button" onClick={() => chooseCategory(item.name)}>{item.name}<ArrowRight size={13} /></button>)}
        </div>
      </section>}
      {isDigitalPharmacy && sections.categories !== false && categories.length > 0 && <section className="store-digital-collections" id="digital-collections" aria-labelledby="digital-collections-heading">
        <div className="store-section-heading"><div><span className="store-kicker">CURATED FOR YOUR HEALTH</span><h2 id="digital-collections-heading">Featured collections</h2></div><button type="button" onClick={() => chooseCategory('')}>View all products <ArrowRight size={14} /></button></div>
        <div className="store-digital-collection-grid">
          {categories.slice(0, 4).map((item, index) => {
            const image = products.find((product) => product.category_name === item.name && product.image)?.image
            return <button type="button" className={`store-digital-collection-card tone-${index % 4}`} key={item.slug} onClick={() => chooseCategory(item.name)}>
              <span>{image ? <img src={image} alt="" /> : <Package size={28} />}</span>
              <b>{item.name}</b><small>Explore collection <ArrowRight size={13} /></small>
            </button>
          })}
        </div>
      </section>}
      {isDigitalPharmacy && <section className="store-digital-steps" id="how-it-works" aria-labelledby="digital-steps-heading">
        <div className="store-section-heading"><div><span className="store-kicker">SIMPLE FROM START TO FINISH</span><h2 id="digital-steps-heading">How ordering works</h2></div></div>
        <div className="store-digital-step-grid">
          <article><span>01</span><h3>Find your products</h3><p>Search the pharmacy catalog or explore categories to find what you need.</p></article>
          <article><span>02</span><h3>Place your order</h3><p>Add items to your cart, provide your details, and submit your order securely.</p></article>
          <article><span>03</span><h3>Receive or collect</h3><p>{store?.accepts_delivery && store?.accepts_pickup ? 'Choose delivery or pharmacy pickup, then use your tracking link for updates.' : store?.accepts_delivery ? 'Choose local delivery, then use your tracking link for updates.' : store?.accepts_pickup ? 'Collect from the pharmacy and use your tracking link for updates.' : 'The pharmacy team will contact you about the next steps.'}</p></article>
        </div>
      </section>}
      {isDigitalPharmacy && <section className="store-digital-trust" id="about" aria-labelledby="digital-trust-heading">
        <div className="store-digital-trust-copy"><span className="store-kicker">CARE WITH A HUMAN CONNECTION</span><h2 id="digital-trust-heading">Digital convenience.<br />Pharmacy care you know.</h2><p>Talk to {store?.name} for help with products, orders, and pharmacy services.</p></div>
        <div className="store-digital-trust-cards">
          <article><span><Phone size={18} /></span><b>Talk to the pharmacy</b>{store?.phone_number && <a href={`tel:${store.phone_number}`}>{store.phone_number}</a>}{store?.email && <a href={`mailto:${store.email}`}>{store.email}</a>}{!store?.phone_number && !store?.email && <small>Visit or contact the pharmacy for support.</small>}</article>
          <article><span><MapPin size={18} /></span><b>Find your pharmacy</b><small>{[store?.address, store?.city, store?.county].filter(Boolean).join(', ') || 'Contact the pharmacy for location details.'}</small></article>
          {store?.license_number && <article><span><ShieldCheck size={18} /></span><b>Pharmacy license</b><small>{store.license_number}</small></article>}
        </div>
      </section>}
      {(isProfessional || isLuxury) && sections.categories !== false && categories.length > 0 && <section className={`store-category-showcase ${isLuxury ? 'store-luxury-collections' : 'store-professional-categories'}`} id="categories">
        <div className="store-section-heading"><div><span className="store-kicker">{isLuxury ? 'CURATED FOR YOUR WELLBEING' : 'FIND WHAT YOU NEED'}</span><h2>{isLuxury ? 'Featured collections' : 'Shop by category'}</h2></div><button type="button" onClick={() => chooseCategory('')}>View all products <ArrowRight size={14} /></button></div>
        <div className="store-category-grid">
          {categories.map((item, index) => {
            const categoryImage = products.find((product) => product.category_name === item.name && product.image)?.image
            return <button type="button" className={`store-category-card ${isLuxury ? `store-luxury-collection-card ${categoryImage ? 'has-image' : ''}` : `tone-${index % 4}`} ${category === item.name ? 'selected' : ''}`} key={item.slug} onClick={() => chooseCategory(item.name)} aria-pressed={category === item.name}>
              {isLuxury
                ? <><span className="store-luxury-collection-image">{categoryImage ? <img src={categoryImage} alt="" /> : <Package size={28} />}</span><span className="store-luxury-collection-copy"><small>COLLECTION</small><b>{item.name}</b></span></>
                : <><span className="store-category-art">{item.name.slice(0, 1).toUpperCase()}</span><b>{item.name}</b></>}
            </button>
          })}
        </div>
      </section>}
      {isClinicalCare && sections.services !== false && <section className="store-clinical-services" id="health-services" aria-labelledby="clinical-services-heading">
        <div className="store-section-heading"><div><span className="store-kicker">CARE BEYOND THE COUNTER</span><h2 id="clinical-services-heading">Healthcare services</h2></div></div>
        <div className="store-clinical-service-grid">
          {clinicalServices.map(({ title, description, icon: Icon, href }) => <a className="store-clinical-service-card" href={href} key={title}>
            <span><Icon size={21} /></span><h3>{title}</h3><p>{description}</p><b>Learn more <ArrowRight size={14} /></b>
          </a>)}
          {(store?.accepts_pickup || store?.accepts_delivery) && <article className="store-clinical-service-card">
            <span><Truck size={21} /></span><h3>Convenient fulfillment</h3>
            <p>{store?.accepts_pickup && store?.accepts_delivery ? 'Choose pharmacy pickup or local delivery at checkout.' : store?.accepts_pickup ? 'Pharmacy pickup is available for your orders.' : 'Local delivery is available for your orders.'}</p>
            <b>Order options <ArrowRight size={14} /></b>
          </article>}
        </div>
      </section>}
      {isClinicalCare && sections.categories !== false && categories.length > 0 && <section className="store-category-showcase store-clinical-categories" id="categories">
        <div className="store-section-heading"><div><span className="store-kicker">CLEARLY ORGANIZED CARE</span><h2>Shop by category</h2></div><button type="button" onClick={() => chooseCategory('')}>View all products <ArrowRight size={14} /></button></div>
        <div className="store-category-grid">
          {categories.map((item, index) => <button type="button" className={`store-category-card tone-${index % 4} ${category === item.name ? 'selected' : ''}`} key={item.slug} onClick={() => chooseCategory(item.name)} aria-pressed={category === item.name}>
            <span className="store-category-art"><Package size={23} /></span><b>{item.name}</b>
          </button>)}
        </div>
      </section>}
      {(isClinicalCare || isDigitalPharmacy) && <section className={`store-clinical-prescriptions ${isDigitalPharmacy ? 'store-digital-prescriptions' : ''}`} id="prescriptions" aria-labelledby="clinical-prescriptions-heading">
        <div className="store-clinical-prescription-icon"><FileText size={27} /></div>
        <div className="store-clinical-prescription-copy">
          <span className="store-kicker">PRESCRIPTION SERVICES</span>
          <h2 id="clinical-prescriptions-heading">Need to submit a prescription?</h2>
          <p>Upload your prescription securely for pharmacy review. Sign in to see the review status of prescriptions you have submitted.</p>
          <p className="store-clinical-privacy"><ShieldCheck size={16} /> Prescription files are private and accessible only to you and authorized pharmacy personnel.</p>
          {customerAccount?.access && prescriptions.length > 0 && <ul className="store-clinical-prescription-list" aria-label="Your prescription review statuses">
            {prescriptions.slice(0, 5).map((prescription) => <li key={prescription.id}>Prescription #{prescription.id}<span>{prescription.status?.toLowerCase().replaceAll('_', ' ') || 'submitted'}</span></li>)}
          </ul>}
          {prescriptionMessage && <p className="store-clinical-upload-message" role="status">{prescriptionMessage}</p>}
        </div>
        <button className="store-clinical-upload-button" type="button" onClick={beginPrescriptionUpload}><FileText size={17} /> Upload Prescription</button>
        <input ref={prescriptionInput} type="file" accept=".jpg,.jpeg,.png,.webp,.pdf" aria-label="Choose prescription file" hidden onChange={(event) => {
          const file = event.target.files?.[0]
          event.target.value = ''
          if (file) uploadPrescription(file)
        }} />
      </section>}
      {isProfessional && sections.services !== false && <section className="store-service-strip" aria-label="Pharmacy services">
        <article className="store-service-card">
          <span className="store-service-icon"><Truck size={20} /></span>
          <div><small>ORDER OPTIONS</small><h3>Choose what works for you</h3><p>{store?.accepts_pickup && store?.accepts_delivery ? 'Choose pharmacy pickup or local delivery at checkout.' : store?.accepts_pickup ? 'Pharmacy pickup is available at checkout.' : store?.accepts_delivery ? 'Local delivery is available at checkout.' : 'Contact the pharmacy for ordering options.'}</p></div>
        </article>
        <article className="store-service-card store-service-contact">
          <span className="store-service-icon"><Phone size={20} /></span>
          <div><small>LOCAL PHARMACY</small><h3>Need a hand?</h3><p>Get in touch with {store?.name} for help with your order.</p><a href={store?.phone_number ? `tel:${store.phone_number}` : `mailto:${store?.email || ''}`}>{store?.phone_number || store?.email || 'View contact details'}</a></div>
        </article>
      </section>}
      {(isProfessional || isLuxury || isClinicalCare || isDigitalPharmacy || isCare || isWellness || isCleanClinical || isSimple) && sections.featured !== false && featuredProducts.length > 0 && <section className={`store-home-products ${isLuxury ? 'store-luxury-products' : ''} ${isClinicalCare ? 'store-clinical-products' : ''} ${isDigitalPharmacy ? 'store-digital-products' : ''} ${isCare ? 'store-care-products' : ''} ${isWellness ? 'store-wellness-products' : ''} ${isCleanClinical ? 'store-clean-clinical-products' : ''} ${isSimple ? 'store-simple-products' : ''}`} id="featured">
        <div className="store-section-heading"><div><span className="store-kicker">SELECTED FOR YOU</span><h2>Featured products</h2></div><a href="#shop">Shop all products <ArrowRight size={14} /></a></div>
        <div className="store-home-product-grid">
          {featuredProducts.map((product) => <StoreProductCard key={`featured-${product.id}`} product={product} formatter={formatter} orderingEnabled={orderingEnabled} onShowDetails={setSelectedProduct} onAddToCart={() => updateQuantity(product, 1)} />)}
        </div>
      </section>}
      {isLuxury && <section className="store-luxury-story" id="brand-story">
        <div><span className="store-kicker">OUR PHARMACY</span><h2>{store?.name}</h2><p>{store?.description || 'Discover carefully selected healthcare and wellness essentials from your trusted pharmacy.'}</p><a href="#contact">Discover Our Pharmacy <ArrowRight size={15} /></a></div>
        <aside><span>{store?.tagline || 'Thoughtfully selected for your wellbeing'}</span><p>{[store?.city, store?.county].filter(Boolean).join(' · ') || 'Your local pharmacy and wellness partner'}</p></aside>
      </section>}
      {isLuxury && sections.brands !== false && featuredBrands.length > 0 && <section className="store-luxury-brands">
        <div className="store-section-heading"><div><span className="store-kicker">SELECTED IN OUR CATALOG</span><h2>Featured brands</h2></div></div>
        <div>{featuredBrands.map((brand) => <span key={brand}>{brand}</span>)}</div>
      </section>}
      {isLuxury && sections.editorial !== false && hasEditorial && <section className="store-luxury-editorial">
        <div><span className="store-kicker">WELLNESS JOURNAL</span><h2>{store.details.editorial_title || 'From our pharmacy'}</h2><p>{store.details.editorial_description}</p></div>
        {store.details.editorial_url && <a href={store.details.editorial_url} target="_blank" rel="noreferrer">Read article <ArrowRight size={15} /></a>}
      </section>}
      {isProfessional && sections.promotion !== false && <section className="store-promotion-banner">
        <div><span className="store-kicker">CARE, MADE CONVENIENT</span><h2>{store?.details?.promotion_title || 'Trusted essentials, close to home.'}</h2><p>{store?.details?.promotion_description || (store?.accepts_delivery && store?.accepts_pickup ? 'Order online and choose convenient pharmacy pickup or local delivery.' : store?.accepts_delivery ? 'Order online and have your pharmacy essentials delivered locally.' : store?.accepts_pickup ? 'Order online and collect your pharmacy essentials at the store.' : 'Browse the pharmacy catalog and contact the team for ordering options.')}</p></div>
        <a href="#shop">Explore the shop <ArrowRight size={15} /></a>
      </section>}
      {isProfessional && sections.bestsellers !== false && bestsellerProducts.length > 0 && <section className="store-home-products store-bestsellers">
        <div className="store-section-heading"><div><span className="store-kicker">POPULAR AT THIS PHARMACY</span><h2>Bestsellers</h2></div><a href="#shop">Browse the catalog <ArrowRight size={14} /></a></div>
        <div className="store-home-product-grid">
          {bestsellerProducts.map((product) => <StoreProductCard key={`bestseller-${product.id}`} product={product} bestseller formatter={formatter} orderingEnabled={orderingEnabled} onShowDetails={setSelectedProduct} onAddToCart={() => updateQuantity(product, 1)} />)}
        </div>
      </section>}
      {isProfessional && sections.benefits !== false && <section className="store-benefits" aria-labelledby="store-benefits-heading">
        <div className="store-section-heading"><div><span className="store-kicker">HERE FOR YOUR HEALTH</span><h2 id="store-benefits-heading">Why choose {store?.name}?</h2></div></div>
        <div className="store-benefit-grid">
          <article><span><Store size={19} /></span><h3>Trusted pharmacy</h3><p>Shop your local pharmacy’s own catalog and get support from its team.</p></article>
          <article><span><ShoppingBag size={19} /></span><h3>Convenient ordering</h3><p>Browse products, check availability and place an order online.</p></article>
          <article><span><Truck size={19} /></span><h3>Flexible fulfillment</h3><p>{store?.accepts_delivery && store?.accepts_pickup ? 'Choose local delivery or pharmacy pickup at checkout.' : store?.accepts_delivery ? 'Local delivery is available at checkout.' : store?.accepts_pickup ? 'Pharmacy pickup is available at checkout.' : 'Contact the pharmacy to discuss order options.'}</p></article>
          <article><span><Phone size={19} /></span><h3>Professional support</h3><p>{store?.phone_number || store?.email ? 'Reach the pharmacy team directly whenever you need assistance.' : 'Visit the pharmacy for personal support.'}</p></article>
        </div>
      </section>}
      {isClinicalCare && <section className="store-clinical-trust" id="about" aria-labelledby="clinical-trust-heading">
        <div className="store-section-heading"><div><span className="store-kicker">HERE WHEN YOU NEED US</span><h2 id="clinical-trust-heading">Pharmacy information & support</h2></div></div>
        <div className="store-clinical-trust-grid">
          <article><span><Phone size={20} /></span><h3>Customer support</h3><p>{store?.phone_number || store?.email ? 'Contact the pharmacy team for help with services and orders.' : 'Visit the pharmacy for customer support.'}</p>{store?.phone_number && <a href={`tel:${store.phone_number}`}>{store.phone_number}</a>}{store?.email && <a href={`mailto:${store.email}`}>{store.email}</a>}</article>
          <article><span><MapPin size={20} /></span><h3>Pharmacy location</h3><p>{[store?.address, store?.city, store?.county].filter(Boolean).join(', ') || 'Contact the pharmacy for location details.'}</p></article>
          {store?.license_number && <article><span><ShieldCheck size={20} /></span><h3>Pharmacy license</h3><p>{store.license_number}</p></article>}
          {(store?.accepts_pickup || store?.accepts_delivery) && <article><span><Truck size={20} /></span><h3>Flexible order options</h3><p>{store?.accepts_pickup && store?.accepts_delivery ? 'Pharmacy pickup and local delivery are available.' : store?.accepts_pickup ? 'Pharmacy pickup is available.' : 'Local delivery is available.'}</p></article>}
        </div>
      </section>}
      <section className="store-catalog" id="shop">
        <div className="store-catalog-heading">
          <div><span className="store-kicker">{isClinicalCare ? 'HEALTHCARE PRODUCTS' : 'SHOP THE PHARMACY'}</span><h2>{isClinicalCare ? 'Shop healthcare products' : 'Shop products'}</h2><p>{products.length} {products.length === 1 ? 'product' : 'products'} in this pharmacy catalog</p></div>
          <span className="store-live-count">{visibleProducts.length} shown</span>
        </div>
        {!isProfessional && !isLuxury && !isClinicalCare && !isDigitalPharmacy && !isWellness && !isCleanClinical && !isSimple && sections.categories !== false && categories.length > 0 && <section className="store-category-showcase" id="categories">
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
          {visibleProducts.map((product) => <StoreProductCard key={product.id} product={product} formatter={formatter} orderingEnabled={orderingEnabled} onShowDetails={setSelectedProduct} onAddToCart={() => updateQuantity(product, 1)} />)}
          {!loading && visibleProducts.length === 0 && <div className="store-empty-state">
            <span><Store size={23} /></span>
            <h3>{products.length === 0 ? 'This pharmacy is setting up its online catalog' : 'No products match these filters'}</h3>
            <p>{products.length === 0 ? 'The storefront is ready, but the pharmacy must list real products and available inventory before customers can shop.' : 'Try another search or clear your filters to see more products.'}</p>
            {products.length === 0 && <a className="store-empty-owner-link" href="/dashboard?page=products">Pharmacy owner? Add real products and inventory in your workspace.</a>}
            {products.length > 0 && <button type="button" onClick={() => { setCategory(''); setQuery(''); setInStockOnly(false); setPrescriptionOnly(false) }}>Clear filters</button>}
          </div>}
        </div>
      </section>
      {!hasExpandedFooter && <section className="store-contact" id="contact">
        <div><h2>Visit {store?.name}</h2><p>{[store?.address, store?.city, store?.county].filter(Boolean).join(', ')}</p></div>
        <div>{store?.phone_number && <a href={`tel:${store.phone_number}`}>{store.phone_number}</a>}{store?.email && <a href={`mailto:${store.email}`}>{store.email}</a>}</div>
      </section>}
    </main>
    <footer className={`store-footer ${isProfessional ? 'store-footer-professional' : isLuxury ? 'store-footer-luxury' : isClinicalCare ? 'store-footer-clinical-care' : isDigitalPharmacy ? 'store-footer-digital' : ''}`} id={hasExpandedFooter ? 'contact' : undefined}>
      <div className="store-footer-main">
        <div className="store-footer-brand">
          <a className="brand" href={`/store/${slug}`}><span className="brand-mark"><Activity size={18} /></span><span>{store?.name}</span></a>
          <span className="store-footer-powered">Online store powered by Pharmora</span>
        </div>
        {hasExpandedFooter && <div className="store-footer-contact">
          <h3>Contact & location</h3>
          <p>{[store?.address, store?.city, store?.county].filter(Boolean).join(', ')}</p>
          {store?.phone_number && <a href={`tel:${store.phone_number}`}>{store.phone_number}</a>}
          {store?.email && <a href={`mailto:${store.email}`}>{store.email}</a>}
        </div>}
        {hasExpandedFooter && <div className="store-footer-hours">
          <h3>Opening hours</h3>
          <p>{store?.details?.opening_hours || 'Please contact the pharmacy for current opening hours.'}</p>
        </div>}
        {isClinicalCare && <div className="store-footer-services">
          <h3>Healthcare services</h3>
          <a href="#health-services">Health services</a>
          <a href="#prescriptions">Prescription services</a>
        </div>}
        {isDigitalPharmacy && <div className="store-footer-services">
          <h3>Digital services</h3>
          {sections.services !== false && <a href="#digital-services">Pharmacy services</a>}
          <a href="#prescriptions">Prescription submissions</a>
          <a href="#how-it-works">How it works</a>
        </div>}
        {hasExpandedFooter && (store?.details?.privacy_policy_url || store?.details?.returns_policy_url || store?.details?.instagram_url || store?.details?.facebook_url) && <div className="store-footer-links">
          <h3>Policies & social</h3>
          {store?.details?.privacy_policy_url && <a href={store.details.privacy_policy_url} target="_blank" rel="noreferrer">Privacy policy</a>}
          {store?.details?.returns_policy_url && <a href={store.details.returns_policy_url} target="_blank" rel="noreferrer">Returns policy</a>}
          {store?.details?.instagram_url && <a href={store.details.instagram_url} target="_blank" rel="noreferrer"><Instagram size={15} /> Instagram</a>}
          {store?.details?.facebook_url && <a href={store.details.facebook_url} target="_blank" rel="noreferrer"><Facebook size={15} /> Facebook</a>}
        </div>}
      </div>
      {hasExpandedFooter && <small>© {new Date().getFullYear()} {store?.name}. All rights reserved.</small>}
    </footer>
    {(isProfessional || isClinicalCare || isDigitalPharmacy || isCare || isWellness || isCleanClinical || isSimple) && <nav className="store-mobile-bottom" aria-label="Quick shopping">
      <a href="#shop"><ShoppingBag size={17} /><span>Shop</span></a>
      {sections.categories !== false && categories.length > 0 && <a href={isDigitalPharmacy ? '#digital-collections' : '#categories'}><Package size={17} /><span>{isDigitalPharmacy ? 'Collections' : 'Categories'}</span></a>}
      {isClinicalCare && <a href="#prescriptions"><FileText size={17} /><span>Prescription</span></a>}
      {isDigitalPharmacy && <a href={sections.services !== false ? '#digital-services' : '#prescriptions'}><Activity size={17} /><span>{sections.services !== false ? 'Services' : 'Prescription'}</span></a>}
      <button type="button" onClick={() => setCheckoutOpen(true)} disabled={!cart.length}><ShoppingBag size={17} /><span>Cart</span><b>{cart.reduce((sum, item) => sum + item.quantity, 0)}</b></button>
    </nav>}
    {selectedProduct && <div className="modal-backdrop" onClick={() => setSelectedProduct(null)}><section className="store-product-modal" role="dialog" aria-modal="true" aria-label={`${selectedProduct.name} details`} onClick={(event) => event.stopPropagation()}><button type="button" className="modal-close" onClick={() => setSelectedProduct(null)} aria-label="Close product details"><X /></button><div className="store-product-modal-image">{selectedProduct.image ? <img src={selectedProduct.image} alt={selectedProduct.name} /> : <ShoppingBag size={42} />}</div><span className="store-kicker">{selectedProduct.category_name || selectedProduct.brand_name || 'PHARMACY PRODUCT'}</span><h2>{selectedProduct.name}</h2>{selectedProduct.strength && <p className="store-product-modal-strength">{selectedProduct.strength}{selectedProduct.pack_size ? ` · ${selectedProduct.pack_size}` : ''}</p>}<p className="store-product-modal-description">{selectedProduct.description || 'Contact the pharmacy for more information about this product.'}</p><dl>{selectedProduct.manufacturer && <div><dt>Manufacturer</dt><dd>{selectedProduct.manufacturer}</dd></div>}{selectedProduct.dosage_form && <div><dt>Form</dt><dd>{selectedProduct.dosage_form.toLowerCase()}</dd></div>}<div><dt>Availability</dt><dd>{Number(selectedProduct.available_stock) > 0 ? `${selectedProduct.available_stock} in stock` : 'Currently unavailable'}</dd></div></dl>{selectedProduct.requires_prescription && <p className="store-product-rx-note">This product requires a prescription. Sign in to upload or select an approved prescription during checkout.</p>}<div className="store-product-modal-footer"><strong>{formatter(selectedProduct.unit_price)}</strong><button className="primary-button" type="button" disabled={Number(selectedProduct.available_stock) < 1 || !orderingEnabled} onClick={() => { updateQuantity(selectedProduct, 1); setSelectedProduct(null) }}><Plus size={15} /> Add to cart</button></div></section></div>}
    {checkoutOpen && <div className="modal-backdrop" onClick={() => setCheckoutOpen(false)}><section className="checkout-modal" role="dialog" aria-modal="true" onClick={(event) => event.stopPropagation()}><button className="modal-close" onClick={() => setCheckoutOpen(false)} aria-label="Close checkout"><X /></button><span className="store-kicker">CHECKOUT</span><h2>Your order</h2>{cart.map(({ product, quantity }) => <div className="cart-line" key={product.id}><span><b>{product.name}</b><small>{quantity} × {formatter(product.unit_price)}</small></span><div><button type="button" onClick={() => updateQuantity(product, -1)} aria-label={`Remove one ${product.name}`}><Minus size={14} /></button><strong>{formatter(Number(product.unit_price) * quantity)}</strong></div></div>)}<div className="cart-total"><span>Total</span><strong>{formatter(total)}</strong></div>{requiresPrescription && <div className="prescription-checkout"><label>Approved prescription<select value={selectedPrescription} onChange={(event) => setSelectedPrescription(event.target.value)}><option value="">Select an approved prescription</option>{prescriptions.filter((item) => item.status === 'APPROVED').map((item) => <option key={item.id} value={item.id}>Prescription #{item.id}</option>)}</select></label><label>Upload prescription<input type="file" accept=".jpg,.jpeg,.png,.webp,.pdf" onChange={(event) => uploadPrescription(event.target.files?.[0])} /></label>{prescriptionMessage && <p>{prescriptionMessage}</p>}</div>}<form onSubmit={submitOrder} className="checkout-form"><label>Full name<input required value={customer.full_name} onChange={(event) => setCustomer({ ...customer, full_name: event.target.value })} /></label><label>Email<input type="email" value={customer.email} onChange={(event) => setCustomer({ ...customer, email: event.target.value })} /></label><label>Phone number<input required value={customer.phone_number} onChange={(event) => setCustomer({ ...customer, phone_number: event.target.value })} /></label><label>Fulfillment<select value={customer.fulfillment} onChange={(event) => setCustomer((current) => ({ ...current, fulfillment: event.target.value, payment_method: current.payment_method === 'MPESA' ? 'MPESA' : event.target.value === 'DELIVERY' ? 'CASH_ON_DELIVERY' : 'CASH' }))}><option value="PICKUP" disabled={!store?.accepts_pickup}>Pickup</option><option value="DELIVERY" disabled={!store?.accepts_delivery}>Delivery</option></select></label>{store?.mpesa_enabled && <label>Payment method<select value={customer.payment_method} onChange={(event) => setCustomer((current) => ({ ...current, payment_method: event.target.value }))}><option value={customer.fulfillment === 'DELIVERY' ? 'CASH_ON_DELIVERY' : 'CASH'}>{customer.fulfillment === 'DELIVERY' ? 'Cash on delivery' : 'Cash on pickup'}</option><option value="MPESA">M-Pesa prompt to phone</option></select></label>}{customer.fulfillment === 'DELIVERY' && <label>Delivery address<input required value={customer.delivery_address} onChange={(event) => setCustomer({ ...customer, delivery_address: event.target.value })} /></label>}<button className="primary-button" type="submit" disabled={!cart.length || !orderingEnabled || (requiresPrescription && !selectedPrescription)}>Place order · {formatter(total)} <ArrowRight size={16} /></button></form></section></div>}
    {accountOpen && <CustomerAccountDialog slug={slug} onClose={() => setAccountOpen(false)} onSuccess={handleCustomerAccount} />}
  </div>
}

function StoreProductCard({ product, formatter, orderingEnabled, onShowDetails, onAddToCart, bestseller = false }) {
  const available = Number(product.available_stock) > 0
  return <article className="store-product">
    <div className="store-product-image">
      {product.image ? <img src={product.image} alt={product.name} /> : <ShoppingBag size={28} />}
      {bestseller && <span className="store-bestseller-badge">Bestseller</span>}
      {product.requires_prescription && <span className="store-prescription-badge">Prescription required</span>}
      {!available && <span className="store-stock-badge">Out of stock</span>}
    </div>
    <div className="store-product-info">
      <small>{product.category_name || product.brand_name || 'Pharmacy product'}</small>
      <h3>{product.name}</h3>
      {product.strength && <p>{product.strength}{product.pack_size ? ` · ${product.pack_size}` : ''}</p>}
      <div><strong>{formatter(product.unit_price)}</strong><span>{available ? `${product.available_stock} in stock` : 'Currently unavailable'}</span></div>
      <button type="button" className="store-product-details" onClick={() => onShowDetails(product)}>View details</button>
      <button type="button" disabled={!available || !orderingEnabled} onClick={onAddToCart}><Plus size={15} /> Add to cart</button>
    </div>
  </article>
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
