import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, toast } from '../api'

export default function CareerGoal({ resume, onSaved, onChangeGoal }) {
  const nav = useNavigate()
  const { detected, keywords, fields, goal, suggestions } = resume.career
  const [form, setForm] = useState(goal || {
    background: detected === 'Other' ? '' : detected, target: '', role: '', level: 'Beginner', focus: ''
  })
  const [custom, setCustom] = useState(!!goal && !(goal.target in fields))
  const [busy, setBusy] = useState(false)
  const [saved, setSaved] = useState(!!goal)
  const change = patch => { onChangeGoal?.(); setSaved(false); setForm(f => ({...f, ...patch})) }
  const { background, target, role, level, focus } = form
  const roles = [...new Set([...(fields[target] || []), ...suggestions])]
  const label = background === target ? target : background + ' with ' + target

  async function save(e) {
    e.preventDefault()
    setBusy(true)
    try {
      await api('/candidate/resumes/' + resume.id + '/goal', {method:'PUT', body:form})
      setSaved(true)
      onSaved()
      toast('Assessment preferences saved')
      if (e.nativeEvent.submitter?.value === 'preview') nav('/assessments#resume-test')
    } catch (err) { toast(err.message) } finally { setBusy(false) }
  }
  return <form className="card" onSubmit={save} style={{borderTop:'3px solid var(--primary)',marginBlock:16}}>
    <h3>What job are you aiming for?</h3>
    <p className="small muted">Latest resume &middot; {resume.filename}</p>
    <p>{detected === 'Other' ? 'Tell us your current field below.' : <>Detected field &middot; <strong>{detected}</strong></>}</p>
    <div style={{display:'flex',flexWrap:'wrap',gap:6,marginBottom:16}}>
      {keywords.map(k => <span className="chip" key={k}>{k}</span>)}
    </div>
    <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(min(100%,240px),1fr))',gap:14}}>
      <label>Current field
        <input required list="career-fields" value={background} onChange={e=>change({background:e.target.value})}
          minLength={2} maxLength={60} placeholder="Choose or type your field" />
        <datalist id="career-fields">{Object.keys(fields).map(x=><option key={x} value={x}/>)}</datalist>
      </label>
      <label>Desired field
        <select required value={custom ? 'Other' : target} onChange={e=>{
          const other = e.target.value === 'Other'
          setCustom(other)
          change({target:other ? '' : e.target.value,role:''})
        }}>
          <option value="">Choose your next field</option>
          {Object.keys(fields).map(x=><option key={x}>{x}</option>)}
        </select>
      </label>
      {custom && <label>Desired field name
        <input required minLength={2} maxLength={60} value={target} onChange={e=>change({target:e.target.value})}/>
      </label>}
      <label>Job role you want
        <input required minLength={2} maxLength={70} list="career-roles" value={role} placeholder="Choose or type a job title" onChange={e=>change({role:e.target.value})}/>
        <datalist id="career-roles">{roles.map(x=><option key={x} value={x}/>)}</datalist>
      </label>
      <label>Your level in the desired field
        <select value={level} onChange={e=>change({level:e.target.value})}>
          {['Beginner','Intermediate','Advanced'].map(x=><option key={x}>{x}</option>)}
        </select>
      </label>
    </div>
    {roles.length > 0 && <div style={{display:'flex',flexWrap:'wrap',gap:6,marginBlock:12}}>
      {roles.map(x=><button type="button" key={x} className="btn secondary sm" onClick={()=>change({role:x})}>{x}</button>)}
    </div>}
    <label>What would you like to practise? (optional)
      <input value={focus} maxLength={80} onChange={e=>change({focus:e.target.value})} placeholder="For example, invoice automation or campaign analysis"/>
    </label>
    <p aria-live="polite">{background && target ? <><strong>{label}</strong> &middot; {role || 'Choose a role'} &middot; {level}</> : 'Combine your experience with your next job in one assessment.'}</p>
    <div style={{display:'flex',gap:10,flexWrap:'wrap'}}>
      <button disabled={busy} className="btn" value="preview">Save &amp; view assessment</button>
      <button disabled={busy || saved} className="btn secondary">{saved ? 'Saved' : 'Save for later'}</button>
    </div>
  </form>
}
