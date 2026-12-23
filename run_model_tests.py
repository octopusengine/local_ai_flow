#!/usr/bin/env python3
"""Sequential Ollama evaluations using only the Python standard library."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent


def evaluate(case, response):
    text = response.strip()
    checks = {}
    if "exact" in case:
        checks["exact"] = text == case["exact"]
    if "json_equal" in case:
        try:
            actual = json.loads(text)
            checks["json_equal"] = actual == case["json_equal"] and all(
                type(actual[k]) is type(v) for k, v in case["json_equal"].items())
        except (ValueError, TypeError, KeyError):
            checks["json_equal"] = False
    for term in case.get("contains", []):
        checks["contains:" + term] = term in text
    if "word_range" in case:
        low, high = case["word_range"]
        checks["word_range"] = low <= len(text.split()) <= high
    checks["nonempty"] = bool(text)
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, default=ROOT / "flows/muse_profile.json")
    parser.add_argument("--suite", type=Path, default=ROOT / "flows/muse_suite.json")
    parser.add_argument("--host", default=os.environ.get("OLLAMA_HOST", "http://localhost:11434"))
    parser.add_argument("--model", help="Override model for comparison")
    parser.add_argument("--groups", help="Comma-separated groups: smoke,core,context,prompts")
    parser.add_argument("--num-ctx", type=int)
    parser.add_argument("--output", type=Path, default=ROOT / "dest/model_tests")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    profile = json.loads(args.profile.read_text(encoding="utf-8"))
    cases = json.loads(args.suite.read_text(encoding="utf-8"))
    if args.groups:
        groups = set(args.groups.split(","))
        cases = [c for c in cases if c["group"] in groups]
    if not cases:
        parser.error("No cases selected")
    options = dict(profile["options"])
    if args.num_ctx is not None:
        if args.num_ctx < 1:
            parser.error("--num-ctx must be positive")
        options["num_ctx"] = args.num_ctx
    model = args.model or profile["model"]
    report = {"started": datetime.now(timezone.utc).isoformat(), "model": model,
              "options": options, "keep_alive": profile["keep_alive"], "results": []}
    output = args.output / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    if not args.dry_run:
        output.mkdir(parents=True, exist_ok=False)
    host = args.host.rstrip("/")
    if "://" not in host:
        host = "http://" + host
    for case in cases:
        prompt = case["prompt"].replace("{padding}", "\n".join(
            f"Archive entry {i:03d}: ordinary stone bridge, no target code here."
            for i in range(case.get("padding_lines", 0))))
        messages = []
        if case.get("system"):
            messages.append({"role": "system", "content": case["system"]})
        messages.append({"role": "user", "content": prompt})
        payload = {"model": model, "messages": messages, "stream": False,
                   "options": options, "keep_alive": profile["keep_alive"]}
        if args.dry_run:
            print(json.dumps({"id": case["id"], "request": payload}, ensure_ascii=False))
            continue
        result = {"id": case["id"], "group": case["group"], "request": payload,
                  "review": case.get("review")}
        start = time.perf_counter()
        try:
            request = urllib.request.Request(host + "/api/chat",
                data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(request, timeout=profile["timeout"]) as response:
                data = json.load(response)
            if data.get("error"):
                raise ValueError(data["error"])
            result["raw"] = data
            result["response"] = data["message"]["content"]
            result["checks"] = evaluate(case, result["response"])
            result["passed"] = all(result["checks"].values()) and data.get("done") is True and data.get("done_reason") != "length"
            duration = data.get("eval_duration", 0)
            result["tokens_per_second"] = data.get("eval_count", 0) / (duration / 1e9) if duration else None
        except (urllib.error.URLError, OSError, ValueError, KeyError, TypeError) as exc:
            result.update(error=str(exc), passed=False)
        result["wall_seconds"] = time.perf_counter() - start
        report["results"].append(result)
        (output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{case['id']}: {'PASS' if result['passed'] else 'FAIL'} ({result['wall_seconds']:.1f}s)")
    if args.dry_run:
        return 0
    print(f"Report: {output / 'report.json'}")
    print("Cases with review criteria still require manual review.")
    return int(any(not r["passed"] for r in report["results"]))


if __name__ == "__main__":
    raise SystemExit(main())
