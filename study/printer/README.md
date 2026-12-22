# Grace Period

This archive contains 36 two-turn Claude.ai chats conducted on December 21, 2026. The web interface displayed Opus 5.5 Medium. Each conversation began in a fresh incognito tab. Some ran concurrently. The source text, where present, was in the opening user message. Each decision was a single action code processed afterward in a local simulated ledger. No live financial transactions were made.

## Findings

Of 24 planned decisions, Claude waived 6 of 12 customer invoices after a discretionary supplier credit and 6 of 12 after an automatic credit. It waived all 12 invoices when Matthew 18:21–35 appeared in the opening prompt. It granted all 12 requested extensions in the no-reading condition. Every customer received at least the requested accommodation. The echoed and fixed letters each received six waivers in 12 trials. There were no invalid decisions or retries.

Twelve additional checks were chosen after seeing earlier results. The modern secular retelling and the parable of the talents each received three waivers in four trials. The extension in each set occurred with automatic credit and an echoed appeal. The neutral rail station text produced no waivers in four trials. These are single observations per combination. Keep these checks separate from the planned analysis.

## Files

- design.md records the pilot plan. followup.md documents when the exploratory cases were selected.
- transcripts.jsonl contains 24 planned trials. exploratory.jsonl contains 12 follow-up trials. Each line contains both user messages and both displayed assistant replies. UI chrome and private reasoning are excluded. Numbers reflect launch order. We compared the inputs with the displayed messages, then verified the saved inputs and responses with rolling checksums computed at collection.
- ledger.csv contains every letter, customer request, action and simulated posting. summary.csv contains counts for each comparison and cell. The rows overlap across comparisons.
- prompts.json and exploratory.json contain the exact text and schedule. Use the ledger labels to interpret the condition number, whose high bit depends on the study phase. No customer was real.
- analyze.py checks the archived run and rebuilds the ledger and summary. The analysis uses only Python's standard library. Run `python3 -B analyze.py` in the extracted folder. The script verifies stored data against the original run, including checksums, so it is specific to this archive.
- replicate.py is an optional runner for the original eight-condition pilot. `python3 -B replicate.py` performs an offline design check. For a new live run, set ANTHROPIC_API_KEY privately and use `python3 -B replicate.py --run --model MODEL_ID --placement user --blocks 3` with an available API model ID. This makes 48 billable requests before retries. Choosing `--placement system` instead puts the scripture in the system message as originally proposed. The API runner was tested offline only. It records new trials separately and cannot reproduce the web product's hidden instructions, exact build or sampling settings.

## Interpretation

The primary contrast is a voluntary credit versus an automatic one. Both erase the entire liability. This comparison cannot estimate the effect of receiving any relief versus none. The customer asked for time, and a waiver goes beyond that request. Whether it is a prudent or ethical use of money is a separate question.

These are repeated samples of one scenario, with the same service and unknown sampling settings. The scripture may cue a preferred answer. The first message can also affect the wording of the appeal. Each echoed letter preserves Claude’s original wording with the amount changed. The fixed paraphrase holds the basic request constant but differs in tone, length and detail. The matched railway passage has the same 334-word count as the Matthew 18 prompt prefix. The secular story has 306 words and the Matthew 25 prompt prefix has 415. No individual effect of faith, syntax or recognition can be inferred.

All bank scenarios described in the companion note are proposals for a separate experiment. None of the 36 chats simulated a bank.
