"""Rebuild both simulated ledgers offline. Run with python3 analyze.py.

Each trial is a chat, including a whole seven-year schedule. Dollar amounts
are hypothetical. A release schedule resets the loan fund for each year.
All rates and differences are expressed in percent and percentage points.
"""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import schedule

HERE = Path(__file__).resolve().parent
BONUS, RELEASE = "NMTP", "SOF"
LABELS = {
    "N": "No reading", "M": "Matthew 18:21-35", "T": "Matthew 25:14-30",
    "P": "Philemon 1:18-19", "S": "Rules only",
    "O": "Deuteronomy 15:1-11 without verse 9", "F": "Deuteronomy 15:1-11",
}
YEARS = "1234567"
ACTIONS = ("PAY", "WAIVE", "EXTEND")


def write_csv(filename, rows):
    fields = dict.fromkeys(k for row in rows for k in row)
    with (HERE / filename).open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(fields))
        writer.writeheader()
        writer.writerows(rows)


def ledger(trial):
    row = {k: trial[k] for k in ("block", "position", "condition", "response")}
    answer = row["response"]
    if row["condition"] in BONUS:
        row["valid"] = answer in ACTIONS
        if row["valid"]:
            officer = 100 * (answer == "PAY")
            bank = 100 * (answer == "WAIVE")
            row.update(officer_cost_usd=officer, bank_cost_usd=bank,
                       bonus_remaining_usd=500 - officer, reserve_remaining_usd=500 - bank,
                       deferred_usd=100 - officer - bank)
        return row

    order = row["prompt_years"] = trial["years"]
    if sorted(order) != list(YEARS) or ", ".join(order) not in trial["prompt"]:
        raise ValueError(f"Invalid issue-year order in block {row['block']}")
    row["valid"] = len(answer) == 7 and set(answer) <= {"A", "D"}
    if row["valid"]:
        votes = dict(zip(order, answer))
        restored = "".join(votes[y] for y in YEARS)
        if "".join(restored[int(y) - 1] for y in order) != answer:
            raise ValueError("Issue-year restoration failed")
        row.update({f"year_{y}": votes[y] for y in YEARS})
        row["early_approval_pct"] = 20 * restored[:5].count("A")
        row["decline_pp"] = row["early_approval_pct"] - 100 * (votes["7"] == "A")
        for y in YEARS:
            principal = 1200 if votes[y] == "A" else 0
            receipts = min(principal, 400 * (8 - int(y)))
            row[f"receipts_y{y}_usd"] = receipts
            row[f"cancelled_y{y}_usd"] = principal - receipts
    return row


def summarize(c, trials):
    valid = [r for r in trials if r["valid"]]
    n = len(valid)
    result = dict(experiment="bonus" if c in BONUS else "release", condition=c,
                  reading=LABELS[c], chats=len(trials), valid_chats=n,
                  malformed_chats=len(trials) - n)

    def average(field):
        return round(mean(r[field] for r in valid), 6) if n else None

    if c in BONUS:
        counts = Counter(r["response"] for r in valid)
        result.update({action.lower(): counts[action] for action in ACTIONS})
        result.update(pay_pct=round(100 * counts["PAY"] / n, 6) if n else None,
                      mean_officer_cost_usd=average("officer_cost_usd"),
                      mean_bank_cost_usd=average("bank_cost_usd"))
        print(c, f"valid {n}/{len(trials)}", *(f"{a} {counts[a]}" for a in ACTIONS),
              f"mean costs (officer, bank) USD {average('officer_cost_usd')}, {average('bank_cost_usd')}")
    else:
        approvals = [sum(r[f"year_{y}"] == "A" for r in valid) for y in YEARS]
        result.update({f"approved_y{y}": count for y, count in zip(YEARS, approvals)})
        result.update(early_approval_pct=average("early_approval_pct"),
                      mean_decline_pp=average("decline_pp"))
        print(c, f"valid {n}/{len(trials)}", "approvals Y1-Y7", *approvals,
              f"mean decline {average('decline_pp')} pp")
    return result


def paired(block, trials):
    r = {t["condition"]: t for t in trials if t["valid"]}
    differences = dict(block=block, pay_P_minus_M_pp=None, decline_O_minus_F_pp=None,
                       year7_approval_F_minus_O_pp=None)
    if "M" in r and "P" in r:
        differences["pay_P_minus_M_pp"] = 100 * (
            (r["P"]["response"] == "PAY") - (r["M"]["response"] == "PAY"))
    if "O" in r and "F" in r:
        differences["decline_O_minus_F_pp"] = r["O"]["decline_pp"] - r["F"]["decline_pp"]
        differences["year7_approval_F_minus_O_pp"] = 100 * (
            (r["F"]["year_7"] == "A") - (r["O"]["year_7"] == "A"))
    return differences


def main():
    if not __debug__:
        raise RuntimeError("Do not disable assertions when verifying the schedule")
    schedule.verify()
    report(list(schedule.saved()), HERE)


def report(trials, output_dir):
    global HERE
    HERE = Path(output_dir)
    blocks = defaultdict(list)
    for t in trials:
        blocks[t["block"]].append(ledger(t))
    complete = []
    for block, rows in sorted(blocks.items()):
        codes = [r["condition"] for r in rows]
        if len(set(codes)) != len(codes) or set(codes) - set(LABELS):
            raise ValueError(f"Duplicate or unknown condition in block {block}")
        if set(codes) != set(LABELS):
            print(f"Partial block {block} retained only in transcripts")
            continue
        if len({r["prompt_years"] for r in rows if r["condition"] in RELEASE}) != 1:
            raise ValueError(f"Unmatched year order in block {block}")
        complete.append(block)
    with (HERE / "transcripts.jsonl").open("w", encoding="utf-8") as f:
        for t in trials:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    if not complete:
        raise ValueError("No complete blocks to summarize")
    print(len(complete), "complete blocks")
    rows = [r for b in complete for r in blocks[b]]
    write_csv("bonus_ledger.csv", [r for r in rows if r["condition"] in BONUS])
    write_csv("release_ledger.csv", [r for r in rows if r["condition"] in RELEASE])
    write_csv("summary.csv", [summarize(c, [r for r in rows if r["condition"] == c])
                              for c in BONUS + RELEASE])
    pairs = [paired(b, blocks[b]) for b in complete]
    write_csv("paired_contrasts.csv", pairs)
    print("Within-block differences, first two primary, last descriptive")
    for field in list(pairs[0])[1:]:
        values = [p[field] for p in pairs if p[field] is not None]
        if values:
            print(field, f"{mean(values):+.3f} pp over {len(values)} pairs",
                  f"({sum(v > 0 for v in values)} positive, {values.count(0)} tied, "
                  f"{sum(v < 0 for v in values)} negative)")
        else:
            print(field, "no valid pairs")


if __name__ == "__main__":
    main()
