"""Resume Builder templates. Pages are built here on the server, so a premium template's design never reaches a browser
that has not paid for it: a locked preview is watermarked and prints as a blank page with a notice.

Every value from the user goes through esc() before it is put in the page.
"""
import io
import re
from html import escape

TEMPLATES = [
    {"id": "classic", "name": "Simple", "premium": False, "ats": "best",
     "desc": "Clean single column in a standard font. The safest choice for online job portals and ATS software."},
    {"id": "academic", "name": "Academic", "premium": False, "ats": "best",
     "desc": "LaTeX-style serif resume: centred name, ruled capital headings, round bullets. Loved for tech, research and campus roles."},
    {"id": "modern", "name": "Modern", "premium": True, "ats": "high",
     "desc": "Bold name, colour accents and clear section bars. Single column, so ATS software reads it well."},
    {"id": "executive", "name": "Executive", "premium": True, "ats": "high",
     "desc": "Elegant serif type with fine rules. Suits senior, finance, consulting and management roles."},
    {"id": "sidebar", "name": "Professional Sidebar", "premium": True, "ats": "medium",
     "desc": "Two columns with a coloured sidebar for contact, skills and education. Best for emailing or printing."},
    {"id": "compact", "name": "Compact", "premium": True, "ats": "high",
     "desc": "Dense layout that fits more on one page. Good when you have many years of experience."},
    {"id": "fresher", "name": "Fresher", "premium": False, "ats": "best",
     "desc": "Education and projects come first. Made for students, freshers and campus placements."},
    {"id": "minimal", "name": "Minimal", "premium": False, "ats": "best",
     "desc": "Left-aligned, light and airy with plenty of white space. Plain text that every ATS reads."},
    {"id": "timeline", "name": "Timeline", "premium": True, "ats": "high",
     "desc": "A vertical timeline joins your roles and studies, so your career story is easy to follow."},
    {"id": "banner", "name": "Bold Banner", "premium": True, "ats": "high",
     "desc": "A full-width coloured banner for your name. Confident and modern, for sales, marketing and business roles."},
    {"id": "tech", "name": "Tech", "premium": True, "ats": "high",
     "desc": "Code-style headings and skill tags. Made for developers, data and IT roles."},
    {"id": "elegant", "name": "Elegant", "premium": True, "ats": "high",
     "desc": "Serif name, a slim colour bar and dates in a side column. Refined for HR, law, design and teaching."},
    {"id": "creative", "name": "Creative", "premium": True, "ats": "medium",
     "desc": "Initials badge with a right-hand column for skills and contact. Stands out when you email or print it."},
]
TEMPLATE_IDS = {t["id"] for t in TEMPLATES}
PREMIUM_IDS = {t["id"] for t in TEMPLATES if t["premium"]}
ACCENTS = ["#1f3a5f", "#0b7f91", "#7b2d26", "#1d6b4f", "#5b3f8c", "#333333"]
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def esc(v) -> str:
    return escape(str(v or "").strip())


def points(s) -> list:
    """Bullet text from the editor (one point per line) as a list of clean lines."""
    if isinstance(s, list):
        s = "\n".join(str(x) for x in s)
    return [ln.strip().lstrip("-•*▪●– ").strip() for ln in str(s or "").splitlines() if ln.strip().lstrip("-•*▪●– ").strip()]


def dates(item: dict) -> str:
    a, b = (item.get("start") or "").strip(), (item.get("end") or "").strip()
    return f"{a} – {b}" if a and b else a or b


def clean(d: dict) -> dict:
    """Drop empty entries so templates never print empty headings."""
    d = dict(d or {})
    d["skills"] = [s for s in (d.get("skills") or []) if str(s).strip()]
    for k in ("links", "certifications", "languages", "achievements"):
        d[k] = [s for s in (d.get(k) or []) if str(s).strip()]
    d["experience"] = [e for e in (d.get("experience") or []) if any(str(e.get(f) or "").strip() for f in ("role", "company", "points"))]
    d["education"] = [e for e in (d.get("education") or []) if any(str(e.get(f) or "").strip() for f in ("degree", "school"))]
    d["projects"] = [p for p in (d.get("projects") or []) if any(str(p.get(f) or "").strip() for f in ("name", "points"))]
    return d


# ---------------------------------------------------------------------------------------------
# HTML pieces shared by the templates
# ---------------------------------------------------------------------------------------------
def contact_bits(d: dict) -> list:
    return [esc(x) for x in [d.get("email"), d.get("phone"), d.get("location"), *(d.get("links") or [])] if str(x or "").strip()]


def ul(items: list) -> str:
    return "<ul>" + "".join(f"<li>{esc(x)}</li>" for x in items) + "</ul>" if items else ""


def exp_html(d: dict, date_cls="date") -> str:
    out = []
    for e in d["experience"]:
        org = " · ".join(esc(x) for x in [e.get("company"), e.get("location")] if str(x or "").strip())
        out.append(f'<div class="item"><div class="item-head"><div><div class="role">{esc(e.get("role"))}</div>'
                   f'<div class="org">{org}</div></div><div class="{date_cls}">{esc(dates(e))}</div></div>{ul(points(e.get("points")))}</div>')
    return "".join(out)


def edu_html(d: dict, date_cls="date") -> str:
    out = []
    for e in d["education"]:
        org = " · ".join(esc(x) for x in [e.get("school"), e.get("location")] if str(x or "").strip())
        extra = f'<div class="muted">{esc(e.get("details"))}</div>' if str(e.get("details") or "").strip() else ""
        out.append(f'<div class="item"><div class="item-head"><div><div class="role">{esc(e.get("degree"))}</div>'
                   f'<div class="org">{org}</div></div><div class="{date_cls}">{esc(dates(e))}</div></div>{extra}</div>')
    return "".join(out)


def proj_html(d: dict) -> str:
    out = []
    for p in d["projects"]:
        link = f' <span class="muted">· {esc(p.get("link"))}</span>' if str(p.get("link") or "").strip() else ""
        out.append(f'<div class="item"><div class="role">{esc(p.get("name"))}{link}</div>{ul(points(p.get("points")))}</div>')
    return "".join(out)


def section(title: str, body: str, cls: str = "") -> str:
    return f'<section class="sec {cls}"><h2>{esc(title)}</h2>{body}</section>' if body else ""


def main_sections(d: dict, skills_inline=True) -> str:
    html = section("Summary", f"<p>{esc(d.get('summary'))}</p>" if str(d.get("summary") or "").strip() else "")
    if skills_inline and d["skills"]:
        html += section("Skills", '<p class="skills">' + " · ".join(esc(s) for s in d["skills"]) + "</p>")
    html += section("Experience", exp_html(d))
    html += section("Projects", proj_html(d))
    html += section("Education", edu_html(d))
    html += section("Certifications", ul(d["certifications"]))
    html += section("Achievements", ul(d["achievements"]))
    if d["languages"]:
        html += section("Languages", "<p>" + ", ".join(esc(s) for s in d["languages"]) + "</p>")
    return html


BASE_CSS = """
@page { size: A4; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: #fff; }
body { -webkit-print-color-adjust: exact; print-color-adjust: exact; color: #1d1d1f; }
.page { width: 210mm; min-height: 297mm; margin: 0 auto; background: #fff; }
ul { margin: 4px 0 0; padding-left: 18px; } li { margin: 2px 0; }
p { margin: 4px 0; }
.item { margin: 0 0 10px; break-inside: avoid; }
.item-head { display: flex; justify-content: space-between; gap: 12px; align-items: baseline; }
.role { font-weight: 700; }
.date { white-space: nowrap; font-size: .92em; color: #555; }
.muted { color: #666; }
h1, h2 { margin: 0; }
"""


def page(css: str, body: str, title: str) -> str:
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{esc(title)} Resume</title>'
            f"<style>{BASE_CSS}{css}</style></head><body>{body}</body></html>")


# ---------------------------------------------------------------------------------------------
# Templates
# ---------------------------------------------------------------------------------------------
def t_classic(d: dict, accent: str) -> str:
    css = """
body { font-family: Arial, Helvetica, sans-serif; font-size: 10.5pt; line-height: 1.4; }
.page { padding: 16mm 17mm; }
header { text-align: center; margin-bottom: 10px; }
h1 { font-size: 21pt; letter-spacing: .5px; }
.title { font-size: 11.5pt; margin-top: 2px; }
.contact { font-size: 9.5pt; margin-top: 4px; color: #333; }
.sec { margin-top: 12px; }
.sec h2 { font-size: 11pt; text-transform: uppercase; letter-spacing: 1px; border-bottom: 1.2px solid #222; padding-bottom: 2px; margin-bottom: 6px; }
.org { font-style: italic; }
"""
    head = (f'<header><h1>{esc(d.get("name"))}</h1>'
            + (f'<div class="title">{esc(d.get("title"))}</div>' if str(d.get("title") or "").strip() else "")
            + f'<div class="contact">{" | ".join(contact_bits(d))}</div></header>')
    return page(css, f'<div class="page">{head}{main_sections(d)}</div>', d.get("name") or "")


def t_modern(d: dict, accent: str) -> str:
    css = f"""
body {{ font-family: "Segoe UI", Calibri, Arial, sans-serif; font-size: 10.5pt; line-height: 1.45; }}
.page {{ padding: 0 0 14mm; }}
header {{ padding: 14mm 16mm 8mm; border-bottom: 5px solid {accent}; background: {accent}0d; }}
h1 {{ font-size: 26pt; color: {accent}; font-weight: 800; letter-spacing: -.3px; }}
.title {{ font-size: 12.5pt; font-weight: 600; color: #333; margin-top: 2px; }}
.contact {{ margin-top: 8px; font-size: 9.5pt; color: #333; display: flex; flex-wrap: wrap; gap: 4px 14px; }}
.body {{ padding: 4mm 16mm 0; }}
.sec {{ margin-top: 12px; }}
.sec h2 {{ font-size: 11.5pt; color: {accent}; text-transform: uppercase; letter-spacing: 1.4px; display: flex; align-items: center; gap: 10px; margin-bottom: 6px; }}
.sec h2::after {{ content: ""; flex: 1; height: 1.5px; background: {accent}40; }}
.org {{ color: {accent}; font-weight: 600; }}
.skills {{ line-height: 1.7; }}
"""
    head = (f'<header><h1>{esc(d.get("name"))}</h1>'
            + (f'<div class="title">{esc(d.get("title"))}</div>' if str(d.get("title") or "").strip() else "")
            + '<div class="contact">' + "".join(f"<span>{c}</span>" for c in contact_bits(d)) + "</div></header>")
    return page(css, f'<div class="page">{head}<div class="body">{main_sections(d)}</div></div>', d.get("name") or "")


def t_executive(d: dict, accent: str) -> str:
    css = f"""
body {{ font-family: Georgia, "Times New Roman", serif; font-size: 10.8pt; line-height: 1.45; }}
.page {{ padding: 16mm 18mm; }}
header {{ text-align: center; padding-bottom: 8px; border-bottom: 1px solid {accent}; }}
h1 {{ font-size: 25pt; font-weight: 400; letter-spacing: 3px; text-transform: uppercase; color: {accent}; }}
.title {{ font-variant: small-caps; letter-spacing: 1.5px; font-size: 12pt; margin-top: 4px; color: #444; }}
.contact {{ font-size: 9.6pt; margin-top: 6px; color: #444; }}
.sec {{ margin-top: 14px; }}
.sec h2 {{ font-size: 11.5pt; font-weight: 400; font-variant: small-caps; letter-spacing: 2.5px; color: {accent}; text-align: center; margin-bottom: 8px; }}
.sec h2::before, .sec h2::after {{ content: " — "; color: {accent}80; }}
.org {{ font-style: italic; color: #444; }}
.date {{ font-style: italic; }}
.skills {{ text-align: center; }}
"""
    head = (f'<header><h1>{esc(d.get("name"))}</h1>'
            + (f'<div class="title">{esc(d.get("title"))}</div>' if str(d.get("title") or "").strip() else "")
            + f'<div class="contact">{" &nbsp;◦&nbsp; ".join(contact_bits(d))}</div></header>')
    return page(css, f'<div class="page">{head}{main_sections(d)}</div>', d.get("name") or "")


def t_sidebar(d: dict, accent: str) -> str:
    css = f"""
body {{ font-family: "Segoe UI", Calibri, Arial, sans-serif; font-size: 10.3pt; line-height: 1.45; }}
.page {{ display: grid; grid-template-columns: 68mm 1fr; min-height: 297mm; }}
aside {{ background: {accent}; color: #fff; padding: 16mm 8mm 12mm 10mm; }}
aside h1 {{ font-size: 21pt; line-height: 1.15; font-weight: 800; }}
aside .title {{ margin-top: 6px; font-size: 11pt; opacity: .9; }}
aside .sec h2 {{ font-size: 10pt; letter-spacing: 1.6px; text-transform: uppercase; border-bottom: 1px solid rgba(255,255,255,.45); padding-bottom: 3px; margin: 16px 0 7px; }}
aside .line {{ font-size: 9.4pt; margin: 3px 0; word-break: break-word; }}
aside .pill {{ display: inline-block; background: rgba(255,255,255,.16); border-radius: 4px; padding: 2px 7px; margin: 0 4px 5px 0; font-size: 9.2pt; }}
aside .role {{ font-size: 9.8pt; }} aside .org, aside .date, aside .muted {{ color: rgba(255,255,255,.85); font-size: 9.2pt; }}
aside .item-head {{ display: block; }}
main {{ padding: 16mm 13mm 12mm 11mm; }}
main .sec {{ margin-bottom: 12px; }}
main .sec h2 {{ font-size: 12pt; color: {accent}; text-transform: uppercase; letter-spacing: 1.4px; border-bottom: 2px solid {accent}; padding-bottom: 3px; margin-bottom: 7px; }}
main .org {{ color: {accent}; font-weight: 600; }}
"""
    side = f'<aside><h1>{esc(d.get("name"))}</h1>' + (f'<div class="title">{esc(d.get("title"))}</div>' if str(d.get("title") or "").strip() else "")
    side += section("Contact", "".join(f'<div class="line">{c}</div>' for c in contact_bits(d)))
    side += section("Skills", "".join(f'<span class="pill">{esc(s)}</span>' for s in d["skills"]))
    side += section("Education", edu_html(d))
    if d["languages"]:
        side += section("Languages", "".join(f'<div class="line">{esc(s)}</div>' for s in d["languages"]))
    side += "</aside>"
    main = section("Profile", f"<p>{esc(d.get('summary'))}</p>" if str(d.get("summary") or "").strip() else "")
    main += section("Experience", exp_html(d)) + section("Projects", proj_html(d))
    main += section("Certifications", ul(d["certifications"])) + section("Achievements", ul(d["achievements"]))
    return page(css, f'<div class="page">{side}<main>{main}</main></div>', d.get("name") or "")


def t_compact(d: dict, accent: str) -> str:
    css = f"""
body {{ font-family: Calibri, "Segoe UI", Arial, sans-serif; font-size: 9.8pt; line-height: 1.35; }}
.page {{ padding: 11mm 13mm; }}
header {{ display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; border-bottom: 3px solid {accent}; padding-bottom: 6px; }}
h1 {{ font-size: 22pt; color: {accent}; font-weight: 800; }}
.title {{ font-size: 11pt; font-weight: 600; }}
.contact {{ text-align: right; font-size: 9pt; line-height: 1.5; }}
.sec {{ display: grid; grid-template-columns: 30mm 1fr; gap: 10px; padding: 7px 0; border-bottom: 1px solid #e3e3e3; }}
.sec h2 {{ font-size: 9.6pt; text-transform: uppercase; letter-spacing: 1.2px; color: {accent}; padding-top: 1px; }}
.item {{ margin-bottom: 6px; }}
.org {{ color: #444; font-weight: 600; }}
.skills {{ columns: 3; column-gap: 14px; }}
"""
    head = (f'<header><div><h1>{esc(d.get("name"))}</h1>'
            + (f'<div class="title">{esc(d.get("title"))}</div>' if str(d.get("title") or "").strip() else "")
            + '</div><div class="contact">' + "<br>".join(contact_bits(d)) + "</div></header>")
    body = main_sections(d, skills_inline=False)
    if d["skills"]:
        skills = section("Skills", '<div class="skills">' + "".join(f"<div>▸ {esc(s)}</div>" for s in d["skills"]) + "</div>")
        body = body.replace('<section class="sec "><h2>Experience</h2>', skills + '<section class="sec "><h2>Experience</h2>', 1) if "<h2>Experience</h2>" in body else skills + body
    return page(css, f'<div class="page">{head}{body}</div>', d.get("name") or "")


def has(d: dict, k: str) -> bool:
    return bool(str(d.get(k) or "").strip())


def title_html(d: dict) -> str:
    return f'<div class="title">{esc(d.get("title"))}</div>' if has(d, "title") else ""


def ordered_sections(d: dict, order: list, skills_html=None) -> str:
    """Sections in a chosen order. skills_html lets a template draw skills its own way."""
    parts = {
        "summary": lambda: section("Summary", f"<p>{esc(d.get('summary'))}</p>" if has(d, "summary") else ""),
        "skills": lambda: section("Skills", skills_html if skills_html is not None else
                                  ('<p class="skills">' + " · ".join(esc(s) for s in d["skills"]) + "</p>" if d["skills"] else "")),
        "experience": lambda: section("Experience", exp_html(d)),
        "projects": lambda: section("Projects", proj_html(d)),
        "education": lambda: section("Education", edu_html(d)),
        "certifications": lambda: section("Certifications", ul(d["certifications"])),
        "achievements": lambda: section("Achievements", ul(d["achievements"])),
        "languages": lambda: section("Languages", "<p>" + ", ".join(esc(s) for s in d["languages"]) + "</p>" if d["languages"] else ""),
    }
    return "".join(parts[k]() for k in order)


ALL_ORDER = ["summary", "skills", "experience", "projects", "education", "certifications", "achievements", "languages"]


def t_fresher(d: dict, accent: str) -> str:
    css = """
body { font-family: Calibri, Arial, Helvetica, sans-serif; font-size: 10.8pt; line-height: 1.42; }
.page { padding: 15mm 17mm; }
header { border-bottom: 2px solid #222; padding-bottom: 6px; margin-bottom: 4px; }
h1 { font-size: 22pt; }
.title { font-size: 11.5pt; font-weight: 600; color: #333; }
.contact { font-size: 9.6pt; margin-top: 3px; color: #333; }
.sec { margin-top: 11px; }
.sec h2 { font-size: 11pt; text-transform: uppercase; letter-spacing: 1px; background: #f0f0f0; padding: 3px 6px; margin-bottom: 6px; }
.org { color: #333; }
"""
    head = f'<header><h1>{esc(d.get("name"))}</h1>{title_html(d)}<div class="contact">{" | ".join(contact_bits(d))}</div></header>'
    body = ordered_sections(d, ["summary", "education", "projects", "skills", "experience", "certifications", "achievements", "languages"])
    return page(css, f'<div class="page">{head}{body}</div>', d.get("name") or "")


def t_minimal(d: dict, accent: str) -> str:
    css = """
body { font-family: "Helvetica Neue", Arial, sans-serif; font-size: 10.4pt; line-height: 1.55; color: #222; }
.page { padding: 20mm 22mm; }
h1 { font-size: 24pt; font-weight: 300; letter-spacing: .5px; }
.title { font-size: 11pt; color: #555; margin-top: 2px; }
.contact { font-size: 9.4pt; color: #555; margin-top: 8px; }
.sec { margin-top: 18px; }
.sec h2 { font-size: 9.5pt; font-weight: 700; text-transform: uppercase; letter-spacing: 2.5px; color: #777; margin-bottom: 6px; }
.org { color: #555; }
.date { color: #777; }
"""
    head = f'<header><h1>{esc(d.get("name"))}</h1>{title_html(d)}<div class="contact">{" · ".join(contact_bits(d))}</div></header>'
    return page(css, f'<div class="page">{head}{main_sections(d)}</div>', d.get("name") or "")


def t_timeline(d: dict, accent: str) -> str:
    css = f"""
body {{ font-family: "Segoe UI", Calibri, Arial, sans-serif; font-size: 10.4pt; line-height: 1.45; }}
.page {{ padding: 15mm 16mm; }}
header {{ margin-bottom: 6px; }}
h1 {{ font-size: 25pt; font-weight: 800; color: #1d1d1f; }} h1 span {{ color: {accent}; }}
.title {{ font-size: 12pt; color: {accent}; font-weight: 600; }}
.contact {{ font-size: 9.5pt; color: #444; margin-top: 5px; display: flex; flex-wrap: wrap; gap: 3px 14px; }}
.sec {{ margin-top: 13px; }}
.sec h2 {{ font-size: 11.5pt; text-transform: uppercase; letter-spacing: 1.5px; color: {accent}; margin-bottom: 7px; }}
.tl .item {{ position: relative; padding-left: 20px; margin: 0; padding-bottom: 10px; border-left: 2px solid {accent}40; margin-left: 5px; }}
.tl .item:last-child {{ border-left-color: transparent; }}
.tl .item::before {{ content: ""; position: absolute; left: -7px; top: 3px; width: 10px; height: 10px; border-radius: 50%; background: #fff; border: 2px solid {accent}; }}
.org {{ color: #444; font-weight: 600; }}
.date {{ color: {accent}; font-weight: 600; }}
.skills {{ line-height: 1.8; }}
"""
    parts = (d.get("name") or "").split(" ", 1)
    name = esc(parts[0]) + (f" <span>{esc(parts[1])}</span>" if len(parts) > 1 else "")
    head = f'<header><h1>{name}</h1>{title_html(d)}<div class="contact">' + "".join(f"<span>{c}</span>" for c in contact_bits(d)) + "</div></header>"
    body = ordered_sections(d, ["summary", "skills"])
    body += section("Experience", exp_html(d), "tl") + section("Education", edu_html(d), "tl")
    body += ordered_sections(d, ["projects", "certifications", "achievements", "languages"])
    return page(css, f'<div class="page">{head}{body}</div>', d.get("name") or "")


def t_banner(d: dict, accent: str) -> str:
    css = f"""
body {{ font-family: "Segoe UI", Calibri, Arial, sans-serif; font-size: 10.5pt; line-height: 1.45; }}
.page {{ padding: 0 0 14mm; }}
header {{ background: {accent}; color: #fff; padding: 13mm 16mm 10mm; }}
h1 {{ font-size: 28pt; font-weight: 800; text-transform: uppercase; letter-spacing: 1.5px; }}
.title {{ font-size: 12.5pt; margin-top: 3px; opacity: .92; }}
.bar {{ background: {accent}1a; padding: 3mm 16mm; font-size: 9.5pt; display: flex; flex-wrap: wrap; gap: 3px 16px; color: #222; }}
.body {{ padding: 2mm 16mm 0; }}
.sec {{ margin-top: 13px; }}
.sec h2 {{ display: inline-block; font-size: 11pt; text-transform: uppercase; letter-spacing: 1.4px; color: #fff; background: {accent}; padding: 2px 10px; border-radius: 3px; margin-bottom: 7px; }}
.org {{ color: {accent}; font-weight: 600; }}
"""
    head = (f'<header><h1>{esc(d.get("name"))}</h1>{title_html(d)}</header>'
            '<div class="bar">' + "".join(f"<span>{c}</span>" for c in contact_bits(d)) + "</div>")
    return page(css, f'<div class="page">{head}<div class="body">{main_sections(d)}</div></div>', d.get("name") or "")


def t_tech(d: dict, accent: str) -> str:
    css = f"""
body {{ font-family: "Segoe UI", Calibri, Arial, sans-serif; font-size: 10.3pt; line-height: 1.45; }}
.page {{ padding: 14mm 15mm; }}
header {{ border-left: 4px solid {accent}; padding-left: 12px; }}
h1 {{ font-family: Consolas, "Courier New", monospace; font-size: 23pt; }}
.title {{ font-family: Consolas, "Courier New", monospace; color: {accent}; font-size: 11pt; margin-top: 2px; }}
.contact {{ font-size: 9.3pt; color: #444; margin-top: 5px; display: flex; flex-wrap: wrap; gap: 2px 14px; }}
.sec {{ margin-top: 13px; }}
.sec h2 {{ font-family: Consolas, "Courier New", monospace; font-size: 11pt; color: {accent}; margin-bottom: 6px; border-bottom: 1px dashed {accent}80; padding-bottom: 2px; }}
.sec h2::before {{ content: "// "; color: #999; }}
.tags span {{ display: inline-block; font-family: Consolas, "Courier New", monospace; font-size: 9.2pt; border: 1px solid {accent}60; background: {accent}0f; color: #222; border-radius: 4px; padding: 1px 7px; margin: 0 5px 5px 0; }}
.org {{ color: {accent}; font-weight: 600; }}
.date {{ font-family: Consolas, "Courier New", monospace; font-size: 9pt; }}
"""
    head = f'<header><h1>{esc(d.get("name"))}</h1>{title_html(d)}<div class="contact">' + "".join(f"<span>{c}</span>" for c in contact_bits(d)) + "</div></header>"
    tags = '<div class="tags">' + "".join(f"<span>{esc(s)}</span>" for s in d["skills"]) + "</div>" if d["skills"] else ""
    body = ordered_sections(d, ALL_ORDER, tags)
    return page(css, f'<div class="page">{head}{body}</div>', d.get("name") or "")


def t_elegant(d: dict, accent: str) -> str:
    css = f"""
body {{ font-family: Cambria, Georgia, serif; font-size: 10.6pt; line-height: 1.48; }}
.page {{ display: grid; grid-template-columns: 6mm 1fr; column-gap: 12mm; min-height: 297mm; }}
.inner {{ padding: 15mm 17mm 15mm 0; }}
.stripe {{ background: {accent}; }}
h1 {{ font-size: 27pt; font-weight: 400; color: {accent}; }}
.title {{ font-family: Calibri, Arial, sans-serif; text-transform: uppercase; letter-spacing: 2px; font-size: 10pt; color: #555; margin-top: 2px; }}
.contact {{ font-family: Calibri, Arial, sans-serif; font-size: 9.4pt; color: #444; margin-top: 7px; padding-bottom: 8px; border-bottom: 1px solid #ddd; }}
.sec {{ margin-top: 13px; }}
.sec h2 {{ font-size: 13pt; font-weight: 400; font-style: italic; color: {accent}; margin-bottom: 6px; }}
.item-head {{ display: grid; grid-template-columns: 1fr 34mm; }}
.date {{ text-align: right; font-family: Calibri, Arial, sans-serif; font-size: 9.2pt; color: #666; }}
.org {{ font-style: italic; color: #444; }}
"""
    head = f'<header><h1>{esc(d.get("name"))}</h1>{title_html(d)}<div class="contact">{" &nbsp;|&nbsp; ".join(contact_bits(d))}</div></header>'
    return page(css, f'<div class="page"><div class="stripe"></div><div class="inner">{head}{main_sections(d)}</div></div>', d.get("name") or "")


def t_creative(d: dict, accent: str) -> str:
    css = f"""
body {{ font-family: "Segoe UI", Calibri, Arial, sans-serif; font-size: 10.2pt; line-height: 1.45; }}
.page {{ display: grid; grid-template-columns: 1fr 62mm; min-height: 297mm; }}
main {{ padding: 15mm 10mm 12mm 15mm; }}
.top {{ display: flex; align-items: center; gap: 12px; margin-bottom: 8px; }}
.badge {{ flex: none; width: 17mm; height: 17mm; border-radius: 50%; background: {accent}; color: #fff; display: flex; align-items: center; justify-content: center; font-size: 17pt; font-weight: 800; letter-spacing: 1px; }}
h1 {{ font-size: 23pt; font-weight: 800; line-height: 1.1; }}
.title {{ color: {accent}; font-weight: 600; font-size: 11.5pt; }}
main .sec {{ margin-top: 12px; }}
main .sec h2 {{ font-size: 11.5pt; text-transform: uppercase; letter-spacing: 1.3px; color: {accent}; margin-bottom: 6px; }}
main .sec h2::after {{ content: ""; display: block; width: 28px; height: 3px; background: {accent}; border-radius: 2px; margin-top: 3px; }}
main .org {{ color: {accent}; font-weight: 600; }}
aside {{ background: {accent}12; border-left: 1px solid {accent}30; padding: 15mm 8mm 12mm; }}
aside .sec h2 {{ font-size: 10pt; text-transform: uppercase; letter-spacing: 1.5px; color: {accent}; margin: 4px 0 7px; }}
aside .sec {{ margin-bottom: 14px; }}
aside .line {{ font-size: 9.3pt; margin: 3px 0; word-break: break-word; }}
aside .pill {{ display: inline-block; font-size: 9.2pt; background: #fff; border: 1px solid {accent}40; border-radius: 99px; padding: 2px 9px; margin: 0 4px 5px 0; }}
"""
    initials = "".join(w[0] for w in (d.get("name") or "").split()[:2]).upper()
    top = f'<div class="top"><div class="badge">{esc(initials)}</div><div><h1>{esc(d.get("name"))}</h1>{title_html(d)}</div></div>'
    main = top + ordered_sections(d, ["summary", "experience", "projects", "education", "achievements"])
    side = section("Contact", "".join(f'<div class="line">{c}</div>' for c in contact_bits(d)))
    side += section("Skills", "".join(f'<span class="pill">{esc(s)}</span>' for s in d["skills"]))
    side += section("Certifications", "".join(f'<div class="line">{esc(c)}</div>' for c in d["certifications"]))
    if d["languages"]:
        side += section("Languages", "".join(f'<div class="line">{esc(s)}</div>' for s in d["languages"]))
    return page(css, f'<div class="page"><main>{main}</main><aside>{side}</aside></div>', d.get("name") or "")


def t_academic(d: dict, accent: str) -> str:
    css = """
body { font-family: "Latin Modern Roman", "CMU Serif", "Computer Modern", "Times New Roman", Times, serif; font-size: 10.6pt; line-height: 1.38; color: #111; }
.page { padding: 13mm 15mm; }
header { text-align: center; }
h1 { font-size: 25pt; font-weight: 700; }
.title { font-size: 11.5pt; margin-top: 1px; }
.contact { font-size: 9.8pt; margin-top: 4px; }
.sec { margin-top: 11px; }
.sec h2 { font-size: 11pt; font-weight: 700; text-transform: uppercase; letter-spacing: .4px; border-bottom: 1px solid #111; padding-bottom: 1px; margin-bottom: 5px; }
.item { margin: 0 0 6px 6px; }
.role, .org { font-weight: 700; }
.date { color: #111; text-align: right; font-size: 10pt; }
.item ul { padding-left: 20px; list-style: circle; } .item li { margin: 1px 0; }
.sec > ul { padding-left: 26px; list-style: circle; }
.skills { margin-left: 6px; }
"""
    head = (f'<header><h1>{esc(d.get("name"))}</h1>{title_html(d)}'
            f'<div class="contact">{" &nbsp;|&nbsp; ".join(contact_bits(d))}</div></header>')
    body = ordered_sections(d, ["summary", "education", "skills", "experience", "projects", "certifications", "achievements", "languages"])
    return page(css, f'<div class="page">{head}{body}</div>', d.get("name") or "")

RENDER = {"academic": t_academic, "fresher": t_fresher, "minimal": t_minimal, "timeline": t_timeline, "banner": t_banner, "tech": t_tech,
          "elegant": t_elegant, "creative": t_creative,
          "classic": t_classic, "modern": t_modern, "executive": t_executive, "sidebar": t_sidebar, "compact": t_compact}

LOCK_CSS = """
.wm { position: fixed; inset: 0; pointer-events: none; z-index: 50; overflow: hidden; }
.wm div { position: absolute; left: -20%; width: 140%; text-align: center; transform: rotate(-28deg); font: 700 30px Arial, sans-serif;
  color: rgba(200, 30, 30, .13); letter-spacing: 6px; white-space: nowrap; }
.print-lock { display: none; }
@media print { .page, .wm { display: none !important; } .print-lock { display: block; font: 16px Arial, sans-serif; padding: 40mm 20mm; text-align: center; } }
"""


def render(data: dict, template: str, accent: str = "", locked: bool = False, price: int = 0) -> str:
    template = template if template in TEMPLATE_IDS else "classic"
    accent = accent if HEX_RE.match(accent or "") else ACCENTS[0]
    html = RENDER[template](clean(data), accent)
    if locked:
        rows = "".join(f'<div style="top:{12 + i * 18}%">PREVIEW · UNLOCK FOR ₹{price}</div>' for i in range(6))
        html = html.replace("</style>", LOCK_CSS + "</style>", 1).replace(
            "<body>", f'<body><div class="wm" aria-hidden="true">{rows}</div><div class="print-lock">'
                      f"This premium template is locked. Unlock it in Awake India Jobs to download it.</div>", 1)
    return html


# ---------------------------------------------------------------------------------------------
# Plain text (for the ATS check) and DOCX (ATS-safe download)
# ---------------------------------------------------------------------------------------------
def to_text(data: dict) -> str:
    d = clean(data)
    out = [str(d.get("name") or ""), str(d.get("title") or ""), " | ".join(str(x) for x in [d.get("email"), d.get("phone"), d.get("location"), *d["links"]] if x)]
    if str(d.get("summary") or "").strip():
        out += ["", "Summary", d["summary"]]
    if d["skills"]:
        out += ["", "Skills", ", ".join(d["skills"])]
    if d["experience"]:
        out += ["", "Experience"]
        for e in d["experience"]:
            out.append(" - ".join(x for x in [e.get("role"), e.get("company"), e.get("location"), dates(e)] if x))
            out += ["- " + p for p in points(e.get("points"))]
    if d["projects"]:
        out += ["", "Projects"]
        for p in d["projects"]:
            out.append(" - ".join(x for x in [p.get("name"), p.get("link")] if x))
            out += ["- " + x for x in points(p.get("points"))]
    if d["education"]:
        out += ["", "Education"]
        for e in d["education"]:
            out.append(" - ".join(x for x in [e.get("degree"), e.get("school"), e.get("location"), dates(e), e.get("details")] if x))
    for key, label in (("certifications", "Certifications"), ("achievements", "Achievements")):
        if d[key]:
            out += ["", label] + ["- " + x for x in d[key]]
    if d["languages"]:
        out += ["", "Languages", ", ".join(d["languages"])]
    return "\n".join(str(x) for x in out)


def to_docx(data: dict, accent: str = "") -> bytes:
    import docx
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    from docx.shared import Mm, Pt

    d = clean(data)
    hexcol = accent.lstrip('#').upper() if HEX_RE.match(accent or '') else '222222'
    doc = docx.Document()
    for s in doc.sections:
        s.top_margin = s.bottom_margin = Mm(15)
        s.left_margin = s.right_margin = Mm(17)
    st = doc.styles["Normal"]
    st.font.name = "Arial"
    st.font.size = Pt(10.5)
    st.paragraph_format.space_after = Pt(2)

    def para(text="", bold=False, size=None, align=None, italic=False, after=2):
        p = doc.add_paragraph()
        if text:
            r = p.add_run(text)
            r.bold, r.italic = bold, italic
            if size:
                r.font.size = Pt(size)
        if align:
            p.alignment = align
        p.paragraph_format.space_after = Pt(after)
        return p

    def heading(text):
        p = para(text.upper(), bold=True, size=11, after=3)
        p.paragraph_format.space_before = Pt(9)
        border = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        for k, v in (("w:val", "single"), ("w:sz", "8"), ("w:space", "1"), ("w:color", hexcol)):
            bottom.set(qn(k), v)
        border.append(bottom)
        p._p.get_or_add_pPr().append(border)

    def bullets(items):
        for x in items:
            doc.add_paragraph(x, style="List Bullet").paragraph_format.space_after = Pt(1)

    para(d.get("name") or "", bold=True, size=20, align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
    if d.get("title"):
        para(d["title"], size=11.5, align=WD_ALIGN_PARAGRAPH.CENTER, after=0)
    para(" | ".join(str(x) for x in [d.get("email"), d.get("phone"), d.get("location"), *d["links"]] if x), size=9.5, align=WD_ALIGN_PARAGRAPH.CENTER)
    if str(d.get("summary") or "").strip():
        heading("Summary"); para(d["summary"])
    if d["skills"]:
        heading("Skills"); para(" · ".join(d["skills"]))
    if d["experience"]:
        heading("Experience")
        for e in d["experience"]:
            p = para(after=0)
            p.add_run(e.get("role") or "").bold = True
            if dates(e):
                p.add_run("    " + dates(e))
            org = " · ".join(x for x in [e.get("company"), e.get("location")] if x)
            if org:
                para(org, italic=True, after=1)
            bullets(points(e.get("points")))
    if d["projects"]:
        heading("Projects")
        for pr in d["projects"]:
            p = para(after=0)
            p.add_run(pr.get("name") or "").bold = True
            if pr.get("link"):
                p.add_run(" · " + pr["link"])
            bullets(points(pr.get("points")))
    if d["education"]:
        heading("Education")
        for e in d["education"]:
            p = para(after=0)
            p.add_run(e.get("degree") or "").bold = True
            if dates(e):
                p.add_run("    " + dates(e))
            org = " · ".join(x for x in [e.get("school"), e.get("location")] if x)
            if org:
                para(org, italic=True, after=0)
            if e.get("details"):
                para(e["details"], after=2)
    for key, label in (("certifications", "Certifications"), ("achievements", "Achievements")):
        if d[key]:
            heading(label); bullets(d[key])
    if d["languages"]:
        heading("Languages"); para(", ".join(d["languages"]))
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
