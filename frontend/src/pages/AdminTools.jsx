import { useState } from 'react'
import { api, toast, useFetch } from '../api'
import { ErrorBox, Skeleton } from '../components/ui'

const grid = {display:'grid',gap:14,gridTemplateColumns:'repeat(auto-fit,minmax(min(100%,235px),1fr))'}
const actions = {display:'flex',alignItems:'center',gap:12,flexWrap:'wrap',marginTop:14}

export function CompanyLogin({reload}) {
  const [open,setOpen] = useState(false)
  const [busy,setBusy] = useState(false)
  async function save(e) {
    e.preventDefault()
    const body = Object.fromEntries(new FormData(e.currentTarget))
    setBusy(true)
    try {
      await api('/admin/company-accounts',{method:'POST',body})
      toast('Recruiter login created. The first login requires email verification.')
      setOpen(false)
      reload()
    } catch (err) { toast(err.message) } finally { setBusy(false) }
  }
  return <div style={{marginBottom:14}}>
    <button className="btn" onClick={()=>setOpen(!open)}>{open?'Close':'Create company login'}</button>
    {open && <form className="card" onSubmit={save}>
      <h3>New recruiter account</h3>
      <p className="small muted">Share the initial password privately. The owner must verify their email when signing in.</p>
      <div style={grid}>{[['company_name','Company name'],['owner_name','Owner name'],['email','Login email','email'],
        ['password','Initial password','password'],['website','Website','url'],['industry','Industry'],['location','Location']]
        .map(([k,label,type],i)=><label key={k}>{label}<input name={k} type={type || 'text'} required={i<4}
          minLength={k==='password'?8:1} maxLength={k==='password'?72:150}
          autoComplete={k==='password'?'new-password':'off'}/></label>)}</div>
      <div style={actions}><button disabled={busy} className="btn">{busy?'Creating...':'Create login'}</button></div>
    </form>}
  </div>
}

function Requirements({job:j}) {
  return <details style={{marginTop:10}}>
    <summary style={{cursor:'pointer'}}><strong>{j.title}</strong> &middot; {j.status}</summary>
    <p>{j.location || 'Location not specified'} &middot; {j.salary_min || j.salary_max ?
      [j.salary_min,j.salary_max].filter(v=>v!=null).join(' - ')+' LPA' : 'Salary not specified'}</p>
    {j.skills?.map(s=><span key={s} className="chip">{s}</span>)}
    <p style={{whiteSpace:'pre-wrap'}}>{j.jd_only ? j.jd?.about : j.description}</p>
    {['responsibilities','requirements','nice_to_have','process'].map(k=>Array.isArray(j.jd?.[k]) && j.jd[k].length>0 &&
      <div key={k}><strong>{k.replaceAll('_',' ')}</strong><ul>{j.jd[k].map((t,i)=><li key={i}>{t}</li>)}</ul></div>)}
    {j.jd?.education && <p>{j.jd.education}</p>}
  </details>
}

function JobList({id}) {
  const {data,loading,error,reload}=useFetch('/admin/companies/'+id+'/jobs')
  if (loading) return <Skeleton n={1}/>
  if (error) return <ErrorBox error={error} retry={reload}/>
  return data?.length ? data.map(j=><Requirements key={j.id} job={j}/>) : <p>No current jobs.</p>
}
export function CompanyJobs({company}) {
  const [open,setOpen]=useState(false)
  return <div style={{marginTop:10}}>
    <button className="btn secondary sm" aria-expanded={open} onClick={()=>setOpen(!open)}>
      {open?'Close job requirements':'View job requirements ('+company.jobs+')'}
    </button>
    {open && <JobList id={company.id}/>}
  </div>
}

export function Config() {
  const {data,loading,error,reload}=useFetch('/admin/config')
  const [form,change]=useState({})
  const [busy,wait]=useState('')
  const [notice,show]=useState('')
  if (loading) return <Skeleton/>
  if (error) return <ErrorBox error={error} retry={reload}/>
  const dirty=Object.keys(form).length>0
  const values={...data.values,...form}
  const field=(key,label,type='text')=>{
    const secret=key in data.configured
    return <label>{label} {secret && data.configured[key] && <span className="chip ok">Saved</span>}
      <input type={secret?'password':type} autoComplete={secret?'new-password':'off'}
        placeholder={secret && data.configured[key]?'Leave blank to keep current value':''}
        value={values[key]??''} onChange={e=>change({...form,[key]:e.target.value})}/></label>
  }
  async function run(action) {
    wait(action); show('')
    try {
      if (action==='save') {
        await api('/admin/config',{method:'PUT',body:form})
        change({});reload();show('Configuration saved and applied.')
      } else {
        const result=await api('/admin/config/test-'+action,{method:'POST'})
        show(result.message)
      }
    } catch(err) { show(err.message) } finally { wait('') }
  }
  const test=(name,label)=><button type="button" className="btn secondary sm" disabled={dirty || !!busy}
    onClick={()=>run(name)}>{busy===name?'Testing...':label}</button>
  return <form onSubmit={e=>{e.preventDefault();run('save')}}>
    <div className="card"><h2>Connected credentials</h2>
      <p className="small muted">Save changes before testing a connection. Tests do not send messages.</p>
      <div style={actions}>
        <span className="chip">AI &middot; {data.ai_ready?data.values.AI_PROVIDER:'No active key'}</span>
        <span className="chip">Email &middot; {data.smtp_ready?'Configured':'Not configured'}</span>
        <span className="chip">WhatsApp &middot; {data.whatsapp_ready?'Configured':'Not configured'}</span>
      </div>
    </div>
    <section className="card"><h3>Resume assessments</h3>
      <label>Questions per candidate<select value={values.RESUME_QUESTIONS || '15'} onChange={e=>change({...form,RESUME_QUESTIONS:e.target.value})}>
        {[5,10,15,20,25,30].map(n=><option key={n} value={n}>{n} questions - up to {n} minutes</option>)}
      </select></label>
      <p className="small muted">Each question closes after 60 seconds. Changes apply to new resume tests only.</p>
    </section>
    <section className="card"><h3>AI provider</h3>
      <p className="small muted">For text generation and chat. Live voice uses the separate voice server.</p>
      <label>Active provider<select value={values.AI_PROVIDER} onChange={e=>change({...form,AI_PROVIDER:e.target.value})}>
        <option value="gpt">GPT / OpenAI-compatible</option><option value="gemini">Gemini</option>
      </select></label>
      <div style={grid}>{field('OPENAI_API_KEY','GPT API key')}{field('OPENAI_MODEL','GPT model')}
        {field('GEMINI_API_KEY','Gemini API key')}{field('GEMINI_MODEL','Gemini model')}</div>
    </section>
    <section className="card"><h3>Hostinger email / login OTP</h3>
      <p className="small muted">Hostinger uses smtp.hostinger.com on port 465 with SSL.</p>
      <div style={grid}>{field('SMTP_HOST','SMTP host')}{field('SMTP_PORT','SMTP port','number')}
        {field('SMTP_USER','Email login')}{field('SMTP_PASSWORD','Mailbox password')}
        {field('MAIL_FROM','From email')}{field('MAIL_FROM_NAME','From name')}{field('SUPPORT_EMAIL','Support email','email')}</div>
      <div style={actions}>{test('email','Test SMTP connection')}</div>
    </section>
    <section className="card"><h3>WhatsApp Cloud API</h3>
      <div style={grid}>{field('WHATSAPP_PHONE_ID','Phone number ID')}{field('WHATSAPP_TOKEN','Access token')}</div>
      <div style={actions}>{test('whatsapp','Test connection')}</div>
    </section>
    <div style={actions}><button disabled={!!busy || !dirty} className="btn">Save configuration</button>
      <span role="status">{notice}</span></div>
  </form>
}
