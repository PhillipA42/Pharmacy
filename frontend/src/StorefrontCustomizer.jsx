import { useEffect, useState } from 'react'
import { ArrowRight, Check, Eye, Globe, LayoutTemplate } from 'lucide-react'
import StorefrontPreview from './StorefrontPreview.jsx'
import StorefrontPaymentSetup from './StorefrontPaymentSetup.jsx'

export const storefrontThemes = [
  {
    id: 'professional',
    name: 'Professional pharmacy',
    description: 'A clean emerald storefront with familiar, easy-to-use shopping.',
    primary: '#087F5B',
    accent: '#D1FAE5',
  },
  {
    id: 'luxury',
    name: 'Luxury wellness',
    description: 'An editorial forest-and-gold look for a premium wellness brand.',
    primary: '#163D32',
    accent: '#C5A46D',
  },
  {
    id: 'clinical_care',
    name: 'Clinical care',
    description: 'A clear, reassuring storefront centered on pharmacy services and prescriptions.',
    primary: '#1976D2',
    accent: '#14B8A6',
  },
  {
    id: 'digital_pharmacy',
    name: 'Digital pharmacy',
    description: 'A contemporary teal-and-violet experience for connected pharmacy services.',
    primary: '#0F9D9A',
    accent: '#8B5CF6',
  },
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
  {
    id: 'simple',
    name: 'Start from scratch',
    description: 'A minimal storefront canvas for a pharmacy owner to shape.',
    primary: '#087F5B',
    accent: '#D1FAE5',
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
  const selectedTheme = storefrontThemes.some((theme) => theme.id === settings.storefront_theme)
    ? settings.storefront_theme
    : 'professional'
  const [previewTheme, setPreviewTheme] = useState(selectedTheme)
  const [assetPreviews, setAssetPreviews] = useState({})
  const sections = settings.storefront_sections || {}
  const previewTemplate = storefrontThemes.find((theme) => theme.id === previewTheme) || storefrontThemes[0]
  const previewPrimary = previewTheme === selectedTheme
    ? values.storefront_primary_color || previewTemplate.primary
    : previewTemplate.primary
  const previewAccent = previewTheme === selectedTheme
    ? values.storefront_accent_color || previewTemplate.accent
    : previewTemplate.accent
  const previewLogo = assetPreviews.logo || profile?.logo
  const previewBanner = assetPreviews.storefront_banner || profile?.storefront_banner
  const details = settings.storefront_details || {}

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

  function updateDetail(key, value) {
    setValues((current) => {
      const currentSettings = JSON.parse(current.settings || '{}')
      return {
        ...current,
        settings: JSON.stringify({
          ...currentSettings,
          storefront_details: {
            ...(currentSettings.storefront_details || {}),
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
          {storefrontThemes.map((theme) => <article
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
          <input type="color" value={values.storefront_primary_color || '#087F5B'} onChange={(event) => updateField('storefront_primary_color', event.target.value)} />
        </label>
        <label className="module-field">Accent color
          <input type="color" value={values.storefront_accent_color || '#D1FAE5'} onChange={(event) => updateField('storefront_accent_color', event.target.value)} />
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
        {selectedTheme !== 'luxury' && <label><input type="checkbox" checked={sections.services !== false} onChange={(event) => updateSection('services', event.target.checked)} /> {selectedTheme === 'clinical_care' ? 'Show healthcare services' : selectedTheme === 'digital_pharmacy' ? 'Show digital pharmacy services' : 'Show pickup, delivery, and contact cards'}</label>}
        <label><input type="checkbox" checked={sections.featured !== false} onChange={(event) => updateSection('featured', event.target.checked)} /> Show featured products</label>
        {selectedTheme !== 'luxury' && selectedTheme !== 'clinical_care' && selectedTheme !== 'digital_pharmacy' && <>
          <label><input type="checkbox" checked={sections.promotion !== false} onChange={(event) => updateSection('promotion', event.target.checked)} /> Show pharmacy promotion</label>
          <label><input type="checkbox" checked={sections.bestsellers !== false} onChange={(event) => updateSection('bestsellers', event.target.checked)} /> Show bestsellers when sales data is available</label>
          <label><input type="checkbox" checked={sections.benefits !== false} onChange={(event) => updateSection('benefits', event.target.checked)} /> Show why choose us</label>
        </>}
        {selectedTheme === 'luxury' && <>
          <label><input type="checkbox" checked={sections.brands !== false} onChange={(event) => updateSection('brands', event.target.checked)} /> Show featured brands when catalog data is available</label>
          <label><input type="checkbox" checked={sections.editorial !== false} onChange={(event) => updateSection('editorial', event.target.checked)} /> Show the wellness editorial when configured</label>
        </>}
      </fieldset>

      <fieldset className="storefront-section-options storefront-business-details">
        <legend>Store information</legend>
        {selectedTheme === 'clinical_care' && <label className="storefront-detail-wide">Additional healthcare services
          <textarea rows={3} maxLength={720} value={Array.isArray(details.clinical_services) ? details.clinical_services.join('\n') : details.clinical_services || ''} onChange={(event) => updateDetail('clinical_services', event.target.value.split(/\r?\n/).map((service) => service.trim()).filter(Boolean).slice(0, 8))} placeholder={'Add services offered by your pharmacy, one per line.\nFor example: Health consultations'} />
          <small>Only list services your pharmacy actually offers. Each line is shown on your storefront.</small>
        </label>}
        {selectedTheme !== 'clinical_care' && <label>Editorial article title
          <input maxLength={140} value={details.editorial_title || ''} onChange={(event) => updateDetail('editorial_title', event.target.value)} placeholder="A pharmacy guide to everyday wellness" />
        </label>}
        {selectedTheme !== 'clinical_care' && <label>Editorial article URL
          <input type="url" value={details.editorial_url || ''} onChange={(event) => updateDetail('editorial_url', event.target.value)} placeholder="https://" />
        </label>}
        {selectedTheme !== 'clinical_care' && <label className="storefront-detail-wide">Editorial summary
          <textarea rows={2} maxLength={500} value={details.editorial_description || ''} onChange={(event) => updateDetail('editorial_description', event.target.value)} placeholder="Add an owner-written health tip or educational article summary" />
        </label>}
        {selectedTheme !== 'clinical_care' && <label>Promotion heading
          <input maxLength={140} value={details.promotion_title || ''} onChange={(event) => updateDetail('promotion_title', event.target.value)} placeholder="Trusted essentials, close to home" />
        </label>}
        {selectedTheme !== 'clinical_care' && <label className="storefront-detail-wide">Promotion message
          <textarea rows={2} maxLength={500} value={details.promotion_description || ''} onChange={(event) => updateDetail('promotion_description', event.target.value)} placeholder="Share a current offer, featured service or welcome message" />
        </label>}
        <label className="storefront-detail-wide">Opening hours
          <textarea rows={2} maxLength={500} value={details.opening_hours || ''} onChange={(event) => updateDetail('opening_hours', event.target.value)} placeholder="For example: Mon–Sat, 8:00 AM–8:00 PM" />
        </label>
        <label>Privacy policy URL
          <input type="url" value={details.privacy_policy_url || ''} onChange={(event) => updateDetail('privacy_policy_url', event.target.value)} placeholder="https://" />
        </label>
        <label>Returns policy URL
          <input type="url" value={details.returns_policy_url || ''} onChange={(event) => updateDetail('returns_policy_url', event.target.value)} placeholder="https://" />
        </label>
        <label>Instagram URL
          <input type="url" value={details.instagram_url || ''} onChange={(event) => updateDetail('instagram_url', event.target.value)} placeholder="https://" />
        </label>
        <label>Facebook URL
          <input type="url" value={details.facebook_url || ''} onChange={(event) => updateDetail('facebook_url', event.target.value)} placeholder="https://" />
        </label>
      </fieldset>

      <fieldset className="storefront-fulfillment-options">
        <legend>Order options</legend>
        <label><input type="checkbox" checked={Boolean(values.storefront_pickup_enabled)} onChange={(event) => updateField('storefront_pickup_enabled', event.target.checked)} /> Customer pickup</label>
        <label><input type="checkbox" checked={Boolean(values.storefront_delivery_enabled)} onChange={(event) => updateField('storefront_delivery_enabled', event.target.checked)} /> Local delivery</label>
      </fieldset>

      <StorefrontPaymentSetup pharmacyId={profile?.id} />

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
        <StorefrontPreview
          previewTheme={previewTheme}
          values={values}
          profile={profile}
          previewPrimary={previewPrimary}
          previewAccent={previewAccent}
          previewLogo={previewLogo}
          previewBanner={previewBanner}
          sections={sections}
          details={details}
        />
      </div>
    </section>
  </div>
}
