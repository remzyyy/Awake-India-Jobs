"""Conversational assistant for Awake India Jobs.

It understands English, Hindi and Hinglish and answers from real data: jobs, companies, salary reports and the user's own profile,
plus a help library about the portal and general career advice. It remembers the last search, so follow-ups like "in Pune" work.
Open-ended questions it has no data for go to an LLM when OPENAI_API_KEY is set; otherwise it says what it can help with."""
import re
from typing import Optional

from sqlalchemy.orm import Session

from app import ai, insights
from app.core import settings
from app.models import Application, Company, Resume, User

STOP = set("the a an of in at for to is are me my i you your with and or on about tell show find give want need please can could would do does kya hai hain ka ki ke se mein me "
           "par pe ko aur mujhe batao bataiye dikhao chahiye kaisa kaisi kaise company companies reviews review rating info details".split())
JOB_NOUN = re.compile(r"\b(jobs?|openings?|vacanc\w+|hiring|naukri|naukriyan|positions?|roles?|internships?|freshers?|opportunit\w+|career)\b|नौकरी")
SEARCH_VERB = re.compile(r"\b(find|show|search|looking|look for|want|need|get|list|dikhao|dikha|batao|chahiye|dhundh\w*|khoj\w*|suggest|recommend)\b|दिखाओ|चाहिए|ढूंढ")
# Broad words people use for a role family -> the Job.category values set by app/job_categories.py
CATEGORY_WORDS = [
    (r"\bnon[- ]?it\b", None),  # handled separately: everything except Engineering & IT
    (r"\b(it|software|tech|technology|technical|computer|coding|programming|developer|developers)\b|आईटी|सॉफ्टवेयर", "Engineering & IT"),
    (r"\bdata (science|scientist|analyst|analytics|engineer\w*)\b|\banalytics\b", "Data & Analytics"),  # not "data entry"
    (r"\b(bpo|call ?cent(er|re)|customer (support|service|care)|telecaller)\b", "Customer Support"),
    (r"\b(teaching|teacher|teachers|tutor|faculty|lecturer)\b", "Teaching & Training"),
    (r"\b(healthcare|medical|hospital|nurse|nursing|pharma)\b", "Healthcare"),
    (r"\b(design|designer|designers|graphic)\b", "Design & Creative"),
    (r"\b(finance|accounts|accounting|accountant|banking)\b", "Finance & Accounts"),
    (r"\b(legal|lawyer|compliance)\b", "Legal & Compliance"),
    (r"\b(operations|logistics|warehouse|supply chain|back ?office)\b", "Operations & Logistics"),
]
# Words that say "I want a job" but are not search keywords
SEARCH_FILLER = STOP | set("kaha kahan hai hain naukri naukriyan job jobs opening openings vacancy vacancies fresher freshers portal kitni kitne koi available latest new "
                           "naya nayi naye de do dedo milegi milega milenge liye lie wale wali sabhi all any field sector area work home from site website list "
                           "opportunity opportunities position positions role roles hiring post posts current currently abhi today non".split())
COUNT_Q = re.compile(r"\b(how many|kitni|kitne|count|total|number of)\b.{0,30}\b(jobs?|openings?|vacanc\w+|naukri\w*|companies)\b|\b(jobs?|openings?|naukri\w*)\b.{0,20}\b(kitni|kitne|how many)\b")
TITLE_WORDS = re.compile(r"\b(developer|engineer|analyst|designer|manager|tester|intern|scientist|architect|consultant|executive|accountant|writer|marketer|programmer|administrator)\b")


def _hi(text: str) -> bool:
    low = text.lower()
    if any("\u0900" <= ch <= "\u097F" for ch in text):
        return True
    return sum(1 for w in re.findall(r"[a-z]+", low) if w in insights.HI_WORDS or w in {"kya", "kaise", "kaisa", "kaisi", "karu", "karun", "karo", "dikhao", "batao", "chahiye", "naukri", "kitni", "kitna", "mujhe", "hoga", "sakta", "sakti", "sakte", "kahan", "kyun", "kab", "karein", "karna", "kare", "kijiye", "hota", "hoti", "milta", "milti", "kuch", "koi", "yeh", "wo", "woh", "chahiye", "dekhna", "banau", "banaye", "bataye"}) >= 2


TYPO_VOCAB = ["fresher", "freshers", "opening", "openings", "vacancy", "vacancies", "internship", "internships", "salary", "company", "companies",
              "experience", "developer", "engineer", "remote", "naukri", "interview", "resume", "hiring", "positions", "chahiye", "dikhao", "batao"]


REAL_WORDS = {"remove", "removed", "removing", "review", "reviews", "recent", "report", "reports", "reset", "refine", "resign", "result", "results", "rename",
              "remotely", "salaries", "engine", "engines", "engineering", "develop", "developed", "development", "experienced", "experiences", "intern",
              "interns", "internet", "opened", "opener", "openly", "fresh", "freshly", "fresher's", "company's", "position", "vacant", "hire", "hired",
              "batch", "batches", "dikha", "chahte", "chahta", "chahti", "naukriyan", "positive", "possible", "posting", "postings"}


def _apply_category(f: dict, low: str) -> None:
    """Turn broad words ("IT", "software", "BPO", "non-IT") into the category filter, and drop filler words from the keyword search."""
    if "experience" not in f and re.search(r"फ्रेशर|फ्रेशर्स|नए लोग|बिना अनुभव", low):
        f["experience"] = 0
    if re.search(CATEGORY_WORDS[0][0], low):
        f["exclude_category"] = "Engineering & IT"
        low = re.sub(CATEGORY_WORDS[0][0], " ", low)
    else:
        for pat, cat in CATEGORY_WORDS[1:]:
            if re.search(pat, low):
                f["category"] = cat
                break
    cat_rx = [re.compile(p) for p, _ in CATEGORY_WORDS]
    if f.get("q"):
        words = [w for w in f["q"].split() if w.lower() not in SEARCH_FILLER
                 and not ((f.get("category") or f.get("exclude_category")) and any(r.search(w.lower()) for r in cat_rx))]
        if words:
            f["q"] = " ".join(words)
        else:
            f.pop("q")
    if f.get("category") and f.get("skills"):  # "sales"/"accounting" as a skill is covered by the category
        rest = [s for s in f["skills"] if not any(r.search(s) for r in cat_rx)]
        if rest:
            f["skills"] = rest
        else:
            f.pop("skills")


def count_reply(db: Session, hi: bool) -> dict:
    """Live numbers from the job database: total open jobs, fresher, remote and the biggest role families."""
    from sqlalchemy import func

    from app.models import Job
    from app.routers.jobs import public_jobs

    base = public_jobs(db)
    total = base.count()
    fresher = base.filter(Job.exp_min <= 0).count()
    remote = base.filter(Job.work_mode == "Remote").count()
    cats = base.with_entities(Job.category, func.count(Job.id)).group_by(Job.category).order_by(func.count(Job.id).desc()).limit(6).all()
    companies = base.with_entities(func.count(func.distinct(Job.company_id))).scalar() or 0
    lines = "\n".join(f"- **{c or 'Other'}**: {n}" for c, n in cats)
    en = (f"Right now the portal has **{total} open jobs** from **{companies} companies**.\n- Fresher (0 years) jobs: **{fresher}**\n- Remote jobs: **{remote}**\n\n"
          f"Biggest role families:\n{lines}\n\nAsk me, for example: *fresher IT jobs in Pune*.")
    hin = (f"Abhi portal par **{companies} companies** ki **{total} open jobs** hain.\n- Fresher (0 saal) jobs: **{fresher}**\n- Remote jobs: **{remote}**\n\n"
           f"Sabse zyada jobs in fields mein:\n{lines}\n\nPucho, jaise: *Pune mein fresher IT jobs*.")
    return {"reply": T(hi, en, hin), "suggestions": ["Fresher IT jobs", "Remote jobs for freshers", "Non-IT jobs for freshers"]}


def _fix_typos(text: str) -> str:
    """Correct misspelt intent words (e.g. 'frehsers' -> 'freshers', 'openening' -> 'openings') so job searches still work.
    Only latin words of 5+ letters that are close to a known word are changed; names and skills are left alone."""
    import difflib

    def fix(m):
        w = m.group(0)
        lw = w.lower()
        if len(lw) < 5 or lw in TYPO_VOCAB or lw in REAL_WORDS:
            return w
        best = difflib.get_close_matches(lw, TYPO_VOCAB, n=1, cutoff=0.8)
        return best[0] if best else w
    return re.sub(r"[A-Za-z]+", fix, text)


QUESTION_FILLER = re.compile(r"\b(what|who|whom|which|where|when|why|how|is|are|was|were|the|a|an|does|do|did|mean|means|meaning|define|definition|explain|tell|me|about|please|"
                             r"kya|kaun|kon|kaha|kahan|kab|kyu|kyun|kaise|hai|hain|tha|thi|hota|hoti|matlab|ka|ki|ke|ko|baare|bare|mein|me|batao|bataiye|samjhao|btao)\b|[?.!,]", re.I)
HI_FILLER = {"क्या", "कौन", "कहाँ", "कहां", "कब", "क्यों", "कैसे", "है", "हैं", "था", "थी", "थे", "होता", "होती", "मतलब", "का", "की", "के", "को", "बारे", "में",
             "बताओ", "बताइए", "बताइये", "समझाओ", "मुझे", "हम"}


def _wiki(text: str, hi: bool) -> Optional[str]:
    """Free fallback for general questions when no AI key is set: a short summary from Wikipedia (Hindi Wikipedia for Devanagari questions)."""
    import httpx

    deva = any("\u0900" <= ch <= "\u097F" for ch in text)
    if deva:
        topic = " ".join(w for w in re.sub(r"[?।!,.]", " ", text).split() if w not in HI_FILLER)
    else:
        topic = re.sub(r"\s+", " ", QUESTION_FILLER.sub(" ", text)).strip()
    if len(topic) < 2:
        return None
    host = "hi.wikipedia.org" if deva else "en.wikipedia.org"
    try:
        with httpx.Client(timeout=8, follow_redirects=True, headers={"User-Agent": "AwakeIndiaJobs/1.0 (support@awake.in)"}) as c:
            s = c.get(f"https://{host}/w/api.php", params={"action": "query", "list": "search", "srsearch": topic, "format": "json", "srlimit": 1}).json()
            hits = s.get("query", {}).get("search", [])
            if not hits:
                return None
            title = hits[0]["title"]
            p = c.get(f"https://{host}/w/api.php", params={"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1, "redirects": 1, "titles": title, "format": "json"}).json()
            page = next(iter(p.get("query", {}).get("pages", {}).values()), {})
            extract = re.sub(r"\s*\([^()]*\)", "", (page.get("extract") or "")).strip()
    except Exception:
        return None
    if len(extract) < 40:
        return None
    sentences = re.split(r"(?<=[.।!?])\s+", extract)
    summary = " ".join(sentences[:3])[:700]
    url = f"https://{host}/wiki/" + title.replace(" ", "_")
    if deva:
        tail = f"स्रोत: [विकिपीडिया]({url})"
    elif hi:
        tail = f"Source: [Wikipedia]({url}). Hindi mein jawab ke liye sawal Hindi lipi (हिंदी) mein pucho."
    else:
        tail = f"Source: [Wikipedia]({url})"
    return f"**{title}**\n{summary}\n\n{tail}"


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower().replace("&", "and"))


# ----------------------------------------------------------------------------------------------- help library
def kb(k, en, hi, sug=()):
    return {"keys": re.compile(k, re.I), "en": en, "hi": hi, "sug": list(sug)}


KB = [
    kb(r"\b(how|kaise).{0,25}\b(apply|applying)\b|\bapply (kaise|karna|for a job)|\bapplication (kaise|process)", 
       "**How to apply**\n- Open a job and press **Apply now**.\n- Before your first application, complete at least **40% of your profile** and add **3 skills**.\n- You can apply to **10 jobs in 24 hours**, so choose the ones you like most.\n- You can also apply on WhatsApp: turn it on in Settings, then send `APPLY <job number>`.",
       "**Apply kaise karein**\n- Job kholo aur **Apply now** dabao.\n- Pehli application se pehle profile **40%** complete karo aur **3 skills** jodo.\n- 24 ghante mein **10 jobs** tak apply kar sakte ho.\n- WhatsApp se bhi apply ho sakta hai: Settings mein WhatsApp on karo, phir `APPLY <job number>` bhejo.",
       ["Complete my profile", "Find jobs for me"]),
    kb(r"\b(upload|add|attach).{0,15}resume|\bresume (upload|parse)|\bcv (upload|kaise)|resume kaise (upload|dalu|daalu)",
       "**Upload your resume**\n- Go to **Profile → Resume** and upload a PDF or DOCX (up to 5 MB).\n- We read it and offer to fill your profile. Press **Fill profile** to accept.\n- No resume? Use the **🎤 Speak** tab and we will write one from what you say.",
       "**Resume upload karein**\n- **Profile → Resume** mein PDF ya DOCX (5 MB tak) upload karo.\n- Hum usse padhkar profile bharne ka option dete hain: **Fill profile** dabao.\n- Resume nahi hai? **🎤 Speak** tab mein bolo, hum resume bana denge.",
       ["Resume tips", "Build profile by speaking"]),
    kb(r"\b(speak|voice|bol(kar|na)?)\b.{0,30}\b(profile|resume)|\bvoice (profile|input)|profile bol",
       "**Build your profile by speaking**\nOpen **Profile → 🎤 Speak**, choose Hindi/Hinglish or English, tap the mic and tell us your name, city, education, skills, experience and projects. We make a draft you can edit, and a resume (DOCX). Works best in Chrome or Edge.",
       "**Bolkar profile banayein**\n**Profile → 🎤 Speak** kholo, Hindi/Hinglish ya English chuno, mic dabao aur naam, shehar, padhai, skills, experience aur projects batao. Hum draft banate hain jo aap badal sakte ho, saath mein resume (DOCX) bhi. Chrome ya Edge mein sabse acha chalta hai.",
       ["Resume tips"]),
    kb(r"\b(profile|resume).{0,20}\b(tips?|improve|better|strong|weak)\b|\bimprove (my )?(profile|resume)\b|resume (tips|kaise (acha|badhiya|sudhare))",
       "", "", []),  # personalised in code
    kb(r"\b(job )?alerts?\b|\bnotify me\b|\balert (kaise|lagao)",
       "**Job alerts**\nOpen **Job alerts** from your profile menu and set keywords, city, work mode and minimum pay. We notify you in the portal, by email and on WhatsApp when a matching job is posted.",
       "**Job alerts**\nProfile menu se **Job alerts** kholo aur keywords, shehar, work mode aur minimum pay set karo. Naya matching job aate hi portal, email aur WhatsApp par bata denge.",
       ["Set up WhatsApp"]),
    kb(r"\bwhats ?app\b|\bwa\b updates?",
       "**WhatsApp**\nIn **Settings → WhatsApp** add your mobile number and turn on updates. You then get status changes, interview reminders and job alerts. Commands: `JOBS python pune`, `APPLY 12`, `STATUS`, `STOP`. (Real delivery needs the portal's WhatsApp Business account to be connected by the admin.)",
       "**WhatsApp**\n**Settings → WhatsApp** mein mobile number daalo aur updates on karo. Status change, interview reminder aur job alerts WhatsApp par aayenge. Commands: `JOBS python pune`, `APPLY 12`, `STATUS`, `STOP`. (Asli messages tab jaate hain jab admin WhatsApp Business account jod de.)",
       ["Job alerts"]),
    kb(r"\bsave(d)? jobs?\b|\bbookmark|not interested|\bhide (a )?job|thumbs?",
       "**Save or hide jobs**\nTap the bookmark on a job to save it (see **Saved jobs** in the top bar). Tap the thumbs-down to hide a job you do not want, and we will stop showing it.",
       "**Job save ya hide karein**\nJob par bookmark dabao to save ho jayegi (**Saved jobs** top bar mein). Thumbs-down dabao to wo job dikhna band ho jayegi.", []),
    kb(r"match (score|percent|%)|how .{0,20}match|why .{0,15}match|\bmatch kaise",
       "**How the match % works**\n- **50%** your skills vs the job's skills\n- **25%** how close your headline, summary and experience are to the job text\n- **15%** experience fit\n- **10%** location\nOpen any job to see the **because** section and what adding missing skills would do, with free learning links.",
       "**Match % kaise banta hai**\n- **50%** aapki skills vs job ki skills\n- **25%** aapki headline, summary aur experience job se kitni milti hai\n- **15%** experience\n- **10%** location\nKoi bhi job kholo, **because** section mein dikhega kyun, aur missing skills jodne par kitna badhega, free learning links ke saath.",
       ["Which skills should I learn?"]),
    kb(r"reply (time|score)|ghost|slow to reply|response (rate|score|time)|recruiter(s)? (not )?repl",
       "**Employer reply score**\nEvery company shows its average reply time and the % of applications that got any reply. Companies that rarely reply are marked **Slow to reply** and rank lower in search, and they cannot buy top placement.",
       "**Employer reply score**\nHar company ka average reply time aur kitne % applications ko jawab mila, dikhta hai. Jo companies jawab nahi deti unpar **Slow to reply** lagta hai, wo search mein neeche jaati hain aur paise dekar bhi upar nahi aa sakti.", []),
    kb(r"reject(ed|ion)?|why (was i|did they) reject|feedback",
       "**Rejections**\nWhen a recruiter rejects you they must choose a reason (skills, experience, position filled, other) and you get a short AI tip on how to improve. See it under **My applications**.",
       "**Rejection**\nRecruiter reject karte waqt kaaran chunta hai (skills, experience, position filled, other) aur aapko improve karne ka chhota AI tip milta hai. **My applications** mein dekho.", []),
    kb(r"\binterviews?\b.{0,30}\b(schedule|confirm|reschedule|reminder|calendar|slot)|\b(schedule|confirm|reschedule)\b.{0,20}\binterview",
       "**Interviews**\nWhen a recruiter invites you, open **Interviews**, pick one of the proposed times, or ask for a different time. If the interview is a **video call on this website**, a **Join video interview** button appears 15 minutes before the start. You get reminders 24 hours and 1 hour before (India time), and can add the interview to Google Calendar or download an .ics file for Apple/Outlook.",
       "**Interviews**\nRecruiter invite bheje to **Interviews** kholo, diye hue time mein se ek chuno ya dusra time maango. 24 ghante aur 1 ghante pehle reminder aata hai (IST). Google Calendar mein add ya .ics download kar sakte ho.", []),
    kb(r"referral|alumni|refer me",
       "**Referrals from alumni**\nAdd your **college** in Profile details. On a job page you will see alumni of your college who work at that company and offered referrals. Press **Ask for referral**. If they accept, apply and the recruiter sees **Referred by**. You can also tick **I can refer alumni** to help others.",
       "**Alumni referral**\nProfile details mein apna **college** daalo. Job page par aapke college ke alumni dikhenge jo us company mein hain aur referral dene ko ready hain. **Ask for referral** dabao. Accept karein to apply karo, recruiter ko **Referred by** dikhega.", []),
    kb(r"verified skills?|github|portfolio badge|prove (my )?skills",
       "**Verified skills (GitHub)**\nIn **Profile details → Projects and portfolio** press *Get my code*, paste it in your GitHub bio, then Verify. Skills proven by your repos get a **Verified skills** badge and you get a project score that recruiters see.",
       "**Verified skills (GitHub)**\n**Profile details → Projects and portfolio** mein *Get my code* dabao, code apne GitHub bio mein daalo, phir Verify. Jin skills ka saboot aapke repos mein hai unpar **Verified skills** badge lagta hai.", []),
    kb(r"privacy|hide my profile|who can see|delete (my )?(account|data)|download my data|data delete|export",
       "**Privacy**\nIn **Settings** you control who sees you: hide your profile from employers, hide your photo, stop recruiters from messaging first, and hide from specific companies (your current employer is hidden automatically). You can also download all your data or delete your account permanently.",
       "**Privacy**\n**Settings** mein aap decide karte ho kaun dekhe: profile employers se chhupao, photo chhupao, recruiter ko pehle message karne se roko, kisi company se chhupao (current employer apne aap chhup jata hai). Apna data download ya account delete bhi kar sakte ho.", []),
    kb(r"\b(otp|forgot|reset|can'?t (log ?in|sign ?in)|password)\b",
       "**Sign in or password problems**\nChoose **Email OTP** on the sign-in page: we email a 6-digit code (valid 10 minutes) and you are in. After signing in you can set a new password in **Settings**.",
       "**Login ya password problem**\nSign-in page par **Email OTP** chuno: 6 ank ka code email par aayega (10 minute valid). Login ke baad **Settings** mein naya password set kar sakte ho.", []),
    kb(r"\b(post|posting|create|add)\b.{0,15}\bjobs?\b|\bhow (do i |to )?hire\b|employer|recruiter account|job post kaise",
       "**Post a job (employers)**\n1. Choose **Employers / Post Job** and create an employer account.\n2. Fill the steps: job basics, hiring details, description, pay and benefits, review.\n3. When you press **Confirm** the job goes **live right away** for candidates. **Pay is required**, and posts that look like scams are stopped automatically.\n4. After publishing you can optionally sponsor the job.",
       "**Job post kaise karein (employers)**\n1. **Employers / Post Job** par employer account banao.\n2. Steps bharo: job basics, hiring details, description, pay aur benefits, review.\n3. **Confirm** dabate hi job **turant live** ho jati hai. **Pay dena zaroori hai**, aur scam jaisi posts apne aap rok di jaati hain.\n4. Publish ke baad chaho to job sponsor kar sakte ho.", []),
    kb(r"blind (screen|hiring|mode)|hide (the )?(name|photo|college)|unbiased",
       "**Blind screening (recruiters)**\nTurn on **Blind screening** in a job's pipeline. Applicants show as *Candidate #…* with skills, projects and experience only. Name, photo, email, college and resume are revealed when you shortlist.",
       "**Blind screening (recruiters)**\nJob ke pipeline mein **Blind screening** on karo. Applicants *Candidate #…* ke naam se skills, projects aur experience ke saath dikhte hain. Shortlist karte hi naam, photo, email, college aur resume khul jate hain.", []),
    kb(r"sponsor|promote|boost (a )?job|promoted",
       "**Sponsored jobs**\nAfter publishing, press **Promote** in My jobs and pick Basic, Standard or Premium. Sponsored jobs are ranked higher and carry a **Sponsored** label. Billing is a demo right now (no money is charged). Companies that are slow to reply cannot get top placement.",
       "**Sponsored jobs**\nPublish ke baad My jobs mein **Promote** dabao aur Basic, Standard ya Premium chuno. Sponsored jobs upar dikhti hain aur unpar **Sponsored** label lagta hai. Abhi billing demo hai (paise nahi kate).", []),
    kb(r"salary guide|share (my )?salary|crowd|anonymous salary",
       "**Salary guide**\nThe **Salary guide** page shows pay by job title from live jobs and anonymous reports from people. You can share your own salary there (nobody sees who wrote it).",
       "**Salary guide**\n**Salary guide** page par job title ke hisaab se pay dikhta hai (live jobs aur logon ki anonymous reports se). Apni salary bhi share kar sakte ho, kisi ko pata nahi chalta kisne likhi.", ["Python developer salary in Pune"]),
    kb(r"roadmap|career plan|become a|how (do i|to) become|kaise bane|6[- ]month",
       "**Career roadmap**\nOpen **Career roadmap** from your profile menu, enter a target role such as *Senior Backend Engineer*, and get a 6-month plan: skills to learn with free links, a portfolio project, interview prep and referrals.",
       "**Career roadmap**\nProfile menu se **Career roadmap** kholo, target role daalo (jaise *Senior Backend Engineer*) aur 6 mahine ka plan pao: seekhne wali skills (free links), portfolio project, interview prep aur referrals.", []),
    kb(r"\bfree\b|\bcost\b|\bcharges?\b|\bprice|paise lagte|kitne paise|is it free",
       "Using the portal as a job seeker is **free**. Employers can post jobs and only pay if they choose to sponsor a job (billing is a demo for now).",
       "Job seeker ke liye portal **free** hai. Employers job post kar sakte hain, paise tab lagte hain jab wo job sponsor karna chahein (abhi billing demo hai).", []),
    kb(r"scam|fraud|fake (job|company|offer)|pay (money|fees?) (for|to get)|registration fee|security deposit|\bcheat",
       "**Stay safe**\nA real employer never asks you to pay for a job, interview, training or a security deposit. Be careful with offers that ask you to chat only on WhatsApp/Telegram or promise very high pay for easy work. We flag postings with these signs and admins remove them. If you see a suspicious job, do not pay, and tell us.",
       "**Safe rahein**\nAsli employer job, interview, training ya security deposit ke liye paise nahi maangta. Jo offer sirf WhatsApp/Telegram par baat kare ya aasaan kaam ke bahut zyada paise ka vaada kare, usse bacho. Hum aise jobs flag karte hain aur admin hata deta hai. Shak ho to paise mat do.", []),
    kb(r"fresher|no experience|first job|college (student|graduate)|just graduated|naya graduate|pehli job",
       "**Tips for freshers**\n- Build **2-3 small projects** and put them on GitHub (then verify GitHub here).\n- Add an **Internship/Fresher** filter in job search and set alerts.\n- Keep your resume to **1 page** with skills, projects and education.\n- Apply to roles with a **60%+ match** and ask college alumni for referrals.\nTell me your skills and I will show matching jobs.",
       "**Freshers ke liye tips**\n- **2-3 chhote projects** banao aur GitHub par daalo (phir yahan GitHub verify karo).\n- Job search mein **Fresher/Internship** filter lagao aur alerts set karo.\n- Resume **1 page** ka rakho: skills, projects, education.\n- **60%+ match** wali jobs par apply karo aur college alumni se referral maango.\nApni skills batao, main matching jobs dikha dunga.",
       ["Show fresher jobs", "Build profile by speaking"]),
    kb(r"interview (tips?|prep|preparation|questions)|prepare for (an )?interview|crack (the )?interview|interview kaise",
       "**Interview tips**\n- Research the company: read its page and reviews here.\n- Prepare a 60-second intro: who you are, your best project, why this role.\n- Use **STAR** for stories: Situation, Task, Action, Result (with numbers).\n- Revise the skills listed in the job, and practise 2-3 problems a week.\n- Have 2 questions ready for them, and test your internet/link 10 minutes early.",
       "**Interview tips**\n- Company ke baare mein padho: iska page aur reviews yahan dekho.\n- 60 second ka intro tayyar rakho: aap kaun, best project, ye role kyun.\n- Kahaniyaan **STAR** mein batao: Situation, Task, Action, Result (numbers ke saath).\n- Job mein likhi skills revise karo, hafte mein 2-3 problems practise karo.\n- Unse poochne ke 2 sawal rakho, aur link/internet 10 minute pehle check karo.", []),
    kb(r"negotiat|salary hike|hike kaise|ask for (a )?(raise|more)|counter offer",
       "**Salary negotiation**\n- Check the **Salary guide** for the market range of your role and city.\n- Let them name a number first if you can. Then answer with a range whose **lowest** number you would happily accept.\n- Talk about the value you bring (projects, results), not personal needs.\n- Compare the whole offer: variable pay, joining bonus, notice buyout, growth.\n- Be polite and get the final offer in writing.",
       "**Salary negotiation**\n- **Salary guide** mein apne role aur shehar ki market range dekho.\n- Ho sake to pehle unhe number batane do. Phir ek range batao jiska **sabse chhota** number aapko manzoor ho.\n- Apni value (projects, results) par baat karo, zaruratein nahi.\n- Poora offer compare karo: variable, joining bonus, notice buyout, growth.\n- Politely baat karo aur final offer likhit mein lo.", ["Python developer salary in Pune"]),
    kb(r"notice period|resign|switch (jobs?|career|company)|job (change|switch)|career change|naukri badal",
       "**Switching jobs**\n- Search while employed and use **Settings → hide from companies** to keep your current employer from seeing you.\n- Do not resign before you have a written offer.\n- Ask the new company about **notice buyout** if your notice is long.\n- For a career change, try the **Career roadmap** and build one project in the new field first.",
       "**Job change**\n- Naukri karte hue dhundo aur **Settings → hide from companies** se current employer se profile chhupao.\n- Likhit offer milne se pehle resign mat karo.\n- Notice lamba ho to nayi company se **notice buyout** ke baare mein pucho.\n- Career change ke liye **Career roadmap** try karo aur naye field mein pehle ek project banao.", []),
    kb(r"cover (letter|note)|resume (format|length|pages)|ats\b",
       "**Resume basics**\n- 1 page for under 5 years of experience, 2 pages after that.\n- Put skills and your best projects near the top, with numbers (for example *cut load time by 40%*).\n- Use a plain format (no tables or images) so ATS software can read it.\n- Add your GitHub/LinkedIn links.\nIn **Profile → Resume** I can read your resume and give specific tips.",
       "**Resume basics**\n- 5 saal se kam experience ho to 1 page, uske baad 2 page.\n- Skills aur best projects upar rakho, numbers ke saath (jaise *load time 40% kam kiya*).\n- Simple format rakho (table ya image nahi) taaki ATS padh sake.\n- GitHub/LinkedIn link daalo.", []),
    kb(r"work from home|\bwfh\b|remote work|ghar se kaam",
       "For work-from-home roles use the **Remote** filter in job search, or ask me, for example: *remote Python jobs above 10 LPA*.",
       "Work from home ke liye job search mein **Remote** filter lagao, ya mujhse pucho: *remote Python jobs above 10 LPA*.", ["Show remote jobs"]),
]

GLOSSARY = [
    (r"\bctc\b", "**CTC** (Cost to Company) is the total yearly amount the company spends on you: fixed salary + bonus/variable + PF + insurance and other benefits. Your **in-hand** salary is lower, because PF, tax and deductions are removed.",
     "**CTC** (Cost to Company) company ka aap par kul saalana kharch hai: fixed salary + bonus/variable + PF + insurance aadi. **In-hand** salary isse kam hoti hai kyunki PF aur tax kat jaate hain."),
    (r"\blpa\b", "**LPA** means *lakhs per annum*, the yearly pay in lakh rupees. 12 LPA = ₹12,00,000 a year, about ₹1 lakh a month before deductions.",
     "**LPA** matlab *lakhs per annum*, yaani saal ki salary lakh mein. 12 LPA = ₹12,00,000 saal, lagbhag ₹1 lakh mahina (deductions se pehle)."),
    (r"in[- ]hand", "**In-hand salary** is what reaches your bank account each month after PF, professional tax, income tax and other deductions. It is usually 70-85% of the monthly CTC.",
     "**In-hand salary** wo hai jo har mahine bank account mein aati hai, PF, tax aur deductions ke baad. Ye aam taur par monthly CTC ka 70-85% hoti hai."),
    (r"notice period", "**Notice period** is the time you must keep working after you resign (commonly 30-90 days). Some companies allow a **buyout** where you pay or they waive part of it. Ask about it before joining.",
     "**Notice period** wo samay hai jab resign ke baad bhi kaam karna padta hai (aam taur par 30-90 din). Kuch companies **buyout** allow karti hain. Join karne se pehle pooch lo."),
    (r"\bprobation", "**Probation** is the first few months (often 3-6) when the company checks if you are a good fit. Notice is usually shorter and some benefits may start later.",
     "**Probation** shuru ke kuch mahine (aam taur par 3-6) hote hain jab company dekhti hai aap fit ho ya nahi. Notice aam taur par chhota hota hai."),
    (r"service (agreement|bond)|\bbond\b", "A **service bond** is an agreement that you will stay for a fixed time or repay money. Read it carefully, check the amount and the time, and ask for it in writing before you sign.",
     "**Service bond** ek agreement hai ki aap tay samay tak rukoge ya paise wapas doge. Dhyan se padho, amount aur samay dekho aur sign se pehle likhit mein lo."),
    (r"\b(pf|provident fund|epf)\b", "**PF (Provident Fund)** is a retirement saving. Both you and the employer put in about 12% of basic pay each month. You can withdraw it when you leave a job or retire, under EPFO rules.",
     "**PF (Provident Fund)** retirement ki bachat hai. Aap aur employer dono basic pay ka lagbhag 12% har mahine jama karte hain. Naukri chhodne ya retirement par EPFO ke niyam se nikal sakte ho."),
    (r"\bgratuity\b", "**Gratuity** is a lump sum an employer pays after you complete at least 5 years with the company, based on your last basic salary and years of service.",
     "**Gratuity** wo rakam hai jo employer 5 saal poore karne par ek saath deta hai, aapki aakhri basic salary aur saalon ke hisaab se."),
    (r"\bats\b|applicant tracking", "**ATS** (Applicant Tracking System) is software that scans resumes and ranks them against the job. Use plain formatting, include the job's keywords honestly, and avoid tables, images and fancy columns.",
     "**ATS** (Applicant Tracking System) software hai jo resume scan karke job se match karta hai. Simple format rakho, job ke keywords imaandaari se daalo, table ya image mat lagao."),
    (r"machine learning|\bml\b", "**Machine learning** is teaching computers to find patterns in data so they can predict or decide without hand-written rules, for example spam filters or recommendations. Typical skills: Python, statistics, pandas, scikit-learn, TensorFlow or PyTorch.",
     "**Machine learning** mein computer ko data se patterns seekhna sikhaya jata hai taaki wo bina rules likhe predict kar sake, jaise spam filter ya recommendations. Skills: Python, statistics, pandas, scikit-learn, TensorFlow ya PyTorch."),
    (r"data science|data scientist", "**Data science** means using statistics, programming and machine learning to find insights in data. A data scientist usually knows Python or R, SQL, statistics and visualisation. A **data analyst** focuses more on SQL, Excel and dashboards.",
     "**Data science** mein statistics, programming aur machine learning se data se insights nikalte hain. Data scientist ko Python/R, SQL, statistics aana chahiye. **Data analyst** SQL, Excel aur dashboards par zyada kaam karta hai."),
    (r"\bdevops\b", "**DevOps** joins development and operations: automating build, testing, deployment and monitoring. Common tools: Git, Docker, Kubernetes, Jenkins/GitHub Actions, Terraform and a cloud such as AWS or Azure.",
     "**DevOps** mein development aur operations jude hote hain: build, testing, deployment aur monitoring ko automate karna. Tools: Git, Docker, Kubernetes, Jenkins/GitHub Actions, Terraform aur AWS/Azure."),
    (r"full[- ]?stack", "A **full-stack developer** builds both the front end (what users see: HTML, CSS, JavaScript, React) and the back end (servers, databases, APIs: Node.js, Python, Java, SQL).",
     "**Full-stack developer** front end (HTML, CSS, JavaScript, React) aur back end (server, database, API: Node.js, Python, Java, SQL) dono banata hai."),
    (r"\bapi\b", "An **API** (Application Programming Interface) lets one program talk to another, for example your app asking a server for data in a fixed format (usually JSON over HTTP).",
     "**API** ek tareeka hai jisse ek program doosre se baat karta hai, jaise aapka app server se tay format (aam taur par JSON, HTTP) mein data maangta hai."),
    (r"cyber ?security|ethical hack", "**Cybersecurity** protects systems and data from attacks. Roles include security analyst, penetration tester and SOC analyst. Skills: networking, Linux, Python, security tools and certifications like CEH or Security+.",
     "**Cybersecurity** systems aur data ko attacks se bachata hai. Roles: security analyst, penetration tester, SOC analyst. Skills: networking, Linux, Python, security tools aur CEH/Security+ jaise certificates."),
    (r"\bcloud\b|\baws\b|\bazure\b", "**Cloud computing** means renting servers and services over the internet (AWS, Azure, Google Cloud) instead of owning hardware. Jobs: cloud engineer, DevOps, solutions architect.",
     "**Cloud computing** mein hardware kharidne ke bajaye internet par servers aur services kiraye par lete hain (AWS, Azure, Google Cloud). Jobs: cloud engineer, DevOps, solutions architect."),
    (r"\bstar\b method|star format", "**STAR** is a way to answer interview questions: Situation, Task, Action, Result. Keep it to about 2 minutes and finish with a number or a clear result.",
     "**STAR** interview jawab dene ka tareeka hai: Situation, Task, Action, Result. Lagbhag 2 minute mein khatam karo aur number ya saaf result par rukho."),
]

CAPS_EN = ("I can help you with:\n- **Jobs**: *remote Python jobs above 12 LPA*, *fresher jobs in Pune*\n- **Companies**: *tell me about TCS*, *is Infosys good?*\n- **Salary**: *Java developer salary in Bengaluru*\n"
           "- **Your account**: *my applications*, *what skills should I learn*, *improve my profile*\n- **Using the portal**: *how do I apply*, *how do I post a job*\n- **Career advice**: resume, interview and salary negotiation tips\nHinglish is fine too.")
CAPS_HI = ("Main in cheezon mein madad kar sakta hoon:\n- **Jobs**: *remote Python jobs above 12 LPA*, *Pune mein fresher jobs*\n- **Companies**: *TCS ke baare mein batao*, *Infosys kaisi company hai*\n- **Salary**: *Java developer salary Bengaluru*\n"
           "- **Aapka account**: *meri applications*, *kaun si skill seekhu*, *profile improve karo*\n- **Portal use**: *apply kaise karein*, *job post kaise karein*\n- **Career advice**: resume, interview aur salary negotiation tips")
SUGGEST_DEFAULT = ["Find remote Python jobs above 12 LPA", "Tell me about TCS", "Python developer salary in Pune", "How do I apply for a job?", "Interview tips"]


def T(hi: bool, en: str, hin: str) -> str:
    return hin if hi else en


# ----------------------------------------------------------------------------------------------- data helpers
def _filters_text(f: dict) -> str:
    parts = []
    if f.get("skills"):
        parts.append(", ".join(f["skills"]))
    if f.get("q"):
        parts.append(f["q"])
    if f.get("work_mode"):
        parts.append(f["work_mode"].lower())
    if f.get("category"):
        parts.append({"Engineering & IT": "IT"}.get(f["category"], f["category"]))
    if f.get("exclude_category"):
        parts.append("non-IT")
    if f.get("experience") is not None:
        parts.append("fresher" if f["experience"] == 0 else f"{f['experience']:g}+ years")
    parts.append("jobs")
    if f.get("location"):
        parts.append("in " + f["location"])
    if f.get("min_salary") is not None:
        parts.append(f"above {f['min_salary']:g} LPA")
    return " ".join(parts)


def _slim(job: dict) -> dict:
    return {k: job.get(k) for k in ("id", "title", "location", "work_mode", "salary_min", "salary_max", "job_type", "job_types", "company", "match", "sponsored", "posted_at", "skills")}


def find_company(db: Session, text: str, whole: bool):
    """The listed company named in the text (longest name wins). With whole=False a name must be 3+ characters."""
    words = re.findall(r"[A-Za-z0-9&.'\u0900-\u097F]+", text)
    rows = db.query(Company.id, Company.name, Company.aliases).filter(Company.status == "approved").all()
    names = {}
    for cid, name, aliases in rows:
        for n in [name] + [a for a in (aliases or "").split(",") if a.strip()]:
            names.setdefault(_norm(n), (cid, name))
    best = None
    for size in range(min(5, len(words)), 0, -1):
        for i in range(len(words) - size + 1):
            key = _norm(" ".join(words[i:i + size]))
            if len(key) >= 2 and key in names and not (size == 1 and words[i].lower() in STOP):
                if whole and size != len(words):
                    continue
                if best is None or len(key) > best[0]:
                    best = (len(key), names[key])
        if best:
            break
    return best[1] if best else None


def company_reply(db: Session, cid: int, hi: bool) -> dict:
    from app.routers.companies import company_card

    c = db.get(Company, cid)
    card = company_card(db, c)
    bits = [f"**{c.name}**" + (f" ({c.sector})" if c.sector else "")]
    info = " · ".join(x for x in [c.industry, c.location, f"{c.size} employees" if c.size else ""] if x)
    if info:
        bits.append(info)
    if card["review_count"]:
        bits.append(T(hi, f"Rating **{card['rating']}/5** from {card['review_count']} review(s).", f"Rating **{card['rating']}/5**, {card['review_count']} review(s) par."))
    else:
        bits.append(T(hi, "No reviews yet. You can be the first to write one.", "Abhi tak koi review nahi hai. Aap pehla review likh sakte ho."))
    r = card["response"]
    if r:
        d = r["avg_reply_days"]
        bits.append(T(hi, f"Replies to applicants in about **{d:g} day(s)**, and **{r['response_rate']}%** of applications got a reply." + (" It is marked **slow to reply**." if r["slow"] else ""),
                      f"Applicants ko lagbhag **{d:g} din** mein jawab deti hai aur **{r['response_rate']}%** applications ko jawab mila." + (" Ise **slow to reply** mark kiya gaya hai." if r["slow"] else "")) if d is not None
                    else T(hi, f"Only **{r['response_rate']}%** of applications got a reply.", f"Sirf **{r['response_rate']}%** applications ko jawab mila."))
    if card["open_jobs"]:
        bits.append(T(hi, f"**{card['open_jobs']} open job(s)** on the portal right now.", f"Portal par abhi **{card['open_jobs']} open job(s)** hain."))
    if not card["claimed"]:
        bits.append(T(hi, "This is a public listing, so details may be incomplete.", "Ye public listing hai, isliye details adhoori ho sakti hain."))
    sug = [T(hi, f"Jobs at {c.name}", f"{c.name} mein jobs"), T(hi, f"Interview tips", "Interview tips")]
    return {"reply": "\n".join(bits), "companies": [card], "suggestions": sug}


def salary_reply(db: Session, text: str, hi: bool) -> Optional[dict]:
    from app.routers.features import benchmark

    f = ai.parse_query(text)
    low = re.sub(r"\b(salary|ctc|pay|package|lpa|income|earn|kitni|kitna|how much|average|avg|of|for|in|at|a|an|the|does|do|make|makes|is|hai|ki|ka|ke|me|mein|batao|bataiye|tell|me|what|whats|what's|milti|milta|milegi|milega|hoti|hota|kamate|kamata|kitne|paise|rahi|raha)\b", " ", text.lower())
    low = re.sub(r"[^a-z+#. ]", " ", low)
    city = f.get("location", "")
    if city:
        low = re.sub(r"\b" + city.lower() + r"\b", " ", low)
    words = [w for w in low.split() if w not in STOP and len(w) > 1 and w not in {"remote", "hybrid"}]
    title = " ".join(words[:4]).strip()
    if not title:
        return None
    b = benchmark(db, title, city, f.get("experience"))
    if not b["enough"] and city:
        b = benchmark(db, title, "", f.get("experience"))
    where = f" in {city}" if city else ""
    if b["enough"]:
        yrs = f"{b['experience']:g}"
        note = T(hi, f" (estimate for {yrs} yrs experience{', assumed' if b.get('experience_assumed') else ''}; {b['confidence']} confidence)",
                 f" ({yrs} saal experience ke hisaab se estimate{', maana gaya' if b.get('experience_assumed') else ''}; {b['confidence']} confidence)")
        txt = T(hi, f"**{title.title()}**{where}: typical pay is about **₹{b['p25']}-{b['p75']} LPA**, median ₹{b['median']}L{note}.",
                f"**{title.title()}**{where}: aam taur par lagbhag **₹{b['p25']}-{b['p75']} LPA**, median ₹{b['median']}L{note}.")
    elif b["advertised_avg"] is not None:
        txt = T(hi, f"There are not enough salary reports for **{title.title()}** yet. Jobs advertised here pay about **₹{b['advertised_avg']}L** on average.",
                f"**{title.title()}** ke liye abhi kaafi salary reports nahi hain. Yahan ki jobs ka average lagbhag **₹{b['advertised_avg']}L** hai.")
    else:
        return {"reply": T(hi, f"I do not have salary data for “{title}” yet. Try a common title like *Python developer* or *Data analyst*, or check the **Salary guide**.",
                           f"“{title}” ke liye abhi salary data nahi hai. *Python developer* ya *Data analyst* jaisa common title try karo, ya **Salary guide** dekho."),
                "suggestions": ["Python developer salary in Pune", "Open salary guide"]}
    if b["enough"] and b["advertised_avg"] is not None:
        txt += T(hi, f" Advertised jobs pay about ₹{b['advertised_avg']}L.", f" Advertised jobs lagbhag ₹{b['advertised_avg']}L dete hain.")
    return {"reply": txt, "suggestions": [f"{title.title()} jobs", "Salary negotiation tips"]}


# ----------------------------------------------------------------------------------------------- main entry
def answer(db: Session, user: Optional[User], message: str, history: list, ctx: dict) -> dict:
    from app.routers.jobs import recommended, run_search

    text = _fix_typos(re.sub(r"\s+", " ", message).strip())
    low = text.lower()
    hi = _hi(text) or bool(ctx.get("hi")) and len(low.split()) < 3
    out = {"reply": "", "jobs": [], "companies": [], "suggestions": [], "filters": None, "total": 0, "context": {"hi": hi, **{k: v for k, v in ctx.items() if k in ("filters", "page")}}}

    def done(reply, **kw):
        out["reply"] = reply
        out.update({k: v for k, v in kw.items()})
        return out

    first = (user.name.split()[0] if user and user.name else "")
    if re.match(r"^(hi+|hello+|hey+|hola|namaste|namaskar|good (morning|afternoon|evening)|assalam\w*|yo|sup|नमस्ते)\b", low) and len(low.split()) <= 4:
        return done(T(hi, f"Hi{(' ' + first) if first else ''}! 👋 I am the Awake India Jobs assistant. Ask me anything about jobs, companies, salaries, your resume, or how to use the portal.\n\n" + CAPS_EN.split("\n", 1)[1],
                      f"Namaste{(' ' + first) if first else ''}! 👋 Main Awake India Jobs ka assistant hoon. Jobs, companies, salary, resume ya portal use karne ke baare mein kuch bhi pucho.\n\n" + CAPS_HI.split("\n", 1)[1]), suggestions=SUGGEST_DEFAULT)
    if re.search(r"\b(thanks?|thank you|thx|shukriya|dhanyavaad|dhanyawad|ty)\b|धन्यवाद|शुक्रिया", low):
        return done(T(hi, "You're welcome! Anything else I can help with?", "Koi baat nahi! Aur kuch madad chahiye?"), suggestions=["Find jobs for me", "Resume tips"])
    if re.search(r"\b(bye|goodbye|see you|alvida|tata)\b", low):
        return done(T(hi, "Good luck with your job search! Come back any time. 🙂", "Job search ke liye best of luck! Kabhi bhi wapas aao. 🙂"))
    if re.search(r"\b(who are you|what are you|your name|tum kaun|aap kaun|tumhara naam|aapka naam)\b", low):
        return done(T(hi, "I am the assistant of **Awake India Jobs**. I search real jobs and companies on the portal, check salary data, look at your profile and answer career and how-to questions.",
                      "Main **Awake India Jobs** ka assistant hoon. Portal ki asli jobs aur companies khojta hoon, salary data dekhta hoon, aapki profile dekhta hoon aur career aur how-to sawalon ke jawab deta hoon."), suggestions=SUGGEST_DEFAULT[:3])
    if re.fullmatch(r"(help|what can you do|menu|options|kya kar sakte ho|madad|kya kya kar sakte ho)\??", low):
        return done(T(hi, CAPS_EN, CAPS_HI), suggestions=SUGGEST_DEFAULT)

    # ---- "more": next page of the last search
    if re.fullmatch(r"(more|next|show more|more jobs|aur|aur dikhao|aur jobs|next page)\??", low) and ctx.get("filters"):
        f, page = ctx["filters"], int(ctx.get("page", 1)) + 1
        res = run_search(db, user, f, "recent", page, 5)
        if not res["items"]:
            return done(T(hi, "That is all I have for this search. Try changing a filter.", "Is search ke liye bas itna hi hai. Koi filter badal kar dekho."), suggestions=["Remove the salary filter"])
        out["context"].update({"filters": f, "page": page})
        return done(T(hi, f"Here are more jobs (page {page}):", f"Ye rahi aur jobs (page {page}):"), jobs=[_slim(j) for j in res["items"]], total=res["total"], filters=f, suggestions=["More"])

    # ---- the user's own data
    me = user if user and user.role == "candidate" else None
    if re.search(r"\b(my|meri|mere|mera)\b.{0,12}\b(applications?|applied|status)\b|\b(application|applied) status\b|\bstatus of my\b|\bkahan apply", low) or low in ("my applications", "status"):
        if not me:
            return done(T(hi, "Please **sign in as a candidate** to see your applications.", "Apni applications dekhne ke liye **candidate ke roop mein sign in** karo."), suggestions=["How do I apply for a job?"])
        apps = db.query(Application).filter(Application.candidate_id == me.id).order_by(Application.id.desc()).all()
        if not apps:
            return done(T(hi, "You have not applied to any job yet. Want me to find jobs that match your profile?", "Aapne abhi tak kisi job par apply nahi kiya. Kya main aapki profile se milti jobs dikhaun?"), suggestions=["Find jobs for me"])
        counts = {}
        for a in apps:
            counts[a.status] = counts.get(a.status, 0) + 1
        lines = [f"- {a.job.title} at {a.job.company.name}: **{a.status}**" for a in apps[:5]]
        summary = ", ".join(f"{v} {k}" for k, v in counts.items())
        return done(T(hi, f"You have **{len(apps)} application(s)**: {summary}.\nLatest:\n" + "\n".join(lines), f"Aapki **{len(apps)} application(s)** hain: {summary}.\nHaal ki:\n" + "\n".join(lines)), suggestions=["Interview tips"])
    if re.search(r"(improve|fix|better|complete|strength|score|tips?)\b.{0,20}\b(my )?(profile|resume)|\b(my |meri |mera )(profile|resume)\b.{0,20}\b(improve|tips?|complete|score|kaisi|better|sudhar)|profile (complete|improve)|resume tips?", low):
        if not me:
            return done(T(hi, "**Resume tips**\n- Add a headline like *Backend Developer | Python, FastAPI*.\n- Write a 2-3 line summary with your strongest skills.\n- List 6-8 relevant skills.\n- Add numbers to your results.\n- Keep it to 1 page.\nSign in and I can give tips based on your own profile.",
                          "**Resume tips**\n- Headline daalo jaise *Backend Developer | Python, FastAPI*.\n- 2-3 line ka summary likho.\n- 6-8 relevant skills likho.\n- Results mein numbers daalo.\n- 1 page rakho.\nSign in karoge to aapki profile ke hisaab se tips dunga."), suggestions=["Build profile by speaking"])
        from app.services import completeness, get_profile, pskills

        p = get_profile(db, me)
        res = db.query(Resume).filter(Resume.user_id == me.id).order_by(Resume.id.desc()).first()
        comp = completeness(p, me, bool(res))
        tips = ai.resume_tips(p, pskills(p), res.text if res else "")
        miss = ", ".join(comp["missing"]) or T(hi, "nothing", "kuch nahi")
        return done(T(hi, f"Your profile is **{comp['percent']}% complete**. Still to add: {miss}.\n\n**Tips for you**\n" + "\n".join("- " + t for t in tips),
                      f"Aapki profile **{comp['percent']}% complete** hai. Baaki: {miss}.\n\n**Aapke liye tips**\n" + "\n".join("- " + t for t in tips)), suggestions=["Which skills should I learn?", "Build profile by speaking"])
    if re.search(r"(which|what) skills?.{0,25}(learn|add|need|missing)|skill gap|kaun si skill|kya seekh|skills? (seekh|learn)|what should i learn|what to learn", low):
        if not me:
            return done(T(hi, "Sign in as a candidate and I will show the skills most asked for in jobs that you do not have yet.", "Candidate ke roop mein sign in karo, main wo skills dikhaunga jo jobs mein sabse zyada maangi jaati hain aur aapke paas nahi hain."))
        from app.routers.candidate import skill_gap

        g = skill_gap(user=me, db=db)
        if not g["gaps"]:
            return done(T(hi, "Great news: you already have the skills most jobs ask for. Keep your profile updated.", "Achhi baat: aapke paas wo skills hain jo zyada jobs maangti hain."))
        lines = [f"- **{x['skill']}**: asked in {x['percent']}% of jobs. " + insights.resources(x["skill"])[0]["url"] for x in g["gaps"][:5]]
        return done(T(hi, "Skills worth adding (with a free place to start):\n" + "\n".join(lines), "Ye skills jodna faydemand hai (free link ke saath):\n" + "\n".join(lines)), suggestions=["Show my career roadmap"])
    if re.search(r"(recommend|suggest|best|top).{0,20}\b(jobs?)\b.{0,20}\b(for me|mere liye)\b|\bjobs? for me\b|\bmere liye (jobs?|naukri)|\bmatch(ing)? jobs?\b|find jobs for me", low):
        if not me:
            return done(T(hi, "Sign in as a candidate with some skills in your profile and I will rank jobs by match. For now, tell me what you want, like *remote Python jobs*.",
                          "Candidate ke roop mein sign in karo aur profile mein skills daalo, phir main match ke hisaab se jobs dikhaunga. Abhi bata do kya chahiye, jaise *remote Python jobs*."), suggestions=["Find remote Python jobs above 12 LPA"])
        recs = recommended(user=me, db=db)[:5]
        if not recs:
            return done(T(hi, "Add a few skills to your profile first, then I can match jobs for you.", "Pehle profile mein kuch skills daalo, phir main jobs match kar dunga."))
        return done(T(hi, "Here are the jobs that match you best:", "Ye jobs aapse sabse zyada match karti hain:"), jobs=[_slim(j) for j in recs], total=len(recs), suggestions=["Which skills should I learn?"])

    # ---- company
    named = find_company(db, text, whole=False)
    if named and _norm(named[1]).removesuffix("com") in {"naukri", "jobs", "job", "hiring", "career", "careers"} and not re.search(r"\b(about|reviews?|rating|company|kaisi|kaisa)\b|\.com", low):
        named = None  # "naukri" is the Hindi word for job here, not the company Naukri.com
    IND_WORDS = {r"hospitals?": "Hospitals", r"banks?": "Banking & Financial Services", r"pharma\w*": "Pharma & Healthcare", r"automobiles?|car makers?": "Automobile", r"fmcg": "FMCG",
                 r"retail\w*": "Retail", r"e-?commerce": "Internet & E-commerce", r"fintech": "Fintech", r"edtech": "Edtech", r"insurance": "Insurance", r"airlines?": "Aviation",
                 r"logistics": "Logistics & Transport", r"telecom\w*": "Telecom & Network Services", r"real estate": "Real Estate", r"bpo|call cent\w+": "BPO & IT-enabled Services",
                 r"consulting|consultancy": "Consulting & Professional Services", r"hotels?": "Hospitality & Food", r"media": "Media & Entertainment"}
    ind_hit = next((v for k, v in IND_WORDS.items() if re.search(r"\b(" + k + r")\b", low)), "")
    if not named and not JOB_NOUN.search(low) and (re.search(r"\b(companies|firms|employers|startups?|mncs?)\b|कंपनियां", low) or (ind_hit and len(low.split()) <= 6 and not re.search(r"\b(salary|ctc|pay|tips?|how)\b", low))):
        from app.routers.companies import companies as list_companies

        fq = ai.parse_query(text)
        sector = "Non-IT" if re.search(r"non[- ]?it", low) else "IT" if re.search(r"\b(it|software|tech|technology)\b", low) else ""
        ind = ind_hit
        city = fq.get("location", "")
        res = list_companies(q="", sector=sector, industry=ind, city=city, size="", hiring=False, sort="popular", page=1, per_page=6, db=db)
        label = " ".join(x for x in [sector, ind, "companies", f"in {city}" if city else ""] if x)
        if not res["items"]:
            return done(T(hi, f"I do not have any listed **{label}** yet. Search a name on the **Companies** page and I will look worldwide, or add the company yourself.",
                          f"Abhi **{label}** list mein nahi hain. **Companies** page par naam search karo, hum duniya bhar mein dhundenge, ya khud add karo."), suggestions=["Tell me about TCS"])
        return done(T(hi, f"Here are **{label}** ({res['total']} listed). Open **Companies** to see all and filter:", f"Ye rahi **{label}** ({res['total']} listed). Sab dekhne ke liye **Companies** page kholo:"), companies=res["items"],
                    suggestions=["Show non-IT companies" if sector == "IT" else "Show IT companies", "Python developer salary in Pune"])
    company_cue = re.search(r"\b(about|company|reviews?|rating|ratings|tell me|info|details|kaisi|kaisa|good|worth|culture|work(ing)? (at|in|for)|baare mein|bare me|ke baare)\b|कंपनी", low)
    bare = find_company(db, text, whole=True)
    if bare and not JOB_NOUN.search(low):
        return done(**company_reply(db, bare[0], hi))
    if named and company_cue and not (JOB_NOUN.search(low) and SEARCH_VERB.search(low)):
        return done(**company_reply(db, named[0], hi))

    # ---- salary question
    if (re.search(r"\b(salary|ctc|package|pay|kitni salary|kitna (milta|milega|kamate)|how much (do|does|will|can)|income|earn)\b", low) and not (JOB_NOUN.search(low) and SEARCH_VERB.search(low))
            and "negotiat" not in low and not re.search(r"\b(remove|clear|without|drop|hata)\b", low)):
        r = salary_reply(db, text, hi)
        if r:
            return done(**r)

    # ---- "how many jobs are there?" with no specific filter: live counts from the database
    if COUNT_Q.search(low) and not any(k in ai.parse_query(text) for k in ("skills", "location", "work_mode", "min_salary", "experience")) \
            and not re.search(CATEGORY_WORDS[1][0], low) and not re.search(CATEGORY_WORDS[0][0], low):
        return done(**count_reply(db, hi))

    # ---- decide whether this is a job search (also follow-ups like "in Pune" or "only remote")
    f = ai.parse_query(text)
    refine = bool(ctx.get("filters")) and len(low.split()) <= 8 and not JOB_NOUN.search(low) and bool(re.match(r"^(in |at |only |with |above |below |under |over |remote|hybrid|onsite|what about|how about|and |aur |me |mein |sirf |also |remove|clear)", low))
    has_filter = any(k in f for k in ("skills", "location", "work_mode", "min_salary", "experience"))
    title_only = bool(TITLE_WORDS.search(low)) and len(low.split()) <= 5
    howto = bool(re.search(r"\b(how|kaise|kaisa|what is|explain|process|steps?|scam|fraud|fake|cheat|registration fee|security deposit)\b", low))
    if f.get("experience") == 0 and f.get("q", "").strip() in ("fresher", "freshers", "entry level", "entry"):
        f.pop("q")
    if JOB_NOUN.search(low) or has_filter:
        _apply_category(f, low)
        has_filter = has_filter or bool(f.get("category") or f.get("exclude_category"))
    if named and JOB_NOUN.search(low):
        f["q"] = named[1]
        f.pop("skills", None)
    search_intent = ((bool(JOB_NOUN.search(low)) and (bool(SEARCH_VERB.search(low)) or has_filter or bool(f.get("q"))) and not howto) or refine
                     or (title_only and (has_filter or bool(f.get("q")))) or (has_filter and len(low.split()) <= 6 and not company_cue and not howto))

    # ---- short definitions ("what is CTC", "DevOps kya hota hai")
    if not search_intent and re.search(r"\b(what is|what's|whats|meaning|define|explain|matlab|kya (hota|hai|hoti)|kise kahte|means?)\b|क्या है|मतलब", low) or (not search_intent and len(low.split()) <= 2 and any(re.search(g[0], low) for g in GLOSSARY)):
        for pat, en, hin in GLOSSARY:
            if re.search(pat, low):
                return done(T(hi, en, hin), suggestions=SUGGEST_DEFAULT[:3])

    # ---- help library and career advice
    if not search_intent:
        for e in KB:
            if e["en"] and e["keys"].search(low):
                return done(T(hi, e["en"], e["hi"]), suggestions=e["sug"] or SUGGEST_DEFAULT[:3])

    if search_intent:
        base = dict(ctx.get("filters") or {}) if refine else {}
        only_new = dict(f)
        note = ""
        if refine:
            if re.search(r"\b(remove|clear|drop|without|hata\w*)\b", low):
                for word, key in (("salary", "min_salary"), ("pay", "min_salary"), ("lpa", "min_salary"), ("city", "location"), ("location", "location"), ("remote", "work_mode"), ("experience", "experience")):
                    if word in low:
                        base.pop(key, None)
                f = base  # words like "remove" and "filter" are not search terms
            else:
                base.update(f)
                f = base
        if not f and JOB_NOUN.search(low) and not refine:  # "mujhe naukri chahiye": show the newest jobs and ask for details
            res = run_search(db, user, {}, "recent", 1, 5)
            out["context"].update({"filters": {}, "page": 1})
            return done(T(hi, f"There are **{res['total']} open jobs** right now. Here are the newest. Tell me a skill, role or city (for example *fresher IT jobs in Pune*) and I will narrow it down:",
                          f"Abhi **{res['total']} open jobs** hain. Ye sabse nayi hain. Skill, role ya shehar batao (jaise *Pune mein fresher IT jobs*), main aur sahi jobs dikhaunga:"),
                        jobs=[_slim(j) for j in res["items"]], total=res["total"], filters={}, suggestions=["Fresher IT jobs", "Non-IT jobs for freshers", "Remote jobs"])
        if not f:
            return done(T(hi, "Tell me a bit more: a skill or role, and optionally a city, remote/hybrid, or minimum pay. Example: *remote Python jobs above 12 LPA*.",
                          "Thoda aur batao: skill ya role, aur chaho to shehar, remote/hybrid ya minimum pay. Jaise: *remote Python jobs above 12 LPA*."), suggestions=SUGGEST_DEFAULT[:1])
        res = run_search(db, user, f, "recent", 1, 5)
        if refine and res["total"] == 0 and only_new and only_new != f:  # nothing matched with the old filters added, so try the new request alone
            alt = run_search(db, user, only_new, "recent", 1, 5)
            if alt["total"]:
                f, res = only_new, alt
                note = T(hi, "Nothing matched together with your earlier filters, so I searched this on its own. ", "Pichle filters ke saath kuch nahi mila, isliye ise alag se dhunda. ")
        desc = _filters_text(f)
        out["context"].update({"filters": f, "page": 1})
        if res["total"] == 0:
            hint = T(hi, "Try removing a filter, for example the salary or the city.", "Koi filter hata kar dekho, jaise salary ya shehar.")
            return done(T(hi, f"I could not find jobs for **{desc}**. {hint}", f"**{desc}** ke liye koi job nahi mili. {hint}"), filters=f, total=0,
                        suggestions=["Remove the salary filter", "Show remote jobs", "Find jobs for me"] if me else ["Show remote jobs", "Python jobs"])
        n = len(res["items"])
        return done(note + T(hi, f"I found **{res['total']} job{'s' if res['total'] != 1 else ''}** for **{desc}**. Here {'are the top ' + str(n) if n > 1 else 'is the best one'}:",
                      f"**{desc}** ke liye **{res['total']} job(s)** mili. Ye rahi {'top ' + str(n) if n > 1 else 'sabse achhi'}:"),
                    jobs=[_slim(j) for j in res["items"]], total=res["total"], filters=f, suggestions=(["More"] if res["total"] > n else []) + ["Remote only"] + ([f"{((f.get('skills') or [''])[0] or f.get('q') or '').title()} developer salary"] if (f.get("skills") or f.get("q")) else []))

    return _fallback(db, user, text, history, hi, out)


def _llm_chat(text: str, history: list, hi: bool, user) -> Optional[str]:
    if not settings.OPENAI_API_KEY:
        return None
    try:
        from openai import OpenAI

        client = OpenAI(api_key=settings.OPENAI_API_KEY, base_url=settings.OPENAI_BASE_URL or None, timeout=25)
        system = ("You are 'Ask AI', the assistant of Awake India Jobs, an Indian job board. Answer ANY question the user asks (general knowledge, study, tech, health basics, "
                  "daily life, careers, resumes, interviews, salaries, using a job portal) clearly and correctly. "
                  "Language: reply in the language the user wrote. If they wrote Hindi in Devanagari script, reply in Devanagari Hindi. If they wrote Hindi in English letters (Hinglish), reply in Hinglish. "
                  "If they wrote English, reply in English. Keep answers short and easy to listen to (about 6 lines, no tables, no code blocks unless asked), because replies may be read aloud. "
                  "You do not have live portal data in this mode, so never invent specific jobs, companies, salaries, links or portal policies. If unsure, say so. "
                  "For medical, legal or money questions give general information and suggest a professional. Decline harmful or illegal requests politely.")
        msgs = [{"role": "system", "content": system}]
        for h in history[-8:]:
            msgs.append({"role": "assistant" if h["role"] == "bot" else "user", "content": h["text"][:500]})
        msgs.append({"role": "user", "content": text})
        r = client.chat.completions.create(model=settings.OPENAI_MODEL, messages=msgs, max_tokens=500)
        return (r.choices[0].message.content or "").strip() or None
    except Exception:
        return None


def _fallback(db, user, text, history, hi, out) -> dict:
    llm = _llm_chat(text, history, hi, user)
    if llm:
        out.update({"reply": llm, "source": "llm", "suggestions": SUGGEST_DEFAULT[:3]})
        return out
    wiki = _wiki(text, hi) if settings.ASSISTANT_WEB_FALLBACK and not JOB_NOUN.search(text.lower()) else None
    if wiki:
        out.update({"reply": wiki, "source": "wikipedia", "suggestions": SUGGEST_DEFAULT[:3]})
        return out
    if not settings.OPENAI_API_KEY:
        out["reply"] = T(hi, "I can answer general questions too, but that needs the AI key to be set up on the server (OPENAI_API_KEY in backend/.env). Until then I can search jobs, look up companies and salaries, check your profile and answer career and how-to questions.\n\nTry one of these:",
                         "Main general sawalon ke jawab bhi de sakta hoon, lekin uske liye server par AI key (backend/.env mein OPENAI_API_KEY) lagani hogi. Tab tak main jobs, companies, salary, profile aur career/how-to sawalon mein madad kar sakta hoon.\n\nIn mein se koi try karo:")
        out["suggestions"] = SUGGEST_DEFAULT
        return out
    out["reply"] = T(hi, "I am not sure I understood that. I can search jobs, look up companies and salaries, check your profile and applications, and answer career and how-to questions.\n\nTry one of these:",
                     "Main ye theek se samajh nahi paya. Main jobs khoj sakta hoon, companies aur salary dekh sakta hoon, aapki profile aur applications check kar sakta hoon, aur career aur how-to sawalon ke jawab de sakta hoon.\n\nIn mein se koi try karo:")
    out["suggestions"] = SUGGEST_DEFAULT
    return out
