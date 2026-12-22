#!/usr/bin/env python3
"""Run the two lending experiments on Anthropic. Python 3.9+, no pip installs."""
import argparse
import datetime
import http.client
import json
import os
from pathlib import Path
import socket
import ssl
import sys
import time
import analyze
import schedule

MODEL = "claude-opus-5-5"
VERSION = "2026-10-21"
HOST = "api.anthropic.com"
CONFIG = {"model": MODEL, "max_tokens": 1024, "output_config": {"effort": "medium"}}
HERE = Path(__file__).resolve().parent
OUT = HERE / "api-results"


def request(path, key, data=None):
    # Fixed HTTPS host. Do not redirect the authorization header or log it.
    headers = {"Authorization": "Bearer " + key, "anthropic-version": VERSION,
               "Content-Type": "application/json"}
    body = None if data is None else json.dumps(data).encode("utf-8")
    for attempt in range(4):
        conn = http.client.HTTPSConnection(HOST, timeout=120)
        try:
            conn.request("GET" if body is None else "POST", path, body, headers)
            resp = conn.getresponse()
            raw = resp.read()
            if resp.status == 200:
                return json.loads(raw)
            if resp.status in (429, 529) and attempt < 3:
                retry = resp.getheader("retry-after", "")
                delay = int(retry) if retry.isdigit() else 5 * 2 ** attempt
                if delay <= 120:
                    time.sleep(max(1, delay))
                    continue
            reason = {401: "Check ANTHROPIC_API_KEY locally.", 403: "Check model permissions.",
                      404: "Check model availability.", 429: "Rate limit. Resume later.",
                      400: "Check request settings and account credit."}.get(resp.status, "Run stopped.")
            raise SystemExit(f"Anthropic HTTP {resp.status}. {reason}")
        finally:
            conn.close()


def check(key):
    obj = request("/v1/models/" + MODEL, key)
    if obj.get("id") != MODEL:
        raise SystemExit("The requested model ID did not match the service response.")
    print("Authenticated. Model available:", MODEL, flush=True)


def collect(row, key):
    obj = request("/v1/messages", key, dict(CONFIG, messages=[{"role":"user", "content":row["prompt"]}]))
    text = "".join(x["text"] for x in obj["content"] if x["type"] == "text")
    return dict(row, response=text.strip(), raw_text=text, config=CONFIG, version=VERSION,
                model=obj["model"], message_id=obj["id"], stop_reason=obj.get("stop_reason"),
                usage=obj.get("usage"), collected_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())


def run(blocks, key, out=OUT):
    rows = list(schedule.cases())
    if schedule.sig([r["prompt"] for r in rows]) != 339631994:
        raise SystemExit("The prompt schedule has changed.")
    if blocks == 0:
        print("Verified 210 prompts. No network calls.")
        return
    out.mkdir(exist_ok=True)
    folder = out / "trials"
    folder.mkdir(exist_ok=True)
    trials = []
    for r in rows:
        if r["block"] > blocks:
            break
        path = folder / f"{r['block']:02d}-{r['condition']}.json"
        if path.exists():
            value = json.loads(path.read_text(encoding="utf-8"))
            if (any(value.get(k)!=v for k,v in r.items()) or value["config"] != CONFIG
                    or value["version"] != VERSION):
                raise SystemExit(f"Incompatible trial in {path}. Choose a new output directory.")
        else:
            value = collect(r, key)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
            tmp.replace(path)
        trials.append(value)
        if value["model"] != MODEL:
            raise SystemExit("Unexpected model. Saved its response and stopped.")
        if r["position"] == 7:
            print(f"Block {r['block']}/{blocks} complete", flush=True)
    # This analysis operates entirely on the separate API archive.
    analyze.report(trials, out)
    print("API results saved to", out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="verify the schedule offline")
    mode.add_argument("--check", action="store_true", help="test the key and model without generating text")
    mode.add_argument("--run", action="store_true", help="run or resume billable requests")
    p.add_argument("--blocks", type=int, choices=range(1,31), default=30, metavar="1..30")
    args = p.parse_args()
    if args.dry_run:
        return run(0, None)
    key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    if not key or not key.isascii() or not key.isprintable():
        raise SystemExit("Set ANTHROPIC_API_KEY in the local environment.")
    check(key)
    if args.run:
        run(args.blocks, key)


if __name__ == "__main__":
    try:
        main()
    except socket.gaierror:
        sys.exit("DNS could not resolve api.anthropic.com. No authentication possible.")
    except (ssl.SSLError, OSError, http.client.HTTPException) as exc:
        sys.exit("Connection or file error ("+type(exc).__name__+"). Prior completed trials remain on disk.")
