import { useEffect, useState } from 'react'
import { Activity } from 'lucide-react'
import PharmacyDashboard from './PharmacyDashboard.jsx'
import PlatformAdministration from './PlatformAdministration.jsx'
import PublicSite from './PublicSite.jsx'
import Storefront from './Storefront.jsx'
import StoreOrderTracking from './StoreOrderTracking.jsx'
import { apiRequest } from './api.js'

export default function App() {
  const path = window.location.pathname.replace(/\/+$/, '') || '/'
  if (path === '/dashboard' || path === '/dashboard/login') return <PharmacyDashboard />
  if (path === '/signup') return <PublicSite initialRegistrationOpen />
  if (path === '/admin' || path.startsWith('/admin/')) return <PlatformAdministration />
  const trackingMatch = path.match(/^\/store\/([^/]+)\/track\/([^/]+)$/)
  if (trackingMatch) {
    return <StoreOrderTracking slug={decodeURIComponent(trackingMatch[1])} token={trackingMatch[2]} />
  }
  const storeMatch = path.match(/^\/store\/([^/]+)$/)
  if (storeMatch) return <Storefront slug={decodeURIComponent(storeMatch[1])} />
  if (path === '/') return <RootDomainRoute />
  return <NotFound />
}

function NotFound() {
  return <main className="login-screen"><section className="login-card"><a className="brand login-brand" href="/"><span className="brand-mark"><Activity size={21} /></span><span>pharmora<span className="brand-dot">.</span></span></a><h1>Page not found</h1><p>This link does not point to a Pharmora page.</p><a className="primary-button" href="/">Go to Pharmora home</a></section></main>
}

function RootDomainRoute() {
  const [slug, setSlug] = useState(null)
  const [resolved, setResolved] = useState(false)
  useEffect(() => {
    let mounted = true
    const hostname = window.location.hostname
    if (['localhost', '127.0.0.1', '::1'].includes(hostname)) {
      setResolved(true)
      return () => { mounted = false }
    }
    const controller = new AbortController()
    const timeout = window.setTimeout(() => controller.abort(), 2500)
    apiRequest('/api/storefront/domain/resolve/', { anonymous: true, signal: controller.signal })
      .then((data) => { if (mounted) setSlug(data.slug) })
      .catch(() => {})
      .finally(() => { window.clearTimeout(timeout); if (mounted) setResolved(true) })
    return () => { mounted = false; controller.abort(); window.clearTimeout(timeout) }
  }, [])
  if (!resolved) return <div className="store-loading">Loading Pharmora…</div>
  return slug ? <Storefront slug={slug} /> : <PublicSite />
}
