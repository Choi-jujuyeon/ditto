import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cmo_llm
import cmo_main


class CmoModelConfig(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ))
        for name in ("OPENAI_API_KEY", "CMO_LLM_MODEL"):
            os.environ.pop(name, None)
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.env_file = root / ".ditto-cmo" / ".env"
        self.env_file.parent.mkdir()
        self.enterContext(patch.object(cmo_main, "__file__", str(root / "team22" / "app" / "cmo_main.py")))

    def test_key_from_local_file_reaches_request(self):
        self.env_file.write_text("OPENAI_API_KEY=unit-test-only\n", encoding="utf-8-sig")
        cmo_main.create_app(store=object())
        body = {"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]}
        with patch.object(cmo_llm, "urlopen", return_value=io.BytesIO(json.dumps(body).encode())) as transport:
            cmo_llm.extract_brief(cmo_llm.configured_model(), "가벼운 선크림", ["lightweight"])
        request = transport.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer unit-test-only")
        self.assertEqual(json.loads(request.data)["model"], "gpt-4.1-mini")

    def test_empty_key_and_explicit_model_settings(self):
        self.env_file.write_text("OPENAI_API_KEY=\n", encoding="utf-8")
        cmo_main.create_app(store=object())
        self.assertIsNone(cmo_llm.configured_model())

        self.env_file.write_text("OPENAI_API_KEY=file-only\nCMO_LLM_MODEL=file-model\n", encoding="utf-8")
        os.environ.update(OPENAI_API_KEY="process-only", CMO_LLM_MODEL="process-model")
        cmo_main.create_app(store=object())
        self.assertEqual(os.environ["OPENAI_API_KEY"], "process-only")
        self.assertEqual(cmo_llm.configured_model(), "process-model")
        os.environ["CMO_LLM_MODEL"] = ""
        self.assertIsNone(cmo_llm.configured_model())
