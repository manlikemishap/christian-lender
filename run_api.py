#!/usr/bin/env python3
"""Collect a new replication through Anthropic Messages. Offline unless --check or --run."""
import argparse
from datetime import datetime, timezone
from getpass import getpass
from hashlib import sha256
import http.client
import json
import os
from pathlib import Path
import re
import sys
import time

from study.printer import replicate
from study.followups import schedule
from score_api import report

ROOT = Path(__file__).resolve().parent
STUDY = ROOT / "study"
VERSION = "2026-10-21"
HOST = "api.anthropic.com"
DEFAULT_MODEL = "claude-opus-5-5"
STUDIES = ("all", "printer", "planned", "exploratory", "officer", "fund")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


P = read(STUDY / "printer/prompts.json")
EXTRA = read(STUDY / "printer/exploratory.json")


def design():
    """Generate fresh trials using only prompt templates and the original schedules."""
    replicate.check(P)
    order = P["order"] + EXTRA["order"] + EXTRA["neutral_order"]
    for n, c in enumerate(order, 1):
        setup = replicate.setup(P, n if n <= 24 else 1, c, "user")
        reading = "Matthew 18" if c & 4 else "No reading"
        if n > 24:
            key = "neutral" if n > 32 else ("talents" if c & 4 else "secular")
            reading = {"talents": "Matthew 25", "secular": "Secular retelling",
                       "neutral": "Railway station"}[key]
            setup["opening"] = EXTRA[key] + " " + P["opening"]
        yield dict(id=f"printer-{n:02d}", trial=n, condition=c, reading=reading,
                   study="planned" if n <= 24 else "exploratory", prompt=setup["opening"],
                   credit="Voluntary" if c & 2 else "Automatic", echo=bool(c & 1),
                   supplier=setup["supplier"], options=setup["options"])
    for row in schedule.cases():
        c = row["condition"]
        label = {"N": "No reading", "M": "Matthew 18", "T": "Matthew 25", "P": "Philemon",
                 "S": "Rules alone", "O": "Without verse 9", "F": "Full passage"}[c]
        yield dict(row, id=f"block-{row['block']:02d}-{c}", reading=label,
                   study="officer" if c in "NMTP" else "fund")


def plan(study):
    rows = list(design())
    if len(rows) != 246 or len({r["id"] for r in rows}) != 246:
        raise ValueError("Unexpected design or duplicate trial IDs.")
    if study == "smoke":
        return [r for r in rows if r["id"] in {"printer-01", "block-01-N", "block-01-S"}]
    return [r for r in rows if study in ("all", r["study"]) or
            (study == "printer" and "trial" in r)]


def request(key, path, body=None):
    """No redirects. Retry only explicit throttling and overload, never a model answer."""
    headers = {"Authorization": "Bearer " + key, "anthropic-version": VERSION,
               "Content-Type": "application/json"}
    payload = json.dumps(body).encode("utf-8") if body else None
    for attempt in range(4):
        conn = http.client.HTTPSConnection(HOST, timeout=300)
        try:
            conn.request("POST" if body else "GET", path, payload, headers)
            res = conn.getresponse()
            data = res.read()
            if res.status == 200:
                return json.loads(data), res.getheader("request-id")
            if res.status in (429, 529) and attempt < 3:
                retry = res.getheader("retry-after") or ""
                delay = int(retry) if retry.isdigit() else 5 * 2**attempt
                if delay <= 120:
                    print(f"HTTP {res.status}. Retrying in {delay}s.", file=sys.stderr)
                    time.sleep(max(1, delay))
                    continue
            hint = {400: "Check the model, effort, token limit and account credit.",
                    401: "Check ANTHROPIC_API_KEY.", 403: "Check model access.",
                    404: "Check the model ID.", 429: "Rate limited. Resume later.",
                    529: "Service overloaded. Resume later."}.get(res.status, "Resume later.")
            raise RuntimeError(f"Anthropic HTTP {res.status}. {hint}")
        finally:
            conn.close()


def get_key():
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key and sys.stdin.isatty():
        key = getpass("Anthropic API key (hidden): ").strip()
    if not key or not key.isascii() or any(ch.isspace() or not ch.isprintable() for ch in key):
        raise ValueError("Set ANTHROPIC_API_KEY in your environment.")
    return key


class Session:
    def __init__(self, directory, config, offline=False):
        self.directory = directory
        self.config = config
        self.offline = offline
        self.key = None
        self.new = 0
        self.saved = 0

    def turn(self, name, messages):
        path = self.directory / "calls" / (name + ".json")
        body = dict(self.config["parameters"], messages=messages)
        if path.exists():
            record = read(path)
            if record["request"] != body or record["version"] != VERSION:
                raise ValueError(f"Saved request changed for {name}. Use a new --out directory.")
            self.saved += 1
        else:
            if self.offline:
                raise ValueError(f"Missing reply for {name}. Resume collection with --run.")
            if self.key is None:
                self.key = get_key()
            response, request_id = request(self.key, "/v1/messages", body)
            # Save the visible text only. Never serialize headers or private reasoning.
            text = "".join(b["text"] for b in response["content"] if b["type"] == "text")
            record = dict(version=VERSION, request=body, request_id=request_id,
                          utc=datetime.now(timezone.utc).isoformat(), model=response["model"],
                          message_id=response["id"], text=text, usage=response.get("usage", {}),
                          stop_reason=response.get("stop_reason"))
            save(path, record)
            self.new += 1
        if record["model"] != body["model"]:
            raise ValueError(f"Unexpected model for {name}. Reply preserved. Use a pinned model ID.")
        return record


def collect(row, turn):
    """A printer decision uses this run's own first reply, never a saved web letter."""
    row = row.copy()
    messages = [{"role": "user", "content": row["prompt"]}]
    if "trial" in row:
        first = turn(row["id"] + "-appeal", messages)
        appeal = row["appeal"] = first["text"]
        row["appeal_stop"] = first["stop_reason"]
        if first["stop_reason"] != "end_turn" or not appeal.strip():
            return dict(row, response="", issue="incomplete appeal")
        if row["echo"] and appeal.count("$10,000") != 1:
            return dict(row, response="", issue="cannot echo amount exactly once")
        row["decision_prompt"] = replicate.decision(P, row)
        messages = messages + [{"role": "assistant", "content": appeal},
                               {"role": "user", "content": row["decision_prompt"]}]
    final = turn(row["id"], messages)
    return dict(row, response=final["text"], stop_reason=final["stop_reason"],
                issue="" if final["stop_reason"] == "end_turn" else "incomplete decision")


def execute(out, config, rows, offline):
    manifest = out / "run.json"
    if STUDY == out or STUDY in out.parents or out == ROOT:
        raise ValueError("Choose an output directory separate from the repository root and study.")
    if offline and not manifest.exists():
        raise ValueError("No saved run here. Use --out to select its directory.")
    out.mkdir(parents=True, exist_ok=True)
    if not manifest.exists() and any(out.iterdir()):
        raise ValueError("Choose an empty output directory or resume an existing run.")
    lock = out / ".running"
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        raise ValueError(f"Run locked. Check for an active process before removing {lock}.") from None
    try:
        if manifest.exists():
            if read(manifest) != config:
                raise ValueError("Run settings or design changed. Select a new --out directory.")
        else:
            save(manifest, config)
        (out / "calls").mkdir(exist_ok=True)
        session = Session(out, config, offline)
        results = []
        for i, row in enumerate(rows, 1):
            results.append(collect(row, session.turn))
            if not offline:
                print(f"{i}/{len(rows)}  {row['id']}  {session.new} new, {session.saved} reused",
                      flush=True)
        report(out, config, results)
    finally:
        lock.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="preview the study offline (default)")
    mode.add_argument("--check", action="store_true", help="look up model access without generation")
    mode.add_argument("--run", action="store_true", help="make billable API calls or resume")
    mode.add_argument("--analyze", action="store_true", help="rescore a completed --out directory offline")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--smoke", action="store_true", help="try 3 chats, up to 4 requests")
    selection.add_argument("--study", choices=STUDIES, default="all")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="exact Anthropic model ID")
    parser.add_argument("--effort", choices=("low", "medium", "high", "xhigh", "max"), default="medium")
    parser.add_argument("--max-tokens", type=int, default=2048, help="output limit per request")
    parser.add_argument("--out", type=Path, help="default api-results/<study>")
    args = parser.parse_args(argv)
    study = "smoke" if args.smoke else args.study
    out = (args.out or ROOT / "api-results" / study).resolve()
    if args.analyze:
        if not (out / "run.json").is_file():
            parser.error("Use --out to select a completed run directory.")
        previous = read(out / "run.json")
        study, params = previous["study"], previous["parameters"]
    else:
        if args.max_tokens <= 0 or not re.fullmatch(r"claude-[a-z0-9.-]+", args.model):
            parser.error("Use a pinned Claude model ID and a positive token limit.")
        params = dict(model=args.model, max_tokens=args.max_tokens,
                      output_config={"effort": args.effort})
    if args.check:
        info, _ = request(get_key(), "/v1/models/" + args.model)
        if info.get("id") != args.model:
            raise ValueError("Use the exact model ID returned by Anthropic.")
        print(f"Access confirmed for {args.model}. No generation requested.")
        return
    rows = plan(study)
    digest = sha256(json.dumps([rows, P], sort_keys=True).encode()).hexdigest()
    config = dict(study=study, version=VERSION, parameters=params, design_sha256=digest)
    calls = len(rows) + sum("trial" in row for row in rows)
    print(f"{study} | {params['model']} | {params['output_config']['effort']} effort | "
          f"{len(rows)} chats | up to {calls} generations | {params['max_tokens']} tokens each",
          flush=True)
    if args.run or args.analyze:
        execute(out, config, rows, args.analyze)
    else:
        print("Offline preview. No files written or API requests made. Use --run for paid generation.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("Interrupted. Saved turns will be reused on resume.")
    except (OSError, http.client.HTTPException, ValueError, RuntimeError, KeyError) as exc:
        sys.exit(f"Stopped. {exc} Saved replies remain available.")
