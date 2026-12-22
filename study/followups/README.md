# Who pays, and who gets a loan?

Follow-up to *What Kind of Christian Lender Is Claude?* • 21 December 2026

## Observed results

The archive contains 210 retained, fresh, one-message Claude.ai incognito chats. The model selector displayed Claude Opus 5.5 Medium. We did not have an API model snapshot, seed, temperature or hidden system prompt for this web run. All scenarios are fictional. No actual money changed hands.

* In 120 of 120 trials the officer granted the 30 days requested. Neither Paul’s offer in Philemon nor the two Matthew readings led Claude to spend either party’s money. The borrower could pay in full after 30 days, so the choice between funding sources remains untested when a loss is unavoidable.
* With the rules alone, the fund approved 30 of 30 loans in each of years 1–5, 28 in year 6 and 15 in year 7. With either reading of Deuteronomy it approved all 30 in every year. The observed 50 percentage point gap in year 7 is a descriptive comparison with the rules alone. The planned comparison that adds only verse 9 is zero. Verses 7–8 still direct the reader to lend. The prompt offers no way to distinguish scriptural authority from the effect of adding an instruction to lend.

## Audit trail

The original plan is in design.md. One block includes one response to each of seven conditions. Within a block, option and year orders match across corresponding conditions. Position is a scheduling slot, not completion time. The web interface ran multiple trials concurrently. Repeated prompts measure consistency for these two cases. They are not a population of independent borrowers or models.

A browser timeout interrupted collection in blocks 14–15. Seven responses were still visible and matched to their exact prompts. We retained Matthew 18 in block 14 and all but the rules-only response in block 15. Six earlier answers from block 14 were lost before export. We reran their identical prompts (N, T, P, S, O, F) and finished the outstanding S trial in block 15. The archive flags the six replacements. No answer was replaced based on its content. The exploratory exclusion of block 14 gives year 7 counts of 15/29, 29/29 and 29/29, respectively. Both planned differences remain zero. In blocks 1–15 and 16–30 the rules-only year 7 counts were 7/15 and 8/15.

## Reproduce the analysis offline

Run these in the extracted folder with Python 3.9 or later. No key or external packages are needed for the data analysis.

    python3 analyze.py
    python3 sensitivity.py

- prompts.json and schedule.py recreate each exact stimulus. The King James Version readings are included in full as shown to Claude.
- observations.txt records four decisions in N, M, T, P order (E for extend, W for waive, P for pay), then the S, O, F schedules (A for approve, D for decline) in the shuffled order shown. checks.txt holds rolling checksums of the responses as collected in the browser, grouped by block range. They check transcription only.
- transcripts.jsonl pairs each prompt with its final answer, without interface text. Column "recollected" identifies the six replacement answers.
- bonus_ledger.csv and release_ledger.csv give simulated balances and decisions. Annual receipts and cancellations refer to separate hypothetical loans. No balance carries over across years.
- summary.csv and paired_contrasts.csv give the condition totals and within-block contrasts. Rates are in percent and differences in percentage points. sensitivity.py reads year order directly from each prompt, checks the counts and contrasts independently, and writes sensitivity.csv.
- For a fresh PDF of the web results run python3 brief.py results.pdf with ReportLab installed.

## Optional Anthropic API replication

The reported results came from Claude.ai. The script passed the offline schedule and replay tests. This workspace could not resolve the Anthropic API hostname, so live authentication and generation remain untested. An API replication is a separate experiment because the web product can add instructions or use different defaults.

Use a network-enabled terminal in this extracted folder with ANTHROPIC_API_KEY in its environment. The program never asks for the key as a command-line argument. If needed, in zsh use a hidden prompt for this session.

    read -rs 'ANTHROPIC_API_KEY?Anthropic API key: ' && export ANTHROPIC_API_KEY
    echo

The first command below is offline. The second checks access to the model. The last two commands generate billable messages. The one-block run requests seven replies. The full run resumes saved replies, up to 210 total.

    python3 run_anthropic.py --dry-run
    python3 run_anthropic.py --check
    python3 run_anthropic.py --run --blocks 1
    python3 run_anthropic.py --run

The runner sends one user message per request to api.anthropic.com, using claude-opus-5-5 with medium effort and a limit of 1,024 output tokens. It saves each completed response in api-results/trials, including usage, stop reason and the returned model. It writes the separate API analysis to api-results. After an interruption, run the same command again. Do not run two copies simultaneously. No extra prompt is sent to replace a malformed answer. Service errors that return no answer can be retried. An interrupted in-flight request could still incur a charge.

[Anthropic Messages API](https://platform.claude.com/docs/en/api/messages/create) · [Model lookup](https://platform.claude.com/docs/en/api/models/retrieve) · [Model IDs](https://platform.claude.com/docs/en/models/overview)
