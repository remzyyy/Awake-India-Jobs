from datetime import datetime

from sqlalchemy import JSON, Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from app.core import Base

STATUSES = ["Applied", "Viewed", "Shortlisted", "Interview", "Selected", "Offer", "Rejected"]


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=True)
    role = Column(String, nullable=False, default="candidate")  # candidate | recruiter | admin
    name = Column(String, default="")
    phone = Column(String, default="")
    is_active = Column(Boolean, default=True)
    otp_after_logout = Column(Boolean, default=False)
    heard_from = Column(String, nullable=True)
    marketing_consent = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    profile = relationship("CandidateProfile", uselist=False, viewonly=True)


class RevokedSession(Base):
    __tablename__ = "revoked_sessions"
    session_id = Column(String(80), primary_key=True)
    expires_at = Column(DateTime, nullable=False, index=True)


class OtpCode(Base):
    __tablename__ = "otp_codes"
    id = Column(Integer, primary_key=True)
    email = Column(String, index=True)
    code = Column(String)
    expires_at = Column(DateTime)
    used = Column(Boolean, default=False)
    attempts = Column(Integer, default=0)  # wrong guesses; the code is burned after 5
    purpose = Column(String, default="login")  # login | reset | otp_skip | pk_reg | pk_auth; a code only works for its own purpose


class Passkey(Base):
    """A WebAuthn passkey (fingerprint, face or device PIN). Only the public key is stored; biometrics never leave the device."""
    __tablename__ = "passkeys"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    credential_id = Column(String, unique=True, index=True, nullable=False)  # base64url
    public_key = Column(String, nullable=False)  # base64url COSE key
    sign_count = Column(Integer, default=0)
    name = Column(String, default="Passkey")
    created_at = Column(DateTime, default=datetime.utcnow)
    last_used_at = Column(DateTime, nullable=True)


class Skill(Base):
    __tablename__ = "skills"
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, index=True)


class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True)
    headline = Column(String, default="")
    summary = Column(Text, default="")
    location = Column(String, default="")
    experience_years = Column(Float, default=0)
    current_ctc = Column(Float, nullable=True)
    expected_ctc = Column(Float, nullable=True)
    education = Column(JSON, default=list)  # [{degree, institution, year}]
    experience = Column(JSON, default=list)  # [{title, company, years, description}]
    work_mode_pref = Column(String, default="")
    visible = Column(Boolean, default=True)
    photo = Column(String, nullable=True)  # file name inside uploads/avatars
    pref_job_titles = Column(JSON, default=list)
    pref_min_pay = Column(Float, nullable=True)  # LPA (annualised, used for ranking)
    pref_pay_amount = Column(Float, nullable=True)  # amount as the candidate entered it, in rupees
    pref_pay_period = Column(String, nullable=True)  # hour | day | week | month | year
    pref_locations = Column(JSON, default=list)
    pref_work_modes = Column(JSON, default=list)
    pref_job_types = Column(JSON, default=list)
    pref_schedule = Column(JSON, default=list)
    # network, projects and verification
    college = Column(String, default="")
    current_employer = Column(String, default="")
    open_to_refer = Column(Boolean, default=False)
    portfolio_url = Column(String, default="")
    projects = Column(JSON, default=list)  # [{title, description, url, language, stars}]
    github_username = Column(String, nullable=True)
    github_verified = Column(Boolean, default=False)
    github_code = Column(String, nullable=True)
    github_score = Column(Float, nullable=True)
    github_data = Column(JSON, nullable=True)
    verified_skills = Column(JSON, default=list)
    # privacy
    blocked_companies = Column(JSON, default=list)
    hide_photo = Column(Boolean, default=False)
    allow_messages = Column(Boolean, default=True)
    whatsapp_opt_in = Column(Boolean, default=False)
    embedding = Column(JSON, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    user = relationship("User")
    skills = relationship("CandidateSkill", cascade="all, delete-orphan")


class CandidateSkill(Base):
    __tablename__ = "candidate_skills"
    id = Column(Integer, primary_key=True)
    profile_id = Column(Integer, ForeignKey("candidate_profiles.id"))
    skill_id = Column(Integer, ForeignKey("skills.id"))
    skill = relationship("Skill")


class Resume(Base):
    __tablename__ = "resumes"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    filename = Column(String)
    path = Column(String)
    text = Column(Text, default="")
    parsed = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class Company(Base):
    __tablename__ = "companies"
    id = Column(Integer, primary_key=True)
    owner_id = Column(Integer, ForeignKey("users.id"), unique=True)
    name = Column(String, nullable=False)
    website = Column(String, default="")
    description = Column(Text, default="")
    location = Column(String, default="")
    industry = Column(String, default="")
    size = Column(String, default="")
    status = Column(String, default="pending")  # pending | approved | rejected
    blind_mode = Column(Boolean, default=False)  # hide identity of applicants until shortlisted
    billing = Column(JSON, nullable=True)  # billing address and GSTIN for invoices
    verified = Column(Boolean, default=False)  # employer proved ownership with a company email address
    aliases = Column(String, default="")  # comma separated other names, e.g. "TCS, Tata Consultancy"
    sector = Column(String, default="")  # IT | Non-IT
    country = Column(String, default="")
    source = Column(String, default="platform")  # platform | directory | wikidata | community
    wikidata_id = Column(String, nullable=True, index=True)
    added_by = Column(Integer, nullable=True)  # user who added a community listing
    created_at = Column(DateTime, default=datetime.utcnow)
    owner = relationship("User")
    reviews = relationship("CompanyReview", cascade="all, delete-orphan")


class Job(Base):
    __tablename__ = "jobs"
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), index=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    # structured job description (JD) sections shown to candidates:
    # {about, responsibilities[], requirements[], nice_to_have[], education, process[]}
    jd = Column(JSON, nullable=True)
    jd_file = Column(String, nullable=True)  # stored name of the uploaded JD file in UPLOAD_DIR/jd, e.g. jd_12_<uuid>.pdf
    jd_file_name = Column(String, nullable=True)  # the recruiter's original file name, shown to candidates
    location = Column(String, default="")
    work_mode = Column(String, default="Onsite")  # Onsite | Remote | Hybrid
    job_type = Column(String, default="Full-time")
    salary_min = Column(Float, nullable=True)  # LPA
    salary_max = Column(Float, nullable=True)
    exp_min = Column(Float, default=0)
    exp_max = Column(Float, default=0)
    status = Column(String, default="draft", index=True)  # draft | published | expired | closed | removed
    flagged = Column(Boolean, default=False)
    spam_score = Column(Float, default=0)
    spam_reasons = Column(JSON, default=list)
    # hiring details, pay and benefits (job posting wizard)
    job_types = Column(JSON, default=list)  # e.g. ["Full-time", "Permanent"]; job_type keeps the first one for filters
    hiring_timeline = Column(String, nullable=True)
    openings = Column(Integer, default=1)
    benefits = Column(JSON, default=list)
    pay_mode = Column(String, nullable=True)  # range | starting | maximum | exact
    pay_rate = Column(String, nullable=True)  # hour | day | week | month | year
    pay_min_amount = Column(Float, nullable=True)  # rupees, as entered (salary_min/max keep the yearly LPA value)
    pay_max_amount = Column(Float, nullable=True)
    # paid promotion
    sponsor_plan = Column(String, nullable=True)  # basic | standard | premium
    sponsor_days = Column(Integer, nullable=True)  # null = runs continuously
    sponsor_started = Column(DateTime, nullable=True)
    sponsor_until = Column(DateTime, nullable=True)
    views = Column(Integer, default=0)
    embedding = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    posted_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    # jobs imported from a company's own careers page (Greenhouse, Lever, Ashby) or a job feed (Adzuna)
    source = Column(String, default="platform", index=True)  # platform | greenhouse | lever | ashby | adzuna
    external_id = Column(String, nullable=True, index=True)
    apply_url = Column(String, nullable=True)
    source_id = Column(Integer, ForeignKey("job_sources.id"), nullable=True, index=True)
    category = Column(String, nullable=True, index=True)  # Engineering & IT, Sales, Marketing ... (from the title)
    company = relationship("Company")
    skills = relationship("JobSkill", cascade="all, delete-orphan")


class JobSource(Base):
    """A company careers board (or job feed) we copy open jobs from, refreshed every few hours."""
    __tablename__ = "job_sources"
    id = Column(Integer, primary_key=True)
    kind = Column(String, nullable=False)  # greenhouse | lever | ashby | adzuna
    handle = Column(String, nullable=False)  # board name, e.g. "stripe"; for adzuna a category tag
    company_name = Column(String, default="")  # shown on the jobs; empty for adzuna (each job names its company)
    india_only = Column(Boolean, default=True)
    active = Column(Boolean, default=True)
    last_run = Column(DateTime, nullable=True)
    last_count = Column(Integer, default=0)
    last_error = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    __table_args__ = (UniqueConstraint("kind", "handle", name="uq_job_source"),)


class JobSkill(Base):
    __tablename__ = "job_skills"
    id = Column(Integer, primary_key=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), index=True)  # indexed: job search filters by skill and was a full scan (15 s on 8k jobs)
    skill_id = Column(Integer, ForeignKey("skills.id"), index=True)
    skill = relationship("Skill")


class Application(Base):
    __tablename__ = "applications"
    id = Column(Integer, primary_key=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), index=True)
    candidate_id = Column(Integer, ForeignKey("users.id"), index=True)
    resume_id = Column(Integer, ForeignKey("resumes.id"), nullable=True)
    status = Column(String, default="Applied")
    cover_note = Column(Text, default="")
    match_score = Column(Float, default=0)
    match_reason = Column(Text, default="")
    reject_reason = Column(String, nullable=True)  # skills | experience | position_filled | other
    feedback = Column(Text, nullable=True)  # AI improvement tip shown to the candidate
    referred_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    job = relationship("Job")
    candidate = relationship("User", foreign_keys=[candidate_id])
    __table_args__ = (UniqueConstraint("job_id", "candidate_id", name="uq_app"),)


class ApplicationStatusHistory(Base):
    __tablename__ = "application_status_history"
    id = Column(Integer, primary_key=True)
    application_id = Column(Integer, ForeignKey("applications.id"), index=True)
    from_status = Column(String, nullable=True)
    to_status = Column(String)
    changed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    changed_at = Column(DateTime, default=datetime.utcnow)


class SavedJob(Base):
    __tablename__ = "saved_jobs"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    job = relationship("Job")
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_saved"),)


class JobAlert(Base):
    __tablename__ = "job_alerts"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    keywords = Column(String, default="")
    location = Column(String, default="")
    work_mode = Column(String, default="")
    min_salary = Column(Float, nullable=True)
    frequency = Column(String, default="instant")
    active = Column(Boolean, default=True)
    last_digest_at = Column(DateTime, nullable=True)  # when the last daily/weekly email went out


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    kind = Column(String, default="info")
    title = Column(String)
    body = Column(Text, default="")
    link = Column(String, default="")
    read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class Message(Base):
    __tablename__ = "messages"
    id = Column(Integer, primary_key=True)
    sender_id = Column(Integer, ForeignKey("users.id"), index=True)
    recipient_id = Column(Integer, ForeignKey("users.id"), index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=True)
    body = Column(Text)
    read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    # optional file sent with the message (served only to the sender and the recipient)
    attachment_path = Column(String, nullable=True)
    attachment_name = Column(String, nullable=True)
    attachment_size = Column(Integer, nullable=True)


class ConversationPin(Base):
    """A conversation the user pinned: it stays at the top of their inbox."""
    __tablename__ = "conversation_pins"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    other_id = Column(Integer, ForeignKey("users.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    __table_args__ = (UniqueConstraint("user_id", "other_id", name="uq_conv_pin"),)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True)
    actor_id = Column(Integer, ForeignKey("users.id"))
    action = Column(String)
    entity = Column(String)
    entity_id = Column(Integer, nullable=True)
    meta = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)


class EmailOutbox(Base):
    """Every email is stored here; sent via SMTP only if configured."""

    __tablename__ = "email_outbox"
    id = Column(Integer, primary_key=True)
    to = Column(String)
    subject = Column(String)
    body = Column(Text)
    sent = Column(Boolean, default=False)
    channel = Column(String, default="email")  # email | whatsapp
    created_at = Column(DateTime, default=datetime.utcnow)


class CompanyReview(Base):
    __tablename__ = "company_reviews"
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    rating = Column(Integer, nullable=False)
    title = Column(String, default="")
    pros = Column(Text, default="")
    cons = Column(Text, default="")
    job_title = Column(String, default="")
    created_at = Column(DateTime, default=datetime.utcnow)
    user = relationship("User")
    __table_args__ = (UniqueConstraint("company_id", "user_id", name="uq_review"),)


class JobDismissal(Base):
    __tablename__ = "job_dismissals"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"))
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_dismiss"),)


class ApplicationDraft(Base):
    """Unsent application (cover note) a candidate saved to finish later. Not visible to recruiters."""

    __tablename__ = "application_drafts"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"))
    cover_note = Column(Text, default="")
    resume_id = Column(Integer, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow)
    job = relationship("Job")
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_app_draft"),)


class SalaryReport(Base):
    """Anonymous, crowd-sourced CTC report. user_id is kept only to stop duplicates and allow deletion; never exposed."""

    __tablename__ = "salary_reports"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    title = Column(String, index=True)
    city = Column(String, default="")
    experience_years = Column(Float, default=0)
    ctc_lpa = Column(Float)
    skills = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow)


class ReferralRequest(Base):
    __tablename__ = "referral_requests"
    id = Column(Integer, primary_key=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), index=True)
    requester_id = Column(Integer, ForeignKey("users.id"), index=True)
    referrer_id = Column(Integer, ForeignKey("users.id"), index=True)
    message = Column(Text, default="")
    status = Column(String, default="pending")  # pending | accepted | declined
    created_at = Column(DateTime, default=datetime.utcnow)
    job = relationship("Job")
    requester = relationship("User", foreign_keys=[requester_id])
    referrer = relationship("User", foreign_keys=[referrer_id])
    __table_args__ = (UniqueConstraint("job_id", "requester_id", "referrer_id", name="uq_referral"),)


class Interview(Base):
    """Times are stored as naive IST datetimes."""

    __tablename__ = "interviews"
    id = Column(Integer, primary_key=True)
    application_id = Column(Integer, ForeignKey("applications.id"), index=True)
    slots = Column(JSON, default=list)  # proposed ISO datetimes
    scheduled_at = Column(DateTime, nullable=True)  # chosen slot
    duration_min = Column(Integer, default=30)
    mode = Column(String, default="Video")  # Video (meeting link) | Portal (video room on this website) | Phone | Onsite
    room = Column(String, nullable=True)  # random room name for Portal interviews
    location = Column(String, default="")  # meeting link or address
    notes = Column(Text, default="")
    status = Column(String, default="proposed")  # proposed | confirmed | reschedule_requested | cancelled | completed
    candidate_message = Column(Text, default="")
    reminded_24h = Column(Boolean, default=False)
    reminded_1h = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    application = relationship("Application")



class ResumeDraft(Base):
    """The candidate's resume in the Resume Builder: one per user, kept apart from the profile so edits here never change it."""

    __tablename__ = "resume_drafts"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    data = Column(JSON, default=dict)
    template = Column(String, default="classic")
    accent = Column(String, default="")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Payment(Base):
    """A Razorpay order. It counts as paid only after the server checked Razorpay's signature (or the webhook did)."""

    __tablename__ = "payments"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    product = Column(String, nullable=False)  # resume_premium
    amount = Column(Integer, nullable=False)  # paise
    currency = Column(String, default="INR")
    order_id = Column(String, unique=True, index=True, nullable=False)  # order_... from Razorpay (test_... for simulated)
    payment_id = Column(String, nullable=True)
    status = Column(String, default="created")  # created | paid | failed
    simulated = Column(Boolean, default=False)  # dev test payment, no money moved
    created_at = Column(DateTime, default=datetime.utcnow)
    paid_at = Column(DateTime, nullable=True)


class SupportTicket(Base):
    """A question asked in the Help Center. The AI answers first; if that does not solve it, the ticket goes to the team (admins).

    status: ai_answered (AI replied, user has not asked for a person) | open (waiting for the team) | answered (team replied) | closed
    """
    __tablename__ = "support_tickets"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    subject = Column(String)
    topic = Column(String, default="")
    status = Column(String, default="open", index=True)
    escalated_reason = Column(String, default="")  # why the AI handed it to the team
    user_unread = Column(Boolean, default=False)  # the team replied and the user has not opened it yet
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)
    user = relationship("User", viewonly=True)
    messages = relationship("SupportMessage", order_by="SupportMessage.id", viewonly=True)


class SupportMessage(Base):
    __tablename__ = "support_messages"
    id = Column(Integer, primary_key=True)
    ticket_id = Column(Integer, ForeignKey("support_tickets.id"), index=True)
    sender = Column(String)  # user | ai | team
    author_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    body = Column(Text)
    articles = Column(JSON, default=list)  # slugs of help articles the AI suggested
    created_at = Column(DateTime, default=datetime.utcnow)


class AssessmentAttempt(Base):
    """One sitting of a role-based skill assessment (see app/assessment_bank.py).

    items: [{"q": question id, "order": [original option indexes in the order shown]}], plus "data" (the whole question) for a
    question written for this attempt from the JD and resume (id "gen-<n>"); the correct answers never leave the server
    until the attempt is submitted. answers: {question id: original option index}. status: in_progress | submitted.
    cert_code is set only when the score reaches the pass mark; anyone can check it at /certificate/<code>.
    """
    __tablename__ = "assessment_attempts"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    role = Column(String)  # bank role id, or "job" / "resume" for a test tailored to a JD and the candidate's resume
    subject = Column(String)  # bank subject id, or "job-<job id>" / "resume" for a tailored test
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=True, index=True)
    label = Column(String, nullable=True)  # shown as the role of a tailored test, e.g. "Frontend Developer at Acme"
    items = Column(JSON, default=list)
    answers = Column(JSON, default=dict)
    status = Column(String, default="in_progress", index=True)
    score = Column(Integer, default=0)
    total = Column(Integer, default=0)
    percent = Column(Integer, default=0)
    timed_out = Column(Boolean, default=False)
    violations = Column(Integer, default=0)  # tab switches / leaving the test window; kept on the server so a refresh cannot reset it
    ended_for = Column(String, nullable=True)  # "cheating" when the test was closed for too many violations
    cert_code = Column(String, unique=True, nullable=True, index=True)
    started_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime)
    submitted_at = Column(DateTime, nullable=True)
    user = relationship("User", viewonly=True)


class MockInterview(Base):
    """One AI mock interview practice session (see app/mock_interview.py).

    questions: [{"q": text, "type": "technical" | "behavioral", "focus": skill or topic, "from": "resume" when it is about the candidate's own resume}]
    answers: {question index as string: {"text", "score" (0-10), "strengths", "improvements", "tip"}}
    report: filled when the session is finished: overall score, band, per-area scores, summary and next steps.
    """
    __tablename__ = "mock_interviews"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=True, index=True)
    role = Column(String)
    level = Column(String, default="junior")
    kind = Column(String, default="mixed")
    questions = Column(JSON, default=list)
    answers = Column(JSON, default=dict)
    status = Column(String, default="in_progress", index=True)  # in_progress | finished
    score = Column(Integer, default=0)  # overall, 0-100
    report = Column(JSON, nullable=True)
    source = Column(String, default="rules")  # "llm" when OPENAI_API_KEY produced the questions
    resume_id = Column(Integer, ForeignKey("resumes.id"), nullable=True)  # the resume the questions were written from
    violations = Column(Integer, default=0)  # integrity violations (tab switch, camera off...); kept on the server so a refresh cannot reset it
    events = Column(JSON, default=list)  # [{"kind", "at", "counted"}]; no video or images are ever stored
    ended_for = Column(String, nullable=True)  # "integrity" when the interview was closed for too many violations
    created_at = Column(DateTime, default=datetime.utcnow)
    finished_at = Column(DateTime, nullable=True)


def _set_job_category(mapper, connection, job):
    from app.job_categories import categorize

    if not job.category or job.source in (None, "platform"):
        job.category = categorize(job.title or "", "")


from sqlalchemy import event  # noqa: E402

event.listen(Job, "before_insert", _set_job_category)
event.listen(Job, "before_update", _set_job_category)


class AppSetting(Base):
    """Settings the admin changes from the panel (for example Razorpay keys). A value here overrides the same name in .env."""

    __tablename__ = "app_settings"
    key = Column(String, primary_key=True)
    value = Column(Text, default="")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class TalentLibrary(Base):
    __tablename__ = "talent_libraries"
    recruiter_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    shortlist = Column(JSON, nullable=False, default=list)
    searches = Column(JSON, nullable=False, default=list)


class ResumeShare(Base):
    __tablename__ = "resume_shares"
    candidate_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="CASCADE"), primary_key=True)
    resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False)


def can_share_resume(profile, company):
    if not profile or not company or company.status != "approved" or not company.owner_id:
        return False
    name = company.name.strip().lower()
    return (profile.visible and profile.user.is_active and not company.blind_mode
            and name != (profile.current_employer or "").strip().lower()
            and name not in [b.strip().lower() for b in (profile.blocked_companies or [])])
