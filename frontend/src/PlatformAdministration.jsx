import { useEffect, useState } from 'react'
import { Activity, ArrowRight, Building2, Check, CircleAlert, LogOut, RefreshCw, Shield, Store } from 'lucide-react'
import { apiRequest, clearSession, readSession, saveSession } from './api.js'

export default function PlatformAdministration() {
  const [session, setSession] = useState(() => readSession())
  const [login, setLogin] = useState({ email: '', password: '' })
  const [pharmacies, setPharmacies] = useState([])
  const [analytics, setAnalytics] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function load(activeSession = session) {
    if (!activeSession?.access) return
    setBusy(true)
    setError('')
    try {
      const [pharmacyData, metrics] = await Promise.all([
        apiRequest('/api/platform/pharmacies/', { token: activeSession.access }),
        apiRequest('/api/platform/analytics/', { token: activeSession.access }),
      ])
      setPharmacies(Array.isArray(pharmacyData) ? pharmacyData : pharmacyData.results || [])
      setAnalytics(metrics)
    } catch (requestError) { setError(requestError.message) }
    finally { setBusy(false) }
  }

  useEffect(() => { if (session?.access && session.user?.is_platform_admin) load(session) }, [])

  async function signIn(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const data = await apiRequest('/api/auth/token/', { method: 'POST', body: JSON.stringify(login) })
      if (!data.user?.is_platform_admin) throw new Error('This area is only available to Pharmora administrators.')
      const next = { access: data.access, refresh: data.refresh, user: data.user, workspaces: data.workspaces || [] }
      saveSession(next)
      setSession(next)
      await load(next)
    } catch (requestError) { setError(requestError.message) }
    finally { setBusy(false) }
  }

  async function setPharmacyStatus(pharmacy) {
    const active = pharmacy.status === 'ACTIVE'
    const reason = active ? window.prompt('Reason for suspending this pharmacy:') : ''
    if (active && !reason?.trim()) return
    try {
      await apiRequest(`/api/platform/pharmacies/${pharmacy.id}/${active ? 'suspend' : 'activate'}/`, {
        token: session.access,
        method: 'POST',
        body: active ? JSON.stringify({ reason }) : undefined,
      })
      await load()
    } catch (requestError) { setError(requestError.message) }
  }

  async function setCustomDomain(pharmacy) {
    const value = window.prompt('Enter a custom domain hostname (without https://):', pharmacy.custom_domain || '')
    if (value === null) return
    try {
      await apiRequest(`/api/platform/pharmacies/${pharmacy.id}/`, {
        token: session.access,
        method: 'PATCH',
        body: JSON.stringify({ custom_domain: value.trim() || null }),
      })
      await load()
    } catch (requestError) { setError(requestError.message) }
  }

  function signOut() { clearSession(); setSession(null); setPharmacies([]); setAnalytics(null) }

  if (!session?.access || !session.user?.is_platform_admin) return <main className="admin-login-page"><form className="login-card" onSubmit={signIn}><a className="brand" href="/"><span className="brand-mark"><Activity size={21} /></span><span>pharmora<span className="brand-dot">.</span></span></a><span className="hero-kicker">PLATFORM OPERATIONS</span><h1>Administrator sign in</h1><p>Sign in with a Pharmora platform administrator account.</p><label>Email<input type="email" autoComplete="username" required value={login.email} onChange={(event) => setLogin({ ...login, email: event.target.value })} /></label><label>Password<input type="password" autoComplete="current-password" required value={login.password} onChange={(event) => setLogin({ ...login, password: event.target.value })} /></label>{error && <div className="api-error" role="alert">{error}</div>}<button className="primary-button login-submit" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button></form></main>

  return <div className="admin-shell"><header className="admin-header"><a className="brand" href="/"><span className="brand-mark"><Activity size={21} /></span><span>pharmora<span className="brand-dot">.</span></span></a><span className="admin-heading"><Shield size={16} /> Platform administration</span><button onClick={signOut}><LogOut size={16} /> Sign out</button></header><main className="admin-content"><div className="admin-title-row"><div><span className="hero-kicker">PLATFORM OVERVIEW</span><h1>Pharmacy network</h1><p>Manage registered pharmacy workspaces and platform operations.</p></div><button className="outline-button" onClick={() => load()}><RefreshCw size={15} /> Refresh</button></div>
    {error && <div className="api-error" role="alert">{error}</div>}
    <section className="admin-metrics">{[
      ['Pharmacies', analytics?.total_pharmacies, Building2], ['Active', analytics?.active_pharmacies, Check], ['Suspended', analytics?.suspended_pharmacies, CircleAlert], ['Workspace users', analytics?.total_workspace_staff, Shield],
    ].map(([label, value, Icon]) => <article className="metric-card" key={label}><div className="metric-top"><span>{label}</span><span className="metric-icon"><Icon size={17} /></span></div><div className="metric-value">{value ?? '—'}</div></article>)}</section>
    <section className="admin-panel"><div className="admin-table-head"><div><h2>Pharmacy accounts</h2><p>Manage pharmacy workspaces, status and configured custom domains.</p></div><span>{pharmacies.length} records</span></div><div className="table-scroll"><table><thead><tr><th>PHARMACY</th><th>OWNER</th><th>LOCATION</th><th>DOMAIN</th><th>STATUS</th><th /></tr></thead><tbody>{pharmacies.map((pharmacy) => <tr key={pharmacy.id}><td><strong>{pharmacy.name}</strong><small>{pharmacy.license_number}</small></td><td>{pharmacy.owner_email || 'No owner assigned'}</td><td>{[pharmacy.city, pharmacy.county].filter(Boolean).join(', ')}</td><td>{pharmacy.custom_domain || `/${pharmacy.slug}`}<button className="admin-domain-action" onClick={() => setCustomDomain(pharmacy)}>{pharmacy.custom_domain ? 'Edit' : 'Set domain'}</button></td><td><span className={`status-pill ${pharmacy.status === 'ACTIVE' ? 'status-ready' : 'status-processing'}`}><i />{pharmacy.status}</span></td><td><button className="admin-action" onClick={() => setPharmacyStatus(pharmacy)}>{pharmacy.status === 'ACTIVE' ? 'Suspend' : 'Activate'}</button></td></tr>)}{!busy && pharmacies.length === 0 && <tr><td colSpan="6">No pharmacy records are available.</td></tr>}</tbody></table></div>{busy && <p className="admin-loading">Loading platform records…</p>}</section>
    <section className="admin-panel subscription-gap"><span className="admin-gap-icon"><CircleAlert size={18} /></span><div><h2>Subscription management</h2><p>The current backend has no plans, subscription records, or subscription management API. This area needs that backend capability before subscriptions can be managed here.</p></div><a href="/">Public website <ArrowRight size={15} /></a></section>
    <a className="admin-store-link" href="/"><Store size={15} /> Public Pharmora website</a>
  </main></div>
}
