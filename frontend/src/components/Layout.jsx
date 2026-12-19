import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { api, useAuth } from '../api'
import InfoFooter from './InfoFooter'
import ThemeToggle from './ThemeToggle'
import { Avatar, Skeleton } from './ui'
import { findLocale } from '../i18n'

const Chatbot = lazy(() => import('./Chatbot'))

const LINKS = {
  candidate: [['/', 'Home'], ['/jobs', 'Find jobs'], ['/resume-builder', 'Resume builder'], ['/assessments', 'Assessments'], ['/companies', 'Company reviews'], ['/salaries', 'Salary guide']],
  recruiter: [['/recruiter/jobs', 'My jobs'], ['/recruiter/candidates', 'Find talent'], ['/recruiter/interviews', 'Interviews'], ['/recruiter/analytics', 'Analytics'], ['/recruiter/company', 'Company']],
  admin: [['/admin', 'Admin panel'], ['/jobs', 'Jobs'], ['/companies', 'Companies']],
  guest: [['/', 'Home'], ['/jobs', 'Find jobs'], ['/companies', 'Company reviews'], ['/salaries', 'Salary guide']],
}
const MENU = {
  candidate: [['/profile', 'Profile'], ['/resume-builder', 'Resume builder & ATS'], ['/assessments', 'Skill assessments'], ['/applications', 'My applications'], ['/interviews', 'Interviews'], ['/roadmap', 'Career roadmap'], ['/saved', 'Saved jobs'], ['/alerts', 'Job alerts'], ['/settings', 'Settings & privacy'], ['/help', 'Help']],
  recruiter: [['/recruiter/company', 'Company profile'], ['/settings', 'Settings'], ['/help', 'Help']],
  admin: [['/admin', 'Admin panel'], ['/admin?tab=Support', 'Support queries'], ['/settings', 'Settings']],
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
const HelpIcon = ICONS['/help']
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

export default function Layout() {
  const { user, signOut } = useAuth()
  const nav = useNavigate()
  const loc = useLocation()
  const [unread, setUnread] = useState(0)
  const [msgUnread, setMsgUnread] = useState(0)
  useEffect(() => {
    if (!user) return
    const load = () => api('/notifications').then((r) => { setUnread(r.unread); setMsgUnread(r.messages_unread || 0) }).catch(() => {})
    load()
    const t = setInterval(load, 30000)
    window.addEventListener('notif-refresh', load)
    return () => { clearInterval(t); window.removeEventListener('notif-refresh', load) }
  }, [user, loc.pathname, loc.search])
  const links = LINKS[user ? user.role : 'guest']
  return (
    <>
      <a href="#main" className="skip">Skip to content</a>
      <header className="nav">
        <div className="nav-in">
          <Link to="/" className="logo notranslate" translate="no"><img src="/logo.svg" alt="" width="34" height="38" /> Awake India Jobs</Link>
          <nav className="nav-links" aria-label="Main">{links.map(([to, t]) => <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => (isActive ? 'active' : '')}>{t}</NavLink>)}</nav>
          <div className="nav-right">
            {user?.role === 'candidate' && <Link to="/saved" className="icon-btn" aria-label="Saved jobs" title="Saved jobs">{Bookmark}</Link>}
            {user && <NavLink to="/messages" className={({ isActive }) => `icon-btn nav-icon ${isActive ? 'active' : ''}`} aria-label={msgUnread ? `Messages, ${msgUnread} unread` : 'Messages'} title="Messages">{Chat}{msgUnread > 0 && <span className="badge-dot">{msgUnread}</span>}</NavLink>}
            {user && <Link to="/notifications" className="icon-btn" aria-label={`Notifications, ${unread} unread`} title="Notifications">{Bell}{unread > 0 && <span className="badge-dot">{unread}</span>}</Link>}
            <NavLink to="/help" className={({ isActive }) => `icon-btn nav-icon ${isActive ? 'active' : ''}`} aria-label="Help Center" title="Help">{HelpIcon}</NavLink>
            <ThemeToggle />
            {user ? <ProfileMenu user={user} onSignOut={() => { signOut(); nav('/') }} /> : (
              <>
                <Link to="/login" className="btn secondary sm">Sign in</Link>
                <span className="nav-sep" aria-hidden="true" />
                <Link to="/employers" className="nav-employer">Employers / Post Job</Link>
              </>
            )}
          </div>
        </div>
      </header>
      <main id="main" className="container"><Suspense fallback={<Skeleton />}><Outlet /></Suspense></main>
      {['/', '/companies', '/salaries', '/countries', '/terms', '/privacy', '/accessibility'].includes(loc.pathname) ? <InfoFooter /> : <footer className="site-foot">
        <span>&copy; {new Date().getFullYear()} Awake India Jobs</span> - <Link to="/terms">Terms</Link> - <Link to="/privacy">Privacy</Link> - <Link to="/accessibility">Accessibility at Awake India</Link> - <Link to="/help">Help Center</Link>
      </footer>}
      <Suspense fallback={null}><Chatbot /></Suspense>
    </>
  )
}
