import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, toast, useFetch } from '../api'
import { ErrorBox, Skeleton, fmtDate } from '../components/ui'

const EMPTY = {
  exp: { role: '', company: '', location: '', start: '', end: '', points: '' },
  edu: { degree: '', school: '', location: '', start: '', end: '', details: '' },
  proj: { name: '', link: '', points: '' },
}
const ATS_LABEL = { best: 'Best for ATS', high: 'ATS friendly', medium: 'Best for sharing' }

export default function ResumeBuilder() {
  const [params, setParams] = useSearchParams()
  const tab = params.get('tab') === 'ats' ? 'ats' : params.get('tab') === 'payments' ? 'payments' : 'build'
  const setTab = (t) => setParams((p) => { const n = new URLSearchParams(p); n.set('tab', t); return n }, { replace: true })
  const cfg = useFetch('/resume-builder/config')
  const [unlockOpen, setUnlockOpen] = useState(false)
  const c = cfg.data

  return (
    <>
      <div className="rb-hero">
        <div>
          <div className="rb-eyebrow">Resume Builder</div>
          <h1>Build a resume that gets past the ATS and in front of recruiters</h1>
          <p className="muted">Make a free ATS-friendly resume, or choose a premium design. Then check your ATS score against any job.</p>
        </div>
        {c && (c.unlocked
          ? <div className="rb-status ok"><strong>Premium unlocked</strong><span>All {c.templates.filter((t) => t.premium).length} premium templates are yours</span></div>
          : <button className="rb-status" onClick={() => setUnlockOpen(true)}><strong>Unlock premium · ₹{c.price}</strong><span>One-time payment. All templates, forever.</span></button>)}
      </div>
      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={tab === 'build'} className={tab === 'build' ? 'on' : ''} onClick={() => setTab('build')}>Build resume</button>
        <button role="tab" aria-selected={tab === 'ats'} className={tab === 'ats' ? 'on' : ''} onClick={() => setTab('ats')}>ATS score check</button>
        <button role="tab" aria-selected={tab === 'payments'} className={tab === 'payments' ? 'on' : ''} onClick={() => setTab('payments')}>Payments</button>
      </div>
      <ErrorBox error={cfg.error} retry={cfg.reload} />
      {!c ? <Skeleton n={3} /> : (
        <>
          {tab === 'build' && <Builder cfg={c} onUnlock={() => setUnlockOpen(true)} onCheck={() => setTab('ats')} />}
          {tab === 'ats' && <AtsCheck jobId={params.get('job')} />}
          {tab === 'payments' && <Payments cfg={c} onUnlock={() => setUnlockOpen(true)} />}
        </>)}
      {unlockOpen && c && <UnlockModal cfg={c} onClose={() => setUnlockOpen(false)} onDone={() => { setUnlockOpen(false); cfg.reload() }} />}
    </>
  )
}

/* ----------------------------------------------------------------------------------------- */
/* Builder                                                                                   */
/* ----------------------------------------------------------------------------------------- */
function Builder({ cfg, onUnlock, onCheck }) {
  const [draft, setDraft] = useState(null)
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0) // bumps when the data is replaced from outside, so list inputs re-read it
  const [saved, setSaved] = useState('saved')
  const [preview, setPreview] = useState({ html: '', locked: false })
  const first = useRef(true)

  const load = useCallback(() => {
    setError('')
    api('/resume-builder/draft').then((d) => { setDraft(d); setVersion((v) => v + 1) }).catch((e) => setError(e.message))
  }, [])
  useEffect(load, [load])

  // live preview + auto-save, both debounced
  useEffect(() => {
    if (!draft) return
    const body = { data: draft.data, template: draft.template, accent: draft.accent }
    const t1 = setTimeout(() => api('/resume-builder/render', { method: 'POST', body }).then(setPreview).catch(() => {}), 250)
    if (first.current) { first.current = false; return () => clearTimeout(t1) }
    setSaved('pending')
    const t2 = setTimeout(() => {
      setSaved('saving')
      api('/resume-builder/draft', { method: 'PUT', body }).then(() => setSaved('saved')).catch((e) => { setSaved('error'); toast(e.message) })
    }, 1200)
    return () => { clearTimeout(t1); clearTimeout(t2) }
  }, [draft])

  if (error) return <ErrorBox error={error} retry={load} />
  if (!draft) return <Skeleton n={4} />
  const d = draft.data
  const set = (patch) => setDraft((x) => ({ ...x, data: { ...x.data, ...patch } }))
  const tpl = cfg.templates.find((t) => t.id === draft.template) || cfg.templates[0]
  const locked = tpl.premium && !cfg.unlocked

  async function reset() {
    if (!window.confirm('Replace what is in the builder with the details from your profile?')) return
    try { const r = await api('/resume-builder/draft/reset', { method: 'POST' }); setDraft((x) => ({ ...x, data: r.data })); setVersion((v) => v + 1); toast('Filled from your profile') } catch (e) { toast(e.message) }
  }
  async function saveNow() {
    await api('/resume-builder/draft', { method: 'PUT', body: { data: draft.data, template: draft.template, accent: draft.accent } })
    setSaved('saved')
  }
  async function docx() {
    try {
      await saveNow()
      const blob = await api('/resume-builder/docx', { blob: true })
      const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = `${((d.name || 'My').split(/\s+/).filter(Boolean).slice(0, 2).join('_') || 'My').replace(/[^\w-]/g, '')}_Resume.docx`; a.click()
      setTimeout(() => URL.revokeObjectURL(a.href), 2000)
    } catch (e) { toast(e.message) }
  }
  async function suggest(kind, entry, apply) {
    try {
      const data = kind === 'bullets' ? { ...d, experience: [entry] } : d
      const r = await api('/resume-builder/suggest', { method: 'POST', body: { data, kind, index: 0 } })
      apply(r.text)
      toast(r.source === 'ai' ? 'AI suggestion added. Please check and edit it.' : 'Draft added from your details. Please edit it.')
    } catch (e) { toast(e.message) }
  }
  async function addToResumes() {
    try { await saveNow(); const r = await api('/resume-builder/save-to-resumes', { method: 'POST' }); toast(`Added "${r.filename}" to your resumes. You can now apply with it.`) } catch (e) { toast(e.message) }
  }
  async function check() { try { await saveNow() } catch { /* the check still runs on the last saved copy */ } onCheck() }

  return (
    <div className="rb-layout">
      <div className="rb-editor">
        <div className="card">
          <div className="spread"><h2 style={{ margin: 0 }}>Choose a template</h2><span className="small muted">{tpl.desc}</span></div>
          <div className="rb-templates">
            {cfg.templates.map((t) => (
              <button key={t.id} type="button" className={`rb-tpl ${draft.template === t.id ? 'on' : ''}`} onClick={() => setDraft((x) => ({ ...x, template: t.id }))} aria-pressed={draft.template === t.id}>
                <TemplateThumb id={t.id} accent={draft.accent} />
                <span className="rb-tpl-name">{t.name}</span>
                <span className="rb-tpl-tags">
                  {t.premium ? <span className={`tag ${cfg.unlocked ? 'green' : 'gold'}`}>{cfg.unlocked ? 'Unlocked' : `Premium ₹${cfg.price}`}</span> : <span className="tag green">Free</span>}
                  <span className="tag">{ATS_LABEL[t.ats]}</span>
                </span>
              </button>))}
          </div>
          {tpl.premium && (
            <div className="rb-accents" role="radiogroup" aria-label="Accent colour">
              <span className="small muted">Colour</span>
              {cfg.accents.map((a) => <button key={a} type="button" role="radio" aria-checked={draft.accent === a} aria-label={a} className={`rb-swatch ${draft.accent === a ? 'on' : ''}`} style={{ background: a }} onClick={() => setDraft((x) => ({ ...x, accent: a }))} />)}
            </div>)}
        </div>

        <Section title="Personal details">
          <div className="rb-grid2">
            <F label="Full name"><input value={d.name} maxLength={100} onChange={(e) => set({ name: e.target.value })} /></F>
            <F label="Job title"><input value={d.title} maxLength={120} placeholder="e.g. Backend Developer" onChange={(e) => set({ title: e.target.value })} /></F>
            <F label="Email"><input type="email" value={d.email} maxLength={150} onChange={(e) => set({ email: e.target.value })} /></F>
            <F label="Phone"><input value={d.phone} maxLength={30} placeholder="+91 98765 43210" onChange={(e) => set({ phone: e.target.value })} /></F>
            <F label="City, State"><input value={d.location} maxLength={100} placeholder="Pune, Maharashtra" onChange={(e) => set({ location: e.target.value })} /></F>
            <F label="Links" hint="LinkedIn, GitHub or portfolio. Separate with commas."><ListInput key={'l' + version} value={d.links} sep="," max={5} onChange={(links) => set({ links })} placeholder="linkedin.com/in/you, github.com/you" /></F>
          </div>
        </Section>

        <Section title="Professional summary" tip="2 to 4 lines: who you are, your strongest skills, and the result you bring.">
          <textarea value={d.summary} maxLength={1500} style={{ minHeight: 90 }} onChange={(e) => set({ summary: e.target.value })}
            placeholder="Backend developer with 3 years building Python APIs used by 20,000+ users. Strong in FastAPI, SQL and AWS." />
          <div className="spread">
            <button type="button" className="btn secondary small" onClick={() => suggest('summary', null, (text) => set({ summary: text }))}>✨ Suggest summary</button>
            <div className="small muted rb-count">{d.summary.length}/1500</div>
          </div>
        </Section>

        <Section title="Skills" tip="Use the exact words from job posts (e.g. 'React', 'Power BI'). Separate with commas.">
          <ListInput key={'s' + version} value={d.skills} sep="," max={40} onChange={(skills) => set({ skills })} placeholder="Python, SQL, React, Communication" />
          {d.skills.length > 0 && <div style={{ marginTop: 8 }}>{d.skills.map((s) => <span key={s} className="chip info">{s}</span>)}</div>}
        </Section>

        <Repeat title="Work experience" tip="One point per line. Start with an action verb and add a number: 'Reduced load time by 40%'." items={d.experience} empty={EMPTY.exp} max={12}
          onChange={(experience) => set({ experience })} label={(e) => e.role || e.company || 'New role'}
          render={(e, upd) => (
            <>
              <div className="rb-grid2">
                <F label="Job title"><input value={e.role} maxLength={120} onChange={(ev) => upd({ role: ev.target.value })} /></F>
                <F label="Company"><input value={e.company} maxLength={120} onChange={(ev) => upd({ company: ev.target.value })} /></F>
                <F label="Location"><input value={e.location} maxLength={80} onChange={(ev) => upd({ location: ev.target.value })} /></F>
                <div className="rb-grid2 tight">
                  <F label="Start"><input value={e.start} maxLength={30} placeholder="Jun 2022" onChange={(ev) => upd({ start: ev.target.value })} /></F>
                  <F label="End"><input value={e.end} maxLength={30} placeholder="Present" onChange={(ev) => upd({ end: ev.target.value })} /></F>
                </div>
              </div>
              <F label="What you did and achieved"><textarea value={e.points} maxLength={3000} onChange={(ev) => upd({ points: ev.target.value })}
                placeholder={'Built REST APIs used by 20,000 customers\nReduced page load time by 40% with caching'} /></F>
              <button type="button" className="btn secondary small" onClick={() => suggest('bullets', e, (text) => upd({ points: text }))}>✨ Improve these points</button>
            </>)} />

        <Repeat title="Projects" tip="Great for freshers. Say what you built, the tools, and the result." items={d.projects} empty={EMPTY.proj} max={10}
          onChange={(projects) => set({ projects })} label={(p) => p.name || 'New project'}
          render={(p, upd) => (
            <>
              <div className="rb-grid2">
                <F label="Project name"><input value={p.name} maxLength={120} onChange={(ev) => upd({ name: ev.target.value })} /></F>
                <F label="Link"><input value={p.link} maxLength={200} placeholder="github.com/you/project" onChange={(ev) => upd({ link: ev.target.value })} /></F>
              </div>
              <F label="Details (one point per line)"><textarea value={p.points} maxLength={2000} style={{ minHeight: 80 }} onChange={(ev) => upd({ points: ev.target.value })} /></F>
            </>)} />

        <Repeat title="Education" items={d.education} empty={EMPTY.edu} max={8} onChange={(education) => set({ education })} label={(e) => e.degree || e.school || 'New entry'}
          render={(e, upd) => (
            <div className="rb-grid2">
              <F label="Degree / course"><input value={e.degree} maxLength={150} placeholder="B.Tech, Computer Science" onChange={(ev) => upd({ degree: ev.target.value })} /></F>
              <F label="College / school"><input value={e.school} maxLength={150} onChange={(ev) => upd({ school: ev.target.value })} /></F>
              <F label="Location"><input value={e.location} maxLength={80} onChange={(ev) => upd({ location: ev.target.value })} /></F>
              <div className="rb-grid2 tight">
                <F label="Start"><input value={e.start} maxLength={30} placeholder="2018" onChange={(ev) => upd({ start: ev.target.value })} /></F>
                <F label="End"><input value={e.end} maxLength={30} placeholder="2022" onChange={(ev) => upd({ end: ev.target.value })} /></F>
              </div>
              <F label="Score or details"><input value={e.details} maxLength={300} placeholder="CGPA 8.4 / 10" onChange={(ev) => upd({ details: ev.target.value })} /></F>
            </div>)} />

        <Section title="More sections" tip="Optional. One item per line.">
          <div className="rb-grid2">
            <F label="Certifications"><ListInput key={'c' + version} area value={d.certifications} sep={'\n'} max={15} onChange={(certifications) => set({ certifications })} placeholder="AWS Certified Cloud Practitioner (2024)" /></F>
            <F label="Achievements"><ListInput key={'a' + version} area value={d.achievements} sep={'\n'} max={15} onChange={(achievements) => set({ achievements })} placeholder="Winner, Smart India Hackathon 2023" /></F>
          </div>
          <F label="Languages" hint="Separate with commas."><ListInput key={'g' + version} value={d.languages} sep="," max={10} onChange={(languages) => set({ languages })} placeholder="English, Hindi, Marathi" /></F>
        </Section>
      </div>

      <div className="rb-side">
        <div className="rb-toolbar card">
          <div className="spread">
            <span className={`rb-save ${saved}`}>{{ saved: '✓ Saved', saving: 'Saving…', pending: 'Editing…', error: 'Not saved' }[saved]}</span>
            <button className="btn ghost sm" onClick={reset}>Fill from profile</button>
          </div>
          {locked ? (
            <div className="rb-lock">
              <div><strong>{tpl.name} is a premium template.</strong> The preview is watermarked. Unlock to download it.</div>
              <button className="btn rb-green" onClick={onUnlock}>Unlock all templates · ₹{cfg.price}</button>
            </div>
          ) : (
            <div className="rb-actions">
              <button className="btn" onClick={() => printFrame()} title="Choose 'Save as PDF' in the print window">⬇ Download PDF</button>
              <button className="btn secondary" onClick={docx} title="Plain Word file in the Simple layout, best for ATS uploads">⬇ Word (ATS-safe)</button>
            </div>)}
          <div className="rb-actions">
            <button className="btn secondary" onClick={check}>📊 Check ATS score</button>
            <button className="btn secondary" onClick={addToResumes}>📎 Use to apply</button>
          </div>
        </div>
        <Preview html={preview.html} />
        {!locked && <p className="small muted" style={{ textAlign: 'center' }}>For PDF: choose <b>Save as PDF</b> as the printer, paper A4, margins None, and tick <b>Background graphics</b>.</p>}
      </div>
    </div>
  )
}

function printFrame() {
  const f = document.getElementById('rb-frame')
  if (!f?.contentWindow) return
  f.contentWindow.focus()
  f.contentWindow.print()
}

function Preview({ html }) {
  const box = useRef()
  const frame = useRef()
  const [scale, setScale] = useState(0.6)
  const [height, setHeight] = useState(1123)
  useEffect(() => {
    if (!box.current) return
    const ro = new ResizeObserver(([e]) => setScale(Math.min(1, e.contentRect.width / 794)))
    ro.observe(box.current)
    return () => ro.disconnect()
  }, [])
  function onLoad() {
    try { setHeight(Math.max(1123, frame.current.contentDocument.documentElement.scrollHeight)) } catch { /* ignore */ }
  }
  return (
    <div className="rb-preview" ref={box} style={{ height: height * scale + 2 }} aria-label="Resume preview">
      {html ? <iframe id="rb-frame" ref={frame} title="Resume preview" srcDoc={html} onLoad={onLoad} sandbox="allow-same-origin allow-modals"
        style={{ width: 794, height, transform: `scale(${scale})` }} /> : <Skeleton h={400} n={1} />}
    </div>
  )
}

function TemplateThumb({ id, accent }) {
  const a = ['classic', 'fresher', 'minimal', 'academic'].includes(id) ? '#333' : accent
  const L = (x, y, w, h = 3, c = '#c9cfd6') => <rect x={x} y={y} width={w} height={h} rx="1" fill={c} />
  const lines = (x, y, w) => <>{L(x, y, w, 2)}{L(x, y + 5, w - 6, 2)}{L(x, y + 10, w - 2, 2)}</>
  const extra = {
    academic: <>{L(24, 7, 36, 5, '#222')}{L(18, 15, 48, 1.6, '#888')}
      {[22, 44, 66, 88].map((y) => <g key={y}>{L(6, y, 24, 2.5, '#222')}<rect x="6" y={y + 4} width="72" height=".6" fill="#222" />{L(10, y + 8, 64, 2)}{L(10, y + 13, 56, 2)}</g>)}</>,    fresher: <>{L(6, 7, 34, 5, a)}{L(6, 15, 26, 2)}<rect x="6" y="20" width="72" height="1.2" fill={a} />
      {[25, 49, 73].map((y) => <g key={y}><rect x="6" y={y} width="72" height="5" fill="#eceff2" />{L(8, y + 1.5, 18, 2, a)}{lines(6, y + 8, 70)}</g>)}</>,
    minimal: <>{L(8, 10, 30, 4, '#555')}{L(8, 17, 22, 2)}{L(8, 22, 44, 1.5)}
      {[32, 56, 80].map((y) => <g key={y}>{L(8, y, 16, 1.6, '#999')}{lines(8, y + 5, 66)}</g>)}</>,
    timeline: <>{L(6, 7, 18, 5, '#333')}{L(26, 7, 18, 5, a)}{L(6, 15, 26, 2, a)}
      <rect x="9" y="30" width="1.2" height="56" fill={a + '66'} />
      {[28, 48, 68].map((y) => <g key={y}><circle cx="9.6" cy={y + 1} r="2.4" fill="#fff" stroke={a} strokeWidth="1.2" />{L(16, y, 30, 2.5, '#333')}{L(62, y, 16, 2, a)}{lines(16, y + 5, 60)}</g>)}</>,
    banner: <><rect width="84" height="22" fill={a} />{L(6, 7, 40, 5, '#fff')}{L(6, 15, 26, 2, '#ffffffaa')}<rect y="22" width="84" height="6" fill={a + '22'} />
      {[34, 58, 82].map((y) => <g key={y}><rect x="6" y={y} width="20" height="4" rx="1" fill={a} />{lines(6, y + 7, 70)}</g>)}</>,
    tech: <><rect x="6" y="6" width="1.6" height="16" fill={a} />{L(10, 7, 34, 5, '#333')}{L(10, 15, 26, 2, a)}
      {L(6, 27, 18, 2.5, a)}{[0, 1, 2, 3].map((i) => <rect key={i} x={6 + i * 17} y="32" width="15" height="5" rx="1.5" fill={a + '1f'} stroke={a + '88'} strokeWidth=".5" />)}
      {[44, 66, 88].map((y) => <g key={y}>{L(6, y, 18, 2.5, a)}<rect x="6" y={y + 4} width="72" height=".5" fill={a + '88'} />{lines(6, y + 7, 70)}</g>)}</>,
    elegant: <><rect width="4" height="108" fill={a} />{L(12, 9, 36, 5, a)}{L(12, 17, 24, 1.6, '#888')}<rect x="12" y="23" width="66" height=".6" fill="#ccc" />
      {[29, 53, 77].map((y) => <g key={y}>{L(12, y, 18, 2.5, a)}{L(12, y + 6, 40, 2)}{L(62, y + 6, 16, 1.6, '#999')}{L(12, y + 11, 60, 2)}{L(12, y + 16, 56, 2)}</g>)}</>,
    creative: <><rect x="58" width="26" height="108" fill={a + '1a'} /><circle cx="12" cy="12" r="7" fill={a} />{L(22, 8, 28, 4, '#333')}{L(22, 15, 20, 2, a)}
      {[26, 50, 74].map((y) => <g key={y}>{L(6, y, 18, 2.5, a)}{L(6, y + 3.5, 6, 1, a)}{lines(6, y + 7, 46)}</g>)}
      {L(62, 8, 14, 2, a)}{L(62, 13, 18, 1.6)}{L(62, 17, 16, 1.6)}{L(62, 28, 12, 2, a)}{[33, 39, 45].map((y) => <g key={y}><rect x="62" y={y} width="9" height="4" rx="2" fill="#fff" stroke={a + '66'} strokeWidth=".5" /><rect x="72" y={y} width="9" height="4" rx="2" fill="#fff" stroke={a + '66'} strokeWidth=".5" /></g>)}</>,
  }
  return (
    <svg viewBox="0 0 84 108" className="rb-thumb" aria-hidden="true">
      <rect width="84" height="108" fill="#fff" />
      {extra[id] || (id === 'sidebar' ? (<>
        <rect width="28" height="108" fill={a} />{L(4, 8, 18, 4, '#fff')}{L(4, 24, 16, 2, '#ffffff99')}{L(4, 29, 19, 2, '#ffffff99')}{L(4, 40, 14, 2, '#ffffff99')}{L(4, 45, 18, 2, '#ffffff99')}
        {L(34, 8, 22, 3, a)}{[14, 19, 24, 36, 41, 46, 58, 63, 68].map((y) => <g key={y}>{L(34, y, 44, 2)}</g>)}</>)
        : id === 'compact' ? (<>
          {L(6, 7, 34, 5, a)}{L(56, 7, 22, 2)}{L(56, 11, 18, 2)}<rect x="6" y="16" width="72" height="1.5" fill={a} />
          {[22, 38, 54, 70, 86].map((y) => <g key={y}>{L(6, y, 14, 2, a)}{L(24, y, 54, 2)}{L(24, y + 5, 48, 2)}{L(24, y + 10, 50, 2)}</g>)}</>)
          : id === 'executive' ? (<>
            {L(22, 8, 40, 5, a)}{L(30, 16, 24, 2)}<rect x="6" y="22" width="72" height=".8" fill={a} />
            {[28, 52, 76].map((y) => <g key={y}>{L(32, y, 20, 2.5, a)}{L(8, y + 7, 68, 2)}{L(8, y + 12, 62, 2)}{L(8, y + 17, 66, 2)}</g>)}</>)
            : id === 'modern' ? (<>
              <rect width="84" height="24" fill={a + '14'} /><rect y="24" width="84" height="2.5" fill={a} />{L(6, 7, 40, 6, a)}{L(6, 17, 50, 2)}
              {[32, 56, 80].map((y) => <g key={y}>{L(6, y, 18, 3, a)}{L(26, y + 1, 52, 1, a + '55')}{L(6, y + 7, 70, 2)}{L(6, y + 12, 64, 2)}{L(6, y + 17, 68, 2)}</g>)}</>)
              : (<>
                {L(22, 7, 40, 5, '#333')}{L(26, 15, 32, 2)}
                {[24, 48, 72].map((y) => <g key={y}>{L(6, y, 22, 3, '#333')}<rect x="6" y={y + 4} width="72" height=".8" fill="#333" />{L(6, y + 8, 70, 2)}{L(6, y + 13, 64, 2)}{L(6, y + 18, 68, 2)}</g>)}</>))}
    </svg>
  )
}

function Section({ title, tip, children }) {
  return <section className="card rb-sec"><h2>{title}</h2>{tip && <p className="small muted rb-tip">💡 {tip}</p>}{children}</section>
}
function F({ label, hint, children }) {
  return <div className="rb-field"><label>{label}</label>{children}{hint && <div className="small muted">{hint}</div>}</div>
}

/** Text box for a list. Keeps what the person typed (trailing commas, blank lines) and reports the clean list. */
function ListInput({ value, onChange, sep, max, area, placeholder }) {
  const [raw, setRaw] = useState((value || []).join(sep === ',' ? ', ' : '\n'))
  const change = (v) => {
    setRaw(v)
    const items = v.split(sep === ',' ? /[,\n]/ : '\n').map((s) => s.trim()).filter(Boolean)
    onChange([...new Set(items)].slice(0, max))
  }
  return area ? <textarea value={raw} style={{ minHeight: 80 }} placeholder={placeholder} onChange={(e) => change(e.target.value)} />
    : <input value={raw} placeholder={placeholder} onChange={(e) => change(e.target.value)} />
}

function Repeat({ title, tip, items, empty, max, onChange, render, label }) {
  const [open, setOpen] = useState(items.length ? 0 : -1)
  const upd = (i, patch) => onChange(items.map((x, j) => (j === i ? { ...x, ...patch } : x)))
  const move = (i, dir) => { const n = [...items]; const [x] = n.splice(i, 1); n.splice(i + dir, 0, x); onChange(n); setOpen(i + dir) }
  return (
    <Section title={title} tip={tip}>
      {items.map((it, i) => (
        <div className={`rb-item ${open === i ? 'open' : ''}`} key={i}>
          <div className="rb-item-head">
            <button type="button" className="rb-item-title" onClick={() => setOpen(open === i ? -1 : i)} aria-expanded={open === i}>{open === i ? '▾' : '▸'} {label(it)}</button>
            <div className="rb-item-tools">
              <button type="button" className="icon-btn" disabled={i === 0} onClick={() => move(i, -1)} aria-label="Move up">↑</button>
              <button type="button" className="icon-btn" disabled={i === items.length - 1} onClick={() => move(i, 1)} aria-label="Move down">↓</button>
              <button type="button" className="icon-btn" onClick={() => { onChange(items.filter((_, j) => j !== i)); setOpen(-1) }} aria-label="Remove">✕</button>
            </div>
          </div>
          {open === i && <div className="rb-item-body">{render(it, (p) => upd(i, p))}</div>}
        </div>))}
      {items.length < max && <button type="button" className="btn ghost sm" onClick={() => { onChange([...items, { ...empty }]); setOpen(items.length) }}>+ Add {title.toLowerCase().replace(/s$/, '').replace('work ', '')}</button>}
    </Section>
  )
}

/* ----------------------------------------------------------------------------------------- */
/* ATS check                                                                                 */
/* ----------------------------------------------------------------------------------------- */
function AtsCheck({ jobId }) {
  const resumes = useFetch('/candidate/resumes')
  const job = useFetch(jobId ? `/jobs/${jobId}` : '/health')
  const [source, setSource] = useState('builder')
  const [rid, setRid] = useState('')
  const [file, setFile] = useState(null)
  const [jd, setJd] = useState('')
  const [useJob, setUseJob] = useState(!!jobId)
  const [res, setRes] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const top = useRef()
  useEffect(() => { if (resumes.data?.length && !rid) setRid(String(resumes.data[0].id)) }, [resumes.data, rid])

  async function run(e) {
    e.preventDefault(); setErr(''); setBusy(true)
    const job_id = useJob && jobId ? Number(jobId) : null
    try {
      let r
      if (source === 'upload') {
        if (!file) throw new Error('Choose a PDF or DOCX file')
        const form = new FormData(); form.append('file', file); form.append('jd_text', jd); if (job_id) form.append('job_id', job_id)
        r = await api('/resume-builder/ats-check/upload', { method: 'POST', form })
      } else {
        if (source === 'resume' && !rid) throw new Error('Upload a resume first, or pick another option')
        r = await api('/resume-builder/ats-check', { method: 'POST', body: { source, resume_id: source === 'resume' ? Number(rid) : null, job_id, jd_text: jd } })
      }
      setRes(r); setTimeout(() => top.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50)
    } catch (x) { setErr(x.message) }
    setBusy(false)
  }

  const jobData = jobId && job.data?.title ? job.data : null
  return (
    <div className="rb-ats">
      <form className="card" onSubmit={run}>
        <h2>Check your ATS score</h2>
        <p className="muted small">Applicant tracking systems (ATS) read your resume before a person does. We run 27 checks in 7 groups: ATS essentials, sections, content, job tailoring, recruiter red flags, bias and seniority, and suggest better wording for weak points.</p>
        <label>1. Which resume?</label>
        <div className="rb-sources" role="radiogroup">
          {[['builder', 'My Resume Builder resume'], ['resume', 'One of my uploaded resumes'], ['upload', 'Upload a file to check']].map(([k, t]) => (
            <button type="button" key={k} role="radio" aria-checked={source === k} className={`period ${source === k ? 'on' : ''}`} onClick={() => setSource(k)}>{t}</button>))}
        </div>
        {source === 'resume' && (resumes.data?.length
          ? <select value={rid} onChange={(e) => setRid(e.target.value)} aria-label="Resume">{resumes.data.map((r) => <option key={r.id} value={r.id}>{r.filename}</option>)}</select>
          : <p className="small muted">No resumes yet. <Link to="/profile">Upload one in your profile</Link>.</p>)}
        {source === 'upload' && (
          <div style={{ marginTop: 6 }}>
            <input type="file" accept=".pdf,.docx" onChange={(e) => setFile(e.target.files[0] || null)} aria-label="Resume file" />
            <div className="small muted">PDF or DOCX, up to 5 MB. The file is checked and not saved.</div>
          </div>)}
        <label>2. Compare with a job <span className="muted">(recommended)</span></label>
        {jobData && (
          <label className="rb-check"><input type="checkbox" checked={useJob} onChange={(e) => setUseJob(e.target.checked)} /> Use <b>{jobData.title}</b> at {jobData.company?.name}</label>)}
        {!(jobData && useJob) && <textarea value={jd} onChange={(e) => setJd(e.target.value)} maxLength={15000} placeholder="Paste the job description here to see which keywords you are missing." style={{ minHeight: 120 }} />}
        {err && <div className="alert error">{err}</div>}
        <button className="btn" style={{ marginTop: 12 }} disabled={busy}>{busy ? 'Checking…' : 'Check ATS score'}</button>
      </form>
      <div ref={top}>{res ? <AtsResult r={res} /> : (
        <div className="card rb-ats-empty">
          <ScoreRing score={null} />
          <h3>Your score will appear here</h3>
          <ul className="small muted">
            <li>80+ is excellent: most ATS will read and rank you well</li>
            <li>65 to 79 is good: fix the high-priority items</li>
            <li>Under 65: your resume may be filtered out before a recruiter sees it</li>
          </ul>
        </div>)}
      </div>
    </div>
  )
}

function ScoreRing({ score, size = 150 }) {
  const r = 62, C = 2 * Math.PI * r
  const color = score == null ? 'var(--border)' : score >= 80 ? 'var(--accent)' : score >= 65 ? 'var(--primary)' : score >= 50 ? 'var(--warn)' : 'var(--danger)'
  return (
    <svg width={size} height={size} viewBox="0 0 150 150" role="img" aria-label={score == null ? 'No score yet' : `ATS score ${score} out of 100`} className="rb-ring">
      <circle cx="75" cy="75" r={r} fill="none" stroke="var(--surface-2)" strokeWidth="12" />
      {score != null && <circle cx="75" cy="75" r={r} fill="none" stroke={color} strokeWidth="12" strokeLinecap="round" strokeDasharray={`${(C * score) / 100} ${C}`} transform="rotate(-90 75 75)" style={{ transition: 'stroke-dasharray .8s' }} />}
      <text x="75" y="78" textAnchor="middle" fontSize="38" fontWeight="700" fill="var(--text)">{score ?? '–'}</text>
      <text x="75" y="102" textAnchor="middle" fontSize="13" fill="var(--muted)">out of 100</text>
    </svg>
  )
}

function AtsResult({ r }) {
  const tone = r.score >= 80 ? 'ok' : r.score >= 65 ? 'info' : r.score >= 50 ? 'warn' : 'bad'
  return (
    <div className="card rb-result">
      <div className="rb-result-head">
        <ScoreRing score={r.score} />
        <div>
          <span className={`chip ${tone}`} style={{ fontSize: '.85rem' }}>{r.grade}</span>
          <h2 style={{ margin: '6px 0 2px' }}>ATS score: {r.score}/100</h2>
          <div className="small muted">{r.source}{r.job ? ` · compared with ${r.job.title}` : r.with_job ? ' · compared with your job description' : ' · general check (add a job for keyword match)'}</div>
        </div>
      </div>
      {r.groups && <DeepReview r={r} />}
      {r.rewrites?.items?.length > 0 && <Rewrites rw={r.rewrites} />}
      <h3 style={{ marginTop: 18 }}>Score breakdown</h3>
      <div className="rb-cats" style={{ marginTop: 8 }}>
        {r.categories.map((c) => (
          <div key={c.key} className="rb-cat">
            <div className="spread"><strong>{c.label}</strong><span className="small">{c.score}/{c.out_of}</span></div>
            <div className="meter"><div style={{ width: `${(c.score / c.out_of) * 100}%` }} /></div>
            <div className="small muted">{c.notes.join(' · ')}</div>
          </div>))}
      </div>
      {(r.matched_keywords.length > 0 || r.missing_keywords.length > 0) && (
        <div className="rb-kw">
          {r.with_job && r.missing_keywords.length > 0 && <div><h3>Missing keywords</h3>{r.missing_keywords.map((k) => <span key={k} className="chip bad">{k}</span>)}</div>}
          {r.matched_keywords.length > 0 && <div><h3>{r.with_job ? 'Matched keywords' : 'Skills found'}</h3>{r.matched_keywords.map((k) => <span key={k} className="chip ok">{k}</span>)}</div>}
        </div>)}
      {r.fixes.length > 0 && (
        <>
          <h3 style={{ marginTop: 16 }}>How to improve</h3>
          <ol className="rb-fixes">{r.fixes.map((f, i) => <li key={i}><span className={`tag ${f.priority === 'high' ? 'pink' : f.priority === 'medium' ? 'gold' : ''}`}>{f.priority}</span> {f.text}</li>)}</ol>
        </>)}
      {r.fixes.length === 0 && <div className="alert ok">Great work. Your resume covers everything ATS software checks for.</div>}
    </div>
  )
}

const STATUS = { pass: ['✓', 'Passed'], warn: ['!', 'Improve'], fail: ['✕', 'Fix'], info: ['i', 'Not checked'] }

function DeepReview({ r }) {
  const [onlyIssues, setOnlyIssues] = useState(false)
  return (
    <div className="rb-deep">
      <div className="spread" style={{ alignItems: 'center', marginTop: 18 }}>
        <div>
          <h3 style={{ margin: 0 }}>Full review</h3>
          <div className="small muted">{r.checks_passed} of {r.checks_total} checks passed · {r.checks_issues} to improve · {r.parse_rate}% read cleanly by ATS</div>
        </div>
        <label className="rb-check small"><input type="checkbox" checked={onlyIssues} onChange={(e) => setOnlyIssues(e.target.checked)} /> Show issues only</label>
      </div>
      {r.groups.map((g) => {
        const checks = onlyIssues ? g.checks.filter((c) => c.status === 'warn' || c.status === 'fail') : g.checks
        if (!checks.length) return null
        return (
          <details key={g.key} className="rb-group" open={g.issues > 0}>
            <summary>
              <span className="rb-group-title">{g.label}</span>
              <span className={`chip ${g.issues ? 'warn' : 'ok'}`}>{g.issues ? `${g.issues} to improve` : 'All good'}</span>
              <span className="small muted">{g.passed}/{g.checks.length}</span>
            </summary>
            <ul>
              {checks.map((c) => (
                <li key={c.key} className={`rb-chk ${c.status}`}>
                  <span className="rb-dot" role="img" aria-label={STATUS[c.status][1]}>{STATUS[c.status][0]}</span>
                  <div>
                    <strong>{c.label}</strong>
                    <div className="small">{c.detail}</div>
                    {c.fix && <div className="small rb-fix">{c.fix}</div>}
                  </div>
                </li>))}
            </ul>
          </details>)
      })}
    </div>
  )
}

function Rewrites({ rw }) {
  const [copied, setCopied] = useState(-1)
  const copy = async (t, i) => { try { await navigator.clipboard.writeText(t); setCopied(i); setTimeout(() => setCopied(-1), 1500) } catch { /* clipboard blocked */ } }
  return (
    <div className="rb-rewrites">
      <h3 style={{ marginTop: 18, marginBottom: 2 }}>Rewrite suggestions <span className="tag">{rw.source === 'ai' ? 'AI' : 'Smart rules'}</span></h3>
      <p className="small muted" style={{ marginTop: 0 }}>Stronger versions of your weakest points. Replace anything in [brackets] with your real numbers. Never add a number that is not true.</p>
      {rw.items.map((x, i) => (
        <div key={i} className="rb-rw">
          <div className="rb-before small">{x.before}</div>
          <div className="rb-after"><span aria-hidden="true">→</span> {x.after}</div>
          <button type="button" className="btn secondary sm" onClick={() => copy(x.after, i)}>{copied === i ? 'Copied' : 'Copy'}</button>
        </div>))}
    </div>
  )
}

/* ----------------------------------------------------------------------------------------- */
/* Payments                                                                                  */
/* ----------------------------------------------------------------------------------------- */
function Payments({ cfg, onUnlock }) {
  const { data, error, loading, reload } = useFetch('/resume-builder/payments')
  return (
    <div className="card">
      <h2>Payments and receipts</h2>
      <ErrorBox error={error} retry={reload} />
      {loading ? <Skeleton n={1} /> : data.length === 0 ? (
        <div className="empty"><p>No payments yet.</p>{!cfg.unlocked && <button className="btn" onClick={onUnlock}>Unlock premium templates · ₹{cfg.price}</button>}</div>
      ) : (
        <table className="rb-table">
          <thead><tr><th>Date</th><th>Item</th><th>Amount</th><th>Payment ID</th></tr></thead>
          <tbody>{data.map((p) => <tr key={p.order_id}><td>{fmtDate(p.paid_at)}</td><td>{p.product}{p.test && <span className="tag" style={{ marginLeft: 6 }}>Test</span>}</td><td>₹{p.amount}</td><td className="small">{p.payment_id}</td></tr>)}</tbody>
        </table>)}
      <p className="small muted" style={{ marginTop: 12 }}>Payments are processed securely by Razorpay. We never see or store your card, UPI or bank details.</p>
    </div>
  )
}

function loadRazorpay() {
  if (window.Razorpay) return Promise.resolve(true)
  return new Promise((res) => {
    const s = document.createElement('script')
    s.src = 'https://checkout.razorpay.com/v1/checkout.js'
    s.onload = () => res(true); s.onerror = () => res(false)
    document.body.appendChild(s)
  })
}

function UnlockModal({ cfg, onClose, onDone }) {
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [testOrder, setTestOrder] = useState(null)
  useEffect(() => {
    const esc = (e) => e.key === 'Escape' && !busy && onClose()
    document.addEventListener('keydown', esc)
    return () => document.removeEventListener('keydown', esc)
  }, [busy, onClose])

  async function pay() {
    setErr(''); setBusy(true)
    try {
      const o = await api('/resume-builder/payments/order', { method: 'POST' })
      if (o.mode === 'test') { setTestOrder(o); setBusy(false); return }
      if (!(await loadRazorpay())) throw new Error('Could not load Razorpay. Check your internet connection and try again.')
      const rz = new window.Razorpay({
        key: o.key_id, amount: o.amount, currency: o.currency, name: o.name, description: o.description, order_id: o.order_id, prefill: o.prefill,
        theme: { color: '#0b7f91' },
        handler: async (resp) => {
          try { await api('/resume-builder/payments/verify', { method: 'POST', body: resp }); toast('Payment successful. Premium templates unlocked!'); onDone() } catch (x) { setErr(x.message); setBusy(false) }
        },
        modal: { ondismiss: () => setBusy(false) },
      })
      rz.on('payment.failed', (r) => { setErr(r.error?.description || 'Payment failed. No money was taken.'); setBusy(false) })
      rz.open()
    } catch (x) { setErr(x.message); setBusy(false) }
  }
  async function testPay() {
    setBusy(true)
    try { await api('/resume-builder/payments/test-pay', { method: 'POST', body: { order_id: testOrder.order_id } }); toast('Test payment done. Premium templates unlocked.'); onDone() } catch (x) { setErr(x.message); setBusy(false) }
  }

  const premium = cfg.templates.filter((t) => t.premium)
  return (
    <div className="modal-back" onMouseDown={(e) => e.target === e.currentTarget && !busy && onClose()}>
      <div className="modal rb-modal" role="dialog" aria-modal="true" aria-labelledby="unlock-title">
        <div className="spread"><h2 id="unlock-title" style={{ margin: 0 }}>Unlock premium resume templates</h2><button className="icon-btn" onClick={onClose} disabled={busy} aria-label="Close">✕</button></div>
        <div className="rb-price"><span className="rb-amt">₹{cfg.price}</span><span className="muted">one-time · no subscription</span></div>
        <div className="rb-thumbs">{premium.map((t) => <div key={t.id}><TemplateThumb id={t.id} accent={cfg.accents[0]} /><span className="small">{t.name}</span></div>)}</div>
        <ul className="rb-perks">
          <li>All {premium.length} premium designs, plus any we add later</li>
          <li>6 accent colours and unlimited PDF downloads</li>
          <li>Unlimited edits and ATS score checks</li>
        </ul>
        {err && <div className="alert error">{err}</div>}
        {testOrder ? (
          <div className="rb-test">
            <div className="alert warn"><b>Test mode.</b> Razorpay keys are not set on this server, so this is a practice payment. No money will be charged.</div>
            <button className="btn rb-gold" style={{ width: '100%' }} onClick={testPay} disabled={busy}>{busy ? 'Processing…' : `Complete test payment of ₹${cfg.price}`}</button>
          </div>
        ) : (
          <button className="btn rb-gold" style={{ width: '100%' }} onClick={pay} disabled={busy}>{busy ? 'Opening secure checkout…' : `Pay ₹${cfg.price} securely`}</button>)}
        <div className="rb-secure small muted">🔒 Secured by Razorpay · UPI, cards, net banking and wallets</div>
      </div>
    </div>
  )
}
