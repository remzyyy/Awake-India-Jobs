// Terms of Service, Privacy Policy and Accessibility pages, linked from the footer and the profile menu.
// Written for this website's real features. Have a lawyer review the Terms and Privacy Policy before launch.
import { useEffect } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { RichText } from '../components/RichText'

const UPDATED = '14 December 2026'
const OWNER = 'Awake India Tech'
const SITE = 'Awake India Jobs'

const S = (id, title, body) => ({ id, title, body })

const TERMS = [
  S('agreement', 'About these terms',
    `These Terms of Service ("Terms") are an agreement between you and **${OWNER}** ("we", "us"), which runs **${SITE}** (the "Service"): this website, its mobile web app, the WhatsApp service and the APIs behind them.\n\n`
    + 'By creating an account or using the Service you accept these Terms and our **Privacy Policy**. If you do not accept them, do not use the Service. If you use the Service for a company, you confirm you may accept these Terms for it.'),
  S('eligibility', 'Who can use the Service',
    '- You must be at least **16 years old**. If you are under 18, use the Service with a parent or guardian\'s consent.\n'
    + '- You may hold one account for yourself. Employer accounts must belong to a real business or organisation you work for.\n'
    + '- You must give true, current information and keep it up to date.\n'
    + '- We may refuse or end accounts used to break these Terms or the law.'),
  S('accounts', 'Your account and security',
    '- Keep your password, sign-in codes (OTP) and passkeys private. **We never ask for your password or OTP** by call, SMS, email or WhatsApp.\n'
    + '- You are responsible for activity on your account. Tell us at once through **Help → Contact support** if you think someone else used it.\n'
    + '- We may ask you to verify your email, phone number or company before you use some features.'),
  S('job-seekers', 'For job seekers and students',
    '- **Free to use.** Searching, applying, the profile, resume upload, the free resume templates and the ATS check cost nothing.\n'
    + '- **Profile and applications.** To apply you need a profile of at least 40% and three skills. You can apply to a limited number of jobs in any 24 hours (shown on the site). When you apply, the employer sees your profile, the resume you choose and your note.\n'
    + '- **Visibility.** In **Settings & privacy** you decide whether employers can find your profile, see your photo, message you, and which companies to hide from.\n'
    + '- **No guarantee.** We do not promise interviews, offers or a job. Employers make their own hiring decisions.\n'
    + '- **Honesty.** Do not invent degrees, experience or skills. Skills shown as "verified" must come from your own work.'),
  S('employers', 'For employers and recruiters',
    '- Post only **real, open jobs** that you are hiring for, with a true salary range (a salary range is required to publish).\n'
    + '- **Never ask candidates for money**, deposits, "registration fees", training fees or bank details as a condition of a job, interview or offer letter.\n'
    + '- Use candidate data only to hire for the job they applied to. Do not sell it, share it, or contact candidates for unrelated marketing.\n'
    + '- Follow Indian employment, equal opportunity and anti-discrimination laws. Do not reject or rank people by religion, caste, gender, disability, marital status or similar.\n'
    + '- Reply to applicants. Each company shows its average reply time; companies that rarely reply are marked **Slow to reply** and rank lower.\n'
    + '- When you reject an application you choose a reason, which the candidate sees with an improvement tip.\n'
    + '- Claiming an existing company page needs a company email matching its website. We may block companies or remove jobs that break these rules.'),
  S('content', 'Your content',
    'You keep ownership of what you upload: resumes, photos, job posts, reviews, salary reports and messages ("Your content"). You give us a non-exclusive, royalty-free licence to store, copy, show and process it **only to run and improve the Service** (for example, to show your profile to an employer you applied to, or to calculate match scores).\n\n'
    + 'Company reviews and salary reports must be honest and based on your own experience. Salary reports are shown only as anonymous ranges. Do not post anything false, hateful, obscene, threatening, or that reveals someone else\'s private information.'),
  S('ai', 'AI features',
    `${SITE} uses AI to read resumes, suggest profile details, calculate match scores, write job description drafts, rank applicants, answer questions in **Ask AI** and the Help Center, and flag possible scam jobs.\n\n`
    + '- AI results can be wrong. **Check every suggestion** before you save it, apply or make a hiring decision.\n'
    + '- Match scores and rankings help you decide; they are not a decision. Employers must review candidates themselves.\n'
    + '- Some AI features may send the text you give them to an AI provider to process it. See the Privacy Policy.'),
  S('payments', 'Payments, premium features and refunds',
    '- Some features are paid, such as **premium resume templates** (a one-time payment) and **sponsored job placement** for employers. The price is shown before you pay.\n'
    + '- Payments are handled by **Razorpay**. We never see or store your card number, UPI PIN or net banking password.\n'
    + '- A sponsored job is labelled "Sponsored". Companies marked Slow to reply cannot buy top placement.\n'
    + '- If money was taken but the feature did not unlock, contact us with the payment date, amount and Razorpay payment ID. We will unlock it or refund you. Approved refunds return to the original payment method, usually within **5 to 7 working days**.\n'
    + '- Except where the law requires otherwise, payments for features you have already used are not refundable.'),
  S('communications', 'Emails, WhatsApp and notifications',
    'We send messages you need to use the Service: sign-in codes, application updates, interview invitations and reminders, replies to your support queries, and messages from employers. If you turn on **WhatsApp updates** we also send these on WhatsApp; reply **STOP** to turn them off. Job alerts and marketing messages are sent only if you ask for them, and you can turn them off at any time.'),
  S('interviews', 'Video interviews',
    'Interviews held on the website use a video room run with **Jitsi**. Only the candidate and the recruiter of that interview can enter, and the room opens shortly before the planned time. Do not record an interview without the other person\'s consent.'),
  S('prohibited', 'What you must not do',
    '- Post fake jobs, pyramid or "work from home" schemes that require payment, or jobs for illegal work.\n'
    + '- Pretend to be another person or company, or misstate your connection to one.\n'
    + '- Scrape, copy or bulk-download profiles, jobs or company data, or use bots to apply or message.\n'
    + '- Send spam, harass users, or contact users outside the Service for purposes they did not agree to.\n'
    + '- Upload viruses or harmful files, try to break into accounts or systems, or get around limits and security checks.\n'
    + '- Use the Service to break any law, including the Information Technology Act, 2000 and the Digital Personal Data Protection Act, 2023.'),
  S('moderation', 'Reporting, moderation and ending accounts',
    'Report jobs, reviews or users from the page, or through **Help → Contact support**. Our team and automatic checks may hide or remove content, limit features, or suspend or close accounts that break these Terms. Where possible we tell you why. You can close your account at any time from **Settings & privacy → Delete my data**.'),
  S('ip', 'Our rights',
    `The Service, its design, software, logo and the name ${SITE} belong to ${OWNER} or its licensors. You may use the Service only as these Terms allow. Do not copy, change or sell any part of it without our written permission.`),
  S('third-party', 'Other services and links',
    'The Service links to and works with other services, such as employer websites, Razorpay, WhatsApp, Google Calendar, GitHub and Jitsi. Their own terms and privacy policies apply, and we are not responsible for them.'),
  S('disclaimer', 'Disclaimers',
    `We work to keep the Service accurate and available, but it is provided **"as is"**. We do not check every job, employer or candidate and do not promise that a job, employer, review or profile is genuine, accurate or suitable. Do your own checks before you share documents, travel for an interview or accept an offer. **${OWNER} is not the employer** for jobs posted by other companies.`),
  S('liability', 'Limitation of liability',
    `As far as the law allows, ${OWNER} is not liable for indirect or consequential loss, loss of income or opportunity, or loss caused by employers, candidates or other users. Our total liability to you for any claim is limited to the amount you paid us in the 12 months before the claim, or ₹1,000, whichever is higher. Nothing in these Terms limits liability that cannot be limited under Indian law.`),
  S('indemnity', 'Your responsibility to us',
    'If you break these Terms or the law, or your content harms someone, you agree to cover the reasonable costs and losses this causes us, including legal fees.'),
  S('changes', 'Changes to the Service and these Terms',
    'We may change or stop features. If we change these Terms in a way that matters, we will show a notice on the site or email you before the change takes effect. If you keep using the Service after that, the new Terms apply.'),
  S('law', 'Governing law and disputes',
    'These Terms are governed by the laws of India. Please contact us first so we can try to solve the problem. If we cannot, the courts of India have jurisdiction.'),
  S('grievance', 'Grievance Officer and contact',
    `Under the Information Technology Act, 2000 and its rules, you can send complaints about content or the Service to our **Grievance Officer** at ${OWNER}. Write to us through **Help → Contact support** and choose *Privacy & safety*. We acknowledge complaints within **24 hours** and aim to resolve them within **15 days**.`),
]

const PRIVACY = [
  S('scope', 'About this policy',
    `This Privacy Policy explains what personal data **${OWNER}** collects through **${SITE}**, why, who we share it with, and the choices and rights you have. It follows the Digital Personal Data Protection Act, 2023 and the Information Technology Act, 2000.`),
  S('collect', 'What we collect',
    '- **Account details:** name, email, phone number, password (stored only as a secure hash), passkeys, role (job seeker, employer, admin).\n'
    + '- **Profile and resume:** headline, city, education, experience, skills, expected pay, photo, resumes you upload or build, and voice-profile text if you use it.\n'
    + '- **Activity:** jobs you view, save, hide or apply to, applications and their status, interviews, messages, job alerts, referral requests, support queries.\n'
    + '- **Employer data:** company details, job posts, candidate notes and pipeline stages.\n'
    + '- **Contributions:** company reviews and salary reports (shown only anonymously).\n'
    + '- **Payments:** order and payment IDs and amounts from Razorpay. We do not receive card numbers or UPI PINs.\n'
    + '- **Optional connections:** GitHub username and public repositories if you verify skills; WhatsApp number if you turn on WhatsApp.\n'
    + '- **Technical data:** IP address, browser and device type, and error logs, used for security and to fix problems.'),
  S('use', 'How we use it',
    '- To run your account and show your profile to employers you apply to (or, if you allow it, employers searching for talent).\n'
    + '- To calculate match scores, recommend jobs, parse resumes and give resume tips.\n'
    + '- To send sign-in codes, application updates, interview reminders, alerts you asked for and replies to support queries.\n'
    + '- To process payments and give refunds.\n'
    + '- To keep the Service safe: stop scams, spam and fake jobs, and investigate misuse.\n'
    + '- To improve the Service using combined, de-identified statistics.\n\n'
    + 'We use your data on the basis of your consent and for the legitimate uses the law allows, such as meeting legal duties.'),
  S('share', 'Who we share it with',
    '- **Employers:** when you apply, or when your profile is visible to search. With **blind screening** on, the employer sees your name, photo, email and college only after shortlisting you.\n'
    + '- **Service providers** who work for us: hosting, email delivery, WhatsApp (Meta), Razorpay, AI processing (for resume reading and AI answers), Jitsi video. They may use your data only to provide their service to us.\n'
    + '- **Authorities**, when the law requires it or to protect users from harm or fraud.\n\n'
    + '**We do not sell your personal data.**'),
  S('ai-data', 'AI processing',
    'When you use AI features, the text needed for that task (for example your resume text or your question) may be sent to an AI provider to process. We send only what the feature needs and do not allow providers to use it to train their models where we can control this. AI results are suggestions you can review and change.'),
  S('storage', 'Cookies and local storage',
    'We do not use advertising cookies. The site stores a few items in your browser to work: your sign-in token, your light or dark theme, your language and country choice, and your Ask AI chat for the current visit.'),
  S('retention', 'How long we keep data',
    '- Account and profile data: while your account is open.\n'
    + '- When you delete your account we delete your profile, resumes, photo and applications. Some records (payments, security logs, and records the law requires) are kept as long as the law requires, then deleted.\n'
    + '- Anonymous salary reports and reviews may stay after you leave, without your name.'),
  S('rights', 'Your rights and choices',
    '- **See and correct** your data in Profile and Settings.\n'
    + '- **Download** a copy with **Settings & privacy → Export my data**.\n'
    + '- **Delete** your account and data with **Settings & privacy → Delete my data**.\n'
    + '- **Control visibility**, photo, who can message you and which companies to hide from.\n'
    + '- **Withdraw consent** for WhatsApp or alerts at any time.\n'
    + '- **Complain** to our Grievance Officer (below), and to the Data Protection Board of India.'),
  S('security', 'Security',
    'Passwords are hashed, sign-in can use OTP codes or passkeys, every action checks your permissions, uploads are checked for type and size, and admin actions are logged. No system is completely secure, so use a strong password and never share your OTP.'),
  S('children', 'Children',
    'The Service is for people aged 16 and over. If you are under 18, a parent or guardian should consent to your use. If we learn we hold data of a child without such consent, we delete it.'),
  S('changes-p', 'Changes to this policy',
    'If we change this policy in a way that matters, we will show a notice on the site or email you before it takes effect.'),
  S('contact-p', 'Grievance Officer and contact',
    `For privacy questions or to use your rights, write to our Grievance Officer at ${OWNER} through **Help → Contact support** (choose *Privacy & safety*). We reply within **15 days**.`),
]

const ACCESS = [
  S('commitment', 'Our commitment',
    `${OWNER} wants every student and job seeker to be able to use ${SITE}, including people who use screen readers, keyboards, voice input, magnification or translated pages. We aim to meet the **Web Content Accessibility Guidelines (WCAG) 2.1, level AA**, and to follow India's Rights of Persons with Disabilities Act, 2016.`),
  S('features', 'What we have built in',
    '- **Keyboard use:** every page works with the keyboard, has a "Skip to content" link, and shows a clear focus outline.\n'
    + '- **Screen readers:** buttons, icons and form fields have labels; search suggestions, menus and dialogs announce their state; live updates (chat replies, results) are read out.\n'
    + '- **Readable design:** text and buttons meet contrast guidelines, text can be zoomed to 200%, and pages reflow on small phones.\n'
    + '- **Dark mode** from the moon button in the top bar.\n'
    + '- **Less motion:** if your device asks for reduced motion, animations stop.\n'
    + '- **Languages:** use **Country and language** in the profile menu to read the site in your language. Ask AI and the Help Center understand Hindi and Hinglish.\n'
    + '- **Voice profile:** build your profile by speaking in Hindi or English instead of typing (Chrome or Edge).\n'
    + '- **Accessible resumes:** the Minimal template downloads as an ATS-safe Word file that screen readers can read.'),
  S('limits', 'Known limitations',
    '- **Video interviews** use Jitsi, a third-party service; some of its controls may be hard to reach by keyboard. Ask the employer for a phone interview if you need one.\n'
    + '- **Drag and drop** on the recruiter Kanban board has buttons to move candidates too, but some views may still be easier with a mouse.\n'
    + '- **Uploaded resumes and company logos** come from users and may not have text alternatives.\n'
    + '- **Translated pages** are machine-translated and may contain mistakes.\n\n'
    + 'We are working on these and test new features with the keyboard and a screen reader before release.'),
  S('help', 'Need help or found a problem?',
    'Tell us which page, what you were trying to do, and the device, browser and assistive technology you use. Write to us through **Help → Contact support** and choose *Technical support*. We reply within **2 working days**, and if a page does not work for you, we will help you complete the task another way, such as applying on your behalf with your permission.'),
]

const PAGES = {
  '/terms': ['Terms of Service', TERMS, 'Please read these terms carefully. They explain your rights and responsibilities when you use the site as a job seeker, student or employer.'],
  '/privacy': ['Privacy Policy', PRIVACY, 'How we collect, use and protect your personal data, and how you can control it.'],
  '/accessibility': [`Accessibility at ${SITE}`, ACCESS, 'How we make the site usable for everyone, what we know still needs work, and how to get help.'],
}

export default function Legal() {
  const { pathname, hash } = useLocation()
  const [title, sections, intro] = PAGES[pathname] || PAGES['/terms']
  useEffect(() => { document.title = `${title} | ${SITE}` }, [title])
  useEffect(() => { if (hash) document.getElementById(hash.slice(1))?.scrollIntoView(); else window.scrollTo(0, 0) }, [pathname, hash])
  return (
    <div className="legal">
      <nav className="legal-tabs" aria-label="Legal pages">
        <NavLink to="/terms">Terms</NavLink><NavLink to="/privacy">Privacy</NavLink><NavLink to="/accessibility">Accessibility</NavLink>
      </nav>
      <header className="legal-head">
        <h1>{title}</h1>
        <p className="legal-intro">{intro}</p>
        <p className="legal-date">Last updated {UPDATED}</p>
      </header>
      <div className="legal-grid">
        <aside className="legal-toc" aria-label="On this page">
          <strong>On this page</strong>
          <ol>{sections.map((s) => <li key={s.id}><a href={'#' + s.id}>{s.title}</a></li>)}</ol>
        </aside>
        <article className="legal-body">
          {sections.map((s, i) => (
            <section key={s.id} id={s.id} aria-labelledby={s.id + '-h'}>
              <h2 id={s.id + '-h'}><span className="legal-n">{i + 1}.</span> {s.title}</h2>
              <RichText text={s.body} />
            </section>))}
          <p className="legal-foot">Questions about this page? <Link to="/help/contact">Contact support</Link>.</p>
        </article>
      </div>
    </div>
  )
}
