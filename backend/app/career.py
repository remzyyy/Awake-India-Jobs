"""Career goals belong to the latest uploaded resume, independently of job applications."""
import re
import uuid
import json
from pydantic import BaseModel, ConfigDict, Field
from app import assessment_fit as fit

# Bank subject, evidence phrases, typical work, suggested roles.
FIELDS = {
    "Accounts": ("accounting", "accountant|accounting|accounts|finance|tally|gst|bookkeeping|ledger|invoices|bank reconciliation|payables|receivables", "invoice", "Accountant|Finance Analyst|Accounts Executive"),
    "Digital Marketing": ("digital-marketing", "digital marketing|seo|sem|google ads|meta ads|social media|campaigns|ga4|google analytics|ppc|content marketing|roas|ctr", "campaign", "Digital Marketer|SEO Specialist|Performance Marketer"),
    "AI": ("machine-learning", "artificial intelligence|machine learning|deep learning|ai engineer|llm|nlp|pytorch|tensorflow|generative ai|ai", "model evaluation", "AI Analyst|AI Engineer|AI Automation Specialist|Machine Learning Engineer"),
    "Data Analytics": ("data-analysis", "data analytics|data analyst|data analysis|tableau|power bi|pandas|statistics|dashboards", "dashboard", "Data Analyst|BI Analyst"),
    "Software Development": ("python", "software developer|software engineer|python|java|javascript|react|frontend|backend|node.js|django|web developer", "software release", "Software Engineer|Frontend Developer|Backend Developer"),
    "Sales": ("sales", "sales|lead generation|business development|crm|salesforce|prospecting", "sales lead", "Sales Executive|Business Development Associate"),
    "Human Resources": ("hr", "human resources|recruitment|recruiter|talent acquisition|onboarding|hr", "recruitment", "Recruiter|HR Executive"),
    "Customer Support": ("customer-support", "customer service|customer support|helpdesk|zendesk|ticket resolution", "support ticket", "Support Specialist|Customer Service Executive"),
    "Cloud & DevOps": ("cloud-devops", "devops|aws|azure|kubernetes|docker|terraform", "deployment", "DevOps Engineer|Cloud Engineer"),
    "IT & Networking": ("networking-security", "networking|network engineer|cybersecurity|firewall|routing|tcp/ip", "network incident", "Network Engineer|IT Support Specialist"),
    "Office Operations": ("excel-office", "office assistant|office administration|data entry|vlookup|spreadsheets|excel", "spreadsheet", "Operations Executive|Office Assistant"),
    "Other": ("communication", "", "project", ""),
}


class Goal(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    background: str = Field(min_length=2, max_length=60)
    target: str = Field(min_length=2, max_length=60)
    role: str = Field(min_length=2, max_length=70)
    level: str = Field(pattern="^(Beginner|Intermediate|Advanced)$")
    focus: str = Field(default="", max_length=80)


def inspect_resume(r, profile=None):
    text = (r.text or "").lower()
    parsed = r.parsed or {}
    matches = {}
    for field, (_, terms, _, _) in FIELDS.items():
        matches[field] = [word for word in terms.split("|") if word and re.search(r"(?<!\\w)" + re.escape(word) + r"(?!\\w)", text)]
    field = max(matches, key=lambda k: (len(matches[k]), -min((text.index(w) for w in matches[k]), default=len(text))))
    if not matches[field]:
        field = "Other"
    keywords = list(dict.fromkeys(matches[field] + [str(s).lower() for s in parsed.get("skills", [])] +
                                  [w for group in matches.values() for w in group]))
    return {"detected": field, "keywords": keywords[:16], "goal": parsed.get("assessment_goal"),
            "suggestions": (profile.pref_job_titles or [])[:6] if profile else [],
            "fields": {k: v[3].split("|") if v[3] else [] for k,v in FIELDS.items()}}


def plan(r):
    goal = (r.parsed or {}).get("assessment_goal") if r else None
    if not goal:
        return None
    bg, target, role = goal["background"], goal["target"], goal["role"]
    label = bg if bg == target else f"{bg} with {target}"
    evidence = inspect_resume(r)["keywords"]
    skills = fit.subject_hits(role + " " + goal["focus"])
    cv = fit.subject_hits(r.text or "", evidence)
    subjects = {}
    for field in [bg, target]:
        sid = FIELDS.get(field, FIELDS["Other"])[0]
        if field == "Software Development":
            development = {"react", "python", "java", "javascript", "html-css", "rest-api", "dsa"}
            sid = next((k for k in [*skills, *cv] if k in development), sid)
        subjects[sid] = 3
    for sid in list(skills)[:2]:
        subjects[sid] = 4
    # Include a specific tool named in the resume alongside the role and fields.
    for sid in cv:
        if sid not in subjects:
            subjects[sid] = 2
            break
    key = uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(goal, sort_keys=True)).hex
    return {**goal, "label": label, "keywords": evidence,
            "subject": f"resume-{r.id}-{key}",
            "subjects": [{"id":sid,"weight":weight,"name":fit.SUBJECTS[sid]["name"],"why":label,"resume":evidence}
                         for sid,weight in subjects.items()]}


def scenarios(g):
    """Applied questions with real distractors even when no text model is configured."""
    bg, target = g["background"], g["target"]
    work = FIELDS.get(bg, FIELDS["Other"])[2]
    rows = []
    def add(question, right, b, c, d, why):
        rows.append(dict(id=f"career-{len(rows)}", subject=None, topic="applied", topic_name=g["label"],
                         text=question, options=[right,b,c,d], answer=0, explain=why))

    if target == "AI":
        if bg == "Accounts":
            add("An AI invoice reader reports a total of 11,800 for a subtotal of 10,000 and tax of 1,800. What should it post as tax?", "1,800", "11,800", "10,000", "13,600", "Tax is the difference between the inclusive total and the subtotal. Posting the total as tax double-counts the expense.")
            add("An AI flags two supplier invoices as duplicates. Which evidence is strongest?", "Same vendor ID, invoice number, date and total", "Same month", "Same tax rate", "Same expense category", "Supplier identifiers and document numbers distinguish repeat purchases from duplicate bills.")
            add("An AI reconciliation tool finds one bank deposit of 9,900 against an invoice of 10,000. The payment processor retained 100. What should you verify?", "Match the deposit plus documented fee to the invoice", "Record the fee as revenue", "Write off the whole invoice", "Duplicate the deposit", "The net receipt plus the supported fee equals the gross amount. Check the settlement statement before posting.")
            add("An AI cash forecast uses invoice dates but receipts come 45 days later. Which input matters most?", "Historical payment delays by customer", "Invoice font size", "Supplier tax codes", "Invoice page count", "Billing dates are not cash receipt dates. Payment patterns help estimate when funds will arrive.")
        if bg == "Digital Marketing":
            add("An AI ranks ads by clicks. Ad A gets 200 clicks and 4 purchases. B gets 100 clicks and 6 purchases. Which converts clicks better?", "B at 6%", "A at 4%", "A at 2% beats B", "Both at 5%", "Divide purchases by clicks. B converts 6 of 100, while A converts 4 of 200, or 2%.")
            add("An AI suggests increasing ad spend. Campaign A earns 6,000 on 2,000 spend. B earns 8,000 on 4,000. Which has higher ROAS?", "A at 3x", "B at 4x", "B at 2x beats A", "Both at 2x", "Return on ad spend is revenue divided by spend. A earns three per unit spent and B earns two.")
            add("How should you test whether an AI headline improves campaign conversions?", "Randomly split the same audience and change only the headline", "Change the headline and offer together", "Use different audiences and budgets", "Compare impressions alone", "A controlled split isolates the headline effect. Measure conversion rates over the same period.")
            add("An AI ad draft claims a product is ranked number one. What should happen before publication?", "Verify the ranking against a credible source or remove it", "Publish if the model is confident", "Repeat the claim on every page", "Use clicks as proof of ranking", "Fluent ad copy can contain invented facts. Verify claims against evidence before using them.")
        role = g["role"].lower()
        if "automat" in role:
            add(f"An automated {work} import retries after a timeout. How can you prevent duplicate entries?", "Check a stable record ID before writing again", "Always create another row", "Clear all previous imports", "Disable all logging", "Repeated requests should produce one record. Store a unique source ID to recognise retries.")
        elif "engineer" in role:
            add(f"An AI engineer splits {work} records for training. Several records have identical source IDs. What prevents overly optimistic results?", "Keep each source ID entirely in one split", "Copy duplicates into the test set", "Train on all rows first", "Remove the test labels only", "Duplicates across training and test sets can reward memorisation. Group related records before splitting.")
        else:
            add(f"An AI analyst finds more {work} errors this month. Volume also doubled. What should the analyst compare?", "Verified errors per 100 records", "Only the count of errors", "The largest record", "Only the days in each month", "Normalising by volume makes the months comparable. A higher count can occur even with a lower error rate.")
        add(f"An AI flags 20 {work} records for review. Only 15 are actual errors. What is its precision?", "75%", "25%", "15%", "80%", "Precision measures true positives among flagged cases. Here 15 divided by 20 is 75%.")
        add(f"Your AI predicts {work} outcomes before work begins. Which input would leak the answer?", "The final outcome recorded after completion", "The initial request date", "The original budget", "Prior monthly totals", "A future outcome is not available at prediction time. Using it would inflate test scores.")
        add(f"An AI trained on last year's {work} data performs poorly this month. What should you check first?", "Compare recent inputs and verified results with training data", "Remove all recent records", "Keep testing only last year's data", "Increase the confidence threshold without checking labels", "Input patterns can change over time. Compare recent errors and data distributions before changing the model.")
        add(f"What is the safest way to prototype an AI assistant using confidential {work} records?", "Use approved tools with anonymised samples", "Upload all raw records to a public chatbot", "Send the records to a personal account", "Remove only column headings", "Removing identifiers and limiting access reduces exposure. Column headings alone do not protect personal data.")
        add(f"An AI summary of a {work} report invents numbers. Which change most directly helps?", "Supply verified source rows and require a reference for each figure", "Ask for longer paragraphs", "Request more creative writing", "Remove all figures from the source", "Ground the summary in actual data and check quoted values against the referenced rows.")
        add(f"Your AI misses costly {work} errors. Which metric tracks the share of all real errors it catches?", "Recall", "Precision", "Processing time", "Number of records", "Recall divides correctly detected errors by all actual errors, including missed ones.")
    detail = g["focus"] or next(iter(g["keywords"]), work)
    add(f"As a {g['role']} working on {bg} with {target}, what is the best way to show whether a change to {detail} helped?", "Compare the same outcome before and after on comparable cases", "Count meetings", "Change several processes at once", "Report only the best case", "A consistent outcome and comparable cases make improvements measurable.")
    add(f"A {target} project uses {work} records with missing values. Before calculating results, what should you do?", "Check why values are missing and document a handling rule", "Treat every missing value as zero", "Duplicate the largest values", "Discard every column", "Missing data may reflect a process issue. Zero and unknown have different meanings.")
    add(f"Two {bg} teams use different definitions for a key metric. How should a {g['role']} combine their reports?", "Agree on the definition and recalculate both", "Add the two percentages", "Pick the larger figure", "Ignore the reporting period", "Use the same population, time window and calculation before comparing results.")
    add(f"Your {target} workflow processes 120 {work} records in 3 hours. At the same rate, how many in 5 hours?", "200", "180", "240", "360", "The rate is 40 records per hour. Multiply by five to get 200.")
    add(f"How should a {g['role']} roll out a new {target} workflow for {bg}?", "Pilot it on a small representative sample with a rollback plan", "Replace every process at once", "Skip validation for familiar records", "Measure only setup time", "A pilot exposes errors early and lets you compare quality and time before expanding.")
    # Prioritise cases that mention the candidate's own tools and practice interests.
    terms = [*g["keywords"], *g["focus"].lower().split()]
    for row in rows:
        row["priority"] = sum(1 for t in terms if len(t) > 2 and t in row["text"].lower())
    return rows
