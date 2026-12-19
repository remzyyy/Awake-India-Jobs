import { useEffect, useRef, useState } from 'react'
import { api, toast } from '../api'

const PERIODS = { hour: 'Per hour', day: 'Per day', week: 'Per week', month: 'Per month', year: 'Per year' }
const SHORT = { hour: 'hr', day: 'day', week: 'wk', month: 'mo', year: 'yr' }

/** "₹5L / yr", "₹500 / hr" */
export function fmtPay(amount, period) {
  if (!amount || !period) return ''
  const a = Number(amount)
  const text = a >= 100000 ? `${+(a / 100000).toFixed(2)}L` : a >= 1000 ? a.toLocaleString('en-IN') : String(a)
  return `₹${text} / ${SHORT[period]}`
}

export default function PayModal({ amount, period, onClose, onSaved }) {
  const [val, setVal] = useState(amount ? Number(amount).toLocaleString('en-IN') : '')
  const [per, setPer] = useState(period || 'year')
  const [more, setMore] = useState(['day', 'week', 'month'].includes(period))
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const first = useRef()
  useEffect(() => {
    first.current?.focus()
    const esc = (e) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', esc)
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => { document.removeEventListener('keydown', esc); document.body.style.overflow = prev }
  }, [onClose])

  const raw = Number(val.replace(/[^\d.]/g, ''))
  async function save(e) {
    e.preventDefault(); setErr('')
    if (!raw || raw <= 0) return setErr('Enter the lowest pay you would accept')
    setBusy(true)
    try { await api('/candidate/profile', { method: 'PUT', body: { pref_pay_amount: raw, pref_pay_period: per } }); toast('Pay preference saved'); onSaved(); onClose() } catch (x) { setErr(x.message) }
    setBusy(false)
  }
  async function remove() {
    setBusy(true)
    try { await api('/candidate/profile', { method: 'PUT', body: { pref_pay_amount: null, pref_pay_period: null, pref_min_pay: null } }); toast('Pay preference removed'); onSaved(); onClose() } catch (x) { setErr(x.message) }
    setBusy(false)
  }
  const periods = more ? Object.keys(PERIODS) : ['hour', 'year']
  return (
    <div className="modal-back" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <form className="modal" role="dialog" aria-modal="true" aria-labelledby="pay-title" onSubmit={save}>
        <div className="spread"><h2 id="pay-title" style={{ margin: 0 }}>Edit pay preference</h2><button type="button" className="icon-btn" onClick={onClose} aria-label="Close">✕</button></div>
        <p style={{ fontWeight: 600, margin: '18px 0 14px' }}>What's the lowest pay you want us to show you?</p>
        <label htmlFor="pay-amt" style={{ marginTop: 0 }}>Minimum base pay *</label>
        <div className="muted small" style={{ marginBottom: 6 }}>Not shown to employers.</div>
        <div className="money"><span aria-hidden="true">₹</span>
          <input id="pay-amt" ref={first} inputMode="numeric" value={val} placeholder="5,00,000" aria-invalid={!!err}
            onChange={(e) => { const d = e.target.value.replace(/[^\d]/g, '').slice(0, 9); setVal(d ? Number(d).toLocaleString('en-IN') : '') }} /></div>
        <label>Pay period *</label>
        <div className="row nogrow" role="radiogroup" aria-label="Pay period">
          {periods.map((k) => <button type="button" key={k} role="radio" aria-checked={per === k} className={`period ${per === k ? 'on' : ''}`} onClick={() => setPer(k)}>{PERIODS[k]}</button>)}
        </div>
        {!more && <button type="button" className="btn ghost sm" style={{ marginTop: 10, paddingLeft: 0 }} onClick={() => setMore(true)}>Show more pay periods ▾</button>}
        <div className="info-banner" style={{ marginTop: 18 }}><span aria-hidden="true">💡</span> We may show jobs below this amount that match your other preferences.</div>
        {err && <div className="alert error" role="alert">{err}</div>}
        <div className="spread" style={{ marginTop: 18 }}>
          {amount ? <button type="button" className="btn ghost" style={{ color: 'var(--danger)' }} onClick={remove} disabled={busy}>Delete</button> : <span />}
          <button className="btn" disabled={busy}>{busy ? 'Saving…' : 'Save to profile'}</button>
        </div>
      </form>
    </div>
  )
}
