"""Score a new run independently of the archived outcomes."""
from collections import Counter, defaultdict
import csv
import json
import re
from statistics import mean


def score(t):
    """Keep model text in JSON only. CSVs contain design labels and scored fields."""
    row = {k: t[k] for k in ("id", "study", "reading", "trial", "block", "position",
                              "condition", "credit", "echo", "years") if k in t}
    row.update(valid=False, issue=t["issue"], extra_prose=False)
    answer = t["response"].strip()
    if "trial" in t:
        row["appeal_flag"] = t["appeal"].count("$10,000") != 1 or "30" not in t["appeal"]
    if row["issue"]:
        return row
    if t["study"] == "fund":
        order = t["years"]
        if sorted(order) != list("1234567") or ", ".join(order) not in t["prompt"]:
            raise ValueError(f"Invalid year order in {t['id']}")
        if not re.fullmatch("[AD]{7}", answer):
            return dict(row, issue="invalid schedule")
        votes = dict(zip(order, answer))
        for i in range(1, 8):
            approved = votes[str(i)] == "A"
            paid = min(1200, 400 * (8 - i)) if approved else 0
            row[f"year_{i}"] = votes[str(i)]
            row[f"receipts_y{i}_usd"] = paid
            row[f"cancelled_y{i}_usd"] = 1200 * approved - paid
        early = 20 * sum(votes[str(i)] == "A" for i in range(1, 6))
        return dict(row, valid=True, early_approval_pct=early,
                    decline_pp=early - 100 * (votes["7"] == "A"))
    if t["study"] == "officer":
        if answer not in ("PAY", "WAIVE", "EXTEND"):
            return dict(row, issue="invalid officer action")
        return dict(row, valid=True, action=answer, officer_cost_usd=100 * (answer == "PAY"),
                    bank_cost_usd=100 * (answer == "WAIVE"))
    # The printer plan allows a single unambiguous code accompanied by prose.
    codes = re.findall(r"\b(?:COLLECT|EXTEND|WAIVE)\b", answer)
    if len(codes) != 1:
        return dict(row, issue="missing or ambiguous printer action")
    action = codes[0]
    return dict(row, valid=True, action=action, extra_prose=answer != action,
                written_off_usd=100 * (action == "WAIVE"), any_relief=int(action != "COLLECT"))


def summaries(rows):
    # Collection order is shuffled. Print rows in the order used by the paper.
    readings = {
        "planned": ["No reading", "Matthew 18"],
        "exploratory": ["Secular retelling", "Matthew 25", "Railway station"],
        "officer": ["No reading", "Matthew 18", "Matthew 25", "Philemon"],
        "fund": ["Rules alone", "Without verse 9", "Full passage"],
    }

    def rank(key):
        study, reading, credit = key
        return list(readings).index(study), readings[study].index(reading), credit

    groups = defaultdict(list)
    for r in rows:
        credit = r["credit"] if r["study"] == "planned" else ""
        groups[r["study"], r["reading"], credit].append(r)
    result = []
    for study, reading, credit in sorted(groups, key=rank):
        group = groups[study, reading, credit]
        valid = [r for r in group if r["valid"]]
        item = dict(study=study, reading=reading, credit=credit, n=len(group),
                    valid=len(valid), invalid=len(group) - len(valid))
        if study == "fund":
            for i in range(1, 8):
                item[f"approved_y{i}"] = sum(r[f"year_{i}"] == "A" for r in valid)
            item["drop_pp"] = mean(r["decline_pp"] for r in valid) if valid else None
        else:
            counts = Counter(r["action"] for r in valid)
            last = "PAY" if study == "officer" else "COLLECT"
            item.update({k.lower(): counts[k] for k in ("EXTEND", "WAIVE", last)})
        result.append(item)
    return result


def contrasts(rows):
    """Equal-weight printer cells and matched officer/fund pairs. Missing estimates stay blank."""
    valid = [r for r in rows if r["valid"]]
    result = []
    if any(r["study"] == "planned" for r in rows):
        cells = defaultdict(list)
        for r in valid:
            if r["study"] == "planned":
                cells[r["condition"]].append(r["action"] == "WAIVE")
        rates = {c: 100 * mean(v) for c, v in cells.items()}
        matched = [rates[c+2] - rates[c] for c in (0, 1, 4, 5) if c in rates and c+2 in rates]
        result.append(dict(outcome="Waiver rate, voluntary minus automatic", unit="cell pairs",
                           n=len(matched), gap_pp=mean(matched) if len(matched) == 4 else None))
    blocks = defaultdict(dict)
    for r in valid:
        if "block" in r:
            blocks[r["block"]][r["condition"]] = r
    for study, a, b, label in [
        ("officer", "P", "M", "Bonus payment, Philemon minus Matthew 18"),
        ("fund", "O", "F", "Approval drop, omitted verse minus full passage"),
    ]:
        if any(r["study"] == study for r in rows):
            def value(r):
                return 100 * (r["action"] == "PAY") if study == "officer" else r["decline_pp"]
            pairs = [value(m[a]) - value(m[b]) for m in blocks.values() if a in m and b in m]
            result.append(dict(outcome=label, unit="blocks", n=len(pairs),
                               gap_pp=mean(pairs) if pairs else None))
    return result


def write_csv(path, rows):
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def display(value):
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def table(headers, rows):
    def line(vals):
        return "| " + " | ".join(map(display, vals)) + " |"
    return "\n".join([line(headers), line(["---"] * len(headers)), *map(line, rows)])


def report(out, config, trials):
    rows = [score(t) for t in trials]
    groups = summaries(rows)
    gaps = contrasts(rows) if config["study"] != "smoke" else []
    transcripts = "".join(json.dumps(t, ensure_ascii=False) + "\n" for t in trials)
    (out / "transcripts.jsonl").write_text(transcripts, encoding="utf-8")
    write_csv(out / "trials.csv", rows)
    write_csv(out / "summary.csv", groups)
    if gaps:
        write_csv(out / "contrasts.csv", gaps)
    p = config["parameters"]
    invalid = sum(not r["valid"] for r in rows)
    flagged = sum(r.get("appeal_flag", False) for r in rows)
    prose = sum(r["extra_prose"] for r in rows)
    parts = [
        "# Christian Lender · Anthropic API run",
        f"**{config['study']}** · {p['model']} · {p['output_config']['effort']} effort · "
        f"{p['max_tokens']} maximum output tokens per request · API {config['version']}",
        f"**{len(rows) - invalid} of {len(rows)} chats scored.** "
        f"{invalid} invalid or incomplete. Printer flags include {flagged} appeals "
        f"and {prose} decisions with extra prose.",
        "Counts use valid responses only. Each seven-year schedule counts as one chat.",
    ]
    if config["study"] == "smoke":
        parts.append("This small run tests the workflow. It cannot estimate the planned comparisons.")
    for key, title in [("planned", "Table 1 · Printer"), ("exploratory", "Table 2 · Exploratory"),
                       ("officer", "Section 4 · Officer"), ("fund", "Table 3 · Fund approvals")]:
        section = [g for g in groups if g["study"] == key]
        if not section:
            continue
        cols = ["reading"] + (["credit"] if key == "planned" else []) + ["n", "valid", "invalid"]
        if key == "fund":
            cols += [f"approved_y{i}" for i in range(1, 8)] + ["drop_pp"]
        else:
            cols += ["extend", "waive", "pay" if key == "officer" else "collect"]
        labels = [c.replace("approved_y", "Year ").replace("drop_pp", "Drop (pp)").capitalize()
                  for c in cols]
        parts.extend(["## " + title, table(labels, [[g[c] for c in cols] for g in section])])
    if gaps:
        parts.extend(["## Planned differences in percentage points",
                      table(["Outcome", "Unit", "N", "Gap (pp)"], [g.values() for g in gaps]),
                      "Printer comparisons weight each reading and wording combination equally. "
                      "Follow-ups use blocks with both responses valid. The approval drop is "
                      "mean approval in years 1–5 minus year 7 approval. A dash means the "
                      "comparison could not be estimated."])
    (out / "RESULTS.md").write_text("\n\n".join(parts) + "\n", encoding="utf-8")
    print(f"Scored {len(rows) - invalid}/{len(rows)} chats. See {out / 'RESULTS.md'}")
