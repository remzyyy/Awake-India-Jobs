import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { RichText } from './RichText'
import { salary } from './ui'

const WELCOME = {
  bot: true,
  text: "Hi! 👋 I am the Awake India Jobs assistant. Ask me anything about jobs, companies, salaries, your resume or how to use the portal. Hindi and Hinglish are fine too.",
  suggestions: ['Find remote Python jobs above 12 LPA', 'Tell me about TCS', 'Python developer salary in Pune', 'How do I apply for a job?', 'Interview tips'],
}
const KEY = 'chat:v1'
const SR = typeof window !== 'undefined' ? (window.SpeechRecognition || window.webkitSpeechRecognition) : null
const TTS = typeof window !== 'undefined' && 'speechSynthesis' in window
const isHindi = (s) => /[\u0900-\u097F]/.test(s)
const plain = (s) => (s || '').replace(/\[([^\]]+)\]\([^)]*\)/g, '').replace(/[*_#>]/g, '').replace(/^\s*-\s+/gm, '').replace(/\s+/g, ' ').trim()

function speak(text, lang) {
  if (!TTS) return
  window.speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(plain(text).slice(0, 1200))
  const l = isHindi(text) ? 'hi-IN' : (lang === 'hi-IN' ? 'hi-IN' : 'en-IN')
  u.lang = l
  const v = window.speechSynthesis.getVoices().find((x) => x.lang === l) || window.speechSynthesis.getVoices().find((x) => x.lang.startsWith(l.slice(0, 2)))
  if (v) u.voice = v
  window.speechSynthesis.speak(u)
}
export default function Chatbot() {
  const [open, setOpen] = useState(false)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [msgs, setMsgs] = useState(() => { try { return JSON.parse(sessionStorage.getItem(KEY)) || [WELCOME] } catch { return [WELCOME] } })
  const [ctx, setCtx] = useState(() => { try { return JSON.parse(sessionStorage.getItem(KEY + ':ctx')) || {} } catch { return {} } })
  const [lang, setLang] = useState(() => localStorage.getItem('chat:lang') || 'en-IN')
  const [voiceOut, setVoiceOut] = useState(() => localStorage.getItem('chat:voiceout') !== '0')
  const [listening, setListening] = useState(false)
  const rec = useRef()
  const sendRef = useRef()
  const end = useRef()
  useEffect(() => { localStorage.setItem('chat:lang', lang) }, [lang])
  useEffect(() => { localStorage.setItem('chat:voiceout', voiceOut ? '1' : '0'); if (!voiceOut && TTS) window.speechSynthesis.cancel() }, [voiceOut])
  useEffect(() => () => { rec.current?.abort?.(); if (TTS) window.speechSynthesis.cancel() }, [])

  function mic() {
    if (listening) { rec.current?.stop(); return }
    if (!SR) { setMsgs((m) => [...m, { bot: true, text: 'Voice input is not supported in this browser. Please use Chrome or Edge.' }]); return }
    if (TTS) window.speechSynthesis.cancel()
    const r = new SR()
    r.lang = lang; r.interimResults = true; r.continuous = false
    let finalText = ''
    r.onresult = (e) => {
      let t = ''
      for (let i = 0; i < e.results.length; i++) t += e.results[i][0].transcript
      setText(t); if (e.results[e.results.length - 1].isFinal) finalText = t
    }
    r.onerror = (e) => {
      setListening(false)
      const msg = e.error === 'not-allowed' ? 'Microphone permission is blocked. Allow the mic in the browser address bar and try again.' : e.error === 'no-speech' ? '' : 'Could not hear you. Please try again.'
      if (msg) setMsgs((m) => [...m, { bot: true, text: msg }])
    }
    r.onend = () => { setListening(false); if (finalText.trim()) sendRef.current(finalText) }
    rec.current = r; setListening(true); r.start()
  }  useEffect(() => { sessionStorage.setItem(KEY, JSON.stringify(msgs.slice(-40))); sessionStorage.setItem(KEY + ':ctx', JSON.stringify(ctx)) }, [msgs, ctx])
  useEffect(() => { end.current?.scrollIntoView?.({ behavior: 'smooth' }) }, [msgs, open, busy])

  async function send(raw) {
    const q = (raw ?? text).trim()
    if (!q || busy) return
    setText(''); setBusy(true)
    const history = msgs.filter((m) => m.text).slice(-8).map((m) => ({ role: m.bot ? 'bot' : 'user', text: m.text.slice(0, 500) }))
    setMsgs((m) => [...m.map((x) => ({ ...x, suggestions: undefined })), { text: q }])
    try {
      const r = await api('/ai/chat', { method: 'POST', body: { message: q.slice(0, 500), history, context: ctx } })
      setCtx(r.context || {})
      setMsgs((m) => [...m, { bot: true, text: r.reply, jobs: r.jobs, companies: r.companies, suggestions: r.suggestions }])
      if (voiceOut) speak(r.reply, lang)
    } catch (err) {
      setMsgs((m) => [...m, { bot: true, text: err.message || 'Something went wrong. Please try again.' }])
    }
    setBusy(false)
  }
  sendRef.current = send
  const reset = () => { setMsgs([WELCOME]); setCtx({}) }

  return (
    <>
      {open && (
        <section className="card chat" aria-label="Awake India Jobs assistant">
          <div className="spread" style={{ padding: '10px 14px', borderBottom: '1px solid var(--border)' }}>
            <strong>🤖 Ask AI</strong>
            <span><button className="btn ghost sm" onClick={() => setLang(lang === 'hi-IN' ? 'en-IN' : 'hi-IN')} title="Voice language" aria-label="Voice language">{lang === 'hi-IN' ? 'हिं' : 'EN'}</button><button className="btn ghost sm" onClick={() => setVoiceOut(!voiceOut)} title="Read answers aloud" aria-pressed={voiceOut}>{voiceOut ? '🔊' : '🔇'}</button><button className="btn ghost sm" onClick={reset} title="Start a new chat">New chat</button><button className="icon-btn" onClick={() => setOpen(false)} aria-label="Close chat">✕</button></span>
          </div>
          <div className="chat-body" aria-live="polite">
            {msgs.map((m, i) => (
              <div key={i}>
                <div className={`msg ${m.bot ? '' : 'me'}`}>{m.bot ? <RichText text={m.text} /> : m.text}</div>
                {m.jobs?.map((j) => (
                  <Link key={j.id} to={`/jobs/${j.id}`} onClick={() => setOpen(false)} className="card chat-job">
                    <strong>{j.title}</strong>{j.sponsored && <span className="tag gold" style={{ marginLeft: 6 }}>Sponsored</span>}
                    <div className="small muted">{j.company.name} · {j.location} · {j.work_mode} · {salary(j)}</div>
                    {j.match && <div className="small">✨ {Math.round(j.match.score)}% match</div>}
                  </Link>))}
                {m.companies?.map((c) => (
                  <Link key={c.id} to={`/companies/${c.id}`} onClick={() => setOpen(false)} className="card chat-job">
                    <strong>{c.name}</strong> <span className="tag">{c.sector}</span>
                    <div className="small muted">{[c.industry, c.location].filter(Boolean).join(' · ')}{c.review_count ? ` · ⭐ ${c.rating} (${c.review_count})` : ''}{c.open_jobs ? ` · ${c.open_jobs} open jobs` : ''}</div>
                  </Link>))}
                {m.suggestions?.length > 0 && i === msgs.length - 1 && <div className="chips-row">{m.suggestions.map((s) => <button key={s} className="opt" onClick={() => send(s)} disabled={busy}>{s}</button>)}</div>}
              </div>))}
            {busy && <div className="msg typing" aria-label="Typing"><span /><span /><span /></div>}
            <div ref={end} />
          </div>
          <form onSubmit={(e) => { e.preventDefault(); send() }} className="row nogrow" style={{ padding: 10, borderTop: '1px solid var(--border)', flexWrap: 'nowrap' }}>
            <input value={text} onChange={(e) => setText(e.target.value)} placeholder={listening ? (lang === 'hi-IN' ? 'सुन रहा हूँ…' : 'Listening…') : 'Ask me anything… / कुछ भी पूछिए'} aria-label="Message" maxLength={500} autoFocus />
            <button type="button" className={"btn ghost"} onClick={mic} disabled={busy} aria-label={listening ? 'Stop listening' : 'Speak your question'} title={lang === 'hi-IN' ? 'बोलिए (Hindi)' : 'Speak (English)'}>{listening ? '⏹️' : '🎤'}</button>
            <button className="btn" disabled={busy || !text.trim()}>Send</button>
          </form>
        </section>
      )}
      <button className="btn chat-fab" onClick={() => setOpen(!open)} aria-expanded={open}>🤖 Ask AI</button>
    </>
  )
}
