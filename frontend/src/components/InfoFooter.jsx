import { Link } from 'react-router-dom'

// Big footer shown under the home page and the public info pages (Terms, Privacy, Accessibility, Companies, Salaries).
const COLS = [
  ['Awake India', [
    ['https://awakeindiatech.com/', 'About Awake India Tech'],
    ['/help/articles/training-internships', 'Training and internships'],
    ['/help/articles/scam-warning', 'Security and scam safety'],
    ['/terms', 'Terms'],
    ['/privacy', 'Privacy Centre'],
    ['/accessibility', 'Accessibility at Awake India'],
    ['/countries', 'Countries'],
  ]],
  ['Jobseekers', [
    ['/jobs', 'Browse jobs'],
    ['/resume-builder', 'Build your resume'],
    ['/companies', 'Company reviews'],
    ['/salaries', 'Salaries'],
    ['/help/articles/first-job-guide', 'Career advice'],
  ]],
  ['Employers', [
    ['/employers', 'Post a job'],
    ['/recruiter/candidates', 'Search candidates'],
    ['/help/articles/post-job', 'Guide to hiring on Awake India'],
    ['/help/articles/interview-video', 'Video interview guide'],
    ['/help/guides', 'Help guides'],
    ['/help/articles/remote-jobs', 'Finding remote jobs'],
  ]],
]

const Ic = ({ d }) => <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{d}</svg>

export default function InfoFooter() {
  return (
    <footer className="info-foot">
      <div className="info-foot-main">
        <div className="info-foot-help">
          <h2>We're here to help</h2>
          <p>Visit our Help Center for answers to common questions or contact us directly.</p>
          <div className="info-foot-btns">
            <Link to="/help" className="info-foot-btn">Help Center</Link>
            <Link to="/help/contact" className="info-foot-btn">Contact support</Link>
          </div>
        </div>
        {COLS.map(([title, links]) => (
          <nav key={title} aria-label={title} className="info-foot-col">
            <h3>{title}</h3>
            <ul>
              {links.map(([to, label]) => (
                <li key={label}>
                  {to.startsWith('http')
                    ? <a href={to} target="_blank" rel="noreferrer">{label}</a>
                    : <Link to={to}>{label}</Link>}
                </li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <div className="info-foot-bar">
        <span>&copy; {new Date().getFullYear()} Awake India Jobs &bull; A product of Awake India Tech, Noida</span>
        <div className="info-foot-icons">
          <a href="mailto:info@awakeindiatech.com" aria-label="Email info@awakeindiatech.com" title="info@awakeindiatech.com"><Ic d={<><rect x="3" y="5" width="18" height="14" rx="2" /><path d="m3 7 9 6 9-6" /></>} /></a>
          <a href="tel:+918700541289" aria-label="Call +91 87005 41289" title="+91 87005 41289"><Ic d={<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 1.9.7 2.8a2 2 0 0 1-.5 2.1L8 9.9a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.8.7a2 2 0 0 1 1.7 2z" />} /></a>
          <a href="https://awakeindiatech.com/" target="_blank" rel="noreferrer" aria-label="awakeindiatech.com website" title="awakeindiatech.com"><Ic d={<><circle cx="12" cy="12" r="10" /><path d="M2 12h20M12 2a15 15 0 0 1 0 20M12 2a15 15 0 0 0 0 20" /></>} /></a>
        </div>
      </div>
    </footer>
  )
}
