"""Sort a job into a broad role family (tech and non-tech) from its title, and its department when we have one."""
import re

# Checked in order: the first family whose pattern matches wins. Specific roles come before broad words,
# so "Sales Engineer" is Sales and "Data Engineer" is Data, but "Software Engineer" is Engineering.
CATEGORIES = [
    ("Data & Analytics", r"data (scien|analy|engineer|insight)|machine learning|\bml\b|\bai engineer|analytics|business analyst|\bbi (analyst|developer)|statistic"),
    ("Sales & Business Development", r"\bsales|business development|\bbde\b|\bbdm\b|\bbd (executive|manager)|account (executive|manager|director)|\bkam\b|renewal|partner(ship)? (development|manager|director|solutions)|partnerships|deal (strateg|desk|lead)|business manager|regional director|public sector|emerging business|\bgtm\b|partnership|inside sales|field sales|territory|relationship manager|key account|channel partner|pre-?sales|merchant acquisition|tele ?sales"),
    ("Marketing & Content", r"marketing|\bseo\b|\bsem\b|content|copywriter|\bcopy\b|social media|brand|growth (manager|lead|marketer)|\bpr\b|public relations|communications|community manager|campaign|growth|events?\b|affiliate"),
    ("Customer Support", r"customer (support|success|service|care|experience)|support (executive|associate|specialist|agent)|call cent|\bbpo\b|tele ?caller|client servic|help ?desk|technical support|service desk|escalation|\bcst\b|candidate experience|customer (account|resilience)"),
    ("Finance & Accounts", r"financ|accountant|accounts|accounting|\bar analyst|\bap analyst|pricing|fraud|underwrit|portfolio|wealth|collection|\bsox\b|investment|\brisk\b|revenue|insurance|m&a|consolidation|\berm\b|\baudit|\btax|chartered|\bca\b|treasury|controller|fp&a|credit|collections|billing|payable|receivable|risk (analyst|manager)"),
    ("HR & Recruiting", r"\bhr\b|human resources|recruit|talent\s+(acquisition|management)|compensation|industrial relations|org(anisational|anizational)? development|people tech|people (partner|operations|team)|payroll|learning (and|&) development|hrbp|employee relations|people (process|safety|experience)"),
    ("Legal & Compliance", r"legal|counsel|forensic|surveillance|data privacy|vigilance|investigation|ethics|lawyer|compliance|company secretary|paralegal|regulatory"),
    ("Design & Creative", r"designer|product design|\bux\b|graphic|illustrat|video editor|animator|creative|visual|motion"),
    ("Product & Project", r"product (manager|owner|lead|director|analyst|management)|program (manager|management)|project (manager|coordinator|lead)|scrum master|\bpm\b"),
    ("Engineering & IT", r"software|developer|\bsde\b|engineer|devops|\bsre\b|\bqa\b|tester|testing|programmer|architect|\bit\b|network|security|front ?end|back ?end|full ?stack|android|\bios\b|cloud|system admin|database|technical|secops|siem|\bsap\b"),
    ("Operations & Logistics", r"operation|\bops\b|supply chain|logistic|warehouse|procurement|purchase|delivery|fleet|inventory|store manager|admin|office|facilit|dispatch|workplace|fulfil|last mile|house manager|executive assistant|personal assistant"),
    ("Consulting & Strategy", r"strateg|consult|professional services|corporate development|business process|field cto|policy|research"),
    ("Teaching & Training", r"teacher|trainer|tutor|faculty|lecturer|instructor|educat"),
    ("Healthcare", r"nurse|doctor|pharma|medical|clinic|health|physiotherap|lab technician"),
]
NAMES = [c for c, _ in CATEGORIES] + ["Other"]
_COMPILED = [(c, re.compile(p, re.I)) for c, p in CATEGORIES]


def categorize(title: str, department: str = "") -> str:
    for text in (title, department):
        for name, rx in _COMPILED:
            if text and rx.search(text):
                return name
    return "Other"
