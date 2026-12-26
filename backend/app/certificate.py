"""Certificate PDF for passed skill assessments (A4 landscape, drawn with reportlab, no extra dependency).

The certificate shows who passed what, the score and grade, a topic-wise skill breakdown, time taken, optional percentile,
and an ID that can be checked on the public verification page.
"""
import io
from datetime import datetime
from typing import List, Optional

GRADE_TEXT = {
    "Distinction": "Demonstrated outstanding command of the subject, with a score in the top band of the assessment.",
    "Merit": "Demonstrated strong, job-ready knowledge of the subject across the topics tested.",
    "Pass": "Demonstrated the working knowledge of the subject required to pass the assessment.",
}


def fmt_duration(seconds: int) -> str:
    m, s = divmod(max(0, int(seconds)), 60)
    return f"{m}m {s:02d}s"


def build_certificate(*, name: str, role: str, subject: str, pct: int, grade: str, when: datetime, code: str, verify_url: str,
                      topics: List[dict], correct: int, total: int, seconds: int, better_than: Optional[int] = None) -> bytes:
    from reportlab.lib.colors import HexColor, white
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.pdfgen import canvas

    navy, teal, gold = HexColor("#10243e"), HexColor("#0b7f91"), HexColor("#b8860b")
    ink, muted, track = HexColor("#17202b"), HexColor("#5d6b79"), HexColor("#e6ebef")
    w, h = landscape(A4)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(w, h))
    c.setTitle(f"Certificate - {subject} - {name}")
    c.setAuthor("Awake India Jobs")
    c.setSubject(f"Certificate ID {code}")

    def spaced(text, font, size, x, y, space=2.0, align="center", color=None):
        if color is not None:
            c.setFillColor(color)
        width = c.stringWidth(text, font, size) + space * (len(text) - 1)
        x0 = x - width / 2 if align == "center" else x
        t = c.beginText(x0, y)
        t.setFont(font, size)
        t.setCharSpace(space)
        t.textOut(text)
        t.setCharSpace(0)  # the spacing would otherwise stay on for all text drawn afterwards
        c.drawText(t)

    def fit(text, font, size, max_w, min_size=10):
        while size > min_size and c.stringWidth(text, font, size) > max_w:
            size -= 1
        return size

    def clip(text, font, size, max_w):
        if c.stringWidth(text, font, size) <= max_w:
            return text
        while text and c.stringWidth(text + "..", font, size) > max_w:
            text = text[:-1]
        return text.rstrip() + ".."

    cx = w / 2

    # background, guilloche-style rings, frame
    c.setFillColor(HexColor("#fffdf8"))
    c.rect(0, 0, w, h, stroke=0, fill=1)
    c.setStrokeColor(HexColor("#eef3f5"))
    c.setLineWidth(0.6)
    for r in range(40, 330, 12):
        c.circle(cx, h / 2 - 20, r, stroke=1, fill=0)
    c.setStrokeColor(navy)
    c.setLineWidth(5)
    c.rect(18, 18, w - 36, h - 36)
    c.setStrokeColor(gold)
    c.setLineWidth(1.4)
    c.rect(27, 27, w - 54, h - 54)
    c.setStrokeColor(navy)
    c.setLineWidth(0.4)
    c.rect(32, 32, w - 64, h - 64)
    for x, y in ((27, 27), (w - 27, 27), (27, h - 27), (w - 27, h - 27)):
        c.setFillColor(gold)
        c.circle(x, y, 7, stroke=0, fill=1)
        c.setFillColor(HexColor("#fffdf8"))
        c.circle(x, y, 3.5, stroke=0, fill=1)

    # header: logo mark and name
    ty = h - 66
    c.setFillColor(navy)
    c.circle(cx - 118, ty + 5, 15, stroke=0, fill=1)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 17)
    c.drawCentredString(cx - 118, ty - 1, "A")
    spaced("AWAKE INDIA JOBS", "Helvetica-Bold", 17, cx + 12, ty + 3, 2.2, color=navy)
    spaced("SKILL ASSESSMENT & VERIFICATION", "Helvetica", 7.5, cx + 12, ty - 12, 2.4, color=gold)

    # title
    spaced("CERTIFICATE", "Times-Bold", 42, cx, h - 128, 6, color=navy)
    spaced("OF ACHIEVEMENT", "Helvetica-Bold", 11, cx, h - 148, 4, color=gold)
    c.setStrokeColor(gold)
    c.setLineWidth(0.8)
    c.line(cx - 150, h - 160, cx - 10, h - 160)
    c.line(cx + 10, h - 160, cx + 150, h - 160)
    c.setFillColor(gold)
    c.saveState()
    c.translate(cx, h - 160)
    c.rotate(45)
    c.rect(-3.5, -3.5, 7, 7, stroke=0, fill=1)
    c.restoreState()

    # recipient
    c.setFillColor(muted)
    c.setFont("Times-Italic", 13)
    c.drawCentredString(cx, h - 184, "This is to certify that")
    c.setFillColor(teal)
    size = fit(name, "Times-BoldItalic", 38, w - 220, 18)
    c.setFont("Times-BoldItalic", size)
    c.drawCentredString(cx, h - 222, name)
    c.setStrokeColor(gold)
    c.setLineWidth(0.9)
    c.line(cx - 200, h - 231, cx + 200, h - 231)

    c.setFillColor(ink)
    c.setFont("Helvetica", 11.5)
    c.drawCentredString(cx, h - 250, "has successfully cleared the")
    line = f"{subject} Assessment"
    c.setFont("Helvetica-Bold", fit(line, "Helvetica-Bold", 20, w - 200, 12))
    c.drawCentredString(cx, h - 274, line)
    pre, role_t = "for the role of  ", clip(role, "Helvetica-Bold", 13, w - 380)
    wp, wr = c.stringWidth(pre, "Helvetica", 12), c.stringWidth(role_t, "Helvetica-Bold", 13)
    x0 = cx - (wp + wr) / 2
    c.setFont("Helvetica", 12)
    c.drawString(x0, h - 294, pre)
    c.setFillColor(teal)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(x0 + wp, h - 294, role_t)
    c.setFillColor(muted)
    c.setFont("Helvetica-Oblique", 9.5)
    c.drawCentredString(cx, h - 313, GRADE_TEXT.get(grade, GRADE_TEXT["Pass"]))

    # skills panel (left)
    px, top = 62, h - 340
    spaced("SKILLS ASSESSED", "Helvetica-Bold", 8, px, top, 1.8, align="left", color=navy)
    c.setStrokeColor(gold)
    c.setLineWidth(0.8)
    c.line(px, top - 5, px + 260, top - 5)
    rows = sorted(topics, key=lambda t: -t["percent"])[:5]
    y = top - 21
    for t in rows:
        p = int(t["percent"])
        col = HexColor("#0f9d58") if p >= 70 else HexColor("#d99a00") if p >= 50 else HexColor("#d64545")
        c.setFillColor(ink)
        c.setFont("Helvetica", 8.5)
        c.drawString(px, y, clip(t["topic"], "Helvetica", 8.5, 112))
        c.setFillColor(track)
        c.roundRect(px + 120, y - 1.5, 105, 7, 3, stroke=0, fill=1)
        c.setFillColor(col)
        c.roundRect(px + 120, y - 1.5, max(4, 105 * p / 100), 7, 3, stroke=0, fill=1)
        c.setFillColor(ink)
        c.setFont("Helvetica-Bold", 8.5)
        c.drawRightString(px + 260, y, f"{p}%")
        y -= 17

    # seal (centre)
    sx, sy = cx, h - 405
    c.setFillColor(gold)
    for i in range(24):  # scalloped edge
        c.saveState()
        c.translate(sx, sy)
        c.rotate(i * 15)
        c.circle(0, 47, 5, stroke=0, fill=1)
        c.restoreState()
    c.circle(sx, sy, 47, stroke=0, fill=1)
    c.setFillColor(navy)
    c.circle(sx, sy, 41, stroke=0, fill=1)
    c.setStrokeColor(gold)
    c.setLineWidth(1)
    c.circle(sx, sy, 37, stroke=1, fill=0)
    c.setFillColor(HexColor("#f2d98a"))
    c.setFont("Helvetica-Bold", 7)
    c.drawCentredString(sx, sy + 24, "SCORE")
    c.setFillColor(white)
    c.setFont("Times-Bold", 27)
    c.drawCentredString(sx, sy + 1, f"{pct}%")
    c.setFillColor(HexColor("#f2d98a"))
    c.setFont("Helvetica-Bold", fit(grade.upper(), "Helvetica-Bold", 8.5, 62, 6))
    c.drawCentredString(sx, sy - 16, grade.upper())
    c.setFont("Helvetica", 6)
    c.drawCentredString(sx, sy - 27, "VERIFIED")

    # verification panel (right)
    vx = w - 62 - 260
    spaced("VERIFY THIS CERTIFICATE", "Helvetica-Bold", 8, vx, top, 1.8, align="left", color=navy)
    c.setStrokeColor(gold)
    c.setLineWidth(0.8)
    c.line(vx, top - 5, vx + 260, top - 5)
    c.setFillColor(ink)
    c.setFont("Helvetica", 8.5)
    c.drawString(vx, top - 23, "Employers can confirm this certificate is genuine")
    c.drawString(vx, top - 36, "by opening the page below and checking the ID.")
    c.setFillColor(muted)
    c.setFont("Helvetica-Bold", 6.5)
    c.drawString(vx, top - 56, "VERIFICATION PAGE")
    c.setFillColor(teal)
    c.setFont("Helvetica", 8.5)
    c.drawString(vx, top - 68, clip(verify_url, "Helvetica", 8.5, 260))

    # stats row
    stats = [("QUESTIONS CORRECT", f"{correct} / {total}"), ("TIME TAKEN", fmt_duration(seconds)), ("PASS MARK", "60%")]
    if better_than:
        stats.append(("RANKING", f"Better than {better_than}%"))
    else:
        stats.append(("GRADE", grade))
    cell = 150
    sx0 = px
    sy0 = 116
    c.setStrokeColor(HexColor("#d9e2e8"))
    c.setLineWidth(0.6)
    for i, (lab, val) in enumerate(stats):
        x = sx0 + i * cell
        if i:
            c.line(x - 10, sy0 - 6, x - 10, sy0 + 20)
        c.setFillColor(muted)
        c.setFont("Helvetica-Bold", 6.5)
        c.drawString(x, sy0 + 14, lab)
        c.setFillColor(navy)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(x, sy0, val)

    # footer: signature, date, id
    fy = 78
    c.setStrokeColor(navy)
    c.setLineWidth(0.6)
    c.line(px, fy, px + 140, fy)
    c.setFillColor(navy)
    c.setFont("Times-BoldItalic", 17)
    c.drawString(px + 6, fy + 5, "Awake India Jobs")
    c.setFillColor(muted)
    c.setFont("Helvetica", 7.5)
    c.drawString(px, fy - 11, "Assessment Team, authorised signatory")

    mx = 280
    c.setFillColor(muted)
    c.setFont("Helvetica-Bold", 6.5)
    c.drawString(mx, fy + 14, "DATE OF ISSUE")
    c.drawString(mx + 130, fy + 14, "CERTIFICATE ID")
    c.setFillColor(ink)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(mx, fy - 1, when.strftime("%d %B %Y"))
    c.setFont("Courier-Bold", 12)
    c.drawString(mx + 130, fy - 1, code)

    c.setFillColor(muted)
    c.setFont("Helvetica", 6.8)
    c.drawCentredString(cx, 46, "Issued after a timed online multiple-choice assessment on Awake India Jobs. It certifies a skill assessment result and is not an academic degree.")
    c.showPage()
    c.save()
    return buf.getvalue()
