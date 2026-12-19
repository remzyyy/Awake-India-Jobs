import { useEffect, useRef, useState } from 'react'
import { api, toast } from '../api'

const SR = typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : null
const PROMPTS = [
  ['hi-IN', 'Hindi / Hinglish', 'Say in Hindi or Hinglish: "Mera naam Rahul hai, main Lucknow se hoon. Maine BCA kiya hai 2024 mein. Mujhe Python aur SQL aata hai. Do saal ka experience hai. Maine ek library management project banaya hai."'],
  ['en-IN', 'English', 'Say: "My name is Priya, I live in Pune. I finished B.Tech in 2023. I know React and JavaScript, with one year of experience. I built a portfolio website."'],
]

/** Speak (or type) in Hindi, Hinglish or English. We build a profile draft and a resume from it. */
export default function VoiceProfile({ onSaved }) {
  const [lang, setLang] = useState('hi-IN')
  const [listening, setListening] = useState(false)
  const [text, setText] = useState('')
  const [draft, setDraft] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const rec = useRef(null)
  const base = useRef('')

  useEffect(() => () => rec.current?.abort?.(), [])

  function start() {
    setErr('')
    if (!SR) return setErr('Voice input is not supported in this browser. Use Chrome or Edge, or type below. Typing works the same.')
    const r = new SR()
    r.lang = lang; r.continuous = true; r.interimResults = true
    base.current = text ? text.trim() + ' ' : ''
    r.onresult = (e) => {
      let s = ''
      for (let i = 0; i < e.results.length; i++) s += e.results[i][0].transcript + ' '
      setText(base.current + s.trim())
    }
    r.onerror = (e) => { setListening(false); setErr(e.error === 'not-allowed' ? 'Microphone permission is blocked. Allow it in the address bar, or type below.' : e.error === 'no-speech' ? 'We did not hear anything. Try again.' : 'Voice error: ' + e.error) }
    r.onend = () => setListening(false)
    rec.current = r
    try { r.start(); setListening(true) } catch { setListening(false) }
  }
  const stop = () => { rec.current?.stop(); setListening(false) }

  async function build() {
    setBusy(true); setErr('')
    try { setDraft(await api('/candidate/voice/draft', { method: 'POST', body: { transcript: text } })) } catch (e) { setErr(e.message) }
    setBusy(false)
  }
  async function save() {
    setBusy(true); setErr('')
    try { await api('/candidate/voice/apply', { method: 'POST', body: { ...draft, create_resume: true } }); toast('Profile and resume created'); setDraft(null); setText(''); onSaved() } catch (e) { setErr(e.message) }
    setBusy(false)
  }
  const set = (k) => (e) => setDraft({ ...draft, [k]: e.target.value })
  const prompt = PROMPTS.find((p) => p[0] === lang)[2]

  if (draft) {
    return (
      <div className="card">
        <h2>Check your draft</h2>
        <p className="muted small">We understood <strong>{draft.language}</strong>. Fix anything that is wrong, then save. This also creates a resume (DOCX) you can use to apply.</p>
        <div className="row"><div><label>Name</label><input value={draft.name} onChange={set('name')} /></div><div><label>City</label><input value={draft.location} onChange={set('location')} /></div>
          <div><label>Experience (years)</label><input type="number" min="0" step="0.5" value={draft.experience_years} onChange={(e) => setDraft({ ...draft, experience_years: Number(e.target.value) })} /></div></div>
        <label>Headline</label><input value={draft.headline} onChange={set('headline')} maxLength={150} />
        <label>Summary</label><textarea value={draft.summary} onChange={set('summary')} maxLength={2000} style={{ minHeight: 80 }} />
        <label>Skills (comma separated)</label><input value={draft.skills.join(', ')} onChange={(e) => setDraft({ ...draft, skills: e.target.value.split(',').map((s) => s.trim()).filter(Boolean) })} />
        <div>{draft.skills.map((s) => <span className="chip info" key={s}>{s}</span>)}</div>
        <label>Education</label>
        {draft.education.length ? draft.education.map((ed, i) => <div className="row" key={i} style={{ marginBottom: 6 }}>
          <input aria-label="Degree" value={ed.degree} onChange={(e) => setDraft({ ...draft, education: draft.education.map((x, k) => (k === i ? { ...x, degree: e.target.value } : x)) })} />
          <input aria-label="College" placeholder="College" value={ed.institution} onChange={(e) => setDraft({ ...draft, education: draft.education.map((x, k) => (k === i ? { ...x, institution: e.target.value } : x)), college: e.target.value })} />
          <input aria-label="Year" style={{ maxWidth: 90 }} value={ed.year} onChange={(e) => setDraft({ ...draft, education: draft.education.map((x, k) => (k === i ? { ...x, year: e.target.value } : x)) })} /></div>) : <p className="small muted">No education found. You can add it later in Profile details.</p>}
        {draft.projects.length > 0 && <><label>Projects</label>{draft.projects.map((p, i) => <input key={i} style={{ marginBottom: 6 }} value={p.description} onChange={(e) => setDraft({ ...draft, projects: draft.projects.map((x, k) => (k === i ? { ...x, description: e.target.value, title: e.target.value.slice(0, 60) } : x)) })} />)}</>}
        {err && <div className="alert error" role="alert">{err}</div>}
        <div className="row nogrow" style={{ marginTop: 14 }}><button className="btn" onClick={save} disabled={busy}>{busy ? 'Saving…' : 'Save profile + create resume'}</button><button className="btn secondary" onClick={() => setDraft(null)}>Back</button></div>
      </div>
    )
  }
  return (
    <div className="card">
      <h2>🎤 Build your profile by speaking</h2>
      <p className="muted">Speak in Hindi, Hinglish or English. We write your profile and a resume for you. No typing needed.</p>
      <div className="row nogrow" role="radiogroup" aria-label="Language">{PROMPTS.map(([k, name]) => <button key={k} type="button" role="radio" aria-checked={lang === k} className={`period ${lang === k ? 'on' : ''}`} onClick={() => setLang(k)} disabled={listening}>{name}</button>)}</div>
      <p className="small muted" style={{ margin: '10px 0' }}>{prompt}</p>
      <div style={{ textAlign: 'center', margin: '14px 0' }}>
        <button type="button" className={`mic ${listening ? 'on' : ''}`} onClick={listening ? stop : start} aria-pressed={listening} aria-label={listening ? 'Stop recording' : 'Start recording'}>{listening ? '■' : '🎤'}</button>
        <div className="small muted" aria-live="polite">{listening ? 'Listening… tap to stop' : SR ? 'Tap the mic and start speaking' : 'Voice is not available in this browser, please type'}</div>
      </div>
      <label htmlFor="vt">What we heard (you can edit or type here)</label>
      <textarea id="vt" value={text} onChange={(e) => setText(e.target.value)} maxLength={4000} placeholder="Your words appear here…" style={{ minHeight: 120 }} />
      {err && <div className="alert error" role="alert">{err}</div>}
      <button className="btn" style={{ marginTop: 12 }} onClick={build} disabled={busy || text.trim().length < 10}>{busy ? 'Working…' : 'Make my profile'}</button>
    </div>
  )
}
