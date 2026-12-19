import { useEffect, useState } from 'react'
import { api } from '../api'
import { Field } from './ui'

/** Structured job description (JD): the recruiter fills it in the job wizard and candidates see it on the job page. */
export const BLANK_JD = { about: '', responsibilities: '', requirements: '', nice_to_have: '', education: '', process: '' }
const LISTS = ['responsibilities', 'requirements', 'nice_to_have', 'process']

const lines = (t) => String(t || '').split(/\r?\n/).map((l) => l.replace(/^\s*[-•*]\s*/, '').trim()).filter(Boolean)

/** API shape (lists as arrays) -> form shape (lists as one point per line). */
export function jdToForm(jd) {
  if (!jd) return { ...BLANK_JD }
  const f = { ...BLANK_JD, about: jd.about || '', education: jd.education || '' }
  LISTS.forEach((k) => { f[k] = (jd[k] || []).join('\n') })
  return f
}

/** Form shape -> API shape. Returns null when nothing was filled in. */
export function formToJd(f) {
  if (!f) return null
  const jd = { about: f.about.trim(), education: f.education.trim() }
  LISTS.forEach((k) => { jd[k] = lines(f[k]) })
  return Object.values(jd).some((v) => v.length) ? jd : null
}

export function jdFilled(f) { return !!formToJd(f) }

/** Empty string when the JD is complete enough to publish, otherwise what is missing. */
export function jdProblem(f) {
  const jd = formToJd(f)
  if (!jd) return 'Fill the job description: About the role, responsibilities and requirements'
  if (jd.about.length < 20) return 'Write About the role (at least 20 characters)'
  if (!jd.responsibilities.length) return 'Add at least one key responsibility'
  if (!jd.requirements.length) return 'Add at least one requirement'
  return ''
}

const count = (t) => lines(t).length

export function JdEditor({ value, onChange }) {
  const set = (k) => (e) => onChange({ ...value, [k]: e.target.value })
  const list = (k, label, hint, placeholder, required) => (
    <Field label={`${label}${required ? ' *' : ''}`} hint={`${hint} · ${count(value[k])} point${count(value[k]) === 1 ? '' : 's'}`}>
      <textarea aria-label={label} value={value[k]} onChange={set(k)} rows={5} maxLength={4000} placeholder={placeholder} />
    </Field>)
  return (
    <div className="jd-editor">
      <Field label="About the role *" hint="2 to 3 sentences: what the person will do and why it matters">
        <textarea aria-label="About the role" value={value.about} onChange={set('about')} rows={3} maxLength={2000} placeholder="We are looking for a Full Stack Developer to build and improve our hiring platform used by thousands of job seekers…" />
      </Field>
      {list('responsibilities', 'Key responsibilities', 'One point per line', 'Build new features end to end\nWrite clean, tested code\nReview pull requests', true)}
      {list('requirements', 'Requirements (must have)', 'One point per line', '2+ years with React and Python\nGood knowledge of SQL\nClear communication', true)}
      {list('nice_to_have', 'Nice to have', 'Optional · one point per line', 'Experience with Docker\nOpen-source contributions')}
      <Field label="Education / qualification" hint="Optional">
        <input aria-label="Education or qualification" value={value.education} onChange={set('education')} maxLength={300} placeholder="B.Tech / BCA / MCA or equivalent" />
      </Field>
      {list('process', 'Hiring process', 'Optional · one step per line, in order', 'Profile screening\nTechnical interview\nHR discussion')}
    </div>
  )
}

/** Candidate-facing JD card. `jd` is the API shape. */
export function JdView({ jd, compact }) {
  if (!jd) return null
  const sec = (k, title, icon) => jd[k]?.length > 0 && (
    <section className="jd-sec"><h4><span aria-hidden="true">{icon}</span> {title}</h4><ul>{jd[k].map((x, i) => <li key={i}>{x}</li>)}</ul></section>)
  return (
    <div className={`jd-card${compact ? ' compact' : ''}`} aria-label="Job description">
      {jd.about && <section className="jd-sec"><h4><span aria-hidden="true">📌</span> About the role</h4><p>{jd.about}</p></section>}
      {sec('responsibilities', 'Key responsibilities', '🛠️')}
      {sec('requirements', 'Requirements', '✅')}
      {sec('nice_to_have', 'Nice to have', '⭐')}
      {jd.education && <section className="jd-sec"><h4><span aria-hidden="true">🎓</span> Education</h4><p>{jd.education}</p></section>}
      {jd.process?.length > 0 && (
        <section className="jd-sec"><h4><span aria-hidden="true">🧭</span> Hiring process</h4>
          <ol className="jd-steps">{jd.process.map((x, i) => <li key={i}><span className="n">{i + 1}</span>{x}</li>)}</ol></section>)}
    </div>
  )
}

/** Upload a JD file (PDF / DOCX): the server reads it and onParsed gets {jd, title, skills, exp_min, exp_max, location, filename}.
 *  The chosen file stays on screen (name, size, View, Remove) for as long as the parent keeps it in `file`. */
export function JdUpload({ file, onFile, onParsed, saved, onRemoveSaved }) {
  const [busy, setBusy] = useState(false)
  const [over, setOver] = useState(false)
  const [err, setErr] = useState('')
  const [url, setUrl] = useState('')
  useEffect(() => {
    if (!file) { setUrl(''); return }
    const u = URL.createObjectURL(file); setUrl(u)
    return () => URL.revokeObjectURL(u)
  }, [file])
  async function send(f) {
    if (!f) return
    if (!/\.(pdf|docx)$/i.test(f.name)) return setErr('Upload the JD as a PDF or Word (.docx) file')
    if (f.size > 5 * 1024 * 1024) return setErr('The file is larger than 5 MB')
    setBusy(true); setErr(''); onFile(f)
    try {
      const fd = new FormData(); fd.append('file', f)
      const r = await api('/recruiter/parse-jd', { method: 'POST', form: fd })
      const msg = onParsed(r)
      if (msg) setErr(msg)
    } catch (e) {
      setErr(/not found/i.test(e.message) ? 'JD reading is not available yet: the backend server needs a restart.' : e.message)
    }
    setBusy(false)
  }
  const isPdf = file && /\.pdf$/i.test(file.name)
  const size = file ? (file.size < 1024 * 1024 ? `${Math.max(1, Math.round(file.size / 1024))} KB` : `${(file.size / 1024 / 1024).toFixed(1)} MB`) : ''
  return (
    <div className="jd-upload">
      <label className={`dropzone jd-drop${over ? ' over' : ''}${file && !busy && !err ? ' done' : ''}`} aria-busy={busy}
        onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); send(e.dataTransfer.files?.[0]) }}>
        <input type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" disabled={busy}
          aria-label="Upload JD file" onChange={(e) => { send(e.target.files?.[0]); e.target.value = '' }} />
        <span className="jd-drop-icon" aria-hidden="true">{busy ? '⏳' : '📄'}</span>
        <strong>{busy ? 'Reading your JD…' : file ? 'Upload a different JD file' : 'Upload JD (PDF or Word)'}</strong>
        <span className="small muted">{busy ? 'This takes a few seconds' : 'Drag and drop here, or click to choose a file. Up to 5 MB. All JD sections fill in automatically.'}</span>
      </label>
      {file && (
        <div className={`jd-file${err ? ' bad' : ''}`}>
          <span className={`jd-file-ic ${isPdf ? '' : 'doc'}`} aria-hidden="true">{isPdf ? 'PDF' : 'DOC'}</span>
          <div className="jd-file-meta"><strong title={file.name}>{file.name}</strong>
            <span className="small muted">{size} · {busy ? 'Reading…' : err ? 'Could not read' : '✓ JD filled below · candidates will see this file'}</span></div>
          {url && <a className="btn secondary sm" href={url} target="_blank" rel="noreferrer" {...(isPdf ? {} : { download: file.name })}>{isPdf ? '👁 View' : '⬇ Open'}</a>}
          <button type="button" className="icon-btn" onClick={() => { onFile(null); setErr('') }} aria-label="Remove file" title="Remove">✕</button>
        </div>)}
      {!file && saved && (
        <div className="jd-file">
          <span className={`jd-file-ic ${saved.kind === 'pdf' ? '' : 'doc'}`} aria-hidden="true">{saved.kind === 'pdf' ? 'PDF' : 'DOC'}</span>
          <div className="jd-file-meta"><strong title={saved.name}>{saved.name}</strong><span className="small muted">Attached to this job · candidates can see it</span></div>
          {saved.url && <a className="btn secondary sm" href={saved.url} target="_blank" rel="noreferrer">👁 View</a>}
          <button type="button" className="icon-btn" onClick={onRemoveSaved} aria-label="Remove file from job" title="Remove">✕</button>
        </div>)}
      {isPdf && url && !busy && !err && (
        <details className="jd-preview"><summary>Show the PDF here</summary><iframe src={url} title={'JD file: ' + file.name} /></details>)}
      {err && <div className="alert error" role="alert" style={{ marginTop: 8 }}>{err}</div>}
    </div>
  )
}

/** The JD file the recruiter uploaded, on the candidate's job page: view, download and (PDF) preview. */
export function JdFile({ file, preview }) {
  if (!file) return null
  const pdf = file.kind === 'pdf'
  return (
    <div className="jd-filebox">
      <div className="jd-file">
        <span className={`jd-file-ic ${pdf ? '' : 'doc'}`} aria-hidden="true">{pdf ? 'PDF' : 'DOC'}</span>
        <div className="jd-file-meta"><strong title={file.name}>{file.name}</strong><span className="small muted">Job description from the employer</span></div>
        {pdf && <a className="btn secondary sm" href={file.url} target="_blank" rel="noreferrer">👁 View</a>}
        <a className="btn secondary sm" href={file.url + '?download=1'} download={file.name}>⬇ Download</a>
      </div>
      {pdf && preview && <details className="jd-preview" open={preview === 'open'}><summary>Show the JD PDF here</summary><iframe src={file.url} title={'JD file: ' + file.name} loading="lazy" /></details>}
    </div>
  )
}
