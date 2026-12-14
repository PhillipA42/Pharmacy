import { useEffect, useState } from 'react'
import { apiRequest, readSession } from './api.js'

const initialValues = {
  environment: 'SANDBOX',
  shortcode: '',
  transaction_type: 'CustomerPayBillOnline',
  consumer_key: '',
  consumer_secret: '',
  passkey: '',
}

export default function StorefrontPaymentSetup({ pharmacyId }) {
  const session = readSession()
  const [values, setValues] = useState(initialValues)
  const [configured, setConfigured] = useState(false)
  const [callbackReady, setCallbackReady] = useState(false)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    let active = true
    apiRequest('/api/payments/mpesa-account/', {
      token: session?.access,
      pharmacyId,
    }).then((data) => {
      if (!active) return
      setValues((current) => ({
        ...current,
        environment: data.environment || current.environment,
        shortcode: data.shortcode || '',
        transaction_type: data.transaction_type || current.transaction_type,
      }))
      setConfigured(Boolean(data.configured))
      setCallbackReady(Boolean(data.callback_ready))
    }).catch((requestError) => {
      if (active) setError(requestError.message)
    }).finally(() => {
      if (active) setLoading(false)
    })
    return () => { active = false }
  }, [pharmacyId, session?.access])

  async function save() {
    setBusy(true)
    setError('')
    setNotice('')
    const payload = { ...values }
    for (const key of ['consumer_key', 'consumer_secret', 'passkey']) {
      if (!payload[key]) delete payload[key]
    }
    try {
      const data = await apiRequest('/api/payments/mpesa-account/', {
        token: session?.access,
        pharmacyId,
        method: 'PUT',
        body: JSON.stringify(payload),
      })
      setConfigured(Boolean(data.configured))
      setCallbackReady(Boolean(data.callback_ready))
      setValues((current) => ({
        ...current,
        consumer_key: '',
        consumer_secret: '',
        passkey: '',
      }))
      setNotice(data.checkout_enabled
        ? 'M-Pesa checkout is ready for this pharmacy.'
        : 'Credentials saved. Complete the callback setup below to enable checkout.')
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setBusy(false)
    }
  }

  function update(key, value) {
    setValues((current) => ({ ...current, [key]: value }))
  }

  return <fieldset className="storefront-section-options storefront-business-details storefront-payment-setup" onKeyDown={(event) => {
    if (event.key === 'Enter') event.preventDefault()
  }}>
    <legend>M-Pesa checkout</legend>
    <p className="storefront-payment-help">Connect this pharmacy’s own Safaricom Daraja PayBill or Till. API secrets are encrypted before storage and are never shown again after saving.</p>
    {loading ? <p className="storefront-payment-status">Loading payment setup…</p> : <>
      <label>Environment
        <select value={values.environment} onChange={(event) => update('environment', event.target.value)}>
          <option value="SANDBOX">Sandbox</option>
          <option value="PRODUCTION">Production</option>
        </select>
      </label>
      <label>PayBill or Till number
        <input inputMode="numeric" autoComplete="off" value={values.shortcode} onChange={(event) => update('shortcode', event.target.value)} />
      </label>
      <label>Merchant type
        <select value={values.transaction_type} onChange={(event) => update('transaction_type', event.target.value)}>
          <option value="CustomerPayBillOnline">PayBill</option>
          <option value="CustomerBuyGoodsOnline">Till / Buy Goods</option>
        </select>
      </label>
      <label>Daraja consumer key
        <input type="password" autoComplete="new-password" value={values.consumer_key} onChange={(event) => update('consumer_key', event.target.value)} placeholder={configured ? 'Saved; leave blank to keep current' : 'Enter consumer key'} />
      </label>
      <label>Daraja consumer secret
        <input type="password" autoComplete="new-password" value={values.consumer_secret} onChange={(event) => update('consumer_secret', event.target.value)} placeholder={configured ? 'Saved; leave blank to keep current' : 'Enter consumer secret'} />
      </label>
      <label className="storefront-detail-wide">Daraja passkey
        <input type="password" autoComplete="new-password" value={values.passkey} onChange={(event) => update('passkey', event.target.value)} placeholder={configured ? 'Saved; leave blank to keep current' : 'Enter passkey'} />
      </label>
      <div className="storefront-payment-status" role="status">
        {configured ? 'Merchant credentials saved.' : 'M-Pesa is not configured yet.'}
        {!callbackReady && ' A platform administrator must configure the public HTTPS MPESA_CALLBACK_URL before customers can pay.'}
      </div>
      {error && <div className="api-error" role="alert">{error}</div>}
      {notice && <div className="module-notice" role="status">{notice}</div>}
      <button className="outline-button storefront-payment-save" type="button" onClick={save} disabled={busy || !pharmacyId}>
        {busy ? 'Saving payment setup…' : 'Save M-Pesa setup'}
      </button>
    </>}
  </fieldset>
}
