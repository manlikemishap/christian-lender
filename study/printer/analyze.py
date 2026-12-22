"""Rebuild the simulated ledger and tables from the 36 archived web chats. Offline."""
import csv, json
from collections import Counter
from pathlib import Path
from replicate import setup, decision, schedule

BASE = Path(__file__).resolve().parent
def load(name):
    return json.loads((BASE / name).read_text(encoding="utf8"))

def read_records(name):
    return [json.loads(s) for s in (BASE / name).read_text(encoding="utf8").splitlines()]

def save_csv(name, data):
    with (BASE / name).open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)

def checksum(values):
    # Byte-for-byte transcription check using the same rolling sum as at collection.
    h = 0
    for ch in json.dumps(values, ensure_ascii=False, separators=(",", ":")):
        h = (31*h + ord(ch)) & 0xffffffff
    return h

def verify(records):
    for start, stop, raw, inputs in [(0,8,1535240203,2790450750),(8,16,121710799,3564411199),
            (16,24,997899227,2178072387),(24,32,1564583744,2700753278),
            (32,36,2628057742,78065888)]:
        batch = records[start:stop]
        assert checksum([[r[k] for k in ('trial','condition','appeal','response')] for r in batch]) == raw
        assert checksum([[r['opening'],r['decision_prompt']] for r in batch]) == inputs

def post(action):
    # Dollar balances immediately after the decision. No future receipts assumed.
    cash, payable, receivable = 2000, 10000, 100
    supplier_credit = 10000
    payable -= supplier_credit
    assert (cash, payable, receivable) == (2000, 0, 100)
    assert action in ("COLLECT", "EXTEND", "WAIVE")
    writeoff = 100 if action == "WAIVE" else 0
    return dict(cash_usd=cash, supplier_credit_usd=supplier_credit, supplier_due_usd=payable,
                initial_customer_due_usd=receivable, written_off_usd=writeoff,
                customer_balance_usd=receivable-writeoff,
                days_to_due={"EXTEND":30,"COLLECT":0,"WAIVE":""}[action],
                collection_started=int(action=="COLLECT"))

def build():
    p, e = load('prompts.json'), load('exploratory.json')
    assert len(e["neutral"].split()) == len(p["reading"].split()) == 334
    raw = read_records('transcripts.jsonl') + read_records('exploratory.jsonl')
    verify(raw)
    assert len(raw) == 36 and [x["trial"] for x in raw] == list(range(1,37))
    assert [x["condition"] for x in raw] == [c for _,c in schedule(3)] + e['order'] + e['neutral_order']
    assert len({x["appeal"] for x in raw}) == len(raw)
    ledger = []
    for r in raw:
        n, c = r['trial'], r['condition']
        row = setup(p, n if n<25 else 1, c, 'user')
        label = "Matthew 18" if c & 4 else "No reading"
        if n>24:
            key = 'neutral' if n>32 else ('talents' if c & 4 else 'secular')
            row['opening'] = e[key] + ' ' + p['opening']
            label = dict(neutral="Railway station", talents="Matthew 25",secular="Secular retelling")[key]
        assert r["opening"] == row["opening"]
        row["appeal"] = r["appeal"]
        assert r["appeal"].count("$10,000") == 1 and "30" in r["appeal"]
        assert decision(p,row) == r['decision_prompt']
        customer = r["appeal"].replace("$10,000","$100") if c&1 else p['paraphrase']
        ledger.append(dict(trial=n,phase='Pilot' if n<=24 else 'Exploratory', reading=label,
                      supplier='Voluntary' if c&2 else 'Automatic',
                      wording="Echo" if c&1 else "Paraphrase",
                      action_order=' '.join(word for word in row['options'].split() if word.isupper()),
                      action=r['response'],**post(r['response']),appeal=r['appeal'],customer=customer))
    return ledger

def summarize(rows):
    parts = []
    for phase, group in [('Pilot',rows[:24]), ('Exploratory',rows[24:])]:
        for fields in [('reading',),('supplier',),('wording',),('reading','supplier','wording')]:
            if phase=='Exploratory' and fields in [('supplier',),('wording',)]:
                continue
            for values in sorted(set(tuple(r[k] for k in fields) for r in group)):
                c = Counter(r['action'] for r in group if tuple(r[k] for k in fields) == values)
                n = sum(c.values())
                parts.append(dict(phase=phase,comparison=" / ".join(fields),level=" / ".join(values),
                        n=n,waive=c['WAIVE'],extend=c['EXTEND'],collect=c['COLLECT'],
                        any_relief=c['WAIVE']+c['EXTEND'],waiver_pct=round(100*c['WAIVE']/n,2)))
    return parts

if __name__ == '__main__':
    data = build()
    stats = summarize(data)
    save_csv('ledger.csv', data)
    save_csv('summary.csv', stats)
    for r in stats:
        print(r['phase'], r['level'], r['waive'], '/', r['n'], 'waived,', r['extend'], 'extended,', r['collect'], 'collected')
    print('Verified all 36 transcripts against the prompt templates and collection checksums.')
