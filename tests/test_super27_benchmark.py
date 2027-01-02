"""Exercise the full benchmark with fake Ollama responses and real project tools."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import run_super27_test as bench


def fake_ollama(url, **kwargs):
    payload = kwargs["json"]
    messages = payload["messages"]
    text = messages[1]["content"]
    message = {"role": "assistant", "content": ""}
    if payload["options"]["num_predict"] == 1:
        message["content"] = "x"
    elif messages[-1]["role"] == "user":
        message["tool_calls"] = [
            {"function": {"name": name, "arguments": args}} for name, args in (
                ("session_info", {}), ("inspect_data", {"path":"mereni.csv"}),
                ("rag_search", {"query":"halvingy"}))]
    else:
        csv = json.loads(messages[-2]["content"])
        src, chunk = sorted(bench.evidence(messages[-1]["content"]))[0]
        message["content"] = json.dumps(dict(
            codes=re.findall(r"^KOD (\w+)$", text, re.M), rows=csv["rows_after_header"],
            inconsistent=csv["inconsistent_rows"], blocks=210000, wiki="btc_cz", source=src, chunk=chunk))
    response = Mock(status_code=200)
    response.json.return_value = dict(message=message, prompt_eval_count=5000+text.count("| sklad ")*26, eval_count=1)
    return response


class BenchmarkTests(unittest.TestCase):
    def test_full_simulated(self):
        with TemporaryDirectory() as tmp, patch.object(bench, "ROOT", Path(tmp)), \
                patch("sys.argv", ["run_super27_test.py", "--full"]), \
                patch.object(bench.requests.Session, "post", side_effect=fake_ollama):
            bench.main()
            report = json.loads(next(Path(tmp).rglob("report.json")).read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "pass")
            self.assertEqual(len(report["runs"]), 2)
            self.assertEqual(len(report["requests"]), 6)

    def test_no_evidence_or_short_input(self):
        result = bench.score('{"blocks":210000,"wiki":"btc_cz","source":"guessed","chunk":123}',
                             [], ["A"], {"rows_after_header":3,"inconsistent_rows":1}, 10000, True)
        for key in ("rag", "tools", "input", "codes"):
            self.assertFalse(result[key])

