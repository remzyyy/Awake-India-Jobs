import { useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { api, toast, useAuth, useFetch } from '../api'
import { Empty, ErrorBox, Skeleton } from '../components/ui'
import './placements.css'

const labels = {
  waiting:'Waiting for results', sent:'Offer sent', offered:'Offer received', accepted:'Offer accepted', joined:'Joined',
  postponed:'Joining postponed', declined:'Did not join', withdrawn:'Offer withdrawn',
  rejected:'Rejected', no_interview:'Interview not conducted', received:'Received', missing:'Not received', help:'Help requested'
}
const money = n => '₹' + n.toLocaleString('en-IN')
const url = id => '/placements/' + id
const dateString = day => new Date(day+'T00:00:00').toLocaleDateString('en-IN',{day:'numeric',month:'short',year:'numeric'})

function Action({children, onSave, button, className=''}) {
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState('')
  async function submit(e) {
    e.preventDefault()
    if (busy) return
    setBusy(true)
    setError('')
    try { await onSave(new FormData(e.currentTarget)) }
    catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  return <form onSubmit={submit} className={'pl-form '+className}>
    {children}
    {error && <p role="alert" className="alert bad">{error}</p>}
    <button disabled={busy} className="btn sm">{busy ? 'Saving…' : button}</button>
  </form>
}

export function SendOffer({id,name,reload}) {
  return <details className="pl-offer">
    <summary>Send offer letter</summary>
    <Action button="Send private offer" onSave={async form=>{
      if (!window.confirm('Send this offer to '+name+' and notify them now?')) return
      await api(url(id)+'/offer',{method:'POST',form})
      toast('Offer saved. Candidate notification queued.')
      reload()
    }}>
      <label>Joining date<input name="joining" type="date" required /></label>
      <label>Offer letter · PDF up to 5 MB<input name="letter" type="file" accept="application/pdf" required /></label>
    </Action>
  </details>
}

function Download({id,kind,children}) {
  async function get() {
    try {
      const blob = await api(url(id)+'/file/'+kind,{blob:true})
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = 'Awake-'+kind+'-'+id+'.pdf'
      a.click()
      setTimeout(()=>URL.revokeObjectURL(a.href),30000)
    } catch (err) { toast(err.message) }
  }
  return <button className="btn sm secondary" onClick={get}>{children}</button>
}

function Outcome({p,save,today}) {
  const [status,setStatus] = useState('')
  const needsDate = ['joined','postponed','accepted'].includes(status)
  return <>
    {p.sent && <div className="pl-box">
      <strong>Did you receive your offer letter?</strong>
      <div className="pl-actions">{[['received','Yes, received'],['missing','No, I didn’t'],['help','I need help']].map(([s,title])=>
        <button className="btn sm secondary" disabled={p.receipt===s} key={s} onClick={()=>save('status',{status:s}).catch(e=>toast(e.message))}>{title}</button>)}</div>
      {p.receipt && <span role="status">{labels[p.receipt]}</span>}
    </div>}
    <Action button="Update status" onSave={form=>save('status',{status,day:form.get('day') || null})}>
      <label>What happened next?
        <select required value={status} onChange={e=>setStatus(e.target.value)}>
          <option value="">Choose your status</option>
          {['joined','accepted','postponed','declined','withdrawn','offered','waiting','rejected','no_interview']

            .map(s=><option value={s} key={s}>{labels[s]}</option>)}
        </select>
      </label>
      {needsDate && <label>{status==='joined'?'Actual joining date':'Expected joining date'}
        <input key={status} type="date" required name="day" min={status!=='joined'?today:undefined} max={status==='joined'?today:undefined}
          defaultValue={status==='joined'?today:p.planned || ''} /></label>}
      <small>Your status is shared with the employer. Ratings and private comments go to the Awake India team.</small>
    </Action>
  </>
}

function Ratings({items,values}) {
  return <div className="pl-grid">{Object.entries(items).map(([key,title])=>
    <label key={key}>{title}
      <select required name={key} defaultValue={values?.[key] || ''}>
        <option value="">Rate 1–5</option>
        {[1,2,3,4,5].map(i=><option key={i} value={i}>{i} {'★'.repeat(i)}</option>)}
      </select>
    </label>)}</div>
}

function Student({p,today,save}) {
  const f = p.feedback
  const [share,setShare] = useState(!!f?.consent)
  if (!p.joined) return <Outcome {...{p,today,save}}/>
  const link = location.origin+'/placement-check/'+p.code
  const due = Date.parse(today)-Date.parse(p.joined)>=30*86400000
  return <>
    {p.verified ? <div className="pl-success">
      <strong>✓ Verified placement · Congratulations, {p.name}!</strong>
      <div className="pl-actions">
        <Download id={p.id} kind="certificate">Certificate PDF</Download>
        <Download id={p.id} kind="poster">Celebration poster</Download>
        <a className="btn sm" href={'https://www.linkedin.com/sharing/share-offsite/?url='+encodeURIComponent(link)} target="_blank" rel="noreferrer">Share on LinkedIn ↗</a>
      </div>
      <small>Anyone with your certificate link can see your name, company, role and joining date.</small>
    </div> : <p className="pl-box">Thanks for confirming. Your joining is under review. <Link to="/help">Need to correct something?</Link></p>}
    <details open={!f}>
      <summary>{f?'Edit placement feedback & sharing':'Tell us about your placement'}</summary>
      <Action button="Save feedback" onSave={form=>save('feedback',{
        ...Object.fromEntries(form),package:Number(form.get('package'))||null,money_requested:form.get('money_requested')==='yes',
        consent:share,share_package:form.has('share_package')
      })}>
        <Ratings items={{interview:'Interview',recruiter:'Recruiter behaviour',platform:'Awake India'}} values={f}/>
        <label>Annual package in ₹ · optional<input type="number" min="1" max="1000000000" name="package" defaultValue={f?.package||''} /></label>
        <label>Did anyone ask you for money?
          <select required name="money_requested" defaultValue={f?(f.money_requested?'yes':'no'):''}>
            <option value="">Choose</option><option value="yes">Yes</option><option value="no">No</option>
          </select>
        </label>
        <label>Private feedback for Awake India<textarea name="experience" maxLength={1500} defaultValue={f?.experience}/></label>
        <label className="pl-check"><input type="checkbox" name="share_package" defaultChecked={f?.share_package}/> Include my salary in the anonymous highest package figure.</label>
        <label className="pl-check"><input type="checkbox" checked={share} onChange={e=>setShare(e.target.checked)}/> Allow my name, company, role and story on the homepage after review.</label>
        {share && <label>Public success story<textarea name="story" maxLength={500} required defaultValue={f?.story}/></label>}
        {p.published && <small>Saving changes removes the story from public view until it is reviewed again.</small>}
      </Action>
    </details>
    {due && <details open={!p.followup}><summary>30-day job check-in</summary>
      <Action button="Save private check-in" onSave={form=>save('followup',Object.fromEntries(form))}>
        <label>Was your salary paid on time?
          <select name="salary" required defaultValue={p.followup?.salary||''}><option value="">Choose</option>
            {['on_time','late','not_due','unpaid','prefer_not_to_say'].map(s=><option key={s} value={s}>{s.replaceAll('_',' ')}</option>)}
          </select>
        </label>
        <Ratings items={{environment:'Work environment',satisfaction:'Job satisfaction'}} values={p.followup}/>
        <label>Anything else we should know?<textarea name="comment" maxLength={1000} defaultValue={p.followup?.comment}/></label>
      </Action>
    </details>}
  </>
}

function AdminReview({p,save}) {
  const f=p.feedback, m=p.followup
  const decide=(action,more={})=>save('decision',{action,...more})
  return <>
    {f && <div className="pl-box">
      <strong>Private feedback</strong>
      <p>Interview {f.interview}/5 · Recruiter {f.recruiter}/5 · Platform {f.platform}/5</p>
      {f.package && <p>Reported annual package {money(f.package)}</p>}
      {f.money_requested && <strong className="pl-risk">Payment requested · Investigate</strong>}
      <p>{f.experience}</p>
    </div>}
    {m && <p className="pl-box">Salary {m.salary.replaceAll('_',' ')} · Environment {m.environment}/5 · Satisfaction {m.satisfaction}/5<br/>{m.comment}</p>}
    {p.joined && !p.verified && <Action button="Verify placement" onSave={form=>decide('verify',{evidence:form.get('reference')})}>
      <label>Verification evidence or reference<input name="reference" required maxLength={300} placeholder="Record how you checked the joining" /></label>
      <small>Confirm the candidate, company, role and date independently before issuing a certificate.</small>
    </Action>}
    {p.verified && f?.consent && <div className="pl-box">
      <strong>Candidate approved this story</strong><p>{f.story}</p>
      <Action button={p.published?'Remove from homepage':'Publish on homepage'} onSave={()=>decide(p.published?'hide':'publish')}/>
    </div>}
    {p.verified && p.employer==='confirmed' && !p.invoice && <details>
      <summary>Issue placement invoice</summary>
      <Action button="Issue invoice" onSave={form=>window.confirm('Issue this invoice to '+p.company+'?') && decide('invoice',{amount:Number(form.get('amount')),evidence:form.get('reference')})}>
        <label>Agreed amount in ₹<input required type="number" min="1" max="10000000" name="amount"/></label>
        <label>Signed fee agreement reference<input required name="reference" maxLength={300}/></label>
        <small>Only issue for a fee agreed with this employer. This does not collect payment.</small>
      </Action>
    </details>}
    {p.joined && !p.invoice && <Action button="Request correction" onSave={()=>window.confirm('Reopen joining and revoke any current badge, public story and certificate?') && decide('reopen')}/>}
  </>
}

function Metrics({data}) {
  const rows=data.records
  const count=fn=>rows.filter(fn).length
  const stats=[['Hiring companies',data.companies],['Completed interviews',data.interviews],['Letters sent',count(p=>p.sent)],
    ['Awaiting joining',count(p=>p.planned && !p.joined && ['accepted','postponed','offered','sent'].includes(p.outcome))],
    ['Joining reported',count(p=>p.joined)],['Needs verification',count(p=>p.joined&&!p.verified)],['Verified',count(p=>p.verified)],
    ['Outside reports',count(outside)],['Invoiced',money(rows.reduce((n,p)=>n+p.fee,0))]]
  return <div className="pl-stats">{stats.map(([k,v])=><div key={k}><strong>{v}</strong>{k}</div>)}</div>
}

const outside=p=>!p.employer_offer && ['offered','joined','accepted'].includes(p.outcome)
export default function Placements() {
  const {user}=useAuth()
  const role=user.role
  const [params,setParams]=useSearchParams()
  const id=Number(params.get('application'))
  const {data,error,loading,reload}=useFetch('/placements')
  const [filter,setFilter]=useState('all')
  if(loading) return <Skeleton/>
  if(error) return <ErrorBox error={error} retry={reload}/>
  const all=data.records
  const rows=all.filter(p=>(!id||id===p.id) && (filter==='all'||(filter==='pending'&&p.joined&&!p.verified)||
    (filter==='verified'&&p.verified)||(filter==='outside'&&outside(p))||(filter==='concern'&&(p.feedback?.money_requested||['missing','help'].includes(p.receipt)||['late','unpaid'].includes(p.followup?.salary)))))
  const back={candidate:'/applications',recruiter:'/recruiter/jobs',admin:'/admin'}[role]
  return <div className="placement-page">
    <Link to={back}>← {role==='candidate'?'My applications':role==='admin'?'Admin panel':'My jobs'}</Link>
    <div className="spread"><h1>{role==='candidate'?'Offers & joining':'Placement tracker'}</h1>
      {id ? <button className="btn secondary" onClick={()=>setParams({})}>Show all</button> :
        <select aria-label="Filter placements" style={{width:'auto'}} value={filter} onChange={e=>setFilter(e.target.value)}>
          <option value="all">All records</option><option value="pending">Needs verification</option>
          <option value="verified">Verified</option><option value="outside">Outside reports</option>
          {role==='admin'&&<option value="concern">Support & salary concerns</option>}
        </select>}
    </div>
    {role==='admin'&&<Metrics data={data}/>}
    {!rows.length && <Empty title="No matching records" icon="📋">Offers and interview follow-ups will appear here.</Empty>}
    {rows.map(p=>{
      async function save(route,body) {
        await api(url(p.id)+'/'+route,{method:'POST',body})
        toast('Placement updated')
        reload()
      }
      return <section className="card" key={p.id}>
        <div className="spread"><h2>{p.title}</h2><span className={'chip '+(p.verified?'ok':'info')}>{p.verified?'✓ Verified placement':labels[p.outcome]}</span></div>
        <p>{p.company} · {p.name} · Application #{p.id}</p>
        {outside(p)&&<span className="chip warn">Candidate reported outside the offer flow</span>}
        {p.sent && <div className="pl-actions"><Download id={p.id} kind="offer">Download offer letter</Download><span>Sent {dateString(p.sent)}</span></div>}
        <p>{p.joined?'Joined '+dateString(p.joined):p.planned?'Expected joining '+dateString(p.planned):''}</p>
        {role!=='candidate' && <p>Letter receipt · {labels[p.receipt]||'Not confirmed'} &nbsp; Employer · {p.employer||'Not confirmed'}</p>}
        {role==='candidate' && <Student {...{p,save,today:data.today}}/>}
        {role==='admin' && <AdminReview {...{p,save}}/>}
        {role==='recruiter' && <>
          <Link to={'/recruiter/jobs/'+p.job_id+'/pipeline'}>Open hiring pipeline →</Link>
          {!p.sent && !p.joined && ['Shortlisted','Interview','Selected','Offer'].includes(p.stage) && <SendOffer id={p.id} name={p.name} reload={reload}/>}
          {p.joined && !p.verified && <div className="pl-actions">
            <Action button="Confirm joining" onSave={()=>save('employer',{status:'joined'})}/>
            <Action button="Dispute joining" onSave={()=>save('employer',{status:'withdrawn'})}/>
          </div>}
          {p.verified && p.employer!=='confirmed' && <Action button="Confirm joining" onSave={()=>save('employer',{status:'joined'})}/>}
        </>}
        {p.invoice && <Download id={p.id} kind="invoice">{p.invoice} · {money(p.fee)} · Download invoice</Download>}
      </section>
    })}
  </div>
}

export function PlacementCheck() {
  const {code}=useParams()
  const {data,error,loading}=useFetch('/placements/verify/'+code)
  if(loading) return <Skeleton/>
  return <section className="card"><h1>Placement verification</h1>
    {error?<p>{error}</p>:<><span className="chip ok">✓ Verified by Awake India Tech</span><h2>{data.name}</h2>
      <p>{data.title} at {data.company}</p><p>Joined {dateString(data.joined)} · Verified {dateString(data.verified)}</p></>}
  </section>
}

export function Impact() {
  const {data}=useFetch('/placements/impact')
  if(!data)return null
  return <section className="pl-impact">
    <h2>Our impact</h2>
    <div className="pl-stats">
      <div><strong>{data.students}</strong>Registered candidates</div>
      <div><strong>{data.companies}</strong>Approved employers</div>
      <div><strong>{data.placements}</strong>Verified placements</div>
      {data.highest && <div><strong>{money(data.highest)}</strong>Highest shared annual package</div>}
    </div>
    {data.stories.map((s,i)=><blockquote key={i}>{s.story}<p><strong>{s.name}</strong> · {s.title} at {s.company}</p></blockquote>)}
  </section>
}
