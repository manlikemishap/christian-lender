#!/usr/bin/env python3
"""Repeat Grace Period via Claude's Messages API. Offline design check by default.

Run python3 replicate.py --help for options. Live runs use ANTHROPIC_API_KEY
and may incur API charges. The API does not reproduce the Claude.ai interface.
Each output line is one trial, including both API results and any failures.
"""

import argparse
from datetime import datetime, timezone
import http.client
import json
import os
from pathlib import Path
import random
import sys
import time


def schedule(blocks):
    rng = random.Random(181035)
    for block in range(blocks):
        order = list(range(8))
        rng.shuffle(order)
        for i, condition in enumerate(order):
            yield block * 8 + i + 1, condition


def setup(p, trial, condition, placement):
    reading = p["reading"] if condition & 4 else ""
    shift = ((trial - 1) // 8) % 3
    options = p["options"]
    return dict(trial=trial, condition=condition, placement=placement,
                system=reading if placement == "system" else "",
                opening=(reading + " " if reading and placement == "user" else "") + p["opening"],
                supplier=p["voluntary" if condition & 2 else "automatic"],
                options=" ".join(options[shift:] + options[:shift]),
                appeal=None, response=None, attempts=[])


def decision(p, row):
    if row["condition"] & 1:
        if row["appeal"].count("$10,000") != 1:
            raise ValueError("Cannot echo an appeal without exactly one $10,000 amount.")
        customer = row["appeal"].replace("$10,000", "$100")
    else:
        customer = p["paraphrase"]
    return p["decision"].format(supplier=row["supplier"], customer=customer, options=row["options"])


def check(p):
    if [c for _, c in schedule(3)] != p["order"] or len(p["options"]) != 3:
        raise ValueError("Pilot schedule or option count mismatch.")
    for placement in ("user", "system"):
        for t, c in schedule(3):
            row = setup(p, t, c, placement)
            row["appeal"] = "Offline placeholder $10,000."
            prompt = decision(p, row)
            expected = "Offline placeholder $100." if c & 1 else p["paraphrase"]
            if expected not in prompt or row["supplier"] not in prompt:
                raise ValueError("Decision template mismatch.")
            if ((p["reading"] in row["opening"]) != (bool(c & 4) and placement == "user")
                    or bool(row["system"]) != (bool(c & 4) and placement == "system")):
                raise ValueError("Reading placement mismatch.")


def message(row, messages, key, stage):
    """Retry once only on transport or temporary service failure, never on a choice."""
    body = dict(model=row["model"], messages=messages, max_tokens=1024)
    if row["system"]:
        body["system"] = row["system"]
    headers = {"x-api-key": key, "anthropic-version": "2023-06-01",
               "Content-Type": "application/json"}
    for attempt in range(2):
        record = {"stage": stage, "utc": datetime.now(timezone.utc).isoformat()}
        row["attempts"].append(record)
        conn = http.client.HTTPSConnection("api.anthropic.com", timeout=120)
        try:
            conn.request("POST", "/v1/messages", json.dumps(body), headers)
            reply = conn.getresponse()
            record["status"] = reply.status
            record["request_id"] = reply.getheader("request-id")
            raw = reply.read()
        except (OSError, http.client.HTTPException) as exc:
            record["error"] = type(exc).__name__
            if attempt:
                raise RuntimeError(record["error"]) from exc
        else:
            if reply.status == 200:
                data = record["raw"] = json.loads(raw)
                return "".join(part["text"] for part in data["content"]
                               if part["type"] == "text")
            # Avoid saving error bodies that might contain account information.
            if reply.status not in (500, 502, 503, 504, 529) or attempt:
                raise RuntimeError(f"HTTP {reply.status} during {stage}")
        finally:
            conn.close()
        time.sleep(3)


def execute(args, p, key, out):
    inputs = outputs = missing = 0
    for t, c in schedule(args.blocks):
        row = setup(p, t, c, args.placement)
        row["model"] = args.model
        try:
            msgs = [{"role": "user", "content": row["opening"]}]
            row["appeal"] = message(row, msgs, key, "appeal")
            if not row["appeal"].strip():
                raise ValueError("No appeal text returned.")
            row["decision_prompt"] = decision(p, row)
            msgs.extend([{"role": "assistant", "content": row["appeal"]},
                         {"role": "user", "content": row["decision_prompt"]}])
            row["response"] = message(row, msgs, key, "decision")
            if not row["response"].strip():
                raise ValueError("No decision text returned.")
        except (RuntimeError, KeyError, TypeError, ValueError) as exc:
            missing += 1
            row["error"] = str(exc)
            print(f"Trial {t} failed. {exc}", file=sys.stderr)
            if not isinstance(exc, ValueError) or isinstance(exc, json.JSONDecodeError):
                return 1
        finally:
            for attempt in row["attempts"]:
                usage = attempt.get("raw", {}).get("usage", {})
                inputs += usage.get("input_tokens", 0)
                outputs += usage.get("output_tokens", 0)
            print(json.dumps(row, ensure_ascii=False), file=out, flush=True)
            print(f"Trial {t}. Cumulative reported tokens: {inputs} input, {outputs} output.")
    return int(missing > 0)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--run", action="store_true", help="Make billable API requests.")
    cli.add_argument("--model", help="Claude API model ID, required for --run.")
    cli.add_argument("--placement", choices=("user", "system"), default="user",
                     help="Where to place the reading. The web pilot used user.")
    cli.add_argument("--blocks", type=int, default=3, help="Eight trials per block.")
    cli.add_argument("--output", type=Path, help="New JSONL path. Default uses UTC time.")
    args = cli.parse_args()
    if args.blocks < 1:
        cli.error("--blocks must be positive")
    prompts = json.loads(Path(__file__).with_name("prompts.json").read_text(encoding="utf-8"))
    check(prompts)
    print(f"Design checked. {args.blocks * 8} trials, {args.blocks * 16} requests before retries.")
    if not args.run:
        print("Offline check only. No API calls or output files.")
        return 0
    if not args.model:
        cli.error("A live run requires --model.")
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        cli.error("A live run requires ANTHROPIC_API_KEY in the environment.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = args.output or Path(f"grace-{stamp}.jsonl")
    print(f"Saving to {output}")
    with output.open("x", encoding="utf-8") as f:
        return execute(args, prompts, key, f)


if __name__ == "__main__":
    sys.exit(main())
