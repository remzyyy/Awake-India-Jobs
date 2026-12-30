"""Experience-based selection for resume assessments, including offline questions."""
import random
import re
from datetime import date

from app.assessment_bank import QUESTIONS, subject_question_ids


def profile(person, resume):
    parsed = (resume.parsed or {}) if resume else {}
    text = (resume.text or "") if resume else ""
    try:
        years = float(parsed.get("experience_years") or 0)
    except (ValueError, TypeError):
        years = 0
    if not 0 < years <= 60:
        match = re.search(r"\b(\d{1,2}(?:\.\d+)?)\+?\s*(?:years?|yrs?)\b", text, re.I)
        years = float(match[1]) if match else 0
    if not years:
        # Merge overlapping jobs. Ignore education and unrelated dates.
        worked = set()
        for job in parsed.get("experience") or []:
            if not isinstance(job, dict):
                continue
            dates = re.findall(r"\b(?:19\d\d|20\d\d|present|current|now)\b", str(job.get("years")), re.I)
            if len(dates) == 2 and dates[0].isdigit():
                end = int(dates[1]) if dates[1].isdigit() else date.today().year
                worked.update(range(int(dates[0]), min(end, date.today().year)))
        years = len(worked) or getattr(person, "experience_years", 0) or 0
    years = max(0, min(years, 60))
    level = ("Expert" if years >= 8 else "Advanced" if years >= 5 else "Hard" if years >= 3
             else "Intermediate" if years >= 1 else "Beginner")
    return {"years": years, "difficulty": level}


def prompt(info, goal):
    return (f"Candidate has {info['years']} years of experience. Test their existing skills at "
            f"{info['difficulty']} level using tools and responsibilities from the resume. "
            "For experienced candidates avoid definitions. Use realistic troubleshooting, trade-offs "
            "and decisions with plausible alternatives, solvable in 60 seconds. "
            + ("Use the selected target level only for the new field. " if goal and goal["background"] != goal["target"] else ""))


def terms(text):
    return set(re.findall(r"[a-z0-9+#]{3,}", text.lower())) - {
        "the", "for", "and", "with", "from", "this", "are", "that", "was", "you", "can"}


def ranked(sid, n, cv, seen, info):
    skills = terms(cv)
    ids = subject_question_ids(sid)
    random.shuffle(ids)

    def score(key):
        q = QUESTIONS[key]
        text = q["text"].lower()
        practical = bool(re.search(r"\d|scenario|should|best|when|why|which action|fails|output|how ", text))
        basic = text.startswith(("what is ", "what does ", "define ", "what are "))
        relevance = len(terms(text + " " + q["topic"]) & skills)
        return (practical - basic) * min(5, info["years"]), min(3, relevance), -seen.get(key, 0)

    return sorted(ids, key=score, reverse=True)[:n]


# Answer first. The attempt shuffles the options before display.
MARKETING = [
    ("Google Ads", "Spend is Rs 60,000. Sales are Rs 300,000 with 30% gross margin. What remains after ads, before fixed costs?",
     ["Rs 30,000","Rs 90,000","Rs 240,000","Rs 18,000"], "Gross profit is 90,000. Subtract the 60,000 ad spend."),
    ("ROAS", "At a 25% contribution margin before ads, what revenue ROAS breaks even on incremental orders?",
     ["4x","2.5x","1.25x","3x"], "One rupee of contribution needs four rupees in sales."),
    ("SEO", "After a migration, indexed product pages decline. Most canonical tags now point to the homepage. What should you fix first?",
     ["Restore canonical URLs for distinct products","Increase crawl rate","Submit only the homepage","Redirect all products to the category"], "Canonical tags signal which URL should represent each product."),
    ("GA4", "GA4 purchases doubled after a tag release. Order totals in the payment system stayed flat. What check best isolates the cause?",
     ["Inspect duplicate purchase hits by transaction ID","Increase the attribution window","Compare monthly impressions","Exclude returning users"], "Reconcile event counts to unique orders before adjusting spend."),
    ("Attribution", "Both Meta and Google claim the same order. How should finance calculate blended acquisition cost?",
     ["Total spend divided by unique new customers","Average platform CPA","Sum of both platform conversions divided by spend","Use the last click CPA only"], "Deduplicate customers across platforms and include spend from both."),
    ("Google Ads", "CPC increases 20% while conversion rate falls from 5% to 4%. How does CPA change?",
     ["Up 50%","Up 40%","Up 25%","Unchanged"], "CPA is CPC divided by conversion rate. The ratio is 1.2 times 5/4."),
    ("Paid social", "A campaign has rising frequency, flat reach and falling CTR. Which test most directly checks creative fatigue?",
     ["Randomly split the same audience between new and old ads","Change bids and audience together","Double the daily cap","Change attribution model"], "Hold targeting and delivery conditions steady to isolate creative impact."),
    ("Conversion", "A landing page improved conversion from 2% to 2.5%. What is the relative lift?",
     ["25%","0.5%","20%","50%"], "Divide the 0.5 percentage point increase by the 2% baseline."),
    ("Incrementality", "Retargeting has high attributed ROAS. How can you measure sales that would not have happened without it?",
     ["Randomly hold out eligible users and compare purchase rates","Extend view-through attribution","Compare clickers with non-clickers","Count repeat orders"], "Random assignment estimates the counterfactual purchase rate."),
    ("Budget", "Channel A averages 6x ROAS but its next Rs 10,000 returns Rs 15,000. B averages 4x and returns Rs 30,000 on the same extra spend. At 50% margin, where should the next Rs 10,000 go?",
     ["B, for Rs 5,000 extra profit","A, for Rs 20,000 extra profit","Neither breaks even","Both return equal profit"], "Use marginal returns. B earns 15,000 before the extra 10,000 spend."),
    ("Lead quality", "A generates 100 leads at Rs 200 each with 5 sales. B generates 40 at Rs 400 with 8 sales. Which has lower customer acquisition cost?",
     ["B at Rs 2,000","A at Rs 200","A at Rs 4,000","B at Rs 400"], "B spends 16,000 for eight sales. A spends 20,000 for five."),
    ("SEO", "Organic clicks fell while position and impressions stayed stable. Which report most directly identifies affected searches?",
     ["Query-level CTR changes by device in Search Console","GA4 average session duration","Backlink counts by domain","Paid keyword quality scores"], "Compare clicks per impression by query and device."),
    ("Experiments", "A test planned for 14 days looks positive after one day. With a fixed-horizon design, what protects the false-positive rate?",
     ["Evaluate at the prespecified endpoint","Stop at the first significant result","Remove low-performing segments","Restart until lift is positive"], "Repeated unplanned significance checks inflate false positives."),
    ("Retention", "Two cohorts have different ages. How should you compare repeat purchase rates fairly?",
     ["Use the same follow-up window after first purchase","Compare lifetime orders to date","Use total monthly revenue","Exclude single-order customers"], "Equal observation windows control for time available to reorder."),
    ("Analytics", "Mobile checkout conversion halves after release while desktop is stable. Which first step best separates tracking failure from real lost sales?",
     ["Reconcile mobile event counts with backend orders before and after release","Cut all mobile spend","Expand desktop audiences","Compare average CPC"], "Independent transaction data distinguishes missing events from lost sales."),
]


def cases(sid, n, info, cv, seen):
    if sid != "digital-marketing":
        return []
    pool = list(enumerate(MARKETING))
    random.shuffle(pool)
    skills = terms(cv)
    pool.sort(key=lambda row: (seen.get(f"dm-case-{row[0]}", 0), -len(terms(row[1][0]) & skills)))
    count = n if info["years"] >= 3 else (n + 1) // 2
    return [dict(id=f"dm-case-{i}", subject=sid, topic_name=topic, topic=topic.lower(),
                 text=text, options=options, answer=0, explain=why)
            for i, (topic, text, options, why) in pool[:count]]
