import { useEffect, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../api'
import CITIES from '../data/india_locations.json'
import './talent.css'
import { api, toast, useFetch } from '../api'
import { Avatar, Empty, ErrorBox, Field, Pager, Skeleton, Verified } from '../components/ui'

const blank = { q:'', role:'', category:'', skills:'', location:'', min_exp:'', max_exp:'', min_salary:'', max_salary:'', job_id:'' }
const categories = {tech:'Tech', non_tech:'Non-Tech', other:'Others'}

const paths = {
  search:'M17 17l5 5 M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0',
  Location:'M12 22Q4 13 4 9a8 8 0 1 1 16 0q0 4-8 13 M15 9a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
  Experience:'M2 7h20v14H2z M8 7V3h8v4 M2 12h20M12 11v3',
  Skills:'M2 7l10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5',
  Summary:'M5 2h10l5 5v15H5z M14 2v6h6 M9 12h7 M9 16h5',
  Education:'M1 8l11-5 11 5-11 5z M5 10v7q7 5 14 0v-7 M22 9v6',
  Salary:'M12 2v20 M18 6H9a3 3 0 0 0 0 6h6a3 3 0 0 1 0 6H5',
  chart:'M3 21V11h4v10z M10 21V7h4v14z M17 21V3h4v18z'
}
function Icon({name}) {
  return <svg className="rp-icon" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round" aria-hidden="true"><path d={paths[name] || paths.Skills}/></svg>
}

function Portrait({person:c}) {
  const [failed,setFailed] = useState(null)
  return !c.masked && c.photo_url && failed !== c.photo_url
    ? <img className="av" width="46" height="46" alt="" src={c.photo_url} onError={()=>setFailed(c.photo_url)}/>
    : <Avatar name={c.masked ? '?' : c.name} size={46}/>
}

function Modal({children,close,label}) {
  const ref = useRef(null)
  useEffect(()=>{ref.current.showModal()},[])
  return <dialog className="talent-modal" ref={ref} aria-label={label} onCancel={close}>{children}</dialog>
}

function CandidateDetail({person:c, close, message}) {
  async function resume() {
    const tab = window.open('', '_blank')
    try {
      const path = c.shared_resume ? '/recruiter/candidates/' + c.id + '/resume' : '/recruiter/applications/' + c.resume_application + '/resume'
      const file = await api(path, {blob:true})
      const url = URL.createObjectURL(file)
      if (tab) { tab.opener = null; tab.location.replace(url) }
      else { const a = document.createElement('a'); a.href = url; a.download = 'Resume'; a.click() }
      setTimeout(() => URL.revokeObjectURL(url), 60000)
    } catch (err) { tab?.close(); toast(err.message) }
  }
  const [expanded,expand] = useState(false)
  const canRead = !c.masked && (c.shared_resume || c.resume_application)
  const profile = <>
    <div className="talent-head">
      <Portrait person={c}/>
      <div><strong>{c.name}</strong><div>{c.headline}</div>
        <div className="muted">{c.location || 'Location not set'} &middot; {c.experience_years} years</div>
      </div>
      {c.open_to_messages && <span className="talent-status">&bull; Available</span>}
      <button className="talent-close" aria-label="Close profile" onClick={()=>expanded ? expand(false) : close()}>&times;</button>
    </div>
    <div className="talent-actions">
      <button className="btn" disabled={!canRead} title={canRead ? (c.shared_resume || 'Open resume') : 'No resume shared with your company'} onClick={resume}>&#9635; Open resume</button>
      {!expanded && <button className="btn secondary" onClick={()=>expand(true)}>&#8599; View full profile</button>}
      <details>
        <summary className="btn secondary" aria-label="More actions">&bull;&bull;&bull;</summary>
        <div>
          <button className="btn secondary sm" disabled={!c.open_to_messages} onClick={()=>{expand(false);message()}}>Message</button>
          <a href="/recruiter/interviews">Interviews</a>
          <a href="/messages">Open inbox</a>
        </div>
      </details>
    </div>
    {c.shared_resume && <p className="muted">Shared resume &middot; {c.shared_resume}</p>}
    {!canRead && !c.masked && <p className="muted">No resume shared with your company.</p>}
    <div className="talent-contact">
      {c.masked ? 'Blind screening is on' : <>
        <div>&#9993; {c.email ? <a href={'mailto:'+c.email}>{c.email}</a> : 'Email not shared'}</div>
        <div>&#9742; {c.phone ? <a href={'tel:'+c.phone.replace(/[^0-9+]/g,'')}>{c.phone}</a> : 'Phone not shared'}</div>
      </>}
      <div>Expected salary: &#8377; {c.expected_ctc ?? <>&mdash;</>} LPA</div>
    </div>
    {c.summary && <section><h3><Icon name="Summary"/>Summary</h3><p>{c.summary}</p></section>}
    <section><h3><Icon name="Skills"/>Skills</h3>{c.skills.map(k=><span key={k} className="chip">{k}</span>)}</section>
    {[['Experience',c.experience],['Education',c.education],['Projects',c.projects]].map(([label,rows]) =>
      rows?.length > 0 && <section key={label} className={label}><h3><Icon name={label}/>{label}</h3>{rows.map((x,i)=>
        <article key={i}><strong>{x.title || x.degree || x.name}</strong>
          <div className="small muted">{[x.company || x.institution, x.years || x.year].filter(Boolean).join(' - ')}</div>
          {x.description && <p>{x.description}</p>}</article>)}</section>)}
  </>
  return <aside className="card talent-detail" aria-label="Candidate details">
    {profile}
    {expanded && <Modal label="Full profile" close={()=>expand(false)}>{profile}</Modal>}
  </aside>
}

function KeywordSearch({value,change,apply}) {
  const [active,focus] = useState(false)
  const [items,setItems] = useState([])
  useEffect(()=>{
    setItems([])
    if (!active || value.trim().length < 2) return
    let cancelled = false
    const timer = setTimeout(async()=>{
      try {
        const result = await api('/recruiter/candidates?q='+encodeURIComponent(value.trim())+'&page=1')
        if (!cancelled) setItems([...new Set([value.trim(), ...result.items.map(c=>c.headline).filter(Boolean)])].slice(0,6))
      } catch { /* The main search reports request errors. */ }
    },300)
    return ()=>{ cancelled=true; clearTimeout(timer) }
  },[active,value])
  return <div className="talent-keywords" onBlur={e=>{if (!e.currentTarget.contains(e.relatedTarget)) focus(false)}}
    onKeyDown={e=>{if(e.key==='Escape'||e.key==='Enter') focus(false)}}>
    <Field label="Keywords"><input value={value} aria-label="Keywords" autoComplete="off"
      onFocus={()=>focus(true)} onChange={e=>{focus(true);change(e)}} type="search" placeholder="Search title, skill or name"/></Field>
    {active && items.length>0 && <div className="talent-suggestions">{items.map(term=>
      <button type="button" key={term} onClick={()=>{focus(false);apply(term)}}>
        <Icon name="search"/>{term}
      </button>)}</div>}
  </div>
}

function Overview({view,jobs,library,save,busy}) {
  const {user}=useAuth()
  const company=useFetch('/recruiter/company')
  const rows=jobs.data || []
  const titles={team:'Team',dashboard:'Dashboard',applications:'Applications',searches:'Saved searches'}
  return <div className="rp-overview"><h1>{titles[view]}</h1>
    <ErrorBox error={jobs.error || company.error}/>
    {view==='team' ? <section className="card"><h2>{company.data?.name}</h2>
      <div className="rp-line"><Avatar name={user.name}/><strong>{user.name}</strong>Company owner &middot; {user.email}</div>
      <Link to="/recruiter/company">Manage company profile</Link></section>
    : view==='searches' ? <>
      {!library.searches.length && <p>Use Save search in Find talent to keep your filters here.</p>}
      {library.searches.map((filters,i)=><section className="card rp-line" key={i}>
        <Link to="/recruiter/candidates" state={{filters}}>{Object.entries(filters).filter(([,v])=>v).map(([k,v])=>k.replaceAll('_',' ')+' = '+v).join(' / ')}</Link>
        <button className="btn secondary" disabled={busy} onClick={()=>save({searches:library.searches.filter((_,j)=>i!==j)})}>Remove</button>
      </section>)}<Link to="/recruiter/candidates">Find talent</Link>
    </> : <>
      {view==='dashboard' && <div className="rp-metrics">
        {[['jobs','Jobs',rows.length],['applications','Applications',rows.reduce((n,j)=>n+j.applications,0)],['shortlists','Shortlists',library.shortlist.length],['searches','Saved searches',library.searches.length]].map(([path,label,n])=>
          <Link className="card" key={path} to={'/recruiter/'+path}>{label}<h2>{n}</h2></Link>)}
      </div>}
      <h2>Applications by job</h2>
      {rows.map(j=><Link className="card rp-line" key={j.id} to={'/recruiter/jobs/'+j.id+'/pipeline'}><b>{j.title}</b>{j.applications} applications &rarr;</Link>)}
      {!rows.length && !jobs.loading && <p>Post a job to start receiving applications.</p>}
      <Link className="btn" to="/recruiter/jobs/new">Post a job</Link>
    </>}
  </div>
}

export default function Candidates({view='candidates'}) {
  const jobs=useFetch('/recruiter/jobs')
  const stored=useFetch('/recruiter/talent-library')
  const [updated,setUpdated]=useState(null)
  const [busy,setBusy]=useState(false)
  const library=updated || stored.data
  async function save(change) {
    setBusy(true)
    try {
      setUpdated(await api('/recruiter/talent-library',{method:'PUT',body:{...library,...change}}))
      if(change.searches) toast('Saved searches updated')
    } catch(e){toast(e.message)} finally {setBusy(false)}
  }
  if(stored.error) return <ErrorBox error={stored.error} retry={stored.reload}/>
  if(!library) return <Skeleton/>
  const props={view,jobs,library,save,busy}
  return ['candidates','shortlists'].includes(view) ? <Search {...props}/> : <Overview {...props}/>
}

function Search({view,jobs,library,save,busy}) {
  const loc=useLocation()
  const [f,setF]=useState({...blank,...loc.state?.filters})
  const [applied,setApplied]=useState(f)
  const [sort,setSort]=useState('match')
  const [page,setPage]=useState(1)
  const [msg,setMsg]=useState(null)
  const [selected,select]=useState(undefined)
  const short=view==='shortlists'
  const qs=new URLSearchParams(Object.entries(applied).filter(([,v])=>v!==''))
  const {data,error,loading,reload}=useFetch('/recruiter/candidates?'+qs+'&page='+page+'&sort='+sort+'&shortlisted='+short,[short ? library.shortlist.length : 0])
  const set=k=>e=>setF({...f,[k]:e.target.value})
  const current=selected===undefined ? (window.innerWidth>=1190 && data?.items[0]) : data?.items.find(c=>c.id===selected)
  function run(next) {
    setF(next);setApplied(next);setPage(1);select(undefined)
  }
  function choose(id) {
    select(id)
    if(window.innerWidth<1190) requestAnimationFrame(()=>document.querySelector('.talent-detail')?.scrollIntoView({block:'start'}))
  }
  const message=c=>setMsg({id:c.id,name:c.name,text:''})
  async function send() {
    try { await api('/messages', { method: 'POST', body: { recipient_id: msg.id, body: msg.text } }); toast('Message sent'); setMsg(null) } catch (e) { toast(e.message) }
  }

  const range=(name,key,hints)=><div><label><Icon name={key==='exp'?'chart':'Salary'}/>{name}</label><div className="talent-range">
    {['min','max'].map((k,i)=><input key={k} type="number" min="0" step="any" aria-label={k+' '+name}
      placeholder={hints[i]} value={f[k+'_'+key]} onChange={set(k+'_'+key)}/>)}</div></div>
  const hasMatch=applied.job_id || applied.skills || applied.q
  return (<div className={'talent-page'+(current?' has-detail':'')}>
    <div className="talent-title"><h1>{short?'Shortlists':'Find talent'}</h1>
      <p>{short?'Candidates you saved for later.':'Search and discover top candidates from the Awake India Jobs talent pool.'}</p></div>
    <form className="talent-filters" onSubmit={e=>{e.preventDefault();run(f)}}>
      <KeywordSearch value={f.q} change={set('q')} apply={q=>run({...f,q})}/>
      <Field label={<><Icon name="Skills"/>Skills</>}><input list="rp-skills" placeholder="Select skills" value={f.skills} onChange={set('skills')}/></Field>
      <datalist id="rp-skills">{[...new Set(data?.items.flatMap(c=>c.skills))].sort().map(k=><option key={k} value={k}/>)}</datalist>
      <Field label={<><Icon name="Experience"/>Category</>}><select value={f.category} onChange={set('category')}><option value="">Select category</option>
        {Object.entries(categories).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></Field>
      <Field label={<><Icon name="Location"/>Location</>}><input list="rp-cities" value={f.location} onChange={set('location')} placeholder="Select location"/></Field>
      <datalist id="rp-cities">{[...new Set([...(data?.locations || []),...CITIES])].map(city=><option key={city} value={city}/>)}</datalist>
      {range('Experience','exp',['Min (e.g. 1 yr)','Max (e.g. 10 yrs)'])}
      {range('Salary (Annual)','salary',['Min (5 LPA)','Max (30 LPA)'])}
      <details><summary>More filters</summary><Field label="Role"><input value={f.role} onChange={set('role')} placeholder="Job titles separated by commas"/></Field></details>
      <Field label="Rank against job"><select value={f.job_id} onChange={set('job_id')}><option value="">Choose job</option>
        {jobs.data?.map(j=><option key={j.id} value={j.id}>{j.title}</option>)}</select></Field>
      <div className="rp-line"><button className="btn"><Icon name="search"/>Search candidates</button><button className="btn secondary" type="button" onClick={()=>run(blank)}>Clear all</button></div>
      <button className="rp-link" disabled={busy || !Object.values(f).some(Boolean)} type="button" onClick={()=>{
        if(library.searches.some(x=>JSON.stringify(x)===JSON.stringify(f))) return toast('Search already saved')
        save({searches:[f,...library.searches]})
      }}>Save search</button>
    </form>
    <div className="talent-results">
      <div className="rp-list-head"><h2>{short?'Shortlisted candidates':'Recommended candidates'}</h2>
        <span>{data?.total ? (page-1)*20+1+'-'+Math.min(page*20,data.total)+' of '+data.total : 0} candidates</span>
        <select aria-label="Sort candidates" value={sort} onChange={e=>{setSort(e.target.value);setPage(1);select(undefined)}}>
          <option value="match">Best match</option><option value="experience">Experience</option><option value="name">Name</option><option value="recent">Newest</option></select></div>
      <ErrorBox error={error} retry={reload}/>
      {loading ? <Skeleton n={4}/> : !data?.items.length ? <Empty title="No candidates found">{short?'Select a checkbox in Find talent to shortlist a candidate.':'Try fewer filters.'}</Empty> :
        data.items.map(c=><article key={c.id} className="talent-result" data-selected={current?.id===c.id}
          onClick={e=>{if(!e.target.closest('button,input')) choose(c.id)}}>
          <input type="checkbox" aria-label={'Shortlist '+c.name} checked={library.shortlist.includes(c.id)} disabled={busy}
            onChange={e=>save({shortlist:e.target.checked?[...library.shortlist,c.id]:library.shortlist.filter(id=>id!==c.id)})}/>
          <Portrait person={c}/>
          <div className="rp-bio"><strong>{c.name} {c.verified && <Verified skills={c.verified_skills} score={c.github_score}/>}</strong>
            <div>{c.headline}</div><small>{c.location && <><Icon name="Location"/>{c.location} &nbsp; </>}<Icon name="Experience"/>{c.experience_years} years</small></div>
          <div className="rp-badges">{c.open_to_messages && <span className="talent-status">&#9679; Available</span>}
            {hasMatch && <b title={c.reason}>{Math.round(c.score)}% match</b>}</div>
          <div className="rp-skillrow">{c.skills.slice(0,5).map(k=><span key={k} className="chip">{k}</span>)}</div>
          <button className="rp-link" onClick={()=>choose(c.id)}>View full profile &rarr;</button>
        </article>)}
      {data && <Pager page={page} pages={data.pages} onPage={n=>{select(undefined);setPage(n)}}/>}
    </div>
    {current && <CandidateDetail key={current.id} person={current} close={()=>select(null)} message={()=>message(current)}/>}
      {msg && (
        <Modal label="Send message" close={()=>setMsg(null)}>
          <h3>Message {msg.name}</h3><textarea autoFocus value={msg.text} onChange={(e) => setMsg({ ...msg, text: e.target.value })} maxLength={3000} />
          <div className="row nogrow" style={{ marginTop: 10 }}><button className="btn" onClick={send} disabled={!msg.text.trim()}>Send</button><button className="btn secondary" onClick={() => setMsg(null)}>Cancel</button></div>
        </Modal>)}
    </div>
  )
}
