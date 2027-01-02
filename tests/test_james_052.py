"""James 0.52. Offline checks for UI, policies, Ollama and documentation."""
import re
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import james as j
import runner

ROOT = j.PROJECT_ROOT


class ReleaseTests(unittest.TestCase):
    def test_draft_rejects_even_when_run_confirm_false(self):
        session = j.CoworkSession(ROOT, policy=j.ToolPolicy.DRAFT, run_confirm=False)
        self.assertTrue(session.confirm_runs)
        confirm = Mock(return_value=False)
        tools = j.build_file_tools(j.ProjectToolScope(ROOT), session.policy,
                                   confirm=confirm, run_confirm=lambda msg: True)
        with patch("lib.wrapp_agent.subprocess.run") as run:
            self.assertIn("declined", tools["run_command"].function("echo hello"))
            run.assert_not_called()
            confirm.assert_called_once()
        session.policy = j.ToolPolicy.CODE
        self.assertFalse(session.confirm_runs)

    def test_server_context_and_timings(self):
        v, ps = Mock(), Mock()
        v.json.return_value = {"version":"0.32.14"}
        ps.json.return_value = {"models":[{"model":"x","context_length":4096}]}
        with patch.object(j.requests, "get", side_effect=[v, ps]):
            self.assertEqual(j.ollama_runtime_info("x"), {"server_version":"0.32.14", "loaded_context":4096})
        with patch.object(j.requests, "get", side_effect=j.requests.Timeout()):
            self.assertEqual(j.ollama_runtime_info("x")["loaded_context"], "unknown")
        metrics = j.AgentEngine._token_metrics({"load_duration":1500000000,"prompt_eval_duration":5000000})
        self.assertEqual((metrics["load_seconds"],metrics["prompt_eval_seconds"]), (1.5,0.005))

    def test_super_header_and_flow(self):
        config = j.load_james_config()
        config["hardware"] = "mac36"
        s = j.cowork_session_from_profile(ROOT, j.load_cowork_agents_config()["super"], config)
        s.rag_profile = j.DatabaseProfile("btc_cz",Path("wiki_btc_cz.db"),"btc_cz")
        with redirect_stdout(StringIO()) as out:
            j.render_page_header(config, "cowork", cowork_session=s)
        for word in ("Super agent 27","out: 32K","think: high","tools: 40","RAG: btc_cz","policy: code"):
            self.assertIn(word,out.getvalue())
        name = "flow_super27_mac_256k.txt"
        self.assertIn(name,config["flows_test"])
        cmd, = runner.load_text_flow(ROOT/"flows"/name)
        self.assertEqual(Path(cmd.execution_arguments[1]).name,"run_super27_test.py")
        self.assertEqual(cmd.execution_arguments[-1],"--full")

    def test_partial_ingest_warning(self):
        config = j.load_james_config()
        profile = j.DatabaseProfile("btc",Path("wiki_btc.db"),"btc")
        with patch.object(j,"clear_screen"), patch.object(j,"pause"), patch.object(j,"render_page_header"), \
             patch.object(j,"load_vector_config",return_value=({},{"btc":profile})), \
             patch.object(j,"new_database_profile",return_value=profile), \
             patch.object(j.subprocess,"run",return_value=Mock(returncode=3)) as call, \
             patch("builtins.input",side_effect=["btc","u"]), redirect_stdout(StringIO()) as out:
            j.ingest_new_wiki(config)
        self.assertIn("--warn-web",call.call_args.args[0])
        self.assertIn("completed with warnings",out.getvalue())

    def test_local_links_and_help(self):
        for stem in ("about","james_help"):
            for suffix in ("","_cz"):
                doc = ROOT/"james"/(stem+suffix+".md")
                text = doc.read_text(encoding="utf-8-sig")
                self.assertIn("Super agent 27",text)
                for url in re.findall(r"\]\(([^)]+)\)",text):
                    if not re.match(r"\w+:|#",url):
                        self.assertTrue((doc.parent/url.split("#")[0]).is_file(),url)
                if stem == "james_help":
                    for term in ("/rag btc_cz", "web_timeout_seconds","flow_super27_mac_256k.txt"):
                        self.assertIn(term,text)
