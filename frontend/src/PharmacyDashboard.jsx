import { useEffect, useMemo, useState } from 'react'
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  Bell,
  Boxes,
  Building2,
  ChevronDown,
  CircleHelp,
  ClipboardList,
  CreditCard,
  LayoutDashboard,
  LogOut,
  Menu,
  PackageSearch,
  Plus,
  Search,
  Settings2,
  ShoppingBag,
  Truck,
  Users,
} from 'lucide-react'
import { apiRequest, clearSession, readSession, saveSession } from './api.js'
import WorkspaceModule from './WorkspaceModule.jsx'

const navigation = [
  { label: 'Overview', icon: LayoutDashboard },
  { label: 'Products', icon: ShoppingBag },
  { label: 'Inventory', icon: Boxes },
  { label: 'Orders', icon: ClipboardList },
  { label: 'Customers', icon: Users },
  { label: 'Suppliers', icon: Truck },
]

function formatCurrency(amount, currencyCode = 'KES') {
  try {
    return new Intl.NumberFormat(undefined, {
      style: 'currency',
      currency: currencyCode,
      maximumFractionDigits: 0,
    }).format(amount)
  } catch {
    return new Intl.NumberFormat().format(amount)
  }
}

function getName(user) {
  return [user?.first_name, user?.last_name].filter(Boolean).join(' ') || user?.email || ''
}

function initials(user) {
  const name = getName(user)
  return name.split(/[\s@.]+/).filter(Boolean).slice(0, 2).map((part) => part[0]).join('').toUpperCase()
}

function unwrapList(payload) {
  return Array.isArray(payload) ? payload : payload?.results || []
}

function App() {
  const [session, setSession] = useState(() => readSession())
  const [activePage, setActivePage] = useState('Overview')
  const [menuOpen, setMenuOpen] = useState(false)
  const [period, setPeriod] = useState(7)
  const [workspace, setWorkspace] = useState(null)
  const [report, setReport] = useState(null)
  const [orders, setOrders] = useState([])
  const [productCount, setProductCount] = useState(null)
  const [loading, setLoading] = useState(Boolean(session?.access))
  const [error, setError] = useState('')
  const [loginError, setLoginError] = useState('')

  const workspaces = session?.workspaces || []
  const pharmacyId = session?.pharmacyId || workspaces[0]?.pharmacy_id

  const refreshDashboard = async (activeSession, selectedPharmacyId, selectedPeriod = period) => {
    if (!activeSession?.access || !selectedPharmacyId) return
    setLoading(true)
    setError('')
    const requestOptions = { token: activeSession.access, pharmacyId: selectedPharmacyId }
    const responses = await Promise.allSettled([
      apiRequest('/api/workspaces/current/', requestOptions),
      apiRequest(`/api/workspaces/report/?days=${selectedPeriod}`, requestOptions),
      apiRequest('/api/orders/', requestOptions),
      apiRequest('/api/catalog/medications/', requestOptions),
    ])

    const [workspaceResult, reportResult, ordersResult, productsResult] = responses
    if (workspaceResult.status === 'fulfilled') setWorkspace(workspaceResult.value)
    if (reportResult.status === 'fulfilled') setReport(reportResult.value)
    else setReport(null)
    if (ordersResult.status === 'fulfilled') setOrders(unwrapList(ordersResult.value).slice(0, 5))
    else setOrders([])
    if (productsResult.status === 'fulfilled') {
      setProductCount(productsResult.value?.count ?? unwrapList(productsResult.value).length)
    } else setProductCount(null)
    if (workspaceResult.status === 'rejected') {
      setError(workspaceResult.reason.message)
      if ([401, 403].includes(workspaceResult.reason.status)) handleLogout()
    } else if ([reportResult, ordersResult, productsResult].every((result) => result.status === 'rejected')) {
      setError('Workspace loaded, but dashboard data could not be retrieved.')
    }
    setLoading(false)
  }

  useEffect(() => {
    if (!session?.access) {
      setLoading(false)
      return
    }
    if (!pharmacyId) {
      setError('Your account has no pharmacy workspace. Contact your platform administrator.')
      setLoading(false)
      return
    }
    refreshDashboard(session, pharmacyId, period)
    // refresh only when the authenticated workspace or reporting period changes
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [session?.access, pharmacyId, period])

  const chart = useMemo(() => buildChart(report?.daily_revenue || []), [report])

  async function handleLogin(credentials) {
    setLoginError('')
    try {
      const result = await apiRequest('/api/auth/token/', {
        method: 'POST',
        body: JSON.stringify(credentials),
      })
      const nextSession = {
        access: result.access,
        refresh: result.refresh,
        user: result.user,
        workspaces: result.workspaces || [],
        pharmacyId: result.workspaces?.[0]?.pharmacy_id || null,
      }
      saveSession(nextSession)
      setSession(nextSession)
      if (!nextSession.pharmacyId) setLoginError('This account has no active pharmacy workspace.')
    } catch (requestError) {
      setLoginError(requestError.message)
    }
  }

  function handleLogout() {
    clearSession()
    setSession(null)
    setWorkspace(null)
    setReport(null)
    setOrders([])
    setError('')
  }

  function changeWorkspace(value) {
    const selectedId = Number(value)
    const nextSession = { ...session, pharmacyId: selectedId }
    saveSession(nextSession)
    setSession(nextSession)
  }

  const selectPage = (page) => {
    setActivePage(page)
    setMenuOpen(false)
  }

  if (!session?.access) return <LoginScreen onLogin={handleLogin} error={loginError} />

  const ownerName = getName(session.user)
  const money = (amount) => formatCurrency(amount, workspace?.settings?.currency || 'KES')
  const dateLabel = new Intl.DateTimeFormat(undefined, {
    weekday: 'long', day: 'numeric', month: 'long', year: 'numeric',
  }).format(new Date()).toUpperCase()
  const storefrontUrl = workspace?.slug
    ? workspace.custom_domain
      ? `https://${workspace.custom_domain}`
      : `/store/${workspace.slug}`
    : undefined

  const metrics = [
    { label: 'Paid sales', value: report ? money(Number(report.paid_revenue)) : '—', note: `Last ${period} days`, icon: CreditCard },
    { label: 'Orders', value: report ? report.order_count : '—', note: report ? `${report.pending_order_count} awaiting action` : `Last ${period} days`, icon: ClipboardList },
    { label: 'Active customers', value: report ? report.customer_count : '—', note: 'Across this pharmacy', icon: Users },
    { label: 'Low stock batches', value: report ? report.low_stock_batch_count : '—', note: 'Review inventory', icon: PackageSearch, attention: true },
  ]

  if (activePage !== 'Overview') {
    return <WorkspaceModule
      page={activePage}
      onBack={() => setActivePage('Overview')}
      onPageChange={setActivePage}
    />
  }

  return (
    <div className="app-shell">
      {menuOpen && <button className="scrim" aria-label="Close menu" onClick={() => setMenuOpen(false)} />}
      <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`}>
        <a className="brand" href="#overview" onClick={() => selectPage('Overview')}>
          <span className="brand-mark"><Activity size={21} strokeWidth={2.6} /></span>
          <span>pharmora<span className="brand-dot">.</span></span>
        </a>

        {workspaces.length > 1 ? (
          <label className="workspace-switcher workspace-select-wrap">
            <span className="workspace-avatar"><Building2 size={18} /></span>
            <select className="workspace-select" value={pharmacyId || ''} onChange={(event) => changeWorkspace(event.target.value)} aria-label="Select pharmacy workspace">
              {workspaces.map((item) => <option key={item.pharmacy_id} value={item.pharmacy_id}>{item.pharmacy_name}</option>)}
            </select>
            <ChevronDown size={16} className="muted-icon" />
          </label>
        ) : (
          <div className="workspace-switcher">
            <span className="workspace-avatar"><Building2 size={18} /></span>
            <span className="workspace-copy"><strong>{workspace?.name || workspaces[0]?.pharmacy_name || 'Pharmacy workspace'}</strong><small>Pharmacy workspace</small></span>
          </div>
        )}

        <div className="nav-label">WORKSPACE</div>
        <nav className="main-nav" aria-label="Main navigation">
          {navigation.map(({ label, icon: Icon }) => (
            <button key={label} className={`nav-item ${activePage === label ? 'nav-active' : ''}`} onClick={() => selectPage(label)}>
              <Icon size={19} strokeWidth={1.8} />
              <span>{label}</span>
              {label === 'Products' && productCount !== null && <span className="nav-badge">{productCount}</span>}
              {label === 'Orders' && report?.pending_order_count > 0 && <span className="nav-badge nav-badge-alert">{report.pending_order_count}</span>}
            </button>
          ))}
        </nav>

        <div className="nav-label tools-label">PREFERENCES</div>
        <nav className="main-nav" aria-label="Preferences">
          <button className={`nav-item ${activePage === 'Storefront' ? 'nav-active' : ''}`} onClick={() => selectPage('Storefront')}><Building2 size={19} strokeWidth={1.8} /><span>Storefront</span>{workspace?.storefront_enabled && <span className="published-dot" title="Storefront published" />}</button>
          <button className={`nav-item ${activePage === 'Settings' ? 'nav-active' : ''}`} onClick={() => selectPage('Settings')}><Settings2 size={19} strokeWidth={1.8} /><span>Settings</span></button>
        </nav>

        <div className="sidebar-bottom">
          <div className="help-card"><span className="help-icon"><CircleHelp size={18} /></span><strong>Need a hand?</strong><p>Contact your Pharmora support team for help with your workspace.</p></div>
          <button className="profile-button" onClick={handleLogout} title="Sign out"><span className="profile-avatar">{initials(session.user)}</span><span className="profile-copy"><strong>{ownerName}</strong><small>{session.user?.role || 'Workspace user'}</small></span><LogOut size={16} className="muted-icon" /></button>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <button className="mobile-menu icon-button" aria-label="Open navigation" onClick={() => setMenuOpen(true)}><Menu size={20} /></button>
          <div className="breadcrumbs"><span>Workspace</span><span className="crumb-slash">/</span><strong>{activePage}</strong></div>
          <div className="topbar-actions">
            <button className="search-trigger" onClick={() => selectPage('Products')}><Search size={17} /><span>Search products</span><kbd>/</kbd></button>
            <button className="icon-button notification-button" aria-label="Notifications"><Bell size={19} /></button>
            <span className="topbar-divider" />
            <button className="top-profile" onClick={handleLogout} title="Sign out"><span className="profile-avatar small-avatar">{initials(session.user)}</span><ChevronDown size={15} /></button>
          </div>
        </header>

        <div className="page-content">
          <section className="welcome-row">
            <div><div className="eyebrow"><span className="live-dot" /> {dateLabel}</div><h1>{activePage === 'Overview' ? `Welcome, ${ownerName}` : activePage}<span className="wave">{activePage === 'Overview' ? ' 👋' : ''}</span></h1><p className="page-subtitle">{workspace?.name || 'Your pharmacy'} · {workspace?.city || ''}</p></div>
            <div className="welcome-actions">
              {storefrontUrl && <a className="outline-button" href={storefrontUrl} target="_blank" rel="noreferrer"><ArrowUpRight size={16} /> View storefront</a>}
              <button className="primary-button" onClick={() => selectPage('Products')}><Plus size={17} /> Add product</button>
            </div>
          </section>

          {error && <div className="api-error" role="alert">{error}<button onClick={() => refreshDashboard(session, pharmacyId)}>Retry</button></div>}

          <section className="metric-grid" aria-label="Business summary">
            {metrics.map(({ label, value, note, icon: Icon, attention }) => <article className="metric-card" key={label}>
              <div className="metric-top"><span>{label}</span><span className="metric-icon"><Icon size={18} strokeWidth={1.8} /></span></div>
              <div className="metric-value">{loading ? '…' : value}</div>
              <div className={`metric-change ${attention ? 'metric-attention' : ''}`}><span>{note}</span></div>
            </article>)}
          </section>

          <section className="insight-grid">
            <article className="panel sales-panel">
              <div className="panel-heading"><div><h2>Sales overview</h2><p>Paid revenue for this pharmacy workspace</p></div><select value={period} onChange={(event) => setPeriod(Number(event.target.value))} aria-label="Sales reporting period"><option value={7}>Last 7 days</option><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option></select></div>
              <div className="sales-summary"><strong>{report ? money(Number(report.paid_revenue)) : loading ? 'Loading…' : '—'}</strong><span className="sales-compare">{report ? `${report.paid_payment_count} completed payments` : ''}</span></div>
              <SalesChart entries={chart} days={period} money={money} />
            </article>

            <article className="panel activity-panel">
              <div className="panel-heading"><div><h2>Best-selling products</h2><p>Based on completed workspace orders</p></div><PackageSearch size={18} className="muted-icon" /></div>
              <div className="activity-list">{report?.best_sellers?.length ? report.best_sellers.slice(0, 4).map((product) => <div className="activity-item" key={product.medication_id}><span className="activity-icon mint"><ShoppingBag size={16} /></span><div className="activity-copy"><strong>{product.medication__name}</strong><span>{product.quantity_sold} units · {money(Number(product.sales_amount))}</span></div></div>) : <EmptyMessage loading={loading} text="No product sales in this period." />}</div>
              <button className="text-link" onClick={() => selectPage('Products')}>Manage products <ArrowRight size={15} /></button>
            </article>
          </section>

          <section className="panel orders-panel">
            <div className="orders-heading"><div><h2>Recent orders</h2><p>Orders received by {workspace?.name || 'your pharmacy'}</p></div><div className="orders-tools"><button className="filter-button" onClick={() => selectPage('Orders')}><span className="filter-dot" /> All orders <ChevronDown size={15} /></button><button className="text-link desktop-link" onClick={() => selectPage('Orders')}>View all orders <ArrowRight size={15} /></button></div></div>
            <div className="table-scroll"><table><thead><tr><th>ORDER</th><th>CUSTOMER</th><th>DATE</th><th>AMOUNT</th><th>STATUS</th><th /></tr></thead><tbody>
              {orders.map((order) => <tr key={order.id}><td><strong className="order-id">{order.order_number}</strong><small>{order.items?.length || 0} items</small></td><td><div className="customer-cell"><span className="customer-avatar">{nameInitials(order.customer_name || 'Walk-in customer')}</span><strong>{order.customer_name || 'Walk-in customer'}</strong></div></td><td className="date-cell">{formatDate(order.created_at)}</td><td className="amount-cell">{money(Number(order.total_amount))}</td><td><OrderStatus status={order.status} /></td><td><button className="row-more" aria-label={`Open order ${order.order_number}`} onClick={() => selectPage('Orders')}><ArrowRight size={15} /></button></td></tr>)}
              {!loading && orders.length === 0 && <tr><td colSpan="6"><EmptyMessage text="No orders have been recorded yet." /></td></tr>}
              {loading && orders.length === 0 && <tr><td colSpan="6">Loading orders…</td></tr>}
            </tbody></table></div>
            <button className="text-link mobile-orders-link" onClick={() => selectPage('Orders')}>View all orders <ArrowRight size={15} /></button>
          </section>

          <footer className="page-footer"><span>© {new Date().getFullYear()} Pharmora</span><span><i className="live-dot" /> {workspace?.status === 'ACTIVE' ? 'Workspace active' : loading ? 'Connecting to workspace' : workspace?.status || 'Workspace status unavailable'}</span></footer>
        </div>
      </main>
    </div>
  )
}

function LoginScreen({ onLogin, error }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setSubmitting(true)
    await onLogin({ email, password })
    setSubmitting(false)
  }

  return <main className="login-screen"><form className="login-card" onSubmit={submit}>
    <a className="brand login-brand" href="#login"><span className="brand-mark"><Activity size={21} strokeWidth={2.6} /></span><span>pharmora<span className="brand-dot">.</span></span></a>
    <h1>Sign in to your workspace</h1><p>Use your pharmacy team account to continue.</p>
    {error && <div className="api-error" role="alert">{error}</div>}
    <label>Email address<input type="email" autoComplete="username" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
    <label>Password<input type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} required /></label>
    <button className="primary-button login-submit" disabled={submitting}>{submitting ? 'Signing in…' : 'Sign in'}</button>
    <small>Authentication is handled by the Pharmora API.</small>
  </form></main>
}

function buildChart(rows) {
  const data = rows.map((row) => ({ day: row.day, amount: Number(row.amount) || 0 }))
  if (!data.length) return []
  const max = Math.max(...data.map((row) => row.amount), 1)
  return data.map((row, index) => ({
    ...row,
    x: data.length === 1 ? 50 : (index / (data.length - 1)) * 100,
    y: 92 - (row.amount / max) * 82,
  }))
}

function SalesChart({ entries, days, money }) {
  if (!entries.length) return <div className="chart-empty">No completed payments in the last {days} days.</div>
  const points = entries.map(({ x, y }) => `${x * 7.2},${y * 1.75}`).join(' ')
  const area = `0,196 ${points} 720,196`
  return <div className="chart-wrap" aria-label="Daily paid revenue chart">
    <div className="chart-y-labels"><span>{money(Math.max(...entries.map(({ amount }) => amount)))}</span><span>{money(0)}</span></div>
    <div className="chart-main"><div className="chart-gridlines"><i /><i /><i /><i /><i /></div><svg className="sales-chart" viewBox="0 0 720 196" preserveAspectRatio="none" role="img" aria-label="Daily paid revenue"><defs><linearGradient id="areaFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor="#18846b" stopOpacity=".18" /><stop offset="100%" stopColor="#18846b" stopOpacity="0" /></linearGradient></defs><polygon points={area} fill="url(#areaFill)" /><polyline points={points} fill="none" stroke="#18846b" strokeWidth="3" vectorEffect="non-scaling-stroke" />{entries.map((entry) => <circle key={entry.day} cx={entry.x * 7.2} cy={entry.y * 1.75} r="4" fill="#fff" stroke="#18846b" strokeWidth="2" vectorEffect="non-scaling-stroke" />)}</svg><div className="chart-x-labels">{entries.slice(-7).map((entry) => <span key={entry.day}>{new Date(`${entry.day}T12:00:00`).toLocaleDateString(undefined, { weekday: 'short', day: 'numeric' })}</span>)}</div></div>
  </div>
}

function EmptyMessage({ loading, text }) {
  return <div className="empty-message">{loading ? 'Loading workspace data…' : text}</div>
}

function nameInitials(name) {
  return String(name).split(/[\s@.]+/).filter(Boolean).slice(0, 2).map((part) => part[0]).join('').toUpperCase()
}

function formatDate(value) {
  if (!value) return '—'
  return new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }).format(new Date(value))
}

function OrderStatus({ status }) {
  const normalized = String(status || '').toLowerCase()
  const state = normalized === 'completed' || normalized === 'delivered' ? 'complete' : normalized === 'preparing' || normalized === 'confirmed' ? 'processing' : normalized.includes('delivery') ? 'delivery' : 'ready'
  const label = String(status || 'Unknown').toLowerCase().replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
  return <span className={`status-pill status-${state}`}><i />{label}</span>
}

function MoreDots() {
  return <span className="more-dots" aria-hidden="true"><i /><i /><i /></span>
}

export default App
