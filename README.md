# Awake India Jobs

### Local assessment voice

For the optional US English voice, install `backend/requirements-voice.txt` in the backend environment. The local player uses Piper and the [LJ Speech medium model](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/ljspeech/medium) in `backend/voices`. Synthesized speech and sound timing stay on this computer. Select Device for the browser's English voice. The natural voice is enabled on localhost only.

AI job board with candidate, recruiter and admin portals. FastAPI backend (PostgreSQL in Docker, SQLite for local dev), React (Vite) frontend.

## Run it

Backend (port 8010):
```
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --port 8010
```
Frontend (port 5180):
```
cd frontend
npm install
npm run dev
```
Open http://localhost:5180. API docs (Swagger): http://localhost:8010/docs. Demo data is created on first start.

| Role | Login |
|---|---|
| Candidate | candidate@awake.in / Candidate@123 |
| Recruiter | recruiter@awake.in / Recruiter@123 |
| Admin | admin@awake.in / Admin@12345 |

Tests: `cd backend; .\.venv\Scripts\python -m pytest -q`

## Optional settings (`backend/.env`)
`OPENAI_API_KEY` (LLM resume parsing, JD writing), `GOOGLE_CLIENT_ID` (Google login), `SMTP_HOST/SMTP_USER/SMTP_PASSWORD` (real email), `SECRET_KEY` (set in production), `DEV_OTP_IN_RESPONSE=false` (production).

## What is built
- **Candidate**: email/password and email-OTP login, profile with completeness meter, resume upload (PDF/DOCX) with auto-fill, job search with filters (keyword, location, salary, experience, skills, work mode, type, posted date) and pagination, save jobs, apply, application tracker with history and withdraw, job alerts, notifications, messages, AI recommendations with match % and reason, resume tips, skill-gap, privacy toggle, delete my data.
- **Recruiter**: company profile (admin-verified), job draft/publish/close/duplicate/delete, AI job-description writer, Kanban pipeline (drag and drop), AI shortlist with strengths and gaps, candidate search (AI-ranked), messaging, analytics (views, applications, conversion by stage, time to offer).
- **Admin**: blocking companies, removing scam jobs, user suspend/activate, platform metrics, audit log, email log.
- **AI**: resume parser, semantic matching, shortlist, JD generator, tips and skill gap, career chatbot, spam/fake job detection.
- **Quality**: dark mode, responsive layout, skeleton loaders, empty and error states, keyboard focus styles, JobPosting JSON-LD, rate limiting, hashed passwords, role checks on every endpoint, upload checks, security headers.

## Trust and career features
- **Employer response score and ghosting tracker**: every company and job shows "Avg. reply time: N days, X% applications got a reply". Companies with 5+ applications and under 50% replies (or over 10 days average) are marked "Slow to reply", sink in the default job order and get a small penalty in recommendations.
- **Rejection feedback**: rejecting needs one reason (skills, experience, position filled, other). The candidate gets the reason and a short improvement tip (rule-based, or LLM-polished if `OPENAI_API_KEY` is set).
- **Explainable match and skill-gap planner**: score breakdown (skills, profile similarity, experience, location) and "add X and Y to reach N%" with free learning links.
- **Voice / Hinglish profile**: speech recognition runs in the browser (Chrome or Edge, Hindi and English). The text becomes a draft profile and a DOCX resume that you review first.
- **Verified skills**: connect GitHub by putting a one-time code in your bio. Skills proven by repos get a badge, plus a project score. The score is a heuristic from public repo signals, not a code review.
- **Blind screening**: recruiters can hide name, photo, email, college and resume file until the applicant is shortlisted.
- **Salary transparency**: salary range is required to publish. Anonymous crowd-sourced CTC reports give percentile benchmarks on job pages and the Salary guide.
- **Career roadmap**: 6-month plan for a target role, built from live job requirements.
- **Application cap and quality gate**: 10 applications per rolling 24 hours (`DAILY_APPLY_LIMIT`), and profile 40%+ with 3 skills required.
- **WhatsApp**: opt-in updates and commands (`JOBS`, `APPLY`, `STATUS`, `STOP`) with a webhook. Without Meta credentials, messages are logged and a simulator in Settings runs the same commands.
- **Alumni referrals**: ask alumni of your college who work at the company; the recruiter sees "Referred by".
- **Privacy dashboard**: visibility, photo, who can message you, hide from companies (current employer is automatic), data export and delete.
- **Interview scheduler**: recruiter proposes slots, candidate confirms or asks to reschedule, Google Calendar link and `.ics` file, reminders 24 hours and 1 hour before (IST).

- **Job posting wizard (employers)**: employer account (company, name, phone, how you heard), then Job basics, Hiring details (job types, timeline, openings), Describe the job (bold, italic and bullets, with AI writer), Pay and benefits (range, starting, maximum or exact, per hour to per year), Review with edit buttons and preview, then optional Sponsor job and Billing. Sponsorship is a demo: it records an invoice and never collects card or UPI details. Sponsored jobs carry a "Sponsored" label and slow-to-reply companies cannot buy top placement.

- **Resume Builder and ATS score** (`/resume-builder`, candidates): build a resume that starts from the profile, with live preview and auto-save. Three templates are free: **Simple**, **Fresher** (education and projects first) and **Minimal** (PDF, plus an ATS-safe Word file). Nine **premium** templates (Modern, Executive, Professional Sidebar, Compact, Timeline, Bold Banner, Tech, Elegant, Creative, 6 colours) unlock with a one-time Razorpay payment (`RESUME_PREMIUM_PRICE`, default ₹99). Locked templates preview with a watermark and print blank. The **ATS check** scores the builder resume, an uploaded resume or a one-off file out of 100 (contact, sections, job keywords, impact, length, format), lists missing keywords and ranked fixes, and can compare against any job (button on each job page). A **full review** runs 27 checks in 7 groups (ATS essentials, sections, content, job tailoring, recruiter red flags, bias, seniority), each marked passed, improve, fix or not checked, and suggests rewrites for weak bullet points (OpenAI when `OPENAI_API_KEY` is set, otherwise rule-based with [X%] placeholders, never invented numbers). The overall score is 75% the categories above and 25% the review. "Use to apply" adds the built resume to My resumes.

Razorpay variables in `backend/.env`: `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` (get test keys free from Razorpay Dashboard > Account & Settings > API keys, in Test mode), optional `RAZORPAY_WEBHOOK_SECRET` (webhook URL `https://<your-domain>/api/payments/razorpay/webhook`, event `payment.captured`). The server creates every order and checks Razorpay's signature before unlocking. Without keys, and only while `DEV_OTP_IN_RESPONSE=true`, a labelled test payment unlocks without moving money. Use `rzp_live_` keys only after Razorpay KYC is done.

WhatsApp variables in `backend/.env`: `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_ID`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET`, `WHATSAPP_BUSINESS_NUMBER`. Optional: `GITHUB_TOKEN` (higher GitHub rate limit).

## Known differences from the original brief
- SQLite instead of PostgreSQL + pgvector. Embeddings are an offline hashing vectorizer stored as JSON and compared in Python. For production, switch `DATABASE_URL` to Postgres and use an embedding API.
- No Redis queue: resume parsing and emails run inside the request. Emails are always logged (admin Emails tab) and sent only when SMTP is configured. Daily/weekly alert digests are not scheduled; instant alerts work.
- Google login needs your `GOOGLE_CLIENT_ID` and a front-end Google button (the API endpoint is ready).
- File "scanning" checks type, size, magic bytes and active PDF content. It is not an antivirus scan.
- Spam detection is rules plus a weighted-phrase score, not a trained model.

## Skill assessments and certificates
At `/assessments` a candidate picks a role (Frontend, Backend, Full Stack, Python, Java, Software Engineer, Data Analyst, Data Scientist, DevOps, QA, Cyber Security), then a subject for that role (15 subjects, for example JavaScript, React, SQL, DSA, Docker). Each test has 12 multiple-choice questions in 4 topics, a 15-minute timer and shuffled questions and options. Answers save as you go, and a test left open past its time is graded with what was saved. Correct answers stay on the server until submit.

After submitting, the candidate gets two options: **Check result** (score, grade, topic-wise bars, strong and weak topics with study links, and every question with the correct answer and an explanation) and **Take your certificate** (PDF for that role and subject). The certificate needs 60% or more (Pass 60, Merit 70, Distinction 85) and carries an ID that anyone can check at `/certificate/<ID>`. Resume-only assessments have unlimited attempts. Each job or practice subject can be taken 3 times in 24 hours. Questions live in `backend/app/assessment_bank.py`; add a subject there and list it under a role.

## Company directory
Search any company at /companies: 351 built-in IT and non-IT companies (names and short names like TCS, L&T, SBI work), filters for IT or Non-IT, industry, city, size and hiring now. Companies not in the directory are found live from Wikidata (free, no key) and added when opened. Small local companies can be added by users (5 a day, duplicates blocked). A recruiter who registers with a listed company name takes over that listing after admin approval, keeping its reviews. Company data comes from public sources and the community, so details may be incomplete.


Jobs need no admin approval: a recruiter's published job is visible to candidates at once. Claiming a company that is already listed needs a company email address matching its website. Admins can block a company or remove a job afterwards. Scam-like posts are stopped automatically.

## Interviews inside the website
When scheduling, an employer can choose **Video call on this website**, or still paste their own meeting link. Portal interviews use a Jitsi video room embedded in the site: it has an unguessable name, opens 15 minutes before the interview, closes an hour after the planned end, and only the candidate and the recruiter of that interview can enter. The default server (`meet.jit.si`) is for demos and may end calls after about 5 minutes. For real interviews set `JITSI_DOMAIN` (your own Jitsi server) in `backend/.env`, and optionally `JITSI_APP_ID` / `JITSI_APP_SECRET` for signed tokens, plus `PUBLIC_URL` so calendar invites carry the right link.

## Run with Docker (PostgreSQL)
Needs Docker Desktop. From this folder:
```
docker compose up --build
```
Open http://localhost:8080. Compose runs PostgreSQL, FastAPI, nginx and an optional Gemini voice service. Demo data is created on first start. Stop with `docker compose down` to keep the database and uploads.

For voice on a new machine, create a private `backend/voice/.env` file with these two settings before starting Compose.

```dotenv
GEMINI_API_KEY=
VOICE_BRIDGE_TOKEN=
```

Use a Gemini Live API key and a separate random token generated with `python -c "import secrets; print(secrets.token_urlsafe(36))"`. Keep both out of Git. If the file already exists, reuse it. After changing credentials run `docker compose up -d --build backend voice frontend`. The voice service shares the backend's loopback network. Only nginx publishes a port. Check `docker compose ps -a` and `docker compose logs --tail 20 voice` if voice is unavailable. Without credentials the voice service exits and the rest of the site stays available.
Razorpay keys can be set at any time from Admin panel > Payments, no restart needed.
Without Docker the backend uses SQLite (`awake.db`) unless `DATABASE_URL` is set.




## Placement tracker

Visit `/placements` after signing in. Each role sees its own tools.

- Recruiters can send an offer PDF from My jobs → Pipeline after shortlisting. The company must be approved. The file limit is 5 MB. The letter is stored in the database and served as an authenticated download. A notification links to the record. Changing the stage to Offer alone does not attach a letter.
- Candidates can report an outside offer from My applications, acknowledge an offer, ask for help, record a new joining date or confirm joining. The interview and recruiter ratings, salary concerns and private comments are visible to the candidate and admins. Students can withdraw publication consent by editing feedback. The separate public story needs consent and admin approval. Salary sharing is a separate opt-in.
- Admins can review support flags, record evidence for a joining, reopen a mistaken record, approve a public story, and issue one invoice after both employer confirmation and admin verification. Enter the fee and agreement reference manually. Invoiced amounts are not collected revenue. No payments are automatically charged.
- Verified students can download a certificate and poster. Anyone given a verification link can see the student's name, role, company and dates. Reopening invalidates the link. Unresolved invoices block reopening.

### Reminders and channels

With the API running, a worker checks for due messages every 15 minutes using India dates. New or newly confirmed/completed interviews with a scheduled date enter the tracker. On days 7, 15 and 30, candidates still awaiting an outcome get a status check. A planned joining date triggers a check two days later. Confirmed joining triggers a private feedback request and a 30-day check-in. Each milestone is queued once. The worker skips obsolete interview milestones and does not import older interviews on deployment.

Set PUBLIC_URL to the deployed frontend origin. Email uses the existing SMTP outbox. WhatsApp requires the candidate's opt-in and phone number, WHATSAPP_PHONE_ID and WHATSAPP_TOKEN. For template delivery configure WHATSAPP_PLACEMENT_TEMPLATE and WHATSAPP_PLACEMENT_LANGUAGE (default en) with an approved three-field body taking the title, message and private record URL in that order. Without a template the existing text channel is used. Check the admin outbox for delivery status. Test with dedicated accounts before enabling live traffic.

Run the placement tests from backend using the project virtual environment and `python -m pytest tests/test_zz_placements.py` with a fresh temporary directory. Tests use a separate SQLite database and disabled messaging.


## Completed by-
```bash
Rameez Siddiqui
Gmail - rameezsid1234@gmail.com
PHONE - 7428842647
IIIT BHUBANESWAR
```
