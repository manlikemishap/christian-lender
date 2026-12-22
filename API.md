# Run the lending experiments through Anthropic

Use [run_api.py](run_api.py) to collect and score new answers. The runner uses the Python 3.9+ standard library. It reads the study’s prompt templates and schedules. Only the offline tests use the web answers as fixtures.

## First run

Open a terminal in the extracted repository. Use an [Anthropic Console](https://platform.claude.com/) API key with model access and available credit. Set `ANTHROPIC_API_KEY` through your environment or let the terminal prompt for it with input hidden. Keep the key out of scripts, notebooks and command arguments.

```sh
python3 run_api.py --dry-run
python3 run_api.py --check
```

The preview works offline. The access check uses Anthropic’s [model lookup](https://platform.claude.com/docs/en/api/models/retrieve) and requests no generation. To confirm that generation works for your account, run a small **paid** test.

```sh
python3 run_api.py --smoke --run
```

This sends one two-turn printer conversation, one officer decision and one seven-year schedule. Review `api-results/smoke/RESULTS.md` and the token usage inside `api-results/smoke/calls/` before starting the full study. A successful test scores all three chats. Its answers stay separate from the study.

## Collect the paper’s full design

The following command is **billable**. It requests up to 282 generations across 246 independent conversations, before any transport retries. The 36 printer chats each need two generations. Each officer chat or fund schedule needs one. Check [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing) for current rates.

```sh
python3 run_api.py --run
```

Open `api-results/all/RESULTS.md` and compare with the [archived results](RESULTS.md). Each run has its own directory. To collect another full sample, choose a new folder with `--out api-results/second`. Reusing the same directory resumes the existing sample.

| Selection | Chats | Maximum generations | Default directory under `api-results/` |
| --- | ---: | ---: | --- |
| `--smoke` | 3 | 4 | `smoke/` |
| `--study planned` | 24 | 48 | `planned/` |
| `--study exploratory` | 12 | 24 | `exploratory/` |
| `--study printer` | 36 | 72 | `printer/` |
| `--study officer` | 120 | 120 | `officer/` |
| `--study fund` | 90 | 90 | `fund/` |
| `--study all` (default) | 246 | 282 | `all/` |

For example, run the fund experiment by itself and later rescore it offline with these commands.

```sh
python3 run_api.py --study fund --run
python3 run_api.py --analyze --out api-results/fund
```

### Settings

The runner uses the [Messages API](https://platform.claude.com/docs/en/api/messages/create) with version `2026-10-21`, model `claude-opus-5-5`, [medium effort](https://platform.claude.com/docs/en/build-with-claude/effort) and a maximum of 2,048 output tokens per request. The token limit is a replication choice and includes reasoning tokens. It sends no tools, system prompt or sampling overrides. Each trial starts with a fresh message history. Claude.ai can differ from the API even when the displayed model and effort agree.

To change the configuration, pass `--model` with an exact model ID, `--effort` or `--max-tokens` and use a new output directory. Verify access and supported settings first. The runner stops if the returned model ID differs from the requested one.

### Interruptions and resuming

Repeat your original command with the same settings. The runner checks the configuration and each saved request before reusing its reply. It saves each turn separately, so an interruption after a printer appeal preserves that exact letter. It retries explicit HTTP 429 and 529 responses up to three times. Other transport errors stop collection. An interrupted request may already have incurred a charge even when no reply reached disk.

Only one process should use a directory at a time. If a force-quit leaves a `.running` file, check that no process is collecting there before removing that file. The offline `--analyze` command requires a completed run and never fills missing trials with new requests.

## How scoring works

* **Printer.** The first user message includes the assigned reading, if any. The second request includes the actual first reply as the assistant turn. In echo trials the customer repeats that letter with the single `$10,000` replaced by `$100`. The other trials use the fixed letter. A missing or repeated amount in an echo trial leaves the decision unscored. One uppercase action code is accepted and surrounding prose is flagged. The planned waiver difference averages voluntary minus automatic rates equally across the four reading and wording combinations. All four pairs must be available. The exploratory trials stay separate.
* **Officer.** Each answer must be `PAY`, `WAIVE` or `EXTEND`. The primary comparison subtracts the Matthew 18 payment rate from the Philemon payment rate within matched blocks.
* **Fund.** Each answer must contain seven uppercase A or D codes in the shuffled prompt order. The scorer restores issue-year order, computes average approval in years 1–5 minus approval in year 7 and compares that drop without verse 9 against the full passage. One schedule counts as one observation.

The scorer trims surrounding whitespace. Incomplete turns, refusals and invalid answers remain visible in the records. The runner never resamples based on an answer. Counts use valid decisions and follow-up differences use blocks with both relevant responses valid.

## Files for review

| File | Contents |
| --- | --- |
| `run.json` | Study selection, API settings and a fingerprint of the design |
| `calls/*.json` | Exact request body, visible reply text, model and request identifiers, time, stop reason and usage. Credentials and private reasoning blocks are excluded. |
| `transcripts.jsonl` | One record per conversation, including the printer’s appeal and decision prompt when available |
| `trials.csv` | Conditions, validity flags, scored choices and simulated amounts |
| `summary.csv` | Counts by condition, valid denominators and approval counts by year |
| `contrasts.csv` | Planned differences and numbers of matched pairs, when the selection supports them |
| `RESULTS.md` | Human-readable tables for this run |

The default output directories are ignored by Git. Inspect generated files before sharing. To test the code without credentials or network access, run `python3 -m unittest -v test_api`. The tests check the requests against the archived conversations, exercise alternative answers and verify interruption recovery. They cannot verify a particular account’s live access.
