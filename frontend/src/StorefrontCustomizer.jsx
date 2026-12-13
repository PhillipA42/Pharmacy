import { useEffect, useState } from 'react'
import { ArrowRight, Check, Eye, Globe, LayoutTemplate, Store } from 'lucide-react'

const themes = [
  {
    id: 'care',
    name: 'Care & delivery',
    description: 'A bold hero, quick shopping links, and a warm neighborhood feel.',
    primary: '#075b4b',
    accent: '#f5b54d',
  },
  {
    id: 'wellness',
    name: 'Wellness market',
    description: 'Bright, category-led shopping with room for promotions and product stories.',
    primary: '#27765d',
    accent: '#edaa59',
  },
  {
    id: 'clinical',
    name: 'Clean clinical',
    description: 'An airy blue layout focused on clear product information and easy browsing.',
    primary: '#2874c8',
    accent: '#55b6a4',
  },
]

export default function StorefrontCustomizer({
  values,
  setValues,
  profile,
  storefrontUrl,
  previewMode,
  setPreviewMode,
  busy,
  onSubmit,
  onPublish,
  onUnpublish,
}) {
  const settings = JSON.parse(values.settings || '{}')
  const selectedTheme = themes.some((theme) => theme.id === settings.storefront_theme)
    ? settings.storefront_theme
    : 'care'
  const [previewTheme, setPreviewTheme] = useState(selectedTheme)
  const [assetPreviews, setAssetPreviews] = useState({})
  const sections = settings.storefront_sections || {}
  const previewTemplate = themes.find((theme) => theme.id === previewTheme) || themes[0]
  const previewPrimary = previewTheme === selectedTheme
    ? values.storefront_primary_color || previewTemplate.primary
    : previewTemplate.primary
  const previewAccent = previewTheme === selectedTheme
    ? values.storefront_accent_color || previewTemplate.accent
    : previewTemplate.accent
  const previewLogo = assetPreviews.logo || profile?.logo
  const previewBanner = assetPreviews.storefront_banner || profile?.storefront_banner

  useEffect(() => {
    setPreviewTheme(selectedTheme)
  }, [selectedTheme])

  useEffect(() => {
    const previews = {}
    for (const [key, file] of [['logo', values.logo], ['storefront_banner', values.storefront_banner]]) {
      if (typeof File !== 'undefined' && file instanceof File) previews[key] = URL.createObjectURL(file)
    }
    setAssetPreviews(previews)
    return () => Object.values(previews).forEach((url) => URL.revokeObjectURL(url))
  }, [values.logo, values.storefront_banner])

  function updateField(key, value) {
    setValues((current) => ({ ...current, [key]: value }))
  }

  function chooseTemplate(theme) {
    setValues((current) => {
      const currentSettings = JSON.parse(current.settings || '{}')
      return {
        ...current,
        storefront_primary_color: theme.primary,
        storefront_accent_color: theme.accent,
        settings: JSON.stringify({ ...currentSettings, storefront_theme: theme.id }),
      }
    })
    setPreviewTheme(theme.id)
  }

  function updateSection(key, value) {
    setValues((current) => {
      const currentSettings = JSON.parse(current.settings || '{}')
      return {
        ...current,
        settings: JSON.stringify({
          ...currentSettings,
          storefront_sections: {
            ...(currentSettings.storefront_sections || {}),
            [key]: value,
          },
        }),
      }
    })
  }

  function updateFile(key, event) {
    updateField(key, event.target.files?.[0] || null)
  }

  return <div className="store-builder">
    <form className="module-form profile-editor storefront-editor" onSubmit={onSubmit}>
      <div className="storefront-editor-heading">
        <span className="storefront-editor-icon"><LayoutTemplate size={17} /></span>
        <div><h2>Design your pharmacy storefront</h2><p>Search, product browsing, cart, checkout and order tracking are built in. Customize the appearance, then publish when ready.</p></div>
      </div>

      <fieldset className="storefront-theme-picker">
        <legend>1. Browse and preview templates</legend>
        <p className="storefront-theme-help">Preview a design without changing your selection. Use a template to apply its starting colors; you can customize them below.</p>
        <div className="storefront-theme-options">
          {themes.map((theme) => <article
            key={theme.id}
            className={`storefront-theme-option ${selectedTheme === theme.id ? 'selected' : ''} ${previewTheme === theme.id ? 'previewing' : ''}`}
          >
            <span className={`storefront-theme-swatch storefront-theme-swatch-${theme.id}`} style={{ '--swatch-primary': theme.primary, '--swatch-accent': theme.accent }}>
              <i /><i /><i /><b />
            </span>
            <span className="storefront-theme-option-copy"><b>{theme.name}</b><small>{theme.description}</small></span>
            <div className="storefront-theme-actions">
              <button type="button" className="storefront-template-preview" onClick={() => setPreviewTheme(theme.id)} aria-pressed={previewTheme === theme.id}>
                <Eye size={13} />{previewTheme === theme.id ? 'Previewing' : 'Preview'}
              </button>
              <button type="button" className="storefront-template-use" onClick={() => chooseTemplate(theme)} disabled={selectedTheme === theme.id} aria-pressed={selectedTheme === theme.id}>
                {selectedTheme === theme.id ? <><Check size={13} /> Selected</> : 'Use template'}
              </button>
            </div>
          </article>)}
        </div>
      </fieldset>

      <div className="storefront-editor-step"><span>2</span><div><h3>Customize your branding</h3><p>Set your store identity, colors, and imagery.</p></div></div>
      <div className="storefront-editor-fields">
        <label className="module-field storefront-editor-wide">Store subdomain
          <div className="storefront-domain-field">
            <input required value={values.slug || ''} onChange={(event) => updateField('slug', event.target.value.toLowerCase().replace(/[^a-z0-9-]/g, '-'))} />
            <span>.{import.meta.env.VITE_PHARMACY_BASE_DOMAIN || 'your-domain.com'}</span>
          </div>
        </label>
        <label className="module-field">Pharmacy name
          <input required value={values.name || ''} onChange={(event) => updateField('name', event.target.value)} />
        </label>
        <label className="module-field">Store tagline
          <input maxLength={180} value={values.storefront_tagline || ''} onChange={(event) => updateField('storefront_tagline', event.target.value)} placeholder="A short welcome for customers" />
        </label>
        <label className="module-field storefront-editor-wide">Store description
          <textarea rows={3} value={values.storefront_description || ''} onChange={(event) => updateField('storefront_description', event.target.value)} placeholder="Tell customers about your pharmacy and services" />
        </label>
        <label className="module-field">Primary color
          <input type="color" value={values.storefront_primary_color || '#176B57'} onChange={(event) => updateField('storefront_primary_color', event.target.value)} />
        </label>
        <label className="module-field">Accent color
          <input type="color" value={values.storefront_accent_color || '#F3B33D'} onChange={(event) => updateField('storefront_accent_color', event.target.value)} />
        </label>
        <label className="module-field">Pharmacy logo
          <input type="file" accept="image/*" onChange={(event) => updateFile('logo', event)} />
        </label>
        <label className="module-field">Hero image
          <input type="file" accept="image/*" onChange={(event) => updateFile('storefront_banner', event)} />
        </label>
      </div>

      <fieldset className="storefront-section-options">
        <legend>3. Choose homepage sections</legend>
        <label><input type="checkbox" checked={sections.categories !== false} onChange={(event) => updateSection('categories', event.target.checked)} /> Show category browsing</label>
        <label><input type="checkbox" checked={sections.services !== false} onChange={(event) => updateSection('services', event.target.checked)} /> Show pickup, delivery, and contact cards</label>
      </fieldset>

      <fieldset className="storefront-fulfillment-options">
        <legend>Order options</legend>
        <label><input type="checkbox" checked={Boolean(values.storefront_pickup_enabled)} onChange={(event) => updateField('storefront_pickup_enabled', event.target.checked)} /> Customer pickup</label>
        <label><input type="checkbox" checked={Boolean(values.storefront_delivery_enabled)} onChange={(event) => updateField('storefront_delivery_enabled', event.target.checked)} /> Local delivery</label>
      </fieldset>

      <div className="storefront-editor-step"><span>5</span><div><h3>Publish your pharmacy</h3><p>Save a draft or publish the storefront for customers.</p></div></div>
      <div className="builder-actions">
        <button className="outline-button" type="submit" disabled={busy}>{busy ? 'Saving…' : 'Save changes'}</button>
        <button className="primary-button" type="button" onClick={onPublish} disabled={busy}><Globe size={15} />{busy ? 'Please wait…' : 'Publish website'}</button>
        {profile?.storefront_enabled && <button className="builder-unpublish" type="button" onClick={onUnpublish} disabled={busy}>{busy ? 'Please wait…' : 'Unpublish website'}</button>}
      </div>
      {profile?.slug && <p className="module-store-link">{profile.storefront_enabled ? 'Published website:' : 'Store address:'} <a href={storefrontUrl} target="_blank" rel="noreferrer">{values.slug || profile.slug}.{import.meta.env.VITE_PHARMACY_BASE_DOMAIN || window.location.host} <ArrowRight size={12} /></a></p>}
    </form>

    <section className={`store-live-preview ${previewMode} preview-theme-${previewTheme}`} aria-label="Storefront preview">
      <div className="preview-toolbar">
        <span><Eye size={15} /> 4. Previewing {previewTemplate.name}</span>
        <div>
          <button type="button" className={previewMode === 'desktop' ? 'selected' : ''} onClick={() => setPreviewMode('desktop')} aria-pressed={previewMode === 'desktop'}>Desktop</button>
          <button type="button" className={previewMode === 'mobile' ? 'selected' : ''} onClick={() => setPreviewMode('mobile')} aria-pressed={previewMode === 'mobile'}>Mobile</button>
        </div>
      </div>
      <div className="preview-browser">
        <div className="preview-browser-bar"><i /><i /><i /><span>{values.slug || profile?.slug || 'your-store'}.{import.meta.env.VITE_PHARMACY_BASE_DOMAIN || window.location.host}</span></div>
        <div className="preview-store-page" style={{ '--preview-primary': previewPrimary, '--preview-accent': previewAccent }}>
          <div className="preview-store-header">{previewLogo ? <img src={previewLogo} alt="" /> : <Store size={18} />}<strong>{values.name || 'Your pharmacy'}</strong><span>{profile?.city}</span></div>
          <div className="preview-store-banner" style={previewBanner ? { backgroundImage: `linear-gradient(90deg,#102a25c9,#102a2555),url(${previewBanner})` } : undefined}>
            <small>{values.storefront_tagline || 'YOUR LOCAL PHARMACY, ONLINE'}</small>
            <h3>{values.storefront_delivery_enabled ? 'Healthcare delivered to your doorstep' : 'Your local pharmacy, made easy'}</h3>
            <p>{values.storefront_description || 'Browse products and order for pickup or delivery.'}</p>
            <span>Shop products <ArrowRight size={13} /></span>
          </div>
          {sections.services !== false && <div className="preview-services"><b>Pharmacy services</b><div>{values.storefront_pickup_enabled && <span>Pickup</span>}{values.storefront_delivery_enabled && <span>Local delivery</span>}<span>Contact the pharmacy</span></div></div>}
          {sections.categories !== false && <div className="preview-catalog"><div><b>Shop by category</b><span>Browse all products</span></div><section><i /><i /><i /></section></div>}
        </div>
      </div>
    </section>
  </div>
}
