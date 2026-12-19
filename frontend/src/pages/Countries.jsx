import { useState } from 'react'
import { LOCALES, getLocale, setLocale } from '../i18n'

const Check = <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12.5 10 17 19 7" /></svg>

export default function Countries() {
  const [q, setQ] = useState('')
  const cur = getLocale()
  const s = q.trim().toLowerCase()
  const list = s ? LOCALES.filter(([c, n, e]) => `${c} ${n} ${e}`.toLowerCase().includes(s)) : LOCALES
  return (
    <section className="countries notranslate" translate="no">
      <h1>Country and language</h1>
      <input className="countries-search" type="search" placeholder="Search" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search country or language" />
      {list.length === 0 ? <p className="muted">No country or language matches “{q}”.</p> : (
        <ul className="countries-grid">
          {list.map(([c, native, en, lang]) => {
            const on = cur.country === c && cur.lang === lang
            return (
              <li key={`${c}-${lang}`}>
                <button className={`country ${on ? 'on' : ''}`} aria-current={on ? 'true' : undefined} onClick={() => !on && setLocale(c, lang)}>
                  <span className="country-check">{on && Check}</span>
                  <span className="country-code">{c}</span>
                  <span className="country-text"><span className="country-native">{native}</span><span className="country-en">{en}</span></span>
                </button>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
