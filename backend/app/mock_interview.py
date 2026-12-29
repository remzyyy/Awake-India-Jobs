"""AI mock interview: question generation, answer feedback and the final report.

With OPENAI_API_KEY set, the LLM writes the questions and the feedback. Without it (or if the LLM fails) the same
features run on rules, so practice always works offline. Rule-based feedback only looks at how the answer is built
(length, structure, examples, numbers, relevance to the question). It does not judge technical correctness, and the
report says so.
"""
import json
import random
import re

from app import ai

LEVELS = {"fresher": "fresher (0-1 years)", "junior": "junior (1-3 years)", "mid": "mid-level (3-6 years)", "senior": "senior (6+ years)"}
KINDS = ("mixed", "technical", "hr")

BEHAVIORAL = [
    "Tell me about yourself and why you are applying for this {role} role.",
    "Describe a time you faced a difficult problem at work or in a project. What did you do and what was the result?",
    "Tell me about a time you disagreed with a teammate. How did you handle it?",
    "Describe a situation where you had to learn something new quickly. How did you approach it?",
    "Tell me about a mistake you made and what you learned from it.",
    "Describe a time you worked under a tight deadline. How did you prioritise?",
    "What is your biggest strength for a {role} role, and can you give an example of it in action?",
    "Where do you see yourself in three years, and how does this role fit that plan?",
    "Why should we hire you over other candidates?",
    "Tell me about a project you are proud of. What was your part in it?",
]
TECHNICAL = [
    "Explain {skill} in your own words and describe where you have used it.",
    "What are common mistakes or pitfalls when working with {skill}, and how do you avoid them?",
    "Walk me through a real problem you solved using {skill}. What was your approach?",
    "How would you test and debug something you built with {skill}?",
    "Compare {skill} with an alternative you know. When would you choose each?",
    "How do you keep your {skill} work clean, readable and easy to maintain?",
]
ROLE_TECHNICAL = [
    "How would you approach the first week as a {role} on a project you have never seen before?",
    "Describe how you break a large {role} task into smaller steps and estimate the time it needs.",
    "How do you make sure the quality of your work is good before you hand it over?",
]
GENERIC_SKILL = "the main tools of this role"

FILLERS = re.compile(r"\b(um+|uh+|erm|you know|like,|basically|actually|kind of|sort of|i guess|i think maybe)\b", re.I)
STAR = {
    "situation": r"\b(when|while|during|at my|in my|our team|the project|the company|situation|context)\b",
    "task": r"\b(task|goal|responsib|needed to|had to|asked to|objective|challenge|problem)\b",
    "action": r"\b(i built|i wrote|i created|i led|i decided|i implemented|i designed|i fixed|i analy[sz]ed|i worked|i organi[sz]ed|i used|i started|i talked|i proposed|i took)\b",
    "result": r"\b(result|outcome|improved|reduced|increased|saved|achieved|delivered|learned|successful|finally|so that)\b",
}
TECH_CUES = r"\b(for example|for instance|because|in my project|i used|we used|trade-?off|performance|test|debug|scal|error|API|database|design)\b"
STOP = set("the a an and or of to in on for with is are was were be been it this that you your we our i my me what how why when do does did can could would should tell about describe explain walk through give example".split())


def _clean(s, n):
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n]


# ---------- questions ----------
SECTION_HEADS = {
    "projects": r"projects?|academic projects?|personal projects?|key projects?",
    "experience": r"(?:work |professional |internship )?experience|internships?|employment( history)?|work history",
    "education": r"education|academics?|qualifications?",
    "other": r"skills|technical skills|certifications?|achievements?|awards?|summary|objective|profile|languages|interests|hobbies|references|declaration|contact",
}


def _head_of(line: str):
    t = re.sub(r"[^a-z& ]", " ", line.lower()).strip()
    t = re.sub(r"\s+", " ", t)
    if not t or len(line) > 40:
        return None
    for key, pat in SECTION_HEADS.items():
        if re.fullmatch(pat, t):
            return key
    return None


def _label(line: str) -> str:
    """A short name for a project or job line: drop dates, links and anything after a separator."""
    t = re.sub(r"^[\W_]+", "", line)
    t = re.split(r"\s[|–—]\s|\s-\s|:", t)[0]
    t = re.sub(r"\(?\b(?:19|20)\d{2}\b.*$", "", t)
    t = re.sub(r"https?://\S+", "", t)
    return re.sub(r"\s+", " ", t).strip(" ,.;")[:70]


def resume_facts(text: str, parsed: dict) -> dict:
    """Projects, jobs and education found in the resume: {"projects": [...], "experience": [...], "education": [...]}."""
    out = {"projects": [], "experience": [], "education": []}
    cur = None
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        h = _head_of(line)
        if h:
            cur = h
            continue
        if cur in out and len(out[cur]) < 3:
            bullet = bool(re.match(r"^[\-•●▪◦*·\u2022]", line))
            words = len(line.split())
            lab = _label(line)
            # a title line is short, not a bullet, and not a full sentence
            if not bullet and 2 <= words <= 14 and not line.endswith(".") and len(lab) >= 4 and lab not in out[cur]:
                out[cur].append(lab)
    for e in (parsed or {}).get("experience") or []:
        if isinstance(e, dict) and e.get("title"):
            lab = f"{e['title']} at {e['company']}" if e.get("company") else str(e["title"])
            if lab[:70] not in out["experience"] and len(out["experience"]) < 3:
                out["experience"].append(lab[:70])
    for e in (parsed or {}).get("education") or []:
        if isinstance(e, dict) and e.get("degree") and len(out["education"]) < 2 and _label(e["degree"]) not in out["education"]:
            out["education"].append(_label(e["degree"]))
    return out


def _resume_questions(facts: dict, role: str) -> list:
    qs = []
    for p in facts["projects"][:2]:
        qs.append({"q": f"I see the project {p} on your resume. What problem did it solve, and what exactly was your part in it?", "type": "technical", "focus": p, "from": "resume"})
    for p in facts["projects"][:1]:
        qs.append({"q": f"In {p}, what was the hardest technical problem you faced, and how did you solve it?", "type": "technical", "focus": p, "from": "resume"})
    for e in facts["experience"][:2]:
        qs.append({"q": f"Tell me about your experience as {e}. What did you work on and what was the result?", "type": "technical", "focus": e, "from": "resume"})
    for d in facts["education"][:1]:
        qs.append({"q": f"You studied {d}. Which subject or project from it helps you most in a {role} role?", "type": "technical", "focus": d, "from": "resume"})
    return qs


def make_questions(role: str, level: str, kind: str, skills: list, jd_text: str, count: int, resume_text: str = "", parsed: dict = None) -> dict:
    """Returns {"questions": [{q, type, focus, from?}], "source": "llm" | "rules"}.
    With a resume, most technical questions are about the candidate's own projects, jobs and skills."""
    n_tech = {"technical": count, "hr": 0}.get(kind, max(1, round(count * 0.6)))
    n_beh = count - n_tech
    facts = resume_facts(resume_text, parsed) if resume_text else {"projects": [], "experience": [], "education": []}
    llm = ai._llm_json(
        "You are a friendly but sharp interviewer for an Indian job portal. Return JSON {\"questions\": [{\"q\": string, \"type\": \"technical\"|\"behavioral\", "
        "\"focus\": short skill, project or topic, \"from\": \"resume\"|\"\"}]}. Questions are spoken aloud, so keep each short, natural and a single question. "
        f"Write exactly {n_tech} technical and {n_beh} behavioral questions, easier first. "
        "If a resume is given, ask mostly about what is IN it: name the candidate's actual projects, jobs, tools and education, probe depth "
        "(why that choice, what went wrong, what they would change) and check claims that look inflated. Set from=\"resume\" for those. "
        "Otherwise use the skills and job description. Never invent projects or employers that are not in the resume. Fit the candidate level.",
        json.dumps({"role": role, "level": LEVELS.get(level, level), "skills": skills[:15], "job_description": jd_text[:3000],
                    "resume": (resume_text or "")[:7000]}),
    )
    if llm and isinstance(llm.get("questions"), list):
        out = []
        for it in llm["questions"]:
            if isinstance(it, dict) and _clean(it.get("q"), 400):
                t = "behavioral" if str(it.get("type")).lower().startswith("b") else "technical"
                item = {"q": _clean(it["q"], 400), "type": t, "focus": _clean(it.get("focus"), 60) or role}
                if str(it.get("from")).lower() == "resume":
                    item["from"] = "resume"
                out.append(item)
        if len(out) >= min(count, 3):
            return {"questions": out[:count], "source": "llm"}

    rng = random.Random()
    pool = list(dict.fromkeys(skills[:8]))
    rng.shuffle(pool)
    rq = _resume_questions(facts, role)
    tech = rq[: max(0, (n_tech + 1) // 2)] if rq else []
    tech = tech[:n_tech]
    for i in range(n_tech - len(tech)):
        if pool and i < len(pool) * 2:
            sk = pool[i % len(pool)]
            tpl = TECHNICAL[(i // len(pool)) % len(TECHNICAL)] if len(pool) > 1 else TECHNICAL[i % len(TECHNICAL)]
            tech.append({"q": tpl.format(skill=sk), "type": "technical", "focus": sk})
        else:
            tpl = ROLE_TECHNICAL[i % len(ROLE_TECHNICAL)]
            tech.append({"q": tpl.format(role=role), "type": "technical", "focus": role})
    beh_pool = BEHAVIORAL[1:]
    rng.shuffle(beh_pool)
    beh_src = [BEHAVIORAL[0]] + beh_pool  # always open with "tell me about yourself" when behavioral questions are asked
    beh = [{"q": t.format(role=role), "type": "behavioral", "focus": "communication"} for t in beh_src[:n_beh]]
    qs = (beh[:1] + tech + beh[1:]) if kind == "mixed" and beh else (tech + beh)
    return {"questions": qs[:count], "source": "rules"}


# ---------- answer feedback ----------
def _keywords(question: str, focus: str) -> list:
    words = re.findall(r"[a-z0-9+#.]{3,}", f"{question} {focus}".lower())
    return [w for w in dict.fromkeys(words) if w not in STOP]


def evaluate(q: dict, answer: str, role: str, level: str) -> dict:
    """Feedback for one answer: {score 0-10, strengths, improvements, tip, source}."""
    answer = answer.strip()
    llm = ai._llm_json(
        "You are a fair, encouraging interview coach. Judge the candidate's answer to the question. Return JSON {\"score\": number 0-10, "
        "\"strengths\": [up to 3 short strings], \"improvements\": [up to 3 short, specific strings], \"tip\": one sentence showing how to "
        "make the answer stronger}. Be honest: a vague or off-topic answer scores low. Never invent facts about the candidate.",
        json.dumps({"role": role, "level": LEVELS.get(level, level), "question": q["q"], "type": q["type"], "answer": answer[:4000]}),
    )
    if llm and isinstance(llm.get("strengths"), list) and isinstance(llm.get("improvements"), list):
        try:
            sc = max(0.0, min(10.0, float(llm.get("score"))))
            return {"score": round(sc, 1), "strengths": [_clean(x, 200) for x in llm["strengths"]][:3],
                    "improvements": [_clean(x, 200) for x in llm["improvements"]][:3], "tip": _clean(llm.get("tip"), 300), "source": "llm"}
        except (TypeError, ValueError):
            pass
    return _rule_feedback(q, answer)


def _rule_feedback(q: dict, answer: str) -> dict:
    low = answer.lower()
    words = len(answer.split())
    strengths, improve = [], []
    pts = 0.0

    # length: 40-180 words reads as a complete spoken answer
    if words < 15:
        improve.append("The answer is very short. Aim for 40 to 150 words so you can explain and give an example.")
    elif words < 40:
        pts += 1.5
        improve.append("Add more detail: explain your reasoning and give one real example.")
    elif words <= 220:
        pts += 3
        strengths.append("Good length. The answer is complete without rambling.")
    else:
        pts += 2
        improve.append("The answer is long. Keep it to about two minutes spoken and lead with the main point.")

    # relevance: share of question/focus keywords that appear in the answer
    kws = _keywords(q["q"], q.get("focus", ""))
    focus_words = [w for w in re.findall(r"[a-z0-9+#.]{2,}", str(q.get("focus", "")).lower()) if w not in STOP]
    hit = sum(1 for w in kws if w in low)
    rel = hit / max(1, min(len(kws), 8))
    if q["type"] == "technical" and q.get("from") != "resume" and focus_words and not any(w in low for w in focus_words):
        improve.append(f"You did not mention {q.get('focus')}. Tie your answer directly to it.")
    elif rel >= 0.35:
        pts += 2
        strengths.append("Stays on topic and uses the key terms from the question.")
    else:
        pts += 0.5
        improve.append("Use the key terms from the question so the interviewer can see you answered it.")

    # structure
    if q["type"] == "behavioral":
        found = [k for k, pat in STAR.items() if re.search(pat, low)]
        pts += 0.75 * len(found)
        if len(found) >= 3:
            strengths.append("Follows a clear Situation, Action, Result shape.")
        else:
            missing = [k for k in ("situation", "task", "action", "result") if k not in found]
            improve.append("Use the STAR method. Your answer is missing: " + ", ".join(missing[:3]) + ".")
    else:
        if len(re.findall(TECH_CUES, answer, re.I)) >= 2:
            pts += 2
            strengths.append("Backs the explanation with reasons or a real example.")
        else:
            pts += 0.5
            improve.append("Support the concept with a real example from a project and say why you chose that approach.")
        if not re.search(r"\b(i |my |we )", low):
            improve.append("Say what YOU did. Interviewers want your own experience, not only a definition.")

    # impact numbers
    if re.search(r"\d+\s*(%|x|percent|users|ms|seconds|hours|days|weeks|lakh|crore|k\b)|\b\d{2,}\b", low):
        pts += 1
        strengths.append("Uses numbers to show impact.")
    else:
        improve.append("Add a number (time saved, users, percentage) to make the result concrete.")

    # fillers
    fill = len(FILLERS.findall(answer))
    if fill >= 4:
        pts -= 1
        improve.append("Cut filler words such as 'basically', 'actually' and 'you know'.")

    score = round(max(0.0, min(10.0, pts)), 1)
    if words < 15:
        score = min(score, 2.5)
    tip = ("Open with a one-line answer, then explain with one real example and end with the result or what you learned."
           if q["type"] == "behavioral" else
           "Start with a simple definition, then show how you used it in a real project and what trade-off you faced.")
    return {"score": score, "strengths": strengths[:3], "improvements": improve[:3], "tip": tip, "source": "rules"}


# ---------- final report ----------
def band(pct: int) -> str:
    return "Interview ready" if pct >= 80 else "Good, a few fixes" if pct >= 60 else "Needs practice" if pct >= 40 else "Start with the basics"


def make_report(role: str, level: str, questions: list, answers: dict) -> dict:
    done = [(i, questions[i], a) for i, a in sorted(((int(k), v) for k, v in answers.items()), key=lambda t: t[0]) if 0 <= i < len(questions)]
    if not done:
        return {"overall": 0, "band": band(0), "areas": [], "summary": "No questions were answered.", "next_steps": [], "answered": 0, "total": len(questions)}
    pct = round(100 * sum(a["score"] for _, _, a in done) / (10 * len(done)))
    areas = []
    for t, label in (("technical", "Technical"), ("behavioral", "Behavioral and HR")):
        sc = [a["score"] for _, q, a in done if q["type"] == t]
        if sc:
            areas.append({"label": label, "score": round(10 * sum(sc) / len(sc)), "answered": len(sc)})
    # the improvement points that came up most often are the next steps
    counts = {}
    for _, _, a in done:
        for s in a.get("improvements", []):
            counts[s] = counts.get(s, 0) + 1
    steps = [s for s, _ in sorted(counts.items(), key=lambda t: -t[1])][:4]
    best = max(done, key=lambda t: t[2]["score"])
    worst = min(done, key=lambda t: t[2]["score"])
    summary = f"You answered {len(done)} of {len(questions)} questions for {role} and scored {pct}%."
    if len(done) > 1:
        summary += f" Strongest answer: question {best[0] + 1}. Weakest: question {worst[0] + 1}."
    llm = ai._llm_json(
        "You are an interview coach. Write a 2-3 sentence honest summary of this mock interview and up to 4 concrete next steps. "
        "Return JSON {\"summary\": string, \"next_steps\": [string]}.",
        json.dumps({"role": role, "level": LEVELS.get(level, level), "score_percent": pct,
                    "answers": [{"q": q["q"], "score": a["score"], "improvements": a.get("improvements", [])} for _, q, a in done]}),
    )
    if llm and llm.get("summary") and isinstance(llm.get("next_steps"), list):
        summary, steps = _clean(llm["summary"], 600), [_clean(x, 200) for x in llm["next_steps"]][:4]
    rules = all(a.get("source") == "rules" for _, _, a in done)
    return {"overall": pct, "band": band(pct), "areas": areas, "summary": summary, "next_steps": steps, "answered": len(done), "total": len(questions),
            "note": "Feedback is rule-based: it checks how your answers are built, not whether the technical content is correct." if rules else ""}
