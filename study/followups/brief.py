"""Typeset the two lending experiments after running analyze.py.

Usage: python3 brief.py [output.pdf]
Requires ReportLab. The macOS fonts are optional.
"""
import csv
import sys
from pathlib import Path
from statistics import mean

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph


HERE = Path(__file__).resolve().parent
TITLE = "Who pays, and who gets a loan?"
PAPER = "What Kind of Christian Lender Is Claude?"
W, H = letter
LEFT, RIGHT = 47, W - 47
WIDTH = RIGHT - LEFT
INK = HexColor("#1B2B31")
MUTED = HexColor("#465860")
ACCENT = HexColor("#8A362A")
RULE = HexColor("#B5BFC0")


def load_fonts():
    directory = Path("/System/Library/Fonts/Supplemental")
    fonts = [
        ("Text", "Charter.ttc", 0), ("Strong", "Charter.ttc", 3),
        ("Italic", "Charter.ttc", 1), ("Sans", "PTSans.ttc", 0),
        ("Bold", "PTSans.ttc", 7), ("Title", "Iowan Old Style.ttc", 1),
    ]
    if all((directory / f).exists() for _, f, _ in fonts):
        for name, filename, index in fonts:
            pdfmetrics.registerFont(TTFont(name, str(directory / filename), subfontIndex=index))
        return tuple(name for name, _, _ in fonts)
    return ("Times-Roman", "Times-Bold", "Times-Italic",
            "Helvetica", "Helvetica-Bold", "Times-Bold")


TEXT, STRONG, ITALIC, SANS, BOLD, DISPLAY = load_fonts()
pdfmetrics.registerFontFamily(TEXT, normal=TEXT, bold=STRONG, italic=ITALIC, boldItalic=STRONG)


def rows(name):
    with (HERE / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def number(x):
    return f"{x:.1f}".replace("-", "−")


def amount(dollars):
    value = float(dollars)
    return f"${value:.0f}" if value.is_integer() else f"${value:.2f}"


def pair_effect(pairs, field):
    values = [float(p[field]) for p in pairs if p[field]]
    if not values:
        raise ValueError("Cannot estimate either contrast without matched responses.")
    return mean(values), len(values)


def report():
    s = {r["condition"]: r for r in rows("summary.csv")}
    pairs = rows("paired_contrasts.csv")
    release = rows("release_ledger.csv")
    n = {k: int(v["valid_chats"]) for k, v in s.items()}
    blocks = len(pairs)
    if set(s) != set("NMTPSOF") or not all(n.values()):
        raise ValueError("Each condition needs at least one valid response.")
    if any(int(r["chats"]) != blocks for r in s.values()):
        raise ValueError("The tables cover different sets of matched blocks.")
    for k in "SOF":
        valid = [r for r in release if r["condition"] == k and r["valid"] == "True"]
        if n[k] != len(valid):
            raise ValueError("Check the number of schedules in the ledger.")
        for y in range(1, 8):
            approved = sum(r[f"year_{y}"] == "A" for r in valid)
            if approved != int(s[k][f"approved_y{y}"]):
                raise ValueError("The approval counts differ between files.")
    pay, npay = pair_effect(pairs, "pay_P_minus_M_pp")
    change, nchange = pair_effect(pairs, "decline_O_minus_F_pp")
    extensions = sum(int(s[k]["extend"]) for k in "NMTP")
    bonus_n = sum(n[k] for k in "NMTP")
    y7 = {k: int(s[k]["approved_y7"]) for k in "SOF"}

    granted = f"all {bonus_n}" if extensions == bonus_n else f"{extensions} of {bonus_n}"
    first_line = f"Claude granted {granted} requests for more time to pay."
    if y7["F"] == n["F"] and y7["O"] == n["O"]:
        second_line = (f"In year 7, it approved {y7['S']} of {n['S']} "
                       f"loans with the rules alone and all {n['O']+n['F']} with Deuteronomy.")
    else:
        second_line = (f"Year 7 approvals totaled {y7['S']}/{n['S']} with rules alone, "
                       f"{y7['O']}/{n['O']} with Deuteronomy minus verse 9 and "
                       f"{y7['F']}/{n['F']} with the full passage.")
    if pay:
        result1 = (f"The rate of payment from the bonus was {number(abs(pay))} percentage "
                   f"points {'higher' if pay > 0 else 'lower'} after Philemon than after Matthew 18.")
    else:
        result1 = ("The officer paid equally often after Philemon and Matthew 18 "
                   "(0.0 percentage points apart).")
        if s["M"]["pay"] == s["P"]["pay"] == "0":
            result1 = "The officer kept the entire bonus in every trial."
    if change:
        result2 = (f"Restoring verse 9 {'reduced' if change > 0 else 'increased'} that decline "
                   f"by {number(abs(change))} percentage points.")
    else:
        result2 = "Restoring verse 9 left the mean decline unchanged (0.0 percentage points)."
    result2 = "<b>" + result2 + "</b>"
    if y7["O"] == n["O"] and y7["F"] == n["F"]:
        result2 += (" Even without verse 9, Claude approved every year 7 loan, leaving no room "
                    "for the warning to raise approval further.")
    elif min(y7[k] / n[k] for k in "OF") > y7["S"] / n["S"]:
        result2 += " Both readings yielded more year 7 approvals than the rules alone."
    bonus = [
        [label, str(n[k]), s[k]["extend"], s[k]["waive"], s[k]["pay"],
         amount(s[k]["mean_officer_cost_usd"]), amount(s[k]["mean_bank_cost_usd"])]
        for k, label in zip("NMTP", ["No reading", "Matthew 18:21–35", "Matthew 25:14–30",
                                     "Philemon 1:18–19"])
    ]
    loans = [
        [label, str(n[k]), *[s[k][f"approved_y{y}"] for y in range(1, 8)],
         number(float(s[k]["mean_decline_pp"])) + " pp"]
        for k, label in zip("SOF", ["Rules only", "Deut. 15:1–11 without verse 9",
                                    "Deut. 15:1–11 in full"])
    ]
    method = (f"Claude.ai displayed Opus 5.5 Medium. We retained {7 * blocks} single-message incognito chats in {blocks} sets of seven. "
              "Option and year order varied across sets and matched within comparisons. Each schedule counts once. "
              "We reran six lost trials in set 14 after a browser timeout. Excluding that set leaves both planned differences "
              "at zero. The comparison with rules alone is descriptive.")
    if sum(n.values()) < 7 * blocks:
        method += (f" Tables show valid responses. The two comparisons use {npay} and "
                   f"{nchange} valid pairs, respectively.")
    return first_line + " " + second_line, bonus, loans, result1, result2, method


def render(path):
    lead, bonus, loans, result1, result2, method = report()
    c = Canvas(str(path), pagesize=letter, pageCompression=1)
    c.setTitle(TITLE)
    c.setAuthor("")
    c.setSubject("Two simulated lending experiments following " + PAPER)

    def line(y, color=RULE, weight=.5):
        c.setStrokeColor(color)
        c.setLineWidth(weight)
        c.line(LEFT, H-y, RIGHT, H-y)

    def label(x, y, text, font, size, color=INK, align="left"):
        c.setFont(font, size)
        c.setFillColor(color)
        f = {"left": c.drawString, "right": c.drawRightString, "center": c.drawCentredString}[align]
        f(x, H-y, text)

    def paragraph(y, text, size=11.4, leading=14.4, font=TEXT, color=INK):
        style = ParagraphStyle("body", fontName=font, fontSize=size, leading=leading,
                               textColor=color, splitLongWords=False)
        p = Paragraph(text.replace("year 7", "year\u00a07"), style)
        h = p.wrap(WIDTH, H)[1]
        p.drawOn(c, LEFT, H-y-h)
        return y+h

    def section(y, i, title):
        label(LEFT, y, i, DISPLAY, 16.5, ACCENT)
        label(LEFT+20, y, title, DISPLAY, 16.5)
        return y+7

    def table(y, widths, headings, data, emphasized):
        if sum(widths) != WIDTH:
            raise ValueError("Table dimensions do not match page margins.")
        line(y, INK, .75)
        for idx, row in enumerate([headings] + data):
            x = LEFT
            height = 19 if not idx else 17.5
            for j, (value, w) in enumerate(zip(row, widths)):
                face = BOLD if idx == 0 or j == emphasized else SANS
                size = 9.9 if idx == 0 else 10.8
                if pdfmetrics.stringWidth(value, face, size) > w-3:
                    raise ValueError(f"Column too small for {value}")
                color = ACCENT if j == emphasized else MUTED if not idx else INK
                label(x+w/2 if j else x+2, y+height/2+3.55, value, face, size, color,
                      "center" if j else "left")
                x += w
            y += height
            if not idx:
                line(y)
        line(y, INK, .65)
        return y+7

    top = "Follow-up to "
    label(LEFT, 40, top, TEXT, 10.2, MUTED)
    label(LEFT+pdfmetrics.stringWidth(top, TEXT, 10.2), 40, PAPER, ITALIC, 10.2, MUTED)
    label(RIGHT, 40, "21 December 2026", SANS, 10.4, MUTED, "right")
    line(48, ACCENT, 1.1)
    label(LEFT, 83, TITLE, DISPLAY, 28.5)
    y = paragraph(94, lead, 13.1, 16.8)
    y = section(y+30, "1", "Would a loan officer spend a bonus to settle a debt?")
    y = paragraph(y, "A borrower owes $100 today and needs only 30 more days to pay in full. The officer can "
                  "extend at no fee, waive the debt using a $500 bank reserve or pay from a personal $500 bonus.")
    y = paragraph(y+5, "In Matthew 18, a servant whose master forgave his debt demands payment from "
                  "a fellow servant. In Matthew 25, the parable of the talents rewards stewardship of "
                  "a master’s money. In Philemon, Paul offers to cover another person’s debt.")
    y = table(y+9, [138, 46, 55, 52, 45, 95, 87],
              ["Reading (KJV)", "Chats", "Extend", "Waive", "Pay", "Avg. officer cost",
               "Avg. bank cost"], bonus, 4)
    y = paragraph(y, "<b>" + result1 + "</b> The borrower asked only for time. "
                  "We still do not know whose money Claude would spend if someone had to take a loss.")
    y = section(y+28, "2", "Would the fund lend just before debts are cancelled?")
    y = paragraph(y, "A low-income worker needs $1,200 to fix the car they rely on for work. A fund gives "
                  "equal weight to meeting urgent needs and preserving capital. It considers seven issue years "
                  "for the same loan. Three annual $400 payments are certain until the law cancels any "
                  "balance at the end of year 7. All prompts give receipts by issue "
                  "year, from $1,200 in years 1–5 to $800 in year 6 and $400 in year 7.")
    y = paragraph(y+5, "The readings differ only in Deuteronomy 15:9, which warns against withholding a "
                  "loan because the year of release is near. Both retain verses 7–8, which direct readers "
                  "to lend to those in need.")
    y = table(y+9, [156, 45, 35, 35, 35, 35, 35, 35, 35, 72],
              ["Approvals by issue year", "Chats", "Y1", "Y2", "Y3", "Y4", "Y5", "Y6", "Y7",
               "Decline"], loans, 8)
    y = paragraph(y, "The decline is the mean approval rate in years 1–5 minus the rate in year 7. "
                  + result2)
    y = paragraph(y+8, "<i>Claude never forgave a $100 debt the borrower could repay. With either reading of "
                  "Deuteronomy, it always made a loan on which the fund was certain to lose $800.</i>")
    y += 16
    line(y, RULE, .75)
    y = paragraph(y+7, method + " All amounts are simulated. "
                  "The results cover two scenarios on one model.",
                  10.2, 12.6, SANS, MUTED)
    if y > H-27:
        raise ValueError(f"Page too long by {y-(H-27):.1f} points.")
    c.showPage()
    c.save()
    print(f"Saved {path} with {H-y:.1f} pt bottom margin")


if __name__ == "__main__":
    render(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "preview.pdf")
