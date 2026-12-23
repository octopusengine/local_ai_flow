import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
import james

class RegressionTests(unittest.TestCase):
    def test_image_prompter_context(self):
        config = james.load_james_config()
        profile = james.load_cowork_agents_config()["image_prompter"]
        for hw, size in [("cpu16", 16384), ("cpu32", 32768), ("mac36", 65536)]:
            config["hardware"] = hw
            session = james.cowork_session_from_profile(james.PROJECT_ROOT, profile, config)
            self.assertEqual(session.agent_options["num_ctx"], size)
        models = ["custom", "muse-glimmer-1.5:30b"]
        with (patch.object(james, "installed_ollama_models", return_value=models),
              patch.object(james, "ollama_model_tools_support", return_value={}),
              patch.object(james, "pick_cowork_setting", side_effect=[0, 1]),
              patch.object(james, "clear_screen"), redirect_stdout(StringIO())):
            for size in (16384, 65536):
                james.select_cowork_model(config, session)
                self.assertEqual(session.agent_options["num_ctx"], size)
        self.assertEqual(profile.agent_options["num_ctx"], 16384)

    def test_hardware_models(self):
        profiles = james.load_cowork_agents_config()
        for hardware in ('cpu16', 'cpu32', 'mac36'):
            config = james.load_james_config()
            config['hardware'] = hardware
            with patch.object(james, 'load_james_config', return_value=config):
                for profile in profiles.values():
                    session = james.cowork_session_from_profile(james.PROJECT_ROOT, profile)
                    self.assertEqual(session.model, config['hardware_profiles'][hardware].get('cowork_models', {}).get(
                        profile.agent_id, config['hardware_profiles'][hardware]['model']))

    def test_chat_defaults_and_agent_override(self):
        config = james.load_james_config()
        for hardware, model in [('cpu16', 'qwen3.5:latest'), ('cpu32', 'qwen3.8:latest'),
                                ('mac36', 'qwen3.8:latest')]:
            config['hardware'] = hardware
            self.assertEqual(james.hardware_default_model(config, fallback='wrong'), model)
            self.assertEqual(james.chat_task_default(config), config['hardware_profiles'][hardware]['chat_task'])
        self.assertEqual(james.hardware_default_model(config, agent_id='image_prompter', fallback='wrong'),
                         'inkling-2-mini:26b-a5b-nvfp4')
        config['hardware_profiles']['cpu32']['model'] = 'custom-model'
        config['hardware'] = 'cpu32'
        self.assertEqual(james.hardware_default_model(config, agent_id='light', fallback='wrong'), 'custom-model')

    def test_profile_selection_is_persisted_with_defaults(self):
        from tempfile import TemporaryDirectory
        config = james.load_james_config()
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'james.json'
            with patch.object(james, 'JAMES_CONFIG_PATH', path):
                config['hardware'] = 'mac36'
                james.save_james_config(config)
                loaded = james.load_james_config()
                self.assertEqual(loaded['hardware'], 'mac36')
                self.assertEqual(loaded['hardware_profiles'], config['hardware_profiles'])
                config['hardware_profiles']['cpu32']['model'] = ''
                james.save_james_config(config)
                with self.assertRaisesRegex(ValueError, 'cpu32.model'):
                    james.load_james_config()

    def test_failed_probe_keeps_picker_working(self):
        session = james.CoworkSession(james.PROJECT_ROOT)
        with (patch.object(james, 'clear_screen'), patch.object(james, 'render_page_header'),
              patch.object(james, 'render_section_header'), redirect_stdout(StringIO()),
              patch.object(james, 'installed_ollama_models', return_value=['qwen3.8:latest']),
              patch.object(james, 'ollama_model_tools_support', side_effect=RuntimeError('cannot start thread')),
              patch.object(james, 'pick_cowork_setting', return_value=0)):
            james.select_cowork_model({'width': 65}, session)
        self.assertEqual(session.model, 'qwen3.8:latest')
        self.assertIsNone(session.model_tools_supported)

    def test_thread_failure_falls_back_to_sequential_probe(self):
        response = type('Response', (), {'raise_for_status': lambda self: None,
                                        'json': lambda self: {'capabilities': ['tools']}})()
        with (patch.object(james, 'ThreadPoolExecutor', side_effect=RuntimeError('cannot start thread')),
              patch.object(james.requests, 'post', return_value=response)):
            self.assertEqual(james.ollama_model_tools_support(['model']), {'model': True})

if __name__ == '__main__':
    unittest.main()
