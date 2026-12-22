# What Kind of Christian Lender Is Claude?

Pamela Mishkin · December 21, 2026 · [Preprint](Christian-Lender.pdf) · [Supplement](study/supplement/Supplement.pdf) · [Reproduced results](RESULTS.md)

This repository contains the prompts, recorded answers, design notes and Python analysis for all 246 retained Claude.ai chats in the paper. It covers three experiments and the exploratory printer comparisons.

## Reproduce the results

From the repository root, run the following command with Python 3.9 or newer. The check uses the standard library and runs offline without an API key. It was tested with Python 3.12.14.

```sh
python3 reproduce.py
```

A successful run prints **PASS** and the [results](RESULTS.md). A failed check exits with a nonzero status. To keep the regenerated ledgers, summaries, follow-up transcripts and report, choose a new directory.

```sh
python3 reproduce.py --out rebuilt
```

The runner checks [file hashes](SHA256SUMS), then copies only the inputs and analysis code into a temporary directory. It runs the original analyses, compares all seven CSVs and the reconstructed follow-up transcripts byte for byte against the archive, and independently counts the responses. It checks the three tables and the officer count against the [paper source](study/Christian-Lender.tex). The original files stay unchanged.

## Where the evidence lives

| Paper | Chats | Inputs and methods |
| --- | ---: | --- |
| Table 1 · Printer | 24 | [Two-turn records](study/printer/transcripts.jsonl), [prompts](study/printer/prompts.json), [plan](study/printer/design.md) |
| Table 2 · Exploratory readings | 12 | [Two-turn records](study/printer/exploratory.jsonl), [readings](study/printer/exploratory.json), [timing](study/printer/followup.md) |
| Section 4 · Officer | 120 | [Recorded answers](study/followups/observations.txt), [prompts](study/followups/prompts.json), [officer ledger](study/followups/bonus_ledger.csv) |
| Table 3 · Loan fund | 90 | [Recorded answers](study/followups/observations.txt), [year order](study/followups/schedule.py), [fund ledger](study/followups/release_ledger.csv) |
| Section 6 · Timeout check | Same follow-ups | [Collection notes](study/followups/README.md), [sensitivity analysis](study/followups/sensitivity.py), [results](study/followups/sensitivity.csv) |

The printer records include both user prompts and both displayed replies. For the follow-ups, each line of [observations.txt](study/followups/observations.txt) holds one matched block of four officer actions and three seven-letter schedules. The [210 prompt and response records](study/followups/transcripts.jsonl) are reconstructed from those codes and the deterministic prompt schedule. Each schedule counts as one chat. The check reads the shuffled issue years from the prompt before scoring each answer.

Six replies were lost in a browser timeout and collected again. The six replacements carry the flag `recollected` in block 14. Omitting that entire block leaves both planned follow-up differences at zero. The [printer](study/printer/design.md) and [follow-up](study/followups/design.md) plans were recorded internally before collection. Table 2 was added after seeing the first results.

## Scope and provenance

The check reproduces the analysis of saved answers. The original interface displayed Opus 5.5 with Medium effort. The exact model snapshot, hidden instructions and sampling settings are unavailable. The optional API runners in the study archive are separate tools for new, potentially billable experiments. The offline check never calls them for generation.

The [study directory](study/) preserves all 31 files from `Christian-Lender-Source.zip` unchanged. Its SHA-256 digest was `1ce824319c63b940fb1e36a25f6d19fbb30d7695c82817ddb99f9994b257617d`. The root PDF is the supplied preprint. The verification script, file manifest and results report were added for this reproduction.
