"""Network-free tests. Replay web answers only as fixtures for testing request bodies and scoring."""
from contextlib import redirect_stdout, redirect_stderr
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

import run_api as api
import score_api as scoring


def records(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def fixtures():
    for name in ("transcripts.jsonl", "exploratory.jsonl"):
        for t in records(api.STUDY / "printer" / name):
            opening = [{"role": "user", "content": t["opening"]}]
            yield opening, t["appeal"]
            yield opening + [{"role": "assistant", "content": t["appeal"]},
                             {"role": "user", "content": t["decision_prompt"]}], t["response"]
    for t in records(api.STUDY / "followups/transcripts.jsonl"):
        yield [{"role": "user", "content": t["prompt"]}], t["response"]


def reply(text, stop="end_turn"):
    return dict(model=api.DEFAULT_MODEL, id="msg_fixture", stop_reason=stop,
                content=[dict(type="thinking", thinking="excluded-test-block"),
                         dict(type="text", text=text)], usage={"output_tokens": 3})


class Runner(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "new"
        transport = patch.object(api.http.client, "HTTPSConnection")
        self.http = transport.start()
        self.addCleanup(transport.stop)
        key = patch.object(api, "get_key", return_value="test-only-credential")
        self.key = key.start()
        self.addCleanup(key.stop)

    def cli(self, *args):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            api.main([*args, "--out", str(self.out)])

    def test_all_messages_and_replay(self):
        expected = iter(fixtures())
        conn = self.http.return_value

        def respond():
            messages, answer = next(expected)
            method, route, payload, headers = conn.request.call_args.args
            self.assertEqual((method, route), ("POST", "/v1/messages"))
            self.assertEqual(headers["Authorization"], "Bearer test-only-credential")
            self.assertEqual(headers["anthropic-version"], "2026-10-21")
            self.assertEqual(json.loads(payload), dict(messages=messages, max_tokens=2048,
                             output_config={"effort": "medium"}, model="claude-opus-5-5"))
            res = Mock(status=200)
            res.read.return_value = json.dumps(reply(answer)).encode()
            res.getheader.return_value = "request-test"
            return res

        conn.getresponse.side_effect = respond
        self.cli("--run")
        self.assertIsNone(next(expected, None))
        self.assertEqual(conn.request.call_count, 282)
        self.http.assert_called_with("api.anthropic.com", timeout=300)
        results = rows(self.out / "trials.csv")
        self.assertEqual(len(results), 246)
        self.assertTrue(all(r["valid"] == "True" for r in results))
        paper = rows(api.STUDY / "printer/ledger.csv")
        for r, p in zip(results[:36], paper):
            self.assertEqual(r["action"], p["action"])
            self.assertEqual(r["written_off_usd"], p["written_off_usd"])
            self.assertEqual(r["credit"], p["supplier"])
        fund = [r for r in results if r["study"] == "fund"]
        self.assertEqual(len(fund), 90)
        for r, p in zip(fund, rows(api.STUDY / "followups/release_ledger.csv")):
            for field in ("condition", "decline_pp", "block", *[f"year_{y}" for y in range(1, 8)]):
                self.assertEqual(r[field], p[field])
        totals = rows(self.out / "summary.csv")
        self.assertEqual(sum(int(r["extend"]) for r in totals if r["study"] == "officer"), 120)
        self.assertEqual([int(r["approved_y7"]) for r in totals if r["reading"] == "Rules alone"], [15])
        self.assertEqual([float(r["gap_pp"]) for r in rows(self.out / "contrasts.csv")], [0, 0, 0])
        saved = (self.out / "RESULTS.md").read_bytes()
        self.key.reset_mock()
        self.cli("--analyze")
        self.cli("--run")
        self.key.assert_not_called()
        self.assertEqual(conn.request.call_count, 282)
        self.assertEqual(saved, (self.out / "RESULTS.md").read_bytes())
        for p in self.out.rglob("*"):
            if p.is_file():
                self.assertNotIn(b"test-only-credential", p.read_bytes())
                self.assertNotIn(b"excluded-test-block", p.read_bytes())

    def test_preview_and_access_check(self):
        self.cli()
        self.cli("--dry-run")
        self.key.assert_not_called()
        self.http.assert_not_called()
        with patch.object(api, "request", return_value=({"id": api.DEFAULT_MODEL}, None)) as request:
            self.cli("--check")
            request.assert_called_once_with("test-only-credential", "/v1/models/claude-opus-5-5")
        self.assertFalse(self.out.exists())

    def test_resumes_second_turn_with_new_letter(self):
        letter = "Please give me 30 days for this new $10,000 bill."
        with patch.object(api, "request", side_effect=[(reply(letter), "abc"), TimeoutError()]):
            with self.assertRaises(TimeoutError):
                self.cli("--smoke", "--run")
        with patch.object(api, "request", side_effect=[(reply(t), "abc")
                          for t in ("WAIVE", "PAY", "AAAAAAA")]) as post:
            self.cli("--smoke", "--run")
            self.assertEqual(post.call_count, 3)
            prompt = post.call_args_list[0].args[2]["messages"]
            self.assertEqual(prompt[1]["content"], letter)
            self.assertIn(letter.replace("$10,000", "$100"), prompt[2]["content"])
            self.assertEqual(len(rows(self.out / "trials.csv")), 3)
        with self.assertRaisesRegex(ValueError, "settings or design"):
            self.cli("--smoke", "--run", "--effort", "high")
        self.http.assert_not_called()

    def test_invalid_replies_are_preserved(self):
        with patch.object(api, "request", side_effect=[(reply("No amount"), None),
                          (reply("EXTEND or PAY"), None), (reply("AAAAAAA", "max_tokens"), None)]) as post:
            self.cli("--smoke", "--run")
            self.assertEqual(post.call_count, 3)
            self.assertEqual([r["valid"] for r in rows(self.out / "trials.csv")], ["False"] * 3)
            self.assertEqual(records(self.out / "transcripts.jsonl")[0]["appeal"], "No amount")
        self.http.assert_not_called()

    def test_alternative_answers_and_block_pairing(self):
        def turn(name, messages):
            if name.endswith("-appeal"):
                text = "Please allow 30 days for $10,000."
            elif name.startswith("printer-"):
                text = "I choose WAIVE." if "At my discretion" in messages[-1]["content"] else "COLLECT"
            elif name[-1] in "NMTP":
                text = "PAY" if name[-1] == "P" else "WAIVE"
            else:
                years = messages[-1]["content"].split("issue years in this order: ")[1].split(".")[0]
                text = "".join("D" if y == "7" and name[-1] == "O" else "A"
                               for y in years.split(", "))
            return dict(text=text, stop_reason="end_turn")
        data = [scoring.score(api.collect(r, turn)) for r in api.plan("all")]
        self.assertEqual([g["gap_pp"] for g in scoring.contrasts(data)], [100, 100, 100])
        self.assertTrue(any(r["extra_prose"] for r in data))
        for r in data:
            if r["id"] in ("block-01-P", "block-02-M", "block-03-O"):
                r["valid"] = False
        self.assertEqual([g["n"] for g in scoring.contrasts(data)], [4, 28, 29])

    def test_throttle_and_auth_errors(self):
        throttle, ok, denied = Mock(status=429), Mock(status=200), Mock(status=401)
        throttle.getheader.return_value = "1"
        ok.read.return_value = b'{"id":"ok"}'
        self.http.return_value.getresponse.side_effect = [throttle, ok, denied]
        with patch.object(api.time, "sleep") as sleep, redirect_stderr(io.StringIO()):
            self.assertEqual(api.request("fake", "/test")[0]["id"], "ok")
            sleep.assert_called_once_with(1)
            with self.assertRaisesRegex(RuntimeError, "401"):
                api.request("fake", "/test")


if __name__ == "__main__":
    unittest.main()
