// "Accessibility and inclusion at Awake India": a long-form page in the style of large job sites' accessibility pages
// (hero photo, sections each paired with a picture, feedback call to action, help block). The pictures other than the
// hero photo are original SVG illustrations drawn here, so there is nothing to license.
import { useEffect } from 'react'
import { Link, NavLink } from 'react-router-dom'
import './accessibility.css'

const UPDATED = '14 December 2026'

/* ---------------------------------------------------------------- illustrations (decorative, hidden from screen readers) */
const Svg = ({ children, label }) => <svg viewBox="0 0 480 340" role="img" aria-label={label} className="ax-ill">{children}</svg>
const bg = (c1, c2) => <><defs><linearGradient id={`g${c1.slice(1)}`} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor={c1} /><stop offset="1" stopColor={c2} /></linearGradient></defs><rect width="480" height="340" rx="28" fill={`url(#g${c1.slice(1)})`} /></>
const Person = ({ x, y, skin = '#c98a5e', shirt = '#0b7f91', hair = '#2b1d16', s = 1 }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <circle cx="0" cy="-58" r="20" fill={skin} /><path d="M-21-62a21 21 0 0 1 42 0c0-14-8-24-21-24s-21 10-21 24z" fill={hair} />
    <path d="M-34 10v-30a26 26 0 0 1 26-26h16a26 26 0 0 1 26 26v30z" fill={shirt} />
  </g>)

const IllInclusion = () => (
  <Svg label="Illustration: three people working together, one using a wheelchair, one with a hearing aid and one with a laptop">
    {bg('#e0f4f7', '#ece8fb')}
    <circle cx="380" cy="80" r="46" fill="#f2a33a" opacity=".85" />
    <rect x="40" y="250" width="400" height="14" rx="7" fill="#0e2a3b" opacity=".12" />
    <Person x={120} y={230} shirt="#6d5bd0" skin="#8d5a3b" />
    <g transform="translate(120 238)"><circle cx="-14" cy="14" r="22" fill="none" stroke="#0e2a3b" strokeWidth="6" /><circle cx="22" cy="26" r="8" fill="#0e2a3b" /><path d="M-30-6h40v20" stroke="#0e2a3b" strokeWidth="6" fill="none" strokeLinecap="round" /></g>
    <Person x={240} y={232} shirt="#0b7f91" skin="#d9a06f" hair="#111" />
    <path d="M223 170q-8 6 0 14" stroke="#f2a33a" strokeWidth="5" fill="none" strokeLinecap="round" />
    <Person x={360} y={232} shirt="#1f9d6b" skin="#b57a4f" hair="#3a2618" />
    <rect x="322" y="214" width="76" height="46" rx="6" fill="#0e2a3b" /><rect x="328" y="220" width="64" height="32" rx="3" fill="#67dbe9" />
    <path d="M170 120q35-30 70-10M290 110q35-25 70 0" stroke="#0e2a3b" strokeWidth="3" fill="none" strokeDasharray="6 7" opacity=".4" />
  </Svg>)

const IllChecklist = () => (
  <Svg label="Illustration: an accessibility checklist with ticked items">
    {bg('#fff4e3', '#e0f4f7')}
    <rect x="120" y="40" width="240" height="270" rx="18" fill="#fff" stroke="#d6e3e6" strokeWidth="3" />
    <rect x="200" y="28" width="80" height="26" rx="13" fill="#0e2a3b" />
    {[0, 1, 2, 3, 4].map((i) => (
      <g key={i} transform={`translate(150 ${88 + i * 44})`}>
        <rect width="28" height="28" rx="8" fill={i < 4 ? '#0b7f91' : '#e2eef0'} />
        {i < 4 && <path d="M7 14l5 5 10-11" stroke="#fff" strokeWidth="3.5" fill="none" strokeLinecap="round" strokeLinejoin="round" />}
        <rect x="42" y="6" width={[140, 110, 150, 120, 96][i]} height="8" rx="4" fill="#0e2a3b" opacity=".75" />
        <rect x="42" y="18" width={[90, 120, 70, 100, 80][i]} height="6" rx="3" fill="#0e2a3b" opacity=".25" />
      </g>))}
    <circle cx="390" cy="250" r="38" fill="#6d5bd0" /><text x="390" y="258" textAnchor="middle" fontFamily="Figtree, sans-serif" fontWeight="700" fontSize="22" fill="#fff">AA</text>
  </Svg>)

const IllDevices = () => (
  <Svg label="Illustration: a laptop and a phone reading the page aloud">
    {bg('#ece8fb', '#e0f4f7')}
    <rect x="70" y="80" width="250" height="160" rx="12" fill="#0e2a3b" /><rect x="82" y="92" width="226" height="136" rx="6" fill="#fff" />
    <rect x="50" y="240" width="290" height="16" rx="8" fill="#0e2a3b" />
    <rect x="100" y="112" width="120" height="12" rx="6" fill="#0b7f91" /><rect x="100" y="134" width="180" height="8" rx="4" fill="#0e2a3b" opacity=".3" />
    <rect x="100" y="150" width="160" height="8" rx="4" fill="#0e2a3b" opacity=".3" /><rect x="96" y="176" width="96" height="30" rx="8" fill="none" stroke="#f2a33a" strokeWidth="4" />
    <rect x="108" y="186" width="72" height="10" rx="5" fill="#0b7f91" />
    <rect x="340" y="110" width="90" height="170" rx="16" fill="#0e2a3b" /><rect x="350" y="126" width="70" height="132" rx="6" fill="#67dbe9" />
    <g stroke="#6d5bd0" strokeWidth="5" fill="none" strokeLinecap="round"><path d="M395 60q14 14 0 28" /><path d="M407 50q24 24 0 48" /><path d="M419 40q34 34 0 68" /></g>
    <circle cx="380" cy="74" r="10" fill="#6d5bd0" />
  </Svg>)

const IllClassroom = () => (
  <Svg label="Illustration: a training session with live captions on the screen">
    {bg('#e3f6ec', '#fff4e3')}
    <rect x="90" y="40" width="300" height="150" rx="12" fill="#0e2a3b" />
    <rect x="110" y="60" width="150" height="10" rx="5" fill="#67dbe9" /><rect x="110" y="80" width="230" height="8" rx="4" fill="#fff" opacity=".5" />
    <rect x="110" y="96" width="200" height="8" rx="4" fill="#fff" opacity=".5" />
    <rect x="110" y="150" width="260" height="26" rx="6" fill="#f2a33a" /><rect x="124" y="160" width="180" height="7" rx="3" fill="#0e2a3b" />
    <text x="364" y="168" textAnchor="end" fontFamily="Figtree, sans-serif" fontWeight="700" fontSize="12" fill="#0e2a3b">CC</text>
    <Person x={150} y={300} shirt="#0b7f91" s={.8} /><Person x={240} y={300} shirt="#6d5bd0" skin="#8d5a3b" s={.8} /><Person x={330} y={300} shirt="#1f9d6b" skin="#d9a06f" s={.8} />
    <g transform="translate(300 240)"><path d="M0 0l10 6 10-6" stroke="#0e2a3b" strokeWidth="3" fill="none" /></g>
  </Svg>)

const IllFeedback = () => (
  <Svg label="Illustration: speech bubbles with a heart and a star, showing feedback">
    {bg('#fde7ef', '#ece8fb')}
    <path d="M90 70h200a24 24 0 0 1 24 24v80a24 24 0 0 1-24 24H160l-40 34v-34H90a24 24 0 0 1-24-24V94a24 24 0 0 1 24-24z" fill="#fff" />
    <rect x="96" y="104" width="160" height="12" rx="6" fill="#0e2a3b" opacity=".75" /><rect x="96" y="128" width="190" height="9" rx="4" fill="#0e2a3b" opacity=".3" />
    <rect x="96" y="146" width="130" height="9" rx="4" fill="#0e2a3b" opacity=".3" />
    <path d="M250 170h140a22 22 0 0 1 22 22v56a22 22 0 0 1-22 22h-24v30l-34-30h-82a22 22 0 0 1-22-22v-56a22 22 0 0 1 22-22z" fill="#0b7f91" />
    <path d="M300 226c-14-10-20-17-20-25a10 10 0 0 1 20-4 10 10 0 0 1 20 4c0 8-6 15-20 25z" fill="#fff" />
    <path d="M360 196l6 13 14 2-10 10 2 14-12-7-12 7 2-14-10-10 14-2z" fill="#f2a33a" />
  </Svg>)

const IllPhone = () => (
  <Svg label="Illustration: a phone showing the job portal in Hindi with a weak signal, still loading quickly">
    {bg('#fff4e3', '#fde7ef')}
    <rect x="170" y="30" width="140" height="280" rx="24" fill="#0e2a3b" /><rect x="182" y="54" width="116" height="232" rx="10" fill="#fff" />
    <text x="240" y="98" textAnchor="middle" fontFamily="Noto Sans, sans-serif" fontWeight="700" fontSize="22" fill="#0b7f91">नमस्ते</text>
    <rect x="196" y="116" width="88" height="8" rx="4" fill="#0e2a3b" opacity=".3" /><rect x="196" y="132" width="70" height="8" rx="4" fill="#0e2a3b" opacity=".3" />
    {[0, 1, 2].map((i) => <rect key={i} x="196" y={156 + i * 38} width="88" height="28" rx="8" fill={['#e0f4f7', '#ece8fb', '#e3f6ec'][i]} />)}
    <g fill="#f2a33a">{[0, 1, 2, 3].map((i) => <rect key={i} x={340 + i * 16} y={110 - i * 14} width="10" height={20 + i * 14} rx="3" opacity={i < 2 ? 1 : .3} />)}</g>
    <path d="M120 200l-30 10 30 10M120 240l-30 10 30 10" stroke="#6d5bd0" strokeWidth="6" fill="none" strokeLinecap="round" strokeLinejoin="round" />
  </Svg>)

/* ---------------------------------------------------------------- page */
function Row({ id, title, children, ill, flip }) {
  return (
    <section id={id} className={`ax-row ${flip ? 'flip' : ''}`} aria-labelledby={id + '-h'}>
      <div className="ax-text"><h2 id={id + '-h'}>{title}</h2>{children}</div>
      {ill && <div className="ax-pic">{ill}</div>}
    </section>)
}

export default function Accessibility() {
  useEffect(() => { document.title = 'Accessibility and inclusion | Awake India Jobs'; window.scrollTo(0, 0) }, [])
  return (
    <div className="ax">
      <nav className="legal-tabs" aria-label="Legal pages">
        <NavLink to="/terms">Terms</NavLink><NavLink to="/privacy">Privacy</NavLink><NavLink to="/accessibility">Accessibility</NavLink>
      </nav>

      <header className="ax-hero">
        <div className="ax-hero-copy">
          <h1>Accessibility and inclusion at Awake India</h1>
          <p>Every student deserves a fair shot at a first job, whatever their ability, language, device or background. We build the Awake India Jobs, and run Awake India Tech's training, internships and placement drives, so that disability is never the reason someone cannot apply, learn or get hired.</p>
          <p>We are not finished. We test, listen to the people who use the site, and fix what gets in their way.</p>
          <p className="ax-updated">Last updated {UPDATED}</p>
        </div>
        <div className="ax-hero-pic"><img src="/img/students.jpg" alt="Two students with school bags walking together and smiling" width="800" height="800" /></div>
      </header>

      <div className="ax-body">
        <section className="ax-lead" aria-labelledby="commit-h">
          <h2 id="commit-h">Our commitment to accessibility</h2>
          <p>We design the portal to be <strong>perceivable, operable, understandable and robust</strong> for everyone, and we aim to meet the Web Content Accessibility Guidelines (WCAG) 2.1 at level AA, in line with India's Rights of Persons with Disabilities Act, 2016.</p>
        </section>

        <Row id="services" title="Accessibility in our job portal" ill={<IllInclusion />}>
          <ul>
            <li><strong>Understandable:</strong> plain words, clear steps, and the same names for actions all the way through. Ask AI and the Help Center understand Hindi and Hinglish.</li>
            <li><strong>Perceivable:</strong> labelled buttons, icons and fields; text and controls with strong contrast; dark mode; pages you can zoom to 200%.</li>
            <li><strong>Operable:</strong> every page works with a keyboard, starts with a "Skip to content" link and shows a clear focus outline. Animations stop if your device asks for less motion.</li>
            <li><strong>Other ways in:</strong> build your profile by speaking instead of typing, read the site in your language from <em>Country and language</em>, and get updates on WhatsApp.</li>
          </ul>
          <h3>Support services</h3>
          <p>Stuck on any page? Ask in the <Link to="/help">Help Center</Link>. If a page does not work for you, our team will help you finish the task another way, such as applying on your behalf with your permission.</p>
        </Row>

        <Row id="belonging" title="Inclusion for every student" ill={<IllPhone />} flip>
          <p>Many of the students we train are the first in their family to look for an office job, study in Hindi, or use only a phone with a slow connection. The portal is built for them too: it works on low-cost phones, keeps pages light, and lets you apply in a few taps.</p>
          <p>Employers can turn on <strong>blind screening</strong>, which hides a candidate's name, photo, email and college until shortlisting, so people are judged on skills first.</p>
          <p className="ax-tagline">Skills first. Every background welcome.</p>
        </Row>

        <Row id="beyond" title="Digital accessibility beyond compliance" ill={<IllChecklist />}>
          <p>Meeting a standard is the starting point. Before we release a feature we:</p>
          <ul>
            <li>use it with only a keyboard, and with a screen reader;</li>
            <li>check colour contrast in light and dark mode;</li>
            <li>give every image, icon and form field a text alternative or label;</li>
            <li>make sure search suggestions, menus, dialogs and chat replies announce what changed;</li>
            <li>check that pages reflow on a 320-pixel-wide phone without sideways scrolling.</li>
          </ul>
        </Row>

        <Row id="assistive" title="Supported assistive technologies" ill={<IllDevices />} flip>
          <p>We test with the most common combinations used in India:</p>
          <ul>
            <li><strong>Windows:</strong> NVDA or JAWS with Chrome or Edge</li>
            <li><strong>Android:</strong> TalkBack with Chrome</li>
            <li><strong>iPhone and Mac:</strong> VoiceOver with Safari</li>
            <li><strong>Voice input:</strong> Chrome or Edge on Windows and Android (for the voice profile)</li>
          </ul>
        </Row>

        <Row id="training" title="Accessible training, workshops and events" ill={<IllClassroom />}>
          <p>Awake India Tech runs courses, free webinars, internships and placement drives. For learners and candidates who need it, we work to provide:</p>
          <ul>
            <li><strong>Online sessions:</strong> captions or a recording, slides shared before the session, and chat for questions instead of speaking.</li>
            <li><strong>Tests and assessments:</strong> extra time, a screen-reader-friendly format, or a reader or scribe.</li>
            <li><strong>In person:</strong> step-free access where the venue allows, seating near the trainer, and breaks when needed.</li>
            <li><strong>With notice:</strong> a sign language interpreter or materials in large print, which we arrange where we can.</li>
          </ul>
        </Row>

        <section className="ax-lead" aria-labelledby="request-h">
          <h2 id="request-h">Asking for support at a training session or event</h2>
          <p>Tell us at least <strong>5 working days</strong> before the date if you can, and include:</p>
          <ul>
            <li>your name, and the course, webinar, interview or event you are joining;</li>
            <li>the support you need, for example captions, extra time, a scribe or a sign language interpreter;</li>
            <li>the best way to reach you (phone, email or WhatsApp);</li>
            <li>anything else that would help you take part fully.</li>
          </ul>
        </section>

        <section className="ax-lead" aria-labelledby="limits-h">
          <h2 id="limits-h">What still needs work</h2>
          <ul>
            <li>Video interviews use Jitsi, a third-party service. Some of its controls are hard to reach by keyboard; ask the employer for a phone interview if you need one.</li>
            <li>Resumes and company logos uploaded by users may not have text alternatives.</li>
            <li>Translated pages are machine translated and may contain mistakes.</li>
          </ul>
        </section>

        <Row id="feedback" title="Help, feedback and continuous improvement" ill={<IllFeedback />} flip>
          <p>Your experience shapes what we fix next. Tell us which page, what you were trying to do, and the device, browser and assistive technology you use. We reply within <strong>2 working days</strong>.</p>
          <Link className="ax-cta" to="/help/contact?topic=technical">Share your experience</Link>
        </Row>
      </div>
    </div>
  )
}
