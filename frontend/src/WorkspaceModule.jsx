import { useEffect, useState } from 'react'
import { Activity, ArrowLeft, ArrowRight, Check, ExternalLink, Eye, Globe, LogOut, Plus, RefreshCw, Store } from 'lucide-react'
import { apiRequest, readSession } from './api.js'

const modules = {
  Products: { endpoint: '/api/catalog/medications/', title: 'Products', fields: [
    ['name', 'Product name', 'text', true], ['sku', 'SKU', 'text', true], ['category', 'Category', 'category', true], ['unit_price', 'Unit price', 'number', true], ['brand_name', 'Brand', 'text'], ['generic_name', 'Generic name', 'text'], ['strength', 'Strength', 'text'], ['requires_prescription', 'Prescription required', 'boolean'],
  ], columns: ['name', 'sku', 'category_name', 'unit_price', 'is_active'] },
  Inventory: { endpoint: '/api/inventory/batches/', title: 'Inventory batches', fields: [
    ['medication', 'Product', 'medication', true], ['batch_number', 'Batch number', 'text', true], ['quantity', 'Quantity', 'number', true], ['reorder_level', 'Reorder level', 'number', true], ['unit_cost', 'Unit cost', 'number', true], ['expiry_date', 'Expiry date', 'date', true],
  ], columns: ['medication_name', 'batch_number', 'quantity', 'reorder_level', 'expiry_date'] },
  Customers: { endpoint: '/api/orders/customers/', title: 'Customers', fields: [
    ['full_name', 'Full name', 'text', true], ['phone_number', 'Phone number', 'text'], ['email', 'Email', 'email'], ['address', 'Address', 'text'],
  ], columns: ['full_name', 'phone_number', 'email', 'is_active'] },
  Suppliers: { endpoint: '/api/inventory/suppliers/', title: 'Suppliers', fields: [
    ['name', 'Supplier name', 'text', true], ['contact_person', 'Contact person', 'text'], ['email', 'Email', 'email'], ['phone_number', 'Phone number', 'text'], ['address', 'Address', 'text'],
  ], columns: ['name', 'contact_person', 'email', 'phone_number', 'is_active'] },
  Staff: { endpoint: '/api/workspaces/staff/', title: 'Staff', fields: [
    ['email', 'Email', 'email', true], ['password', 'Temporary password', 'password', true], ['first_name', 'First name', 'text'], ['last_name', 'Last name', 'text'], ['phone_number', 'Phone number', 'text'], ['role', 'Role', 'role', true],
  ], columns: ['email', 'first_name', 'last_name', 'role', 'is_active'] },
}

export default function WorkspaceModule({ page, onBack, onPageChange, onLogout }) {
  const session = readSession()
  const pharmacyId = session?.pharmacyId || session?.workspaces?.[0]?.pharmacy_id
  const token = session?.access
  const config = modules[page]
  const [rows, setRows] = useState([])
  const [categories, setCategories] = useState([])
  const [medications, setMedications] = useState([])
  const [profile, setProfile] = useState(null)
  const [formOpen, setFormOpen] = useState(false)
  const [values, setValues] = useState({})
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [previewMode, setPreviewMode] = useState('desktop')

  async function load() {
    setLoading(true)
    setError('')
    try {
      if (page === 'Storefront' || page === 'Settings') {
        const data = await apiRequest('/api/workspaces/current/', { token, pharmacyId })
        setProfile(data)
        setValues({
          name: data.name || '', slug: data.slug || '', email: data.email || '', phone_number: data.phone_number || '', address: data.address || '', city: data.city || '', county: data.county || '',
          storefront_enabled: data.storefront_enabled, storefront_delivery_enabled: data.storefront_delivery_enabled, storefront_pickup_enabled: data.storefront_pickup_enabled,
          storefront_tagline: data.storefront_tagline || '', storefront_description: data.storefront_description || '', storefront_primary_color: data.storefront_primary_color || '#176B57', storefront_accent_color: data.storefront_accent_color || '#F3B33D',
          settings: JSON.stringify(data.settings || {}, null, 2),
        })
      } else {
        const result = await apiRequest(page === 'Orders' ? '/api/orders/' : config.endpoint, { token, pharmacyId })
        setRows(Array.isArray(result) ? result : result.results || [])
        if (page === 'Products') {
          const categoriesData = await apiRequest('/api/catalog/categories/', { token, pharmacyId })
          setCategories(Array.isArray(categoriesData) ? categoriesData : categoriesData.results || [])
        }
        if (page === 'Inventory') {
          const productsData = await apiRequest('/api/catalog/medications/', { token, pharmacyId })
          setMedications(Array.isArray(productsData) ? productsData : productsData.results || [])
        }
      }
    } catch (requestError) { setError(requestError.message) }
    finally { setLoading(false) }
  }

  useEffect(() => { load() }, [page, pharmacyId])

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      let payload = { ...values }
      if (page === 'Settings') {
        payload.settings = JSON.parse(values.settings || '{}')
        await apiRequest('/api/workspaces/current/', { token, pharmacyId, method: 'PATCH', body: JSON.stringify(payload) })
      } else if (page === 'Storefront') {
        const formData = new FormData()
        for (const [key, value] of Object.entries(payload)) {
          if (value !== '' && value !== null && value !== undefined) formData.append(key, typeof value === 'boolean' ? String(value) : value)
        }
        await apiRequest('/api/workspaces/current/', { token, pharmacyId, method: 'PATCH', body: formData })
      } else {
        payload = Object.fromEntries(Object.entries(payload).filter(([, value]) => value !== '' && value !== undefined))
        if (page === 'Products') {
          payload.unit_price = Number(payload.unit_price)
          payload.category = Number(payload.category)
          payload.requires_prescription = payload.requires_prescription === true || payload.requires_prescription === 'true'
        }
        if (page === 'Inventory') {
          for (const field of ['medication', 'quantity', 'reorder_level']) payload[field] = Number(payload[field])
          payload.unit_cost = Number(payload.unit_cost)
        }
        await apiRequest(config.endpoint, { token, pharmacyId, method: 'POST', body: JSON.stringify(payload) })
      }
      setNotice(`${page === 'Storefront' ? 'Storefront' : page === 'Settings' ? 'Workspace' : page.slice(0, -1)} saved.`)
      setFormOpen(false)
      await load()
    } catch (requestError) { setError(requestError.message) }
    finally { setBusy(false) }
  }

  async function publishStorefront() {
    setBusy(true)
    setError('')
    try {
      const formData = new FormData()
      for (const [key, value] of Object.entries({ ...values, storefront_enabled: true })) {
        if (value !== '' && value !== null && value !== undefined) formData.append(key, typeof value === 'boolean' ? String(value) : value)
      }
      const updated = await apiRequest('/api/workspaces/current/', { token, pharmacyId, method: 'PATCH', body: formData })
      setProfile(updated)
      setValues((previous) => ({ ...previous, storefront_enabled: true }))
      setNotice('Your pharmacy website is published and available to customers.')
    } catch (requestError) { setError(requestError.message) }
    finally { setBusy(false) }
  }

  async function unpublishStorefront() {
    setBusy(true)
    setError('')
    try {
      const updated = await apiRequest('/api/workspaces/current/', { token, pharmacyId, method: 'PATCH', body: JSON.stringify({ storefront_enabled: false }) })
      setProfile(updated)
      setValues((previous) => ({ ...previous, storefront_enabled: false }))
      setNotice('Your pharmacy website is unpublished and no longer visible to customers.')
    } catch (requestError) { setError(requestError.message) }
    finally { setBusy(false) }
  }

  async function advanceOrder(order) {
    const nextStatus = { PENDING: 'CONFIRMED', CONFIRMED: 'PREPARING', PREPARING: order.sale_type === 'DELIVERY' ? 'OUT_FOR_DELIVERY' : 'COMPLETED', OUT_FOR_DELIVERY: 'DELIVERED' }[order.status]
    if (!nextStatus) return
    try {
      await apiRequest(`/api/orders/${order.id}/update-status/`, { token, pharmacyId, method: 'POST', body: JSON.stringify({ status: nextStatus }) })
      await load()
    } catch (requestError) { setError(requestError.message) }
  }

  const storefrontUrl = profile?.slug ? `/store/${profile.slug}` : ''
  const title = page === 'Storefront' ? 'Storefront customization' : page === 'Settings' ? 'Workspace settings' : config?.title || page

  return <main className="module-page"><header className="module-header"><button className="module-back" onClick={onBack}><ArrowLeft size={17} /> Workspace home</button><a className="brand" href="/"><span className="brand-mark"><Activity size={19} /></span><span>pharmora<span className="brand-dot">.</span></span></a><span className="module-workspace">{profile?.name || session?.workspaces?.find((item) => item.pharmacy_id === pharmacyId)?.pharmacy_name || 'Pharmacy workspace'}</span><button className="module-signout-button" onClick={onLogout}><LogOut size={15} /><span>Sign out</span></button></header><section className="module-content"><div className="module-title"><div><span className="hero-kicker">PHARMACY WORKSPACE</span><h1>{title}</h1><p>Manage {page.toLowerCase()} in this pharmacy workspace.</p></div><div className="module-actions"><button className="outline-button" onClick={load}><RefreshCw size={15} /> Refresh</button>{config && <button className="primary-button" onClick={() => { setValues({}); setFormOpen(true) }}><Plus size={16} /> Add {page === 'Staff' ? 'staff member' : page.slice(0, -1)}</button>}{storefrontUrl && <a className="outline-button" href={storefrontUrl} target="_blank" rel="noreferrer"><ExternalLink size={15} /> Open store</a>}</div></div>
    <nav className="module-nav">{['Products', 'Inventory', 'Orders', 'Customers', 'Staff', 'Suppliers', 'Storefront', 'Settings'].map((item) => <button className={page === item ? 'active' : ''} key={item} onClick={() => onPageChange(item)}>{item}</button>)}</nav>
    {error && <div className="api-error" role="alert">{error}</div>}{notice && <div className="module-notice"><Check size={15} />{notice}<button onClick={() => setNotice('')}>Dismiss</button></div>}
    {page === 'Storefront' && <div className="store-builder"><form className="module-form profile-editor" onSubmit={submit}><h2>Customize your pharmacy website</h2><p className="builder-intro">Edit your store details and see changes in the preview before publishing.</p><label className="module-field builder-domain-field">Store subdomain<div><input value={values.slug || ''} onChange={(event) => setValues({ ...values, slug: event.target.value.toLowerCase().replace(/[^a-z0-9-]/g, '-') })} required /><span>.{import.meta.env.VITE_PHARMACY_BASE_DOMAIN || 'your-domain.com'}</span></div></label>{['name', 'storefront_tagline', 'storefront_description', 'storefront_primary_color', 'storefront_accent_color'].map((key) => <Field key={key} field={[key, labelize(key), key.includes('color') ? 'color' : key.includes('description') ? 'textarea' : 'text', key === 'name']} value={values[key]} onChange={(value) => setValues({ ...values, [key]: value })} />)}<Field field={['logo', 'Pharmacy logo', 'file']} onChange={(value) => setValues({ ...values, logo: value })} /><Field field={['storefront_banner', 'Storefront banner', 'file']} onChange={(value) => setValues({ ...values, storefront_banner: value })} /><Field field={['storefront_delivery_enabled', 'Accept delivery', 'boolean']} value={values.storefront_delivery_enabled} onChange={(value) => setValues({ ...values, storefront_delivery_enabled: value })} /><Field field={['storefront_pickup_enabled', 'Accept pickup', 'boolean']} value={values.storefront_pickup_enabled} onChange={(value) => setValues({ ...values, storefront_pickup_enabled: value })} /><div className="builder-actions"><button className="outline-button" type="submit" disabled={busy}>{busy ? 'Saving…' : 'Save changes'}</button><button className="primary-button" type="button" onClick={publishStorefront} disabled={busy}><Globe size={15} />{busy ? 'Publishing…' : 'Publish website'}</button>{profile?.storefront_enabled && <button className="builder-unpublish" type="button" onClick={unpublishStorefront} disabled={busy}>{busy ? 'Please wait…' : 'Unpublish website'}</button>}</div>{profile?.slug && <p className="module-store-link">{profile.storefront_enabled ? 'Published website:' : 'Store address:'} <a href={storefrontUrl} target="_blank" rel="noreferrer">{values.slug || profile.slug}.{import.meta.env.VITE_PHARMACY_BASE_DOMAIN || window.location.host} <ExternalLink size={12} /></a></p>}</form><section className={`store-live-preview ${previewMode}`}><div className="preview-toolbar"><span><Eye size={15} /> Live preview</span><div><button type="button" className={previewMode === 'desktop' ? 'selected' : ''} onClick={() => setPreviewMode('desktop')}>Desktop</button><button type="button" className={previewMode === 'mobile' ? 'selected' : ''} onClick={() => setPreviewMode('mobile')}>Mobile</button></div></div><div className="preview-browser"><div className="preview-browser-bar"><i /><i /><i /><span>{values.slug || profile?.slug || 'your-store'}.{import.meta.env.VITE_PHARMACY_BASE_DOMAIN || window.location.host}</span></div><div className="preview-store-page" style={{ '--preview-primary': values.storefront_primary_color || '#176B57', '--preview-accent': values.storefront_accent_color || '#F3B33D' }}><div className="preview-store-header">{profile?.logo ? <img src={profile.logo} alt="" /> : <Store size={18} />}<strong>{values.name || 'Your pharmacy'}</strong><span>{profile?.city}</span></div><div className="preview-store-banner" style={profile?.storefront_banner ? { backgroundImage: `linear-gradient(90deg,#102a25c9,#102a2555),url(${profile.storefront_banner})` } : undefined}><small>{values.storefront_tagline || 'YOUR HEALTH, OUR PRIORITY'}</small><h3>{values.name || 'Care that comes closer to home.'}</h3><p>{values.storefront_description || 'Browse products and order for pickup or delivery.'}</p><span>Browse products <ArrowRight size={13} /></span></div><div className="preview-catalog"><div><b>Available products</b><span>Shop by category</span></div><section><i /><i /><i /></section></div></div></div></section></div>}
    {formOpen && config && <div className="modal-backdrop" onClick={() => setFormOpen(false)}><form className="module-form module-modal" onSubmit={submit} onClick={(event) => event.stopPropagation()}><button type="button" className="modal-close" onClick={() => setFormOpen(false)}>×</button><h2>Add {page === 'Staff' ? 'staff member' : page.slice(0, -1)}</h2>{config.fields.map((field) => <Field key={field[0]} field={field} options={field[2] === 'category' ? categories : field[2] === 'medication' ? medications : []} value={values[field[0]]} onChange={(value) => setValues({ ...values, [field[0]]: value })} />)}<button className="primary-button" disabled={busy}>{busy ? 'Saving…' : 'Save record'}</button></form></div>}
  </section></main>
}

function Field({ field, value, onChange, options = [] }) {
  const [name, label, type, required] = field
  if (type === 'boolean') return <label className="module-field module-checkbox"><input type="checkbox" checked={Boolean(value)} onChange={(event) => onChange(event.target.checked)} />{label}</label>
  if (type === 'category' || type === 'medication' || type === 'role') return <label className="module-field">{label}<select required={required} value={value ?? ''} onChange={(event) => onChange(event.target.value)}><option value="">Select {label.toLowerCase()}</option>{type === 'role' ? [['PHARMACIST','Pharmacist'],['CASHIER','Cashier'],['INVENTORY_MANAGER','Inventory manager'],['ASSISTANT','Assistant'],['DELIVERY_DRIVER','Delivery driver']].map(([id,text]) => <option key={id} value={id}>{text}</option>) : options.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
  if (type === 'textarea') return <label className="module-field">{label}<textarea required={required} value={value ?? ''} onChange={(event) => onChange(event.target.value)} rows={4} /></label>
  if (type === 'file') return <label className="module-field">{label}<input type="file" accept="image/*" onChange={(event) => onChange(event.target.files?.[0] || null)} /></label>
  return <label className="module-field">{label}<input type={type} required={required} step={type === 'number' ? 'any' : undefined} value={value ?? ''} onChange={(event) => onChange(event.target.value)} /></label>
}

function labelize(value) { return value.replace(/^storefront_/, '').replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase()) }
function formatCell(value, key) {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'boolean') return value ? 'Active' : 'Inactive'
  if (key === 'created_at') return new Date(value).toLocaleString()
  if (key === 'unit_price' || key === 'total_amount') return new Intl.NumberFormat(undefined, { style: 'currency', currency: 'KES', maximumFractionDigits: 0 }).format(Number(value))
  return String(value).replaceAll('_', ' ')
}
function nextAction(status) { return ({ PENDING: 'Confirm', CONFIRMED: 'Prepare', PREPARING: 'Complete / dispatch', OUT_FOR_DELIVERY: 'Mark delivered' })[status] || 'View' }
