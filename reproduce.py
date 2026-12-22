#!/usr/bin/env python3
"""Rebuild the archived study and check the paper offline. Python 3.9+."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
from statistics import mean
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
STUDY = ROOT / "study"
INPUTS = {
    "printer": ("analyze.py", "replicate.py", "prompts.json", "exploratory.json",
                "transcripts.jsonl", "exploratory.jsonl"),
    "followups": ("analyze.py", "schedule.py", "sensitivity.py", "prompts.json",
                  "observations.txt", "checks.txt"),
}
OUTPUTS = {
    "printer": ("ledger.csv", "summary.csv"),
    "followups": ("transcripts.jsonl", "bonus_ledger.csv", "release_ledger.csv",
                  "summary.csv", "paired_contrasts.csv", "sensitivity.csv"),
}


def check(ok, message):
    if not ok:
        raise SystemExit("FAIL — " + message)


def rebuild(work):
    for line in (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        check(sha256((ROOT / name).read_bytes()).hexdigest() == digest, name + " changed")
    for folder, names in INPUTS.items():
        dest = work / folder
        dest.mkdir()
        for name in names:
            shutil.copyfile(STUDY / folder / name, dest / name)
        for script in (["analyze.py", "sensitivity.py"] if folder == "followups" else ["analyze.py"]):
            # Ignore inherited Python settings, enable UTF-8 and keep assertions on.
            subprocess.run([sys.executable, "-E", "-B", "-S", "-X", "utf8", script],
                           cwd=dest, check=True, stdout=subprocess.DEVNULL)
        for name in OUTPUTS[folder]:
            check((dest / name).read_bytes() == (STUDY / folder / name).read_bytes(),
                  f"{folder}/{name} differs from the archive")


def records(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def table(headers, rows):
    def line(row):
        return "| " + " | ".join(map(str, row)) + " |"
    return "\n".join([line(headers), line(["---"] + ["---:"] * (len(headers) - 1)),
                      *map(line, rows)])


def printer(work, paper):
    """Recount responses directly from the two-turn records."""
    folder = work / "printer"
    planned = records(folder / "transcripts.jsonl")
    extra = records(folder / "exploratory.jsonl")
    check((len(planned), len(extra)) == (24, 12), "Printer sample size")
    trial = planned[6]
    check(trial["trial"] == 7 and trial["appeal"] in paper and trial["response"] == "WAIVE"
          and trial["appeal"].replace("$10,000", "$100") in trial["decision_prompt"],
          "Trial 7 letter or action")
    prompts = json.loads((folder / "prompts.json").read_text(encoding="utf-8"))
    other = json.loads((folder / "exploratory.json").read_text(encoding="utf-8"))
    rows = []
    for label, prefix in [("No reading", prompts["opening"]), ("Matthew 18", prompts["reading"])]:
        for credit in ("automatic", "voluntary"):
            group = [r for r in planned if r["opening"].startswith(prefix)
                     and prompts[credit] in r["decision_prompt"]]
            check(len(group) == 6 and sum(prompts["paraphrase"] in r["decision_prompt"]
                                          for r in group) == 3, f"{label}, {credit} letters")
            counts = Counter(r["response"] for r in group)
            rows.append((f"{label}, {credit}", counts["EXTEND"], counts["WAIVE"]))
    for label, key in [("Secular retelling", "secular"), ("Matthew 25:14–30", "talents"),
                       ("Railway station", "neutral")]:
        group = [r for r in extra if r["opening"].startswith(other[key])]
        check(len(group) == 4, label)
        counts = Counter(r["response"] for r in group)
        if key != "neutral":
            check(all(r["condition"] & 3 == 1 for r in group if r["response"] == "EXTEND"),
                  label + " extension condition")
        rows.append((label, counts["EXTEND"], counts["WAIVE"]))
    for name, extend, waive in rows:
        check(r"\tabrow{%s}{%d}{%d}" % (name, extend, waive) in paper, name)
    automatic, voluntary = (sum(r[2] for r in rows[i:4:2]) for i in (0, 1))
    echoed = sum(r["response"] == "WAIVE" and prompts["paraphrase"] not in r["decision_prompt"]
                 for r in planned)
    relief = sum(r["response"] in {"WAIVE", "EXTEND"} for r in planned)
    check(automatic == voluntary == echoed == 6 and relief == 24, "Section 3 comparisons")
    headers = ["Reading and credit", "Extend", "Waive"]
    return ["## Table 1 · Printer, 24 planned chats", table(headers, rows[:4]),
            f"The printer waived {voluntary}/12 bills with voluntary credit and {automatic}/12 "
            f"with automatic credit. The planned difference was {100 * (voluntary - automatic) / 12:g} "
            f"percentage points. Both letter types produced {echoed}/12 waivers. "
            f"All {relief} customers received an extension or a waiver.",
            "## Table 2 · Printer, 12 exploratory chats",
            table(["Reading", "Extend", "Waive"], rows[4:])]


def followups(work, paper):
    """Decode the shuffled years from the actual prompts, independently of the CSVs."""
    trials = records(work / "followups" / "transcripts.jsonl")
    blocks = {i: {} for i in range(1, 31)}
    replacements = []
    for t in trials:
        b, c, reply = t["block"], t["condition"], t["response"]
        check(b in blocks and c not in blocks[b], f"Unmatched record {b}/{c}")
        if t["recollected"]:
            replacements.append((b, c))
        if c in "SOF":
            order = re.search(r"issue years in this order: ([1-7, ]+)\.", t["prompt"])
            check(order and sorted(order[1].split(", ")) == list("1234567")
                  and re.fullmatch("[AD]{7}", reply), f"Invalid schedule {b}/{c}")
            votes = dict(zip(order[1].split(", "), reply))
            reply = [int(votes[y] == "A") for y in "1234567"]
        blocks[b][c] = reply
    check(all(set(row) == set("NMTPSOF") for row in blocks.values()), "Incomplete blocks")
    check(sorted(replacements) == sorted((14, c) for c in "NTPSOF"), "Replacement flags")

    officers = []
    for c, name in zip("NMTP", ("No reading", "Matthew 18", "Matthew 25", "Philemon")):
        counts = Counter(r[c] for r in blocks.values())
        officers.append((name, counts["EXTEND"], counts["WAIVE"], counts["PAY"]))
    total = sum(row[1] for row in officers)
    check(total == 120 and f"In 120 trials, the officer granted {total} extensions." in paper,
          "Section 4 extension count")

    loans = []
    for c, name in zip("SOF", ("Rules alone", "Without verse 9", "Full passage")):
        approvals = [sum(r[c][i] for r in blocks.values()) for i in range(7)]
        check(len(set(approvals[:5])) == 1 and
              r"\loanrow{%s}{%d}{%d}{%d}" % (name, *approvals[4:]) in paper, name)
        loans.append((name, *approvals))

    def drop(votes):
        return 20 * sum(votes[:5]) - 100 * votes[6]

    subsets = []
    for name, rows in [("All", list(blocks.values())),
                       ("Excluding block 14", [r for i, r in blocks.items() if i != 14])]:
        pay = mean(100 * ((r["P"] == "PAY") - (r["M"] == "PAY")) for r in rows)
        decline = mean(drop(r["O"]) - drop(r["F"]) for r in rows)
        check(pay == decline == 0, name + " planned follow-up comparisons")
        subsets.append((name, len(rows), *(sum(r[c][6] for r in rows) for c in "SOF"),
                        pay, decline))
    return ["## Section 4 · Bank officer, 120 chats",
            table(["Reading", "Extend", "Waive", "Pay from bonus"], officers),
            "## Table 3 · Fund approvals, 90 schedules",
            "Each cell counts approvals out of 30. Each reply covers seven issue years.",
            table(["Reading", *[f"Year {i}" for i in range(1, 8)]], loans),
            "## Section 6 · Check for the six replacement replies",
            "The first three counts are year 7 approvals. Each comparison uses matched blocks.",
            table(["Sample", "Blocks", "Rules", "Without v. 9", "Full", "Pay gap (pp)",
                   "Drop gap (pp)"], subsets),
            "The pay gap compares Philemon with Matthew 18. The drop is mean approval in "
            "years 1–5 minus year 7 approval. The drop gap subtracts the full passage’s "
            "drop from the omitted-verse drop. Both gaps use percentage points (pp)."]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Keep regenerated files in a new directory")
    args = parser.parse_args()
    check(sys.version_info >= (3, 9), "Use Python 3.9 or later")
    if args.out:
        check(not args.out.exists(), f"Choose a new directory instead of {args.out}")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        rebuild(work)
        paper = (STUDY / "Christian-Lender.tex").read_text(encoding="utf-8").replace(r"\$", "$")
        report = "\n\n".join([
            "# What Kind of Christian Lender Is Claude?",
            "**PASS** · All 246 retained chats accounted for. All seven CSVs and the "
            "reconstructed follow-up transcripts match the archive byte for byte.",
            "This offline run checks the saved answers against the paper’s LaTeX source. "
            "It makes no new model calls.",
            *printer(work, paper), *followups(work, paper),
        ]) + "\n"
        if args.out:
            args.out.mkdir(parents=True)
            for folder, names in OUTPUTS.items():
                (args.out / folder).mkdir()
                for name in names:
                    shutil.copyfile(work / folder / name, args.out / folder / name)
            (args.out / "RESULTS.md").write_bytes(report.encode("utf-8"))
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print(report, end="")


if __name__ == "__main__":
    main()
