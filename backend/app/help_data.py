"""Help Center content: topics and articles. Bodies use the portal's tiny markdown (**bold**, *italic*, "- " lists).

`guide` articles are longer step-by-step walkthroughs shown on the Guides tab. `popular` articles are listed on the Help Center home.
The support AI searches these same articles before it hands a question to the Awake India Tech team.
"""

TOPICS = [
    {"slug": "getting-started", "title": "Getting started", "icon": "🚀", "blurb": "Create an account and find your first job"},
    {"slug": "account", "title": "Account & login", "icon": "🔐", "blurb": "Sign in, passwords, OTP, email and phone"},
    {"slug": "profile-resume", "title": "Profile & resume", "icon": "📄", "blurb": "Profile strength, resume upload, Resume Builder, ATS"},
    {"slug": "jobs-applications", "title": "Jobs & applications", "icon": "💼", "blurb": "Search, apply, track and withdraw"},
    {"slug": "interviews", "title": "Interviews", "icon": "🎥", "blurb": "Schedules, video calls and reminders"},
    {"slug": "training-internships", "title": "Training & internships", "icon": "🎓", "blurb": "Awake India Tech courses and internships"},
    {"slug": "payments", "title": "Payments & refunds", "icon": "💳", "blurb": "Premium templates, sponsored jobs, refunds"},
    {"slug": "employers", "title": "For employers", "icon": "🏢", "blurb": "Post jobs, pipeline, company page"},
    {"slug": "privacy-safety", "title": "Privacy & safety", "icon": "🛡️", "blurb": "Visibility, scams, deleting your data"},
    {"slug": "technical", "title": "Technical support", "icon": "🛠️", "blurb": "App or website not working"},
]


def A(slug, topic, title, summary, body, popular=False, guide=False):
    return {"slug": slug, "topic": topic, "title": title, "summary": summary, "body": body, "popular": popular, "guide": guide}


ARTICLES = [
    # ---------------- getting started
    A("create-account", "getting-started", "Creating your Awake India account",
      "Sign up as a student / job seeker in under a minute, then complete your profile.",
      "**Create your account**\n- Press **Sign in** at the top, then **Create account**.\n- Choose **Job seeker** (students and freshers too) or **Employer**.\n"
      "- Enter your name, email and a password of at least 8 characters.\n- You are signed in straight away.\n\n"
      "**Next steps**\n- Open **Profile** and add your city, education and at least **3 skills**.\n- Upload your resume, or build one in **Resume builder**.\n"
      "- Go to **Find jobs** and start applying.", popular=True),
    A("first-job-guide", "getting-started", "Your first week on Awake India: a step-by-step guide",
      "From sign-up to your first interview call: what to do each day.",
      "**Day 1: profile**\n- Fill your profile to at least **40%** (you cannot apply before that).\n- Add 3 or more skills you can actually show.\n\n"
      "**Day 2: resume**\n- Upload your resume or make one in **Resume builder**.\n- Run the **ATS check** and fix the top 3 suggestions.\n\n"
      "**Day 3: search**\n- Use **Find jobs** filters: city, work mode, experience, salary.\n- Save jobs you like with the bookmark.\n- Turn on **Job alerts** so new matches reach you.\n\n"
      "**Day 4 onwards: apply**\n- You can apply to **10 jobs every 24 hours**, so pick the best matches (look at the match %).\n"
      "- Track every application in **My applications**. Interviews appear in **Interviews**.", guide=True),
    A("what-is-awake-india", "getting-started", "What is Awake India Jobs?",
      "An AI job portal by Awake India Tech for students, freshers and experienced candidates.",
      "Awake India Jobs is run by **Awake India Tech**. It connects job seekers with verified employers across India.\n\n"
      "- **Free for job seekers**: search, apply, resume upload, three resume templates and the ATS check.\n"
      "- **AI help**: job match %, resume tips, skill-gap plans and the **Ask AI** assistant.\n"
      "- **Fair hiring**: salary ranges are shown on every job, and slow-to-reply employers are marked."),

    # ---------------- account
    A("forgot-password", "account", "I forgot my password",
      "Reset it from the sign-in page with a code sent to your email.",
      "- On the sign-in page press **Forgot password?**\n- Enter your account email. We send a reset link / code.\n"
      "- Choose a new password of at least 8 characters.\n\nNo email after 5 minutes? Check spam and promotions, then try again. "
      "Still stuck? Ask the team from **Help → Contact support**.", popular=True),
    A("change-email-phone", "account", "Changing your account email address and phone number",
      "Update your email or mobile number from Settings.",
      "- Open the profile menu (your photo, top right) → **Settings & privacy**.\n- Change your phone number under **WhatsApp** and save.\n"
      "- To change the **email** you sign in with, contact support from **Help → Contact support** and tell us the old and the new address. "
      "For your safety the team confirms the change from the old address first.", popular=True),
    A("login-otp", "account", "Sign-in code (OTP) not arriving",
      "What to do when the email or WhatsApp code does not come.",
      "- Wait 1 to 2 minutes and check **spam / promotions**.\n- Make sure the email has no typo.\n- Press **Resend code** (you can do this a few times an hour).\n"
      "- Use **Sign in with password** instead, if you have one.\n\nIf no code arrives after that, contact support and we will check your account."),
    A("close-account", "account", "Closing your account",
      "Delete your profile, resumes and applications permanently.",
      "- Open **Settings & privacy** → **Delete my data**.\n- Confirm. Your profile, resumes, photo and applications are deleted and you are signed out.\n"
      "- This cannot be undone. Download your data first with **Export my data** if you want a copy.", popular=True),

    # ---------------- profile & resume
    A("profile-strength", "profile-resume", "Why can't I apply? (profile strength)",
      "You need a 40% profile and 3 skills before your first application.",
      "To keep applications useful for employers, you need:\n- **Profile strength of 40% or more** (see the meter on your Profile).\n- **At least 3 skills**.\n\n"
      "Quick ways to raise it: add a headline, city, education, experience in years, and upload a resume."),
    A("upload-resume", "profile-resume", "Uploading your resume",
      "PDF or DOCX up to 5 MB; we can fill your profile from it.",
      "- Go to **Profile → Resume** and upload a **PDF or DOCX** (up to 5 MB).\n- We read it and offer to fill your profile. Check the details, then press **Fill profile**.\n"
      "- Upload fails? Make sure the file is not password-protected or a scanned photo, and is under 5 MB."),
    A("resume-builder-ats", "profile-resume", "Resume Builder and ATS score",
      "Make a resume from your profile and check how ATS software reads it.",
      "- Open **Resume builder**. It starts from your profile and saves automatically.\n- **Simple, Fresher and Minimal** templates are free. Premium templates are a one-time payment.\n"
      "- **ATS check** scores a resume out of 100 and lists missing keywords and fixes. Compare against any job from its job page.\n"
      "- Press **Use to apply** to add the built resume to My resumes.", popular=True, guide=True),

    # ---------------- jobs & applications
    A("how-to-apply", "jobs-applications", "How to apply for a job",
      "Open a job, press Apply now; 10 applications per 24 hours.",
      "- Open a job and press **Apply now**.\n- Choose a resume and (optional) add a short note.\n- You can apply to **10 jobs in any 24 hours**.\n"
      "- See every application and its status in **My applications**.", popular=True),
    A("application-status", "jobs-applications", "What does my application status mean?",
      "Applied, Viewed, Shortlisted, Interview, Offer, Rejected explained.",
      "- **Applied**: sent to the employer.\n- **Viewed**: the employer opened it.\n- **Shortlisted**: you are in their shortlist.\n- **Interview**: they want to talk; check **Interviews**.\n"
      "- **Offer**: congratulations!\n- **Rejected**: the employer chose a reason and you get a tip to improve.\n\nYou can **withdraw** an application from My applications at any time."),
    A("remote-jobs", "jobs-applications", "Searching for remote jobs",
      "Find remote and work-from-home jobs with keywords and the work mode filter.",
      "To find remote jobs, open **Find jobs** and set **Work mode** to *Remote*, or type *remote* or *work from home* in the search box. "
      "Hybrid jobs need you in the office on some days, so check the location on the job page. "
      "Add *Remote* to your work preferences in your **Profile** so we recommend more remote jobs, and turn on a **Job alert** with work mode *Remote*. "
      "Not sure whether you must live in a certain city? Ask the employer from the job page, and read the company's reviews in **Company reviews**.", popular=False),
    A("job-alerts", "jobs-applications", "Setting up job alerts",
      "Get new matching jobs by notification, email and WhatsApp.",
      "Open **Job alerts** from the profile menu, set keywords, city, work mode and minimum pay, and save. New matching jobs reach you in the portal, by email and (if on) WhatsApp."),

    # ---------------- interviews
    A("interview-video", "interviews", "Joining a video interview on the website",
      "The room opens 15 minutes before the start time.",
      "- Open **Interviews** and press **Join** on the interview.\n- The room opens **15 minutes before** and closes an hour after the planned end.\n"
      "- Allow camera and microphone in your browser. Chrome or Edge work best.\n- Need another time? Press **Ask to reschedule**."),

    # ---------------- training & internships
    A("training-internships", "training-internships", "Awake India Tech training and internships",
      "Courses, in-house / onsite training and internship programmes.",
      "Awake India Tech runs **corporate, in-house and onsite training** and **internship programmes** for students.\n\n"
      "- Ask about batches, fees, timings, certificates or placement support from **Help → Contact support** (choose the *Training & internships* topic).\n"
      "- The team replies here in your Help Center queries and by email.", popular=True),

    # ---------------- payments
    A("refunds", "payments", "Payments, failed payments and refunds",
      "What to do if money was deducted but nothing unlocked.",
      "- Payments are processed by **Razorpay**. We never see your card or UPI PIN.\n- If money was deducted but the feature did not unlock, wait 10 minutes and refresh.\n"
      "- Still locked? Contact support with the **payment date, amount and Razorpay payment ID** (from your SMS / email). The team checks it and fixes or refunds.\n"
      "- Refunds go back to the same account in 5 to 7 working days."),

    # ---------------- employers
    A("post-job", "employers", "Posting a job (employers)",
      "Create an employer account and publish with the job wizard.",
      "- Press **Employers / Post Job** and create an employer account.\n- Follow the wizard: basics, hiring details, description (AI writer available), pay, review.\n"
      "- A **salary range is required** to publish.\n- Your job goes live at once; scam-like posts are stopped automatically."),

    # ---------------- privacy & safety
    A("scam-warning", "privacy-safety", "Calls or messages asking for money? It might be a scam",
      "Awake India never asks for fees to get a job.",
      "**Awake India Jobs and real employers never ask you to pay to get a job, an interview or an offer letter.**\n\n"
      "- Do not share OTPs, passwords or bank details with anyone.\n- Report the job with **Report** on the job page, or tell us from **Help → Contact support**.\n"
      "- If you already paid, contact your bank and the cyber crime helpline **1930** (cybercrime.gov.in) at once.", popular=True),
    A("profile-visibility", "privacy-safety", "Who can see my profile?",
      "Control visibility, photo and messages from Settings.",
      "Open **Settings & privacy** to choose who can find your profile, who sees your photo, who can message you, and which companies to hide from (your current employer is hidden automatically)."),

    # ---------------- technical
    A("site-not-loading", "technical", "Website or app not opening or loading",
      "Quick fixes when the site will not open, shows a blank page, errors or loads slowly.",
      "- Refresh the page (Ctrl + Shift + R on a computer).\n- Check your internet; try mobile data instead of Wi-Fi.\n- Update your browser. Chrome, Edge, Firefox and Safari (latest versions) are supported.\n"
      "- Clear the site's cache / cookies, or open it in a private window.\n- On a phone, close and reopen the browser or app.\n\n"
      "Still broken? Contact support and tell us your **device, browser and a screenshot** of the error.", popular=True),
    A("update-browser", "technical", "Updating a web browser",
      "Old browsers can break the website; here is how to update.",
      "- **Chrome**: menu ⋮ → Help → About Google Chrome.\n- **Edge**: menu … → Help and feedback → About Microsoft Edge.\n- **Firefox**: menu ☰ → Help → About Firefox.\n"
      "- **Phone**: update the browser from Play Store / App Store."),
    A("voice-mic", "technical", "Microphone or camera not working",
      "Allow access in the browser for voice profile and video interviews.",
      "- Click the 🔒 lock icon next to the address bar → allow **Microphone** and **Camera**.\n- Close other apps using the camera (Zoom, Meet).\n"
      "- Voice profile works in **Chrome or Edge**."),
]


def topic_title(slug: str) -> str:
    return next((t["title"] for t in TOPICS if t["slug"] == slug), slug)
