import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { api, useAuth } from '../api'
import './recruiter.css'
import InfoFooter from './InfoFooter'
import ThemeToggle from './ThemeToggle'
import { Avatar, Skeleton } from './ui'
import { findLocale } from '../i18n'

const Chatbot = lazy(() => import('./Chatbot'))

const LINKS = {
  candidate: [['/', 'Home'], ['/jobs', 'Find jobs'], ['/resume-builder', 'Resume builder'], ['/assessments', 'Assessments'], ['/mock-interview', 'Mock interview'], ['/companies', 'Company reviews'], ['/salaries', 'Salary guide']],
  recruiter: [['/recruiter/jobs', 'My jobs'], ['/recruiter/candidates', 'Find talent'], ['/recruiter/interviews', 'Interviews'], ['/recruiter/analytics', 'Analytics'], ['/recruiter/company', 'Company']],
  admin: [['/admin', 'Admin panel'], ['/jobs', 'Jobs'], ['/companies', 'Companies']],
  guest: [['/', 'Home'], ['/jobs', 'Find jobs'], ['/companies', 'Company reviews'], ['/salaries', 'Salary guide']],
}
const MENU = {
  candidate: [['/profile', 'Profile'], ['/resume-builder', 'Resume builder & ATS'], ['/assessments', 'Skill assessments'], ['/mock-interview', 'AI mock interview'], ['/applications', 'My applications'], ['/interviews', 'Interviews'], ['/roadmap', 'Career roadmap'], ['/saved', 'Saved jobs'], ['/alerts', 'Job alerts'], ['/settings', 'Settings & privacy'], ['/help', 'Help']],
  recruiter: [['/recruiter/company', 'Company profile'], ['/settings', 'Settings'], ['/help', 'Help']],
  admin: [['/admin', 'Admin panel'], ['/admin?tab=Support', 'Support queries'], ['/admin?tab=Config', 'Config'], ['/settings', 'Settings']],
}

const I = (d) => <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{d}</svg>
const Bookmark = I(<path d="M6 3h12v18l-6-4-6 4z" />)
const Chat = <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" fillRule="evenodd" d="M5 3h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9.5L5 20.8V17a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM7 7.2h10V9H7zM7 11h7v1.8H7z" /></svg>
const Bell = I(<><path d="M18 8a6 6 0 1 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" /><path d="M13.7 21a2 2 0 0 1-3.4 0" /></>)

const MI = (d) => <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{d}</svg>
const ICONS = {
  '/profile': MI(<><path d="M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8z" /><path d="M14 3v5h5M9 13h6M9 17h6" /></>),
  '/resume-builder': MI(<><path d="M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8z" /><path d="M14 3v5h5" /><path d="m9 15 2 2 4-4" /></>),
  '/assessments': MI(<><circle cx="12" cy="9" r="6" /><path d="m9 9 2 2 4-4M8.5 14 7 22l5-3 5 3-1.5-8" /></>),
  '/mock-interview': MI(<><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></>),
  '/applications': MI(<><rect x="3" y="7" width="18" height="13" rx="2" /><path d="M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2" /></>),
  '/interviews': MI(<><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M16 3v4M8 3v4M3 11h18" /></>),
  '/roadmap': MI(<><path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2z" /><path d="M9 4v14M15 6v14" /></>),
  '/referrals': MI(<><circle cx="9" cy="8" r="3.5" /><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M18 14a6 6 0 0 1 3.5 6" /></>),
  '/saved': MI(<path d="M6 3h12v18l-6-4-6 4z" />),
  '/alerts': MI(<><path d="M18 8a6 6 0 1 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" /><path d="M13.7 21a2 2 0 0 1-3.4 0" /></>),
  '/settings': MI(<><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" /></>),
  '/recruiter/company': MI(<><path d="M3 21h18M5 21V5a1 1 0 0 1 1-1h8a1 1 0 0 1 1 1v16M15 9h3a1 1 0 0 1 1 1v11" /><path d="M8 8h3M8 12h3M8 16h3" /></>),
  '/admin': MI(<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z" />),
}
ICONS['/help'] = MI(<><circle cx="12" cy="12" r="9" /><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6V14M12 17.5v.01" /></>)
ICONS['/admin?tab=Support'] = ICONS['/help']
ICONS['/'] = MI(<path d="M3 11 12 3l9 8M5 10v10h5v-6h4v6h5V10" />)
ICONS['/jobs'] = MI(<><circle cx="11" cy="11" r="7" /><path d="m21 21-4.3-4.3" /></>)
ICONS['/companies'] = ICONS['/recruiter/company']
ICONS['/salaries'] = MI(<><circle cx="12" cy="12" r="9" /><path d="M9 8h6M9 12h6M10 8c4 0 4 5 0 5l4 4" /></>)
const HelpIcon = ICONS['/help']

// Demo: left sidebar with every link. Set to false to go back to the top-only navigation.
const SIDEBAR = true
const Chevron = <svg className="sb-chev" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>
const Arrow = <svg className="sb-arrow" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m15 6-6 6 6 6" /></svg>
const PanelIcon = MI(<><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M9 4v16" /></>)
const SignOutIcon = MI(<><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" /><path d="m16 17 5-5-5-5M21 12H9" /></>)
ICONS['/messages'] = MI(<path d="M21 15a2 2 0 0 1-2 2H8l-5 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />)
ICONS['/notifications'] = ICONS['/alerts']
// Plain string = section heading. [to, label, icon, badgeKey?] = single link.
// { label, icon, items: [[to, label, tag?], ...] } = group that expands to show its items.
const SIDE = {
  candidate: [
    'Main',
    ['/', 'Home', '/'],
    { label: 'Jobs', icon: '/jobs', items: [['/jobs', 'Find jobs'], ['/applications', 'My applications'], ['/saved', 'Saved jobs'], ['/alerts', 'Job alerts']] },
    ['/interviews', 'Interviews', '/interviews'],
    ['/messages', 'Messages', '/messages', 'msg'],
    ['/notifications', 'Notifications', '/notifications', 'notif'],
    'Grow',
    { label: 'Career tools', icon: '/resume-builder', items: [['/resume-builder', 'Resume builder & ATS'], ['/assessments', 'Skill assessments'], ['/mock-interview', 'AI mock interview', 'AI'], ['/roadmap', 'Career roadmap']] },
    { label: 'Research', icon: '/companies', items: [['/companies', 'Company reviews'], ['/salaries', 'Salary guide']] },
    'Account',
    { label: 'Account', icon: '/settings', items: [['/profile', 'Profile'], ['/settings', 'Settings & privacy'], ['/help', 'Help']] },
  ],
  recruiter: [
    'Main',
    ['/recruiter/dashboard','Dashboard','/'],
    ['/recruiter/candidates','Find talent','/jobs'],
    {label:'Hiring',icon:'/applications',items:[
      ['/recruiter/jobs','Jobs'],['/recruiter/applications','Applications'],
      ['/recruiter/shortlists','Shortlists'],['/recruiter/searches','Saved searches'],
      ['/recruiter/interviews','Interviews'],['/placements','Placement tracker']
    ]},
    ['/messages','Messages','/messages','msg'],
    ['/notifications','Notifications','/notifications','notif'],
    ['/recruiter/analytics','Reports','/salaries'],
    'Account',
    {label:'Company',icon:'/recruiter/company',items:[['/recruiter/company','Company profile'],['/recruiter/team','Team']]},
    ['/settings','Settings','/settings'],['/help','Help','/help'],
  ],
  admin: [
    'Manage',
    { label: 'Admin', icon: '/admin', items: [['/admin', 'Admin panel'], ['/admin?tab=Support', 'Support queries'], ['/admin?tab=Config', 'Config']] },
    { label: 'Browse', icon: '/jobs', items: [['/jobs', 'Jobs'], ['/companies', 'Companies']] },
    ['/notifications', 'Notifications', '/notifications', 'notif'],
    'Account',
    ['/settings', 'Settings', '/settings'],
  ],
}
function Sidebar({ user, collapsed, onToggle, onExpand, onSignOut, badges }) {
  const loc = useLocation()
  const entries = SIDE[user.role] || []
  const isOn = (to) => {
    const [p, q] = to.split('?')
    if (q) return loc.pathname === p && loc.search === `?${q}`
    if (to === '/') return loc.pathname === '/'
    return loc.pathname === p || loc.pathname.startsWith(`${p}/`)
  }
  const groups = entries.filter((e) => typeof e === 'object' && !Array.isArray(e))
  const holds = (g) => g.items.some(([to]) => isOn(to))
  const [open, setOpen] = useState(() => Object.fromEntries(groups.map((g) => [g.label, holds(g)])))
  useEffect(() => {
    groups.forEach((g) => { if (holds(g)) setOpen((o) => (o[g.label] ? o : { ...o, [g.label]: true })) })
  }, [loc.pathname, loc.search]) // eslint-disable-line react-hooks/exhaustive-deps
  const clickGroup = (g) => {
    if (collapsed) { onExpand(); setOpen((o) => ({ ...o, [g.label]: true })) } else setOpen((o) => ({ ...o, [g.label]: !o[g.label] }))
  }
  const [q, setQ] = useState('')
  const term = q.trim().toLowerCase()
  const found = term ? entries.flatMap((e) => (typeof e === 'string' ? [] : Array.isArray(e) ? [[e[0], e[1]]] : e.items.map(([to, t]) => [to, t]))).filter(([, t]) => t.toLowerCase().includes(term)) : []
  return (
    <aside className={`sidebar ${collapsed ? 'is-collapsed' : ''}`} aria-label="Sidebar">
      <button type="button" className="sb-toggle" onClick={onToggle} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}>
        <span className="sb-toggle-ic">{PanelIcon}</span><span className="sb-toggle-text">Menu</span>{Arrow}
      </button>
      {!collapsed && (
        <div className="sb-me">
          <Link to={user.role === 'recruiter' ? '/recruiter/company' : '/profile'} className="sb-me-av" aria-label={user.role === 'recruiter' ? 'View company profile' : 'Edit profile photo'}>
            <Avatar name={user.name || user.email} src={user.photo_url} size={72} />
            <span className="sb-me-cam" aria-hidden="true"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z" /><circle cx="12" cy="13" r="4" /></svg></span>
          </Link>
          <strong className="sb-me-name">{user.name || user.email}</strong>
          <div className="sb-me-row"><Link to={user.role === 'recruiter' ? '/recruiter/company' : '/profile'}>View profile</Link><span className="sb-me-pill">{user.role}</span></div>
        </div>
      )}
      {!collapsed && (
        <div className="sb-find">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find a page" aria-label="Find a page" />
        </div>
      )}
      {term ? (
        <nav className="sb-nav">
          {found.length === 0 && <div className="sb-section">No page found</div>}
          {found.map(([to, t]) => <Link key={to} to={to} className={`sb-item ${isOn(to) ? 'active' : ''}`} onClick={() => setQ('')}><span className="sb-label">{t}</span></Link>)}
        </nav>
      ) : (
      <nav className="sb-nav">
        {entries.map((e, i) => {
          if (typeof e === 'string') return <div key={`h${i}`} className="sb-section" role="presentation"><span>{e}</span></div>
          if (Array.isArray(e)) {
            const [to, t, ic, bk] = e
            const n = bk ? badges[bk] : 0
            return (
              <Link key={to} to={to} className={`sb-item ${isOn(to) ? 'active' : ''}`} data-tip={t} aria-current={isOn(to) ? 'page' : undefined}>
                {ICONS[ic]}<span className="sb-label">{t}</span>{n > 0 && <span className="sb-badge">{n > 99 ? '99+' : n}</span>}
              </Link>
            )
          }
          const isOpen = !collapsed && open[e.label]
          const id = `sb-g-${e.label.replace(/\W+/g, '-')}`
          return (
            <div key={e.label} className={`sb-group ${isOpen ? 'open' : ''} ${holds(e) ? 'has-active' : ''}`}>
              <button type="button" className="sb-item sb-head" onClick={() => clickGroup(e)} aria-expanded={isOpen} aria-controls={id} data-tip={e.label}>
                {ICONS[e.icon]}<span className="sb-label">{e.label}</span>{Chevron}
              </button>
              <div className="sb-sub" id={id}>
                <div className="sb-sub-in">
                  {collapsed && <div className="sb-pop-title">{e.label}</div>}
                  {e.items.map(([to, t, tag]) => (
                    <Link key={to} to={to} className={`sb-link ${isOn(to) ? 'active' : ''}`} aria-current={isOn(to) ? 'page' : undefined}>
                      <span>{t}</span>{tag && <span className="sb-tag">{tag}</span>}
                    </Link>
                  ))}
                </div>
              </div>
            </div>
          )
        })}
      </nav>
      )}
      <div className="sb-user">
        <Link to={user.role === 'recruiter' ? '/recruiter/company' : '/profile'} className="sb-user-card" data-tip={user.name || user.email}>
          <Avatar name={user.name || user.email} src={user.photo_url} size={34} />
          <span className="sb-user-text"><strong>{user.name || user.email}</strong><small>{user.role}</small></span>
        </Link>
        <button type="button" className="sb-signout" onClick={onSignOut} aria-label="Sign out" data-tip="Sign out">{SignOutIcon}<span className="sb-so-text">Sign out</span></button>
      </div>
    </aside>
  )
}
const Globe = MI(<><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18" /></>)
function ProfileMenu({ user, onSignOut }) {
  const [open, setOpen] = useState(false)
  const ref = useRef()
  const hide = () => setOpen(false)
  const [code, native] = findLocale()
  useEffect(() => {
    const close = (e) => { if (ref.current && !ref.current.contains(e.target)) hide() }
    const esc = (e) => e.key === 'Escape' && hide()
    document.addEventListener('mousedown', close); document.addEventListener('keydown', esc)
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('keydown', esc) }
  }, [])
  return (
    <div className="menu-wrap" ref={ref}>
      <button className="avatar" onClick={() => (open ? hide() : setOpen(true))} aria-haspopup="menu" aria-expanded={open} aria-label="Account menu"><Avatar name={user.name || user.email} src={user.photo_url} size={38} /></button>
      {open && (
        <div className="menu card" role="menu">
          <div className="menu-head"><strong>{user.name || user.email}</strong>{user.name && <div className="small muted">{user.email}</div>}<span className="chip info">{user.role}</span></div>
          {MENU[user.role].map(([to, t]) => <Link key={to} to={to} role="menuitem" className="menu-item" onClick={hide}>{ICONS[to]}<span>{t}</span></Link>)}
          <Link to="/countries" role="menuitem" className="menu-item" onClick={hide}>
            {Globe}<span>Country and language<span className="menu-sub notranslate" translate="no"><b>{code}</b> {native}</span></span>
          </Link>
          <div className="menu-foot">&copy; {new Date().getFullYear()} Awake India - <Link to="/terms" onClick={hide}>Terms</Link> - <Link to="/accessibility" onClick={hide}>Accessibility at Awake India</Link></div>
          <button role="menuitem" className="menu-out" onClick={() => { hide(); onSignOut() }}>Sign out</button>
        </div>
      )}
    </div>
  )
}

const tools = SIDE.candidate.find(group => group.label === 'Career tools').items
const morePages = [
  ['/jobs','Find jobs'], ['/recommended','Recommended jobs'], ['/saved','Saved jobs'],
  ['/applications','My applications'], ['/alerts','Job alerts'], ['/interviews','Interviews'],
  ['/placements','Placement tracker'], ['/companies','Companies'], ['/salaries','Salary insights'],
  ['/referrals','Referrals'], ['/settings','Settings & privacy'], ['/help','Help & support']
]
const guestPages = [['/employers/sign-in','Recruiter login'], ['/employers','Employers / Post Job'], ['/salaries','Salary guide'], ['/help','Help & support'], ['/help/contact','Contact us'], ['/privacy','Privacy'], ['/terms','Terms']]
const accountPages = [['/login','Sign in'], ['/register','Register'], ['/employers/sign-in','Recruiter login']]
const recruiterPages = [
  ['/recruiter/dashboard','Dashboard'], ['/recruiter/applications','Applications'],
  ['/recruiter/shortlists','Shortlists'], ['/recruiter/searches','Saved searches'], ['/recruiter/team','Team'],
  ['/recruiter/jobs','My jobs'], ['/recruiter/candidates','Find talent'],
  ['/recruiter/interviews','Interviews'], ['/placements','Placement tracker'],
  ['/recruiter/analytics','Analytics'], ['/recruiter/company','Company profile'],
  ['/settings','Settings'], ['/help','Help & support']
]
function PhoneTabs({recruiter, panel, setPanel, msgUnread, logout, guest, chatOpen, setChatOpen}) {
  const links = recruiter ? recruiterPages : guest ? (panel === 'Account' ? accountPages : guestPages) : (panel === 'AI Career' ? tools : morePages)
  const dialog = useRef(null)
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const close = () => setPanel('')
  const active = path => pathname === path || pathname.startsWith(path + '/')
  useEffect(() => {
    if (!panel) return
    const sheet = dialog.current
    sheet.showModal()
    sheet.querySelector('input')?.focus()
    const desktop = matchMedia('(min-width:900px)')
    const resize = () => { if (desktop.matches) setPanel('') }
    desktop.addEventListener('change', resize)
    return () => { desktop.removeEventListener('change', resize); sheet.close() }
  }, [panel, setPanel])
  const tab = (path, label, icon, related = []) =>
    <Link to={path} aria-current={[path,...related].some(active) ? 'page' : undefined}>
      <span>{icon}{path === '/messages' && msgUnread > 0 && <b className="badge-dot">{Math.min(99,msgUnread)}</b>}</span>
      {label}
    </Link>
  return <>
    <nav className={guest ? 'candidate-tabs guest-tabs' : 'candidate-tabs'} aria-label="Mobile navigation">
      {recruiter ? <>
        <Link to="/recruiter/jobs" aria-current={active('/recruiter/jobs') && !active('/recruiter/jobs/new') ? 'page' : undefined}>
          <span>{ICONS['/applications']}</span>My Jobs
        </Link>
        {tab('/recruiter/candidates', 'Talent', ICONS['/referrals'])}
        <Link className="post-job-tab" to="/recruiter/jobs/new" aria-current={active('/recruiter/jobs/new') ? 'page' : undefined}>
          <span>{MI(<path d="M12 4v16M4 12h16"/>)}</span>Post Job
        </Link>
        {tab('/messages', 'Messages', ICONS['/messages'])}
        {tab('/recruiter/company', 'Company', ICONS['/recruiter/company'])}
      </> : <>
      {tab('/', 'Home', ICONS['/'])}
      {tab('/jobs', 'Jobs', ICONS['/applications'], ['/saved','/applications','/alerts','/recommended'])}
      {guest ? <>
        <button type="button" className="ask-tab" aria-expanded={chatOpen} onClick={() => setChatOpen(!chatOpen)}>
          <span>{MI(<><rect x="3" y="6" width="18" height="14" rx="5"/><path d="M12 3v3M8 11v2m8-2v2m-6 3h4"/></>)}</span>Ask AI
        </button>
        {tab('/companies', 'Companies', ICONS['/companies'], ['/salaries'])}
        <button type="button" aria-expanded={panel === 'Account'} aria-haspopup="dialog"
          aria-current={active('/login') || active('/register') ? 'page' : undefined} onClick={() => setPanel('Account')}>
          <span>{MI(<><circle cx="12" cy="8" r="4"/><path d="M4 21a8 7 0 0 1 16 0"/></>)}</span>Account
        </button>
      </> : <>
      <button type="button" onClick={() => setPanel('AI Career')} aria-haspopup="dialog"
        aria-expanded={panel === 'AI Career'} className={tools.some(([path]) => active(path)) ? 'selected' : ''}>
        <span>{MI(<path d="M10 3Q10 12 2 12Q10 12 10 21Q10 12 18 12Q10 12 10 3ZM19 2v6m-3-3h6" />)}</span>AI Career
      </button>
      {tab('/messages', 'Messages', ICONS['/messages'])}
      {tab('/profile', 'Profile', MI(<><circle cx="12" cy="8" r="4"/><path d="M4 21a8 7 0 0 1 16 0"/></>), ['/settings'])}
      </>}
      </>}
    </nav>
    <dialog className="candidate-sheet" ref={dialog} aria-labelledby="phone-heading"
      onCancel={close} onClick={e => { if (e.target === dialog.current) close() }}>
      <div>
        <div className="spread"><h2 id="phone-heading">{panel}</h2>
          <button className="icon-btn" onClick={close} aria-label="Close">{MI(<path d="M6 6l12 12M6 18 18 6"/>)}</button>
        </div>
        {panel === 'Search jobs' ? <form onSubmit={e => {
          e.preventDefault()
          const keyword = e.currentTarget.elements.keyword.value.trim()
          close()
          navigate(keyword ? '/jobs?q=' + encodeURIComponent(keyword) : '/jobs')
        }}>
          <input name="keyword" aria-label="Job title or skill" placeholder="Job title or skill" maxLength={120}/>
          <button className="btn">Search</button>
        </form> : <>
          {links.map(([path,label]) =>
            <Link key={path} to={path} onClick={close}>{ICONS[path] || ICONS['/applications']}{label}</Link>)}
          {panel === 'Menu' && <div className="spread"><ThemeToggle />
            {!guest && <button className="btn secondary" onClick={() => { close(); logout() }}>Sign out</button>}
          </div>}
        </>}
      </div>
    </dialog>
  </>
}

export default function Layout() {
  const { user, signOut } = useAuth()
  const nav = useNavigate()
  async function logout() {
    if (await signOut()) nav('/', {replace:true})
  }
  const loc = useLocation()
  const [panel, setPanel] = useState('')
  const [chatOpen, setChatOpen] = useState(false)
  const recruiter = user?.role === 'recruiter'
  const mobile = !user || (recruiter || user?.role === 'candidate') && !/^\/(assessments\/\d+\/?$|mock-interview\/\d+|interviews\/\d+\/room)/.test(loc.pathname)
  useEffect(() => { setPanel(''); setChatOpen(false) }, [loc.key, user?.role])
  useEffect(() => { if (panel) setChatOpen(false) }, [panel])
  const [sbCollapsed, setSbCollapsed] = useState(() => localStorage.getItem('sb-collapsed') === '1')
  useEffect(() => { localStorage.setItem('sb-collapsed', sbCollapsed ? '1' : '0') }, [sbCollapsed])
  const [unread, setUnread] = useState(0)
  const [msgUnread, setMsgUnread] = useState(0)
  useEffect(() => {
    if (!user) return
    const load = () => api('/notifications').then((r) => { setUnread(r.unread); setMsgUnread(r.messages_unread || 0) }).catch(() => {})
    load()
    const t = setInterval(load, 10000)
    window.addEventListener('notif-refresh', load)
    return () => { clearInterval(t); window.removeEventListener('notif-refresh', load) }
  }, [user, loc.pathname, loc.search])
  const links = LINKS[user ? user.role : 'guest']
  return (
    <>
      <a href="#main" className="skip">Skip to content</a>
      <header className={mobile ? 'nav candidate-header' : 'nav'}>
        <div className="nav-in">
          <Link to="/" className="logo notranslate" translate="no"><img src="/logo.svg" alt="" width="34" height="38" /> Awake India Jobs</Link>
          <nav className={`nav-links ${SIDEBAR ? 'nav-links-hidden' : ''}`} aria-label="Main">{links.map(([to, t]) => <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => (isActive ? 'active' : '')}>{t}</NavLink>)}</nav>
          {mobile && <div className="candidate-tools">
            {recruiter ? <Link className="icon-btn" aria-label="Find talent" to="/recruiter/candidates">{ICONS['/jobs']}</Link>
              : <button className="icon-btn" aria-label="Search jobs" onClick={() => setPanel('Search jobs')}>{ICONS['/jobs']}</button>}
            {user && <Link to="/notifications" className="icon-btn" aria-label={'Notifications, ' + unread + ' unread'}>{Bell}{unread > 0 && <span className="badge-dot">{unread}</span>}</Link>}
            <button className="icon-btn" aria-label="Menu" onClick={() => setPanel('Menu')}>{MI(<path d="M3 6h18M3 12h18M3 18h18"/>)}</button>
          </div>}
          <div className="nav-right">
            {user?.role === 'candidate' && <Link to="/saved" className="icon-btn" aria-label="Saved jobs" title="Saved jobs">{Bookmark}</Link>}
            {user && <NavLink to="/messages" className={({ isActive }) => `icon-btn nav-icon ${isActive ? 'active' : ''}`} aria-label={msgUnread ? `Messages, ${msgUnread} unread` : 'Messages'} title="Messages">{Chat}{msgUnread > 0 && <span className="badge-dot">{msgUnread}</span>}</NavLink>}
            {user && <Link to="/notifications" className="icon-btn" aria-label={`Notifications, ${unread} unread`} title="Notifications">{Bell}{unread > 0 && <span className="badge-dot">{unread}</span>}</Link>}
            <NavLink to="/help" className={({ isActive }) => `icon-btn nav-icon ${isActive ? 'active' : ''}`} aria-label="Help Center" title="Help">{HelpIcon}</NavLink>
            <ThemeToggle />
            {user ? <ProfileMenu user={user} onSignOut={logout} /> : (
              <>
                <Link to="/login" className="btn secondary sm">Sign in</Link>
                <span className="nav-sep" aria-hidden="true" />
                <Link to="/employers/sign-in" className="btn sm">Recruiter login</Link>
                <Link to="/employers" className="nav-employer">Post Job</Link>
              </>
            )}
          </div>
        </div>
        {!user && <div className="guest-logins">
          <Link to="/login">Candidate login</Link>
          <Link to="/employers/sign-in">Recruiter login</Link>
        </div>}
      </header>
      <div className={SIDEBAR && user ? `shell has-sidebar ${sbCollapsed ? 'sb-collapsed' : ''}` : 'shell'}>
        {SIDEBAR && user && <Sidebar user={user} collapsed={sbCollapsed} onToggle={() => setSbCollapsed((c) => !c)} onExpand={() => setSbCollapsed(false)} onSignOut={logout} badges={{ msg: msgUnread, notif: unread }} />}
        <main id="main" className={recruiter && /^\/recruiter\/(candidates|dashboard|applications|searches|shortlists|team)\/?$/.test(loc.pathname) ? 'container rp' : 'container'}><Suspense fallback={<Skeleton />}><Outlet /></Suspense></main>
      </div>
      {['/', '/companies', '/salaries', '/countries', '/terms', '/privacy', '/accessibility'].includes(loc.pathname) ? <InfoFooter /> : <footer className="site-foot">
        <span>&copy; {new Date().getFullYear()} Awake India Jobs</span> - <Link to="/terms">Terms</Link> - <Link to="/privacy">Privacy</Link> - <Link to="/accessibility">Accessibility at Awake India</Link> - <Link to="/help">Help Center</Link>
      </footer>}
      {mobile && <PhoneTabs recruiter={recruiter} guest={!user} chatOpen={chatOpen} setChatOpen={setChatOpen} panel={panel} setPanel={setPanel} msgUnread={msgUnread} logout={logout} />}
      <Suspense fallback={null}><Chatbot open={chatOpen} setOpen={setChatOpen} /></Suspense>
    </>
  )
}
