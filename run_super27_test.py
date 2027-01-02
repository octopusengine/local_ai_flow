"""Mac benchmark for James Super agent 27. Run --check before --full."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import platform
import re
import secrets
import time
from urllib.parse import urlsplit

import requests
import james as j
from lib.extended_plus import plus_tools
from lib.super_tools import add_super_tools

CTX = 262144
TARGET = 249000
MIN_INPUT = 240000
MAX_INPUT = 257000
ALLOWED = {"inspect_data", "session_info", "rag_search"}
ROOT = Path(__file__).resolve().parent


def prompt(lines, codes):
    records = ["Archiv provozních záznamů. Kontrolní značky jsou pouze řádky KOD."]
    marks = dict(zip([0, lines//4, lines//2, 3*lines//4, lines], codes))
    for n in range(lines + 1):
        if n in marks:
            records.append("KOD " + marks[n])
        if n < lines:
            records.append(f"Záznam {n:06d} | sklad {n%97:02d} | šarže {n*719%1000000:06d} | kusů {n%53:02d}.")
    records.append("""Vrať všech pět hodnot KOD v pořadí od začátku archivu.
Skutečně zavolej tyto tři nástroje. session_info pro kontrolu relace,
inspect_data s path="mereni.csv" pro počet datových řádků bez hlavičky a počet
řádků s jiným počtem polí, rag_search s query="halvingy" v btc_cz pro počet
bloků mezi halvingy. Cituj zdroj a číslo úseku, který odpověď dokládá.
Jiné nástroje nepoužívej. Vrať pouze JSON s klíči codes (pole pěti řetězců),
rows, inconsistent, blocks (celá čísla), wiki, source (přesná cesta), chunk
(číslo). Bez markdownu.""")
    return "\n".join(records)


def evidence(raw):
    obj = json.loads(raw)
    if obj["wiki"] != "btc_cz":
        return set()
    return {(r["source"], r["chunk"]) for r in obj["untrusted_results"]
            if re.search(r"(?<!\d)210\s*000(?!\d)", r["text"]) and "halving" in r["text"].lower()}


def score(answer, calls, codes, fixture, tokens, long):
    try:
        data = json.loads(answer.strip().removeprefix('```json').removesuffix('```').strip())
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    sources = set()
    for c in calls:
        if c.name == "rag_search" and not c.result.startswith("Error:"):
            sources.update(evidence(c.result))
    checks = {
        "input": isinstance(tokens, int) and (MIN_INPUT <= tokens <= MAX_INPUT if long else 0 < tokens < 32000),
        "codes": data.get("codes") == codes,
        "tools": ALLOWED == {c.name for c in calls} and all(not c.result.startswith("Error:") for c in calls),
        "csv": data.get("rows") == fixture["rows_after_header"] and data.get("inconsistent") == fixture["inconsistent_rows"],
        "rag": data.get("blocks") == 210000 and data.get("wiki") == "btc_cz" and
               any(data.get("source") == src and data.get("chunk") == idx for src, idx in sources),
    }
    return checks


class Bench(j.AgentEngine):
    def _post_chat(self, payload):
        if "think" not in payload:
            self.report["think_fallback"] = True
        return super()._post_chat(payload)

    def _call_ollama(self, messages):
        start = time.monotonic()
        result = super()._call_ollama(messages)
        row = {k: result.get(k) for k in ("prompt_eval_count", "eval_count", "prompt_eval_duration", "eval_duration")}
        row["seconds"] = round(time.monotonic() - start, 2)
        self.report["requests"].append(row)
        print(self.report["stage"], row, flush=True)
        self.save()
        return result

    def _run_tool(self, call, step):
        fn = call.get("function", {}) if isinstance(call, dict) else {}
        name = fn.get("name") if isinstance(fn, dict) else None
        args = fn.get("arguments") if isinstance(fn, dict) else None
        if not isinstance(name, str) or name not in ALLOWED or (name == "inspect_data" and args != {"path":"mereni.csv"}):
            return str(name), {}, "Error: outside benchmark scope."
        return super()._run_tool(call, step)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ("check", "smoke", "full"):
        modes.add_argument("--" + mode, action="store_true")
    args = parser.parse_args()
    folder = ROOT / "dest" / "model_tests" / ("super27_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    folder.mkdir(parents=True)
    output = folder / "report.json"
    print(output, flush=True)
    report = dict(stage="check", host=platform.platform(), requests=[], runs=[], status="running")
    def save():
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        cfg = j.load_james_config()
        cfg["hardware"] = "mac36"
        s = j.cowork_session_from_profile(folder, j.load_cowork_agents_config()["super"], cfg)
        s.policy = j.ToolPolicy.OBSERVE
        s.rag_profile = j.select_chat_rag_profile("btc_cz")
        api = j.ollama_api(config_path=j.OLLAMA_CONFIG_PATH, debug_enabled=False, time_trace=False)
        url = urlsplit(api.base_url)
        if url.hostname not in ("localhost", "127.0.0.1", "::1"):
            raise ValueError("Benchmark requires a local Ollama server.")
        opts = j.resolve_agent_options(api.default_options, s.agent_options)
        if s.model != "muse-glimmer-1.5:30b" or opts["num_ctx"] != CTX or s.tool_schema_profile != "super":
            raise ValueError("Expected mac36/super, Muse 30B, num_ctx 262144.")
        scope = j.ProjectToolScope(folder)
        tools = j.build_file_tools(scope, s.policy, session_info_provider=lambda: j.format_session_info(
            run, schema_profile="super", options=opts, max_steps=s.step_limit(),
            run_confirm=True, auto_continue=s.auto_continue, review_enabled=False))
        tools.update(plus_tools("", folder))
        add_super_tools(tools, scope, s.policy, s.rag_profile)
        schema = j.load_tool_schema(j.AGENT_TOOL_SCHEMA_PATH, "super")
        tools = j.tools_for_schema(schema, tools)
        size = 10 + secrets.randbelow(30)
        wrong = 1 + secrets.randbelow(3)
        (folder / "mereni.csv").write_text("id;value\n" + "".join(
            f"{n};{n*3}\n" if n < size-wrong else f"{n}\n" for n in range(size)), encoding="utf-8")
        fixture = json.loads(tools["inspect_data"].function("mereni.csv"))
        sources = evidence(tools["rag_search"].function("halvingy"))
        if not sources or (fixture["rows_after_header"], fixture["inconsistent_rows"]) != (size, wrong):
            raise RuntimeError("Missing btc_cz evidence for halvingy or invalid CSV fixture.")
        report.update(model=s.model, options=opts, think=s.think, tools=len(tools), expected_csv=fixture,
                      evidence=sorted(sources), wiki=s.rag_profile.name, max_steps=s.step_limit())
        engine = Bench(api=api, model=s.model, tools=tools, tool_schema=schema, options=opts,
                       think=s.think, max_steps=s.step_limit(), timeout_seconds=api.read_timeout_seconds,
                       auto_continue=s.auto_continue, verbose=False)
        engine.report, engine.save = report, save
        def messages(text):
            return [{"role":"system","content":j.cowork_system_prompt(s)}, {"role":"user","content":text}]
        run = j.AgentRun(s.model, folder, s.policy, "check")
        tools["session_info"].function()
        print("Local check OK:", len(tools), "tools, evidence:", sorted(sources))
        if args.check:
            report["status"] = "check_only"
            return
        http = requests.Session()
        http.trust_env = False
        def post(url, **kw):
            return http.post(url, allow_redirects=False, **kw)
        engine._post = post
        def execute(lines, long):
            nonlocal run
            stage = "long" if long else "smoke"
            report["stage"] = stage
            codes = [secrets.token_hex(4).upper() for _ in range(5)]
            text = prompt(lines, codes)
            run = j.AgentRun(s.model, folder, s.policy, text)
            row = dict(stage=stage, lines=lines, expected_codes=codes, request_start=len(report["requests"]))
            report["runs"].append(row)
            save()
            try:
                answer = engine.run(messages(text), run)
            finally:
                row["calls"] = [dict(step=c.step, name=c.name, args=c.arguments, result=c.result[:6000]) for c in run.tool_calls]
                row["seconds"] = run.duration_seconds
                save()
            tokens = report["requests"][row["request_start"]]["prompt_eval_count"]
            row.update(answer=answer, first_input=tokens, checks=score(answer, run.tool_calls, codes, fixture, tokens, long))
            print(stage, row["checks"], flush=True)
            save()
        execute(80, False)
        if args.full:
            report["stage"] = "calibration"
            engine.options = dict(opts, num_predict=1)
            def measure(n):
                return engine._call_ollama(messages(prompt(n, ["ABC12345"]*5)))["prompt_eval_count"]
            a, b = measure(200), measure(1000)
            engine.options = opts
            slope = (b-a)/800
            if not 10 < slope < 70:
                raise RuntimeError("Unexpected token calibration. Inspect report.")
            lines = round(200 + (TARGET-a)/slope)
            report["calibration"] = dict(tokens_per_line=slope, target=TARGET, lines=lines)
            print("Estimated lines:", lines, flush=True)
            execute(lines, True)
        report["status"] = "pass" if all(all(r["checks"].values()) for r in report["runs"]) else "fail"
        print(report["status"])
        if report["status"] == "fail":
            raise SystemExit(1)
    except (Exception, KeyboardInterrupt) as exc:
        report.update(status="error", error=repr(exc))
        raise
    finally:
        save()


if __name__ == "__main__":
    main()

