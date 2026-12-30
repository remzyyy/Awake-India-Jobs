import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, getToken, toast, useAuth, useFetch } from '../api'
import { Avatar, ErrorBox, Field, Skeleton, fmtDate } from '../components/ui'
import CareerGoal from '../components/CareerGoal'
import PayModal, { fmtPay } from '../components/PayModal'
import GithubVerify from '../components/GithubVerify'
import VoiceProfile from '../components/VoiceProfile'
import PhotoCropper from '../components/PhotoCropper'

const initials = (n = '') => n.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join('') || '?'
const I = (d, s = 18) => <svg width={s} height={s} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{d}</svg>
const Pencil = I(<><path d="M12 20h9" /><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z" /></>, 16)
const Eye = I(<><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8S1 12 1 12z" /><circle cx="12" cy="12" r="3" /></>)
const EyeOff = I(<><path d="M17.9 17.9A10.9 10.9 0 0 1 12 20C5 20 1 12 1 12a18.5 18.5 0 0 1 5.1-5.9M9.9 4.2A9.1 9.1 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.2 3.2M1 1l22 22" /><path d="M14.1 14.1a3 3 0 1 1-4.2-4.2" /></>)
const Camera = I(<><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z" /><circle cx="12" cy="13" r="4" /></>, 16)
const File = I(<><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><path d="M14 2v6h6M8 13h8M8 17h5" /></>, 22)

function TagInput({ values, onChange, placeholder, max = 10 }) {
  const [v, setV] = useState('')
  const add = () => { const t = v.trim(); if (t && !values.includes(t) && values.length < max) onChange([...values, t]); setV('') }
  return (
    <div>
      <div>{values.map((t) => <span key={t} className="chip info">{t} <button type="button" className="chip-x" aria-label={`Remove ${t}`} onClick={() => onChange(values.filter((x) => x !== t))}>×</button></span>)}</div>
      <div className="row nogrow" style={{ flexWrap: 'nowrap', marginTop: 6 }}>
        <input value={v} placeholder={placeholder} onChange={(e) => setV(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); add() } }} maxLength={60} aria-label={placeholder} />
        <button type="button" className="btn secondary" onClick={add}>Add</button>
      </div>
    </div>
  )
}

function Checks({ options, values, onChange }) {
  return <div className="checks">{options.map((o) => <label key={o} className="check"><input type="checkbox" checked={values.includes(o)} onChange={() => onChange(values.includes(o) ? values.filter((x) => x !== o) : [...values, o])} /> {o}</label>)}</div>
}

function Accordion({ icon, title, summary, children }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="acc">
      <button type="button" className="acc-head" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="acc-ico">{icon}</span><span className="acc-title">{title}{!open && summary && <span className="muted small"> · {summary}</span>}</span><span className="acc-plus">{open ? '−' : '+'}</span>
      </button>
      {open && <div className="acc-body">{children}</div>}
    </div>
  )
}

function ResumeSharing({resume,refresh}) {
  const [query,setQuery]=useState('')
  const [companies,setCompanies]=useState([])
  const [busy,setBusy]=useState(false)
  useEffect(()=>{
    let live=true
    setCompanies([])
    if(query.trim().length<2) return
    const timer=setTimeout(()=>api('/candidate/resume-companies?q='+encodeURIComponent(query.trim()))
      .then(rows=>{if(live) setCompanies(rows)}).catch(e=>{if(live) toast(e.message)}),300)
    return ()=>{live=false;clearTimeout(timer)}
  },[query])
  async function change(company,grant) {
    if(grant && !window.confirm('Share '+resume.filename+' with '+company.name+'? They can read and download it, including contact details inside. This replaces your previous direct share with this company.')) return
    setBusy(true)
    try {
      await api('/candidate/resumes/'+resume.id+'/share/'+company.id,{method:grant?'PUT':'DELETE'})
      toast(grant?'Resume shared':'Direct sharing stopped')
      refresh()
    } catch(e){toast(e.message)} finally {setBusy(false)}
  }
  return <>
    {resume.shared_with?.map(c=><div className="spread" key={c.id}>
      <span>Shared with {c.name}</span>
      <button type="button" className="btn secondary sm" disabled={busy} onClick={()=>change(c,false)}>Stop sharing</button>
    </div>)}
    <details style={{marginTop:10}}>
      <summary style={{cursor:'pointer'}}>Share resume with a company</summary>
      <p className="small muted">Share this file in Find talent without applying. Stopping direct sharing does not remove copies already downloaded or sent with applications.</p>
      <input aria-label="Company name" value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search company name"/>
      {companies.map(c=><div className="spread" key={c.id}>{c.name} {c.location}
        <button type="button" className="btn sm" disabled={busy} onClick={()=>change(c,true)}>Share resume</button>
      </div>)}
    </details>
  </>
}

function VisibilityMenu({ visible, onChange }) {
  const [open, setOpen] = useState(false)
  const ref = useRef()
  useEffect(() => { const c = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false); document.addEventListener('mousedown', c); return () => document.removeEventListener('mousedown', c) }, [])
  return (
    <div className="menu-wrap" ref={ref} style={{ display: 'inline-block' }}>
      <button type="button" className={`vis ${visible ? 'on' : ''}`} onClick={() => setOpen(!open)} aria-haspopup="listbox" aria-expanded={open}>{visible ? Eye : EyeOff} Employers {visible ? 'can' : "can't"} find you <span aria-hidden="true">▾</span></button>
      {open && (
        <div className="menu card" role="listbox" style={{ left: '50%', right: 'auto', transform: 'translateX(-50%)', width: 300 }}>
          {[[true, 'Employers can find you', 'Recruiters can see your profile in candidate search and message you.'], [false, "Employers can't find you", 'Your profile is hidden from search. You can still apply to jobs.']].map(([val, t, d]) => (
            <button type="button" key={t} role="option" aria-selected={visible === val} className="menu-opt" onClick={() => { setOpen(false); onChange(val) }}><strong>{visible === val ? '✓ ' : ''}{t}</strong><div className="small muted">{d}</div></button>))}
        </div>)}
    </div>
  )
}

export default function Profile() {
  const { data, error, loading, reload } = useFetch('/candidate/profile')
  const tips = useFetch('/candidate/tips', [data?.completeness?.percent])
  const gap = useFetch('/candidate/skill-gap')
  const resumes = useFetch('/candidate/resumes')
  const { reload: reloadUser, user } = useAuth()
  const [photoBusy, setPhotoBusy] = useState(false)
  const [cropFile, setCropFile] = useState(null)
  const photoInput = useRef()
  const [tab, setTab] = useState('resume')
  const [editing, setEditing] = useState(false)
  const [head, setHead] = useState({ name: '', phone: '', location: '' })
  const [f, setF] = useState(null)
  const [skillText, setSkillText] = useState('')
  const [pref, setPref] = useState(null)
  const [parsed, setParsed] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [payOpen, setPayOpen] = useState(false)
  useEffect(() => {
    if (!data) return
    setF(data); setSkillText(data.skills.join(', ')); setHead({ name: data.name || '', phone: data.phone || '', location: data.location || '' })
    setPref({ titles: data.pref_job_titles, pay: data.pref_min_pay ?? '', locations: data.pref_locations, modes: data.pref_work_modes, types: data.pref_job_types, schedule: data.pref_schedule })
  }, [data])
  if (loading || !f || !pref) return error ? <ErrorBox error={error} retry={reload} /> : <Skeleton h={200} />

  async function patch(body, msg = 'Saved') {
    setSaving(true)
    try { await api('/candidate/profile', { method: 'PUT', body }); toast(msg); reload(); reloadUser() } catch (x) { toast(x.message) }
    setSaving(false)
  }
  const saveHead = async (e) => { e.preventDefault(); await patch({ name: head.name, phone: head.phone, location: head.location }, 'Profile updated'); setEditing(false) }
  const saveDetails = (e) => {
    e.preventDefault()
    patch({ headline: f.headline, summary: f.summary, experience_years: f.experience_years ?? 0, current_ctc: f.current_ctc, expected_ctc: f.expected_ctc,
      skills: skillText.split(',').map((s) => s.trim()).filter(Boolean), education: f.education, experience: f.experience,
      college: f.college || '', current_employer: f.current_employer || '', open_to_refer: !!f.open_to_refer, portfolio_url: f.portfolio_url || '', projects: f.projects || [] }, 'Profile details saved')
  }
  const savePrefs = () => patch({ pref_job_titles: pref.titles, pref_locations: pref.locations, pref_work_modes: pref.modes, pref_job_types: pref.types, pref_schedule: pref.schedule }, 'Preferences saved')

  async function upload(e) {
    const file = e.target.files[0]; if (!file) return
    setUploading(true); setParsed(null)
    try { const fd = new FormData(); fd.append('file', file); const r = await api('/candidate/resume', { method: 'POST', form: fd }); setParsed(r); resumes.reload(); reload() }
    catch (x) { toast(x.message) }
    setUploading(false); e.target.value = ''
  }
  async function autofill(id) {
    try { await api(`/candidate/resumes/${id}/autofill`, { method: 'POST' }); toast('Profile filled from resume'); setParsed(null); reload() } catch (x) { toast(x.message) }
  }
  function pickPhoto(e) {
    const file = e.target.files[0]
    e.target.value = ''
    if (!file) return
    if (!/^image\/(jpeg|png|webp)$/.test(file.type)) return toast('Please choose a JPG, PNG or WEBP image')
    if (file.size > 10 * 1024 * 1024) return toast('Photo is too large (max 10 MB)')
    setCropFile(file)
  }
  async function uploadPhoto(blob) {
    setPhotoBusy(true)
    try { const fd = new FormData(); fd.append('file', blob, 'photo.jpg'); await api('/candidate/photo', { method: 'POST', form: fd }); toast('Photo updated'); setCropFile(null); reload(); reloadUser() } catch (x) { toast(x.message) }
    setPhotoBusy(false)
  }
  async function removePhoto() {
    try { await api('/candidate/photo', { method: 'DELETE' }); toast('Photo removed'); reload(); reloadUser() } catch (x) { toast(x.message) }
  }
  async function viewResume(id) {
    try {
      const res = await fetch(`/api/candidate/resumes/${id}/file`, { headers: { Authorization: 'Bearer ' + getToken() } })
      if (!res.ok) throw new Error('Could not open the file')
      window.open(URL.createObjectURL(await res.blob()), '_blank')
    } catch (x) { toast(x.message) }
  }
  async function removeResume(id) {
    if (!confirm('Delete this resume?')) return
    try { await api('/candidate/resumes/' + id, { method: 'DELETE' }); resumes.reload(); reload() } catch (x) { toast(x.message) }
  }
  const setField = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const num = (k) => (e) => setF({ ...f, [k]: e.target.value === '' ? null : Number(e.target.value) })
  const c = data.completeness
  const sub = [data.location, data.phone && `+91 ${data.phone.replace(/^\+?91/, '').trim()}`.replace('+91 +91', '+91'), data.email].filter(Boolean)

  return (
    <div style={{ maxWidth: 820, margin: '0 auto' }}>
      <header className="p-head">
        <div className="p-avatar-wrap">
          <div className="p-avatar">{data.photo_url ? <img src={data.photo_url} alt={`${data.name} profile photo`} /> : <span aria-hidden="true">{initials(data.name || user.name)}</span>}</div>
          <button type="button" className="p-cam" onClick={() => photoInput.current?.click()} disabled={photoBusy} aria-label={data.photo_url ? 'Change profile photo' : 'Add profile photo'} title={data.photo_url ? 'Change photo' : 'Add photo'}>{Camera}</button>
          <input ref={photoInput} type="file" accept="image/jpeg,image/png,image/webp" onChange={pickPhoto} hidden />
          {cropFile && <PhotoCropper file={cropFile} busy={photoBusy} onCancel={() => setCropFile(null)} onDone={uploadPhoto} />}
        </div>
        {data.photo_url && <button type="button" className="btn ghost sm" onClick={removePhoto}>Remove photo</button>}
        <div className="p-name"><h1>{data.name || 'Your name'}</h1><button className="icon-btn" onClick={() => setEditing(!editing)} aria-label="Edit name, phone and location" title="Edit">{Pencil}</button></div>
        {editing ? (
          <form className="card p-edit" onSubmit={saveHead}>
            <div className="row"><Field label="Full name"><input required value={head.name} onChange={(e) => setHead({ ...head, name: e.target.value })} maxLength={100} /></Field>
              <Field label="Phone"><input value={head.phone} onChange={(e) => setHead({ ...head, phone: e.target.value })} maxLength={20} inputMode="tel" /></Field>
              <Field label="Location (city, state)"><input value={head.location} onChange={(e) => setHead({ ...head, location: e.target.value })} maxLength={100} /></Field></div>
            <div className="row nogrow" style={{ marginTop: 12 }}><button className="btn" disabled={saving}>Save</button><button type="button" className="btn secondary" onClick={() => setEditing(false)}>Cancel</button></div>
          </form>
        ) : (
          <>
            {data.location ? <div className="muted">{data.location}</div> : <button className="btn ghost sm" onClick={() => setEditing(true)}>+ Add your location</button>}
            <div className="muted small">{[data.phone, data.email].filter(Boolean).join(' · ')}</div>
          </>)}
        <VisibilityMenu visible={!!data.visible} onChange={(v) => patch({ visible: v }, v ? 'Employers can now find you' : 'Your profile is hidden from employers')} />
        <div className="p-meter"><div className="spread small"><span>Profile strength</span><strong>{c.percent}%</strong></div>
          <div className="meter" role="progressbar" aria-valuenow={c.percent} aria-valuemin="0" aria-valuemax="100"><div style={{ width: c.percent + '%' }} /></div>
          {c.missing.length > 0 && <div className="small muted" style={{ marginTop: 4 }}>Add: {c.missing.join(', ')}</div>}</div>
      </header>

      <div className="tabs p-tabs" role="tablist">
        {[['resume', 'Resume'], ['speak', '🎤 Speak'], ['details', 'Profile details'], ['prefs', 'Preferences']].map(([k, t]) => <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{t}</button>)}
      </div>

      {tab === 'resume' && (
        <section>
          <label className="dropzone">
            <input type="file" accept=".pdf,.docx" onChange={upload} disabled={uploading} aria-label="Upload resume" />
            {File}<strong>{uploading ? 'Reading your resume…' : 'Upload a resume'}</strong><span className="small muted">PDF or DOCX, up to 5 MB. We read it and offer to fill your profile.</span>
          </label>
          {resumes.data?.[0]?.career && <CareerGoal key={resumes.data[0].id} resume={resumes.data[0]} onSaved={resumes.reload} />}
          {parsed && (
            <div className="card" style={{ borderColor: 'var(--accent)' }}>
              <h3>We found this in {parsed.filename}</h3>
              <div className="small muted">{parsed.parsed.skills.length} skills{parsed.parsed.experience_years ? ` · ${parsed.parsed.experience_years} yrs experience` : ''}{parsed.parsed.location ? ` · ${parsed.parsed.location}` : ''}</div>
              <div style={{ margin: '8px 0' }}>{parsed.parsed.skills.slice(0, 14).map((s) => <span key={s} className="chip">{s}</span>)}</div>
              <button className="btn" onClick={() => autofill(parsed.id)}>Fill my profile</button> <button className="btn ghost" onClick={() => setParsed(null)}>Not now</button>
            </div>)}
          {resumes.loading ? <Skeleton n={1} /> : !resumes.data?.length ? <div className="empty card"><h3>No resume yet</h3><p>Upload one to apply faster and unlock AI matching.</p></div> : resumes.data.map((r) => (
            <div className="card resume-card" key={r.id}>
              <div className="spread"><div className="row nogrow" style={{ flexWrap: 'nowrap' }}><span className="muted">{File}</span><div><strong>{r.filename}</strong><div className="muted small">Uploaded {fmtDate(r.created_at)} · {r.words} words</div></div></div>
                <div className="row nogrow"><button className="btn secondary sm" onClick={() => viewResume(r.id)}>View</button><button className="btn secondary sm" onClick={() => autofill(r.id)}>Fill profile</button><button className="btn ghost sm" onClick={() => removeResume(r.id)}>Delete</button></div></div>
              <ResumeSharing resume={r} refresh={resumes.reload}/>
              {r.skills.length > 0 && <div style={{ marginTop: 8 }}>{r.skills.map((s) => <span key={s} className="chip">{s}</span>)}</div>}
            </div>))}
        </section>
      )}

      {tab === 'speak' && <VoiceProfile onSaved={() => { reload(); resumes.reload(); setTab('details') }} />}

      {tab === 'details' && (
        <div className="layout-2" style={{ gridTemplateColumns: '1fr 300px' }}>
          <form className="card" onSubmit={saveDetails}>
            <Field label="Headline"><input value={f.headline || ''} onChange={setField('headline')} maxLength={150} placeholder="Backend Developer | Python, FastAPI" /></Field>
            <Field label="Summary"><textarea value={f.summary || ''} onChange={setField('summary')} maxLength={2000} /></Field>
            <div className="row">
              <Field label="Experience (years)"><input type="number" min="0" max="60" step="0.5" value={f.experience_years ?? ''} onChange={num('experience_years')} /></Field>
              <Field label="Current CTC (LPA)"><input type="number" min="0" step="0.5" value={f.current_ctc ?? ''} onChange={num('current_ctc')} /></Field>
              <Field label="Expected CTC (LPA)"><input type="number" min="0" step="0.5" value={f.expected_ctc ?? ''} onChange={num('expected_ctc')} /></Field>
            </div>
            <Field label="Skills (comma separated)"><input value={skillText} onChange={(e) => setSkillText(e.target.value)} placeholder="python, react, sql" /></Field>
            <div>{skillText.split(',').map((s) => s.trim()).filter(Boolean).map((s) => <span className="chip info" key={s}>{s}</span>)}</div>
            <h3 style={{ marginTop: 18 }}>Projects and portfolio</h3>
            <GithubVerify github={data.github} onChange={() => { reload(); reloadUser() }} />
            <Field label="Portfolio link (optional)"><input value={f.portfolio_url || ''} onChange={setField('portfolio_url')} placeholder="https://" maxLength={300} /></Field>
            {(f.projects || []).map((x, i) => (
              <div className="card" key={i} style={{ background: 'var(--surface-2)', boxShadow: 'none', marginTop: 8 }}>
                <div className="row"><input aria-label="Project name" placeholder="Project name" value={x.title || ''} onChange={(e) => setF({ ...f, projects: f.projects.map((y, k) => (k === i ? { ...y, title: e.target.value } : y)) })} />
                  <input aria-label="Link" placeholder="Link (optional)" value={x.url || ''} onChange={(e) => setF({ ...f, projects: f.projects.map((y, k) => (k === i ? { ...y, url: e.target.value } : y)) })} /></div>
                <textarea aria-label="What it does" placeholder="What does it do? What did you use?" style={{ minHeight: 60, marginTop: 8 }} value={x.description || ''} onChange={(e) => setF({ ...f, projects: f.projects.map((y, k) => (k === i ? { ...y, description: e.target.value } : y)) })} />
                <button type="button" className="btn ghost sm" onClick={() => setF({ ...f, projects: f.projects.filter((_, k) => k !== i) })}>Remove</button>
              </div>))}
            <button type="button" className="btn secondary sm" style={{ marginTop: 8 }} onClick={() => setF({ ...f, projects: [...(f.projects || []), { title: '', description: '', url: '' }] })}>+ Add project</button>
            <h3 style={{ marginTop: 18 }}>College and referrals</h3>
            <div className="row"><Field label="College"><input value={f.college || ''} onChange={setField('college')} placeholder="e.g. NIT Trichy" maxLength={150} /></Field>
              <Field label="Current employer" hint="Hidden from this company's recruiters"><input value={f.current_employer || ''} onChange={setField('current_employer')} maxLength={150} /></Field></div>
            <label className="check" style={{ marginTop: 10 }}><input type="checkbox" checked={!!f.open_to_refer} onChange={(e) => setF({ ...f, open_to_refer: e.target.checked })} /> I can refer alumni of my college at my company</label>
            <h3 style={{ marginTop: 18 }}>Work experience</h3>
            {(f.experience || []).map((x, i) => (
              <div className="card" key={i} style={{ background: 'var(--surface-2)', boxShadow: 'none' }}>
                <div className="row"><input aria-label="Job title" placeholder="Job title" value={x.title || ''} onChange={(e) => setF({ ...f, experience: f.experience.map((y, k) => (k === i ? { ...y, title: e.target.value } : y)) })} />
                  <input aria-label="Company" placeholder="Company" value={x.company || ''} onChange={(e) => setF({ ...f, experience: f.experience.map((y, k) => (k === i ? { ...y, company: e.target.value } : y)) })} />
                  <input aria-label="Years" placeholder="Years" style={{ maxWidth: 90 }} value={x.years || ''} onChange={(e) => setF({ ...f, experience: f.experience.map((y, k) => (k === i ? { ...y, years: e.target.value } : y)) })} /></div>
                <textarea aria-label="Description" placeholder="What did you do?" style={{ minHeight: 70, marginTop: 8 }} value={x.description || ''} onChange={(e) => setF({ ...f, experience: f.experience.map((y, k) => (k === i ? { ...y, description: e.target.value } : y)) })} />
                <button type="button" className="btn ghost sm" onClick={() => setF({ ...f, experience: f.experience.filter((_, k) => k !== i) })}>Remove</button>
              </div>))}
            <button type="button" className="btn secondary sm" onClick={() => setF({ ...f, experience: [...(f.experience || []), { title: '', company: '', years: '', description: '' }] })}>+ Add experience</button>
            <h3 style={{ marginTop: 18 }}>Education</h3>
            {(f.education || []).map((ed, i) => (
              <div className="row" key={i} style={{ marginBottom: 8 }}>
                <input aria-label="Degree" placeholder="Degree" value={ed.degree || ''} onChange={(e) => setF({ ...f, education: f.education.map((x, k) => (k === i ? { ...x, degree: e.target.value } : x)) })} />
                <input aria-label="Institution" placeholder="Institution" value={ed.institution || ''} onChange={(e) => setF({ ...f, education: f.education.map((x, k) => (k === i ? { ...x, institution: e.target.value } : x)) })} />
                <input aria-label="Year" placeholder="Year" style={{ maxWidth: 90 }} value={ed.year || ''} onChange={(e) => setF({ ...f, education: f.education.map((x, k) => (k === i ? { ...x, year: e.target.value } : x)) })} />
                <button type="button" className="btn ghost sm" style={{ flex: '0 0 auto' }} onClick={() => setF({ ...f, education: f.education.filter((_, k) => k !== i) })}>Remove</button>
              </div>))}
            <button type="button" className="btn secondary sm" onClick={() => setF({ ...f, education: [...(f.education || []), { degree: '', institution: '', year: '' }] })}>+ Add education</button>
            <div style={{ marginTop: 18 }}><button className="btn" disabled={saving}>{saving ? 'Saving…' : 'Save details'}</button></div>
          </form>
          <aside>
            <div className="card"><h3>AI resume tips</h3>{tips.loading ? <Skeleton n={2} h={20} /> : <ul className="small" style={{ paddingLeft: 18 }}>{tips.data?.tips.map((t) => <li key={t}>{t}</li>)}</ul>}</div>
            <div className="card"><h3>Skill gap</h3>
              {gap.data?.gaps.length ? <><p className="small muted">Most requested skills you do not list yet:</p>{gap.data.gaps.map((g) => <div key={g.skill} className="small spread"><span className="chip warn">{g.skill}</span><span className="muted">{g.percent}% of jobs</span></div>)}</> : <p className="small muted">No gaps found. Nice!</p>}</div>
          </aside>
        </div>
      )}

      {payOpen && <PayModal amount={data.pref_pay_amount} period={data.pref_pay_period} onClose={() => setPayOpen(false)} onSaved={reload} />}
      {tab === 'prefs' && (
        <section>
          <div className="info-banner">{EyeOff} Employers can't see these preferences. We use them only to rank the jobs we recommend to you.</div>
          <Accordion icon={I(<><rect x="2" y="7" width="20" height="14" rx="2" /><path d="M16 7V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v2" /></>)} title="Job titles" summary={pref.titles.join(', ')}>
            <p className="small muted" style={{ marginTop: 0 }}>Which roles are you looking for? Press Enter to add.</p><TagInput values={pref.titles} onChange={(v) => setPref({ ...pref, titles: v })} placeholder="e.g. Backend Developer" /></Accordion>
          <Accordion icon={I(<><rect x="2" y="6" width="20" height="12" rx="2" /><circle cx="12" cy="12" r="2.5" /></>)} title="Minimum base pay" summary={fmtPay(data.pref_pay_amount, data.pref_pay_period)}>
            <p className="small muted" style={{ marginTop: 0 }}>The lowest pay you want us to show you. Not shown to employers.</p>
            <button type="button" className="btn secondary" onClick={() => setPayOpen(true)}>{data.pref_pay_amount ? 'Edit pay preference' : 'Add pay preference'}</button></Accordion>
          <Accordion icon={I(<><path d="M12 21s-7-6.2-7-11a7 7 0 1 1 14 0c0 4.8-7 11-7 11z" /><circle cx="12" cy="10" r="2.5" /></>)} title="Commute / preferred locations" summary={pref.locations.join(', ')}>
            <p className="small muted" style={{ marginTop: 0 }}>Cities where you would like to work.</p><TagInput values={pref.locations} onChange={(v) => setPref({ ...pref, locations: v })} placeholder="e.g. Noida" /></Accordion>
          <Accordion icon={I(<><rect x="3" y="4" width="18" height="12" rx="2" /><path d="M8 20h8M12 16v4" /></>)} title="Remote" summary={pref.modes.join(', ')}>
            <Checks options={['Remote', 'Hybrid', 'Onsite']} values={pref.modes} onChange={(v) => setPref({ ...pref, modes: v })} /></Accordion>
          <Accordion icon={I(<><rect x="2" y="7" width="20" height="14" rx="2" /><path d="M2 13h20" /></>)} title="Job types" summary={pref.types.join(', ')}>
            <Checks options={['Full-time', 'Part-time', 'Contract', 'Internship']} values={pref.types} onChange={(v) => setPref({ ...pref, types: v })} /></Accordion>
          <Accordion icon={I(<><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>)} title="Work schedule" summary={pref.schedule.join(', ')}>
            <Checks options={['Day shift', 'Night shift', 'Flexible hours', 'Weekends']} values={pref.schedule} onChange={(v) => setPref({ ...pref, schedule: v })} /></Accordion>
          <button className="btn" style={{ marginTop: 16 }} onClick={savePrefs} disabled={saving}>{saving ? 'Saving…' : 'Save preferences'}</button>
        </section>
      )}
    </div>
  )
}
