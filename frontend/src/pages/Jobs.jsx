import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, useFetch } from '../api'
import CITIES from '../data/india_locations.json'
import { Empty, ErrorBox, Pager, Skeleton, SplitJobs } from '../components/ui'
import SearchField from '../components/SearchField'

const SearchIcon = <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" /><path d="m20 20-4.6-4.6" /></svg>
const PinIcon = <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinejoin="round" aria-hidden="true"><path d="M12 22s7-6.2 7-12a7 7 0 0 0-14 0c0 5.8 7 12 7 12z" /><circle cx="12" cy="10" r="2.6" /></svg>

export { SearchField }

/** Used when the server's /jobs/locations is not available. */
export const localCities = (v) => { const q = v.trim().toLowerCase(); const m = CITIES.filter((c) => c.toLowerCase().includes(q)); return m.sort((a, b) => !a.toLowerCase().startsWith(q) - !b.toLowerCase().startsWith(q)).slice(0, 10) }

export default function Jobs() {
  const [sp, setSp] = useSearchParams()
  const g = (k) => sp.get(k) || ''
  const set = (k, v) => { const n = new URLSearchParams(sp); if (v === '' || v == null) n.delete(k); else n.set(k, v); if (k !== 'page') n.delete('page'); setSp(n, { replace: true }) }
  const [q, setQ] = useState(g('q'))
  const [loc, setLoc] = useState(g('location'))
  const keyword = g('q')
  const location = g('location')
  useEffect(() => { setQ(keyword); setLoc(location) }, [keyword, location])
  const [more, setMore] = useState(false)
  const { data, error, loading, reload } = useFetch('/jobs?' + sp.toString() + (sp.get('per_page') ? '' : '&per_page=10'))
  const submit = (e) => { e.preventDefault(); const n = new URLSearchParams(sp); q ? n.set('q', q) : n.delete('q'); loc ? n.set('location', loc) : n.delete('location'); n.delete('page'); setSp(n, { replace: true }) }
  const { data: cats } = useFetch('/jobs/categories')
  const sel = (k, label, opts) => <select aria-label={label} className="pill-select" value={g(k)} onChange={(e) => set(k, e.target.value)}><option value="">{label}</option>{opts.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select>
  return (
    <>
      <form className="searchbar sb-icons" onSubmit={submit} role="search">
        <SearchField icon={SearchIcon} label="Job title, keywords, or company" placeholder="Job title, keywords, or company" value={q} onChange={setQ}
          fetcher={(v) => v.trim().length < 2 ? Promise.resolve([]) : api('/jobs/suggest?q=' + encodeURIComponent(v)).then((r) => [...new Set(r.map((x) => x.value))])} />
        <span className="sb-divider" aria-hidden="true" />
        <SearchField icon={PinIcon} label="City" placeholder='City, state, or "remote"' value={loc} onChange={setLoc}
          fetcher={(v) => api('/jobs/locations?q=' + encodeURIComponent(v.trim())).catch(() => localCities(v))} />
        <button className="btn">Find jobs</button>
      </form>
      <div className="filter-row">
        {sel('category', 'Role type', (cats || []).filter((c) => c.count > 0 || c.name === g('category')).map((c) => [c.name, `${c.name} (${c.count})`]))}
        {sel('work_mode', 'Work mode', [['Remote', 'Remote'], ['Hybrid', 'Hybrid'], ['Onsite', 'On-site']])}
        {sel('min_salary', 'Pay', [['3', '₹3+ LPA'], ['6', '₹6+ LPA'], ['10', '₹10+ LPA'], ['15', '₹15+ LPA'], ['25', '₹25+ LPA']])}
        {sel('posted_within', 'Date posted', [['1', 'Last 24 hours'], ['7', 'Last 7 days'], ['30', 'Last 30 days']])}
        {sel('job_type', 'Job type', [['Full-time', 'Full-time'], ['Permanent', 'Permanent'], ['Part-time', 'Part-time'], ['Contractual / Temporary', 'Contract / Temporary'], ['Fresher', 'Fresher'], ['Internship', 'Internship'], ['Freelance', 'Freelance']])}
        {sel('experience', 'Experience', [['0', 'Fresher'], ['2', '2 yrs'], ['5', '5 yrs'], ['8', '8+ yrs']])}
        <button type="button" className="pill-select" onClick={() => setMore(!more)} aria-expanded={more}>Skills {more ? '▴' : '▾'}</button>
        {sp.toString() && <button type="button" className="btn ghost sm" onClick={() => { setSp({}); setQ(''); setLoc('') }}>Clear all</button>}
        <select aria-label="Sort by" className="pill-select" style={{ marginLeft: 'auto' }} value={g('sort')} onChange={(e) => set('sort', e.target.value)}><option value="">Most recent</option><option value="salary">Highest pay</option></select>
      </div>
      {more && <div className="card" style={{ margin: '10px 0' }}><label htmlFor="sk" style={{ marginTop: 0 }}>Skills (comma separated, all must match)</label><input id="sk" defaultValue={g('skills')} onBlur={(e) => set('skills', e.target.value)} onKeyDown={(e) => e.key === 'Enter' && set('skills', e.target.value)} placeholder="python, sql" /></div>}
      <ErrorBox error={error} retry={reload} />
      <h1 style={{ fontSize: '1.125rem', margin: '14px 0 10px' }} aria-live="polite">{loading ? 'Searching…' : `${data?.total ?? 0} jobs`}</h1>
      {loading ? <Skeleton n={4} /> : data?.items.length ? <SplitJobs jobs={data.items} onChange={reload} /> : data?.related ? (
        <>
          <div className="info-banner" role="status">{data.related.note}</div>
          <SplitJobs jobs={data.related.items} onChange={reload} />
        </>
      ) : !error && <Empty title="No jobs match your search">Try removing a filter or searching for a broader keyword.</Empty>}
      {data && <Pager page={data.page} pages={data.pages} onPage={(p) => set('page', String(p))} />}
    </>
  )
}
