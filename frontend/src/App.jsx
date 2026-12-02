import { useEffect, useState } from 'react'
import PharmacyDashboard from './PharmacyDashboard.jsx'
import PlatformAdministration from './PlatformAdministration.jsx'
import PublicSite from './PublicSite.jsx'
import Storefront from './Storefront.jsx'
import { apiRequest } from './api.js'

export default function App() {
  const path = window.location.pathname.replace(/\/+$/, '') || '/'
  if (path === '/dashboard' || path === '/dashboard/login') return <PharmacyDashboard />
  if (path === '/admin' || path.startsWith('/admin/')) return <PlatformAdministration />
  const storeMatch = path.match(/^\/store\/([^/]+)$/)
  if (storeMatch) return <Storefront slug={decodeURIComponent(storeMatch[1])} />
  if (path === '/') return <RootDomainRoute />
  return <PublicSite />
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
