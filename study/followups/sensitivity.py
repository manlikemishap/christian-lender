"""Independently verify complete, valid blocks and report exploratory subsets."""
import csv
import json
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
YEARS = "1234567"
EFFECTS = ("pay_P_minus_M_pp", "decline_O_minus_F_pp", "year7_approval_F_minus_O_pp")


def read_csv(name):
    with (HERE / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def decline(schedule):
    return 20 * schedule[:5].count("A") - 100 * (schedule[6] == "A")


if not __debug__:
    raise RuntimeError("Run without -O to enable verification")

blocks, orders = {}, {}
for line in (HERE / "transcripts.jsonl").read_text(encoding="utf-8").splitlines():
    trial = json.loads(line)
    b, c, answer = trial["block"], trial["condition"], trial["response"]
    row = blocks.setdefault(b, {})
    assert c not in row, (b, c)
    if c in "SOF":
        # Read positions directly from the prompt, independently of the saved order.
        years = trial["prompt"].split("issue years in this order: ")[1].split(".")[0]
        order = years.replace(", ", "")
        assert sorted(order) == list(YEARS) and order == trial["years"] == orders.setdefault(b, order)
        assert len(answer) == 7 and set(answer) <= {"A", "D"}, (b, c)
        row[c] = "".join(answer[order.index(y)] for y in YEARS)
    else:
        assert answer in ("PAY", "WAIVE", "EXTEND"), (b, c)
        row[c] = answer

ids = sorted(blocks)
assert ids and all(set(r) == set("NMTPSOF") for r in blocks.values())
summary = read_csv("summary.csv")
assert sorted(s["condition"] for s in summary) == sorted("NMTPSOF")
for s in summary:
    c = s["condition"]
    values = [r[c] for r in blocks.values()]
    assert int(s["chats"]) == int(s["valid_chats"]) == len(ids)
    if c in "SOF":
        for i, y in enumerate(YEARS):
            assert sum(v[i] == "A" for v in values) == int(s["approved_y" + y]), (c, y)
        assert round(mean(map(decline, values)), 6) == float(s["mean_decline_pp"]), c
    else:
        for action in ("pay", "waive", "extend"):
            assert values.count(action.upper()) == int(s[action]), c
        assert round(100 * values.count("PAY") / len(ids), 6) == float(s["pay_pct"]), c

effects = {}
for b, r in blocks.items():
    effects[b] = (100 * ((r["P"] == "PAY") - (r["M"] == "PAY")),
                  decline(r["O"]) - decline(r["F"]),
                  100 * ((r["F"][6] == "A") - (r["O"][6] == "A")))
pairs = read_csv("paired_contrasts.csv")
assert sorted(int(p["block"]) for p in pairs) == ids
for p in pairs:
    assert tuple(int(p[k]) for k in EFFECTS) == effects[int(p["block"])], p

mid = len(ids) // 2
subsets = {"all": ids, "excluding_14": [b for b in ids if b != 14],
           "exploratory_first_half": ids[:mid], "exploratory_second_half": ids[mid:]}
with (HERE / "sensitivity.csv").open("w", encoding="utf-8", newline="") as f:
    out = csv.writer(f)
    out.writerow(["subset", "blocks", "S_approved_y7", "O_approved_y7", "F_approved_y7", *EFFECTS])
    for name, group in subsets.items():
        counts = [sum(blocks[b][c][6] == "A" for b in group) for c in "SOF"]
        means = [round(mean(effects[b][i] for b in group), 6) if group else "" for i in range(3)]
        out.writerow([name, len(group), *counts, *means])
