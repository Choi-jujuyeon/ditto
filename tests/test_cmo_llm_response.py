import io
import json
import os
import unittest
from unittest.mock import patch

import cmo_llm


class SurveyResponseTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"OPENAI_API_KEY": "test-only"}))
        self.answer = {"rating": 4, "strengthTag": "hydration", "concernTag": None,
                       "changeType": "none", "reason": "보습을 선호합니다.", "requestedChange": ""}

    def survey(self):
        return cmo_llm.survey_agent("test-model", brief={}, profile={}, questions=[])

    def test_survey_requests_one_nullable_tag_and_all_fields(self):
        envelope = {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(self.answer)}}]}
        with patch.object(cmo_llm, "urlopen", return_value=io.BytesIO(json.dumps(envelope).encode())) as transport:
            self.assertEqual(self.survey(), self.answer)
        request = json.loads(transport.call_args.args[0].data)["response_format"]
        self.assertEqual(request["type"], "json_schema")
        self.assertTrue(request["json_schema"]["strict"])
        schema = request["json_schema"]["schema"]
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(self.answer), set(schema["required"]))
        for tag in ("strengthTag", "concernTag"):
            self.assertEqual(set(schema["properties"][tag]["type"]), {"string", "null"})

    def test_unusable_answers_remain_distinct_from_connection_errors(self):
        for change in ({"strengthTag": ["hydration"]}, {"concernTag": []}, {"rating": 6},
                       {"rating": True}, {"requestedChange": None}):
            with self.subTest(change=change), patch.object(cmo_llm, "_object", return_value={**self.answer, **change}):
                with self.assertRaises(cmo_llm.InvalidProviderResponse):
                    self.survey()
        for finish, message in (("length", {"content": "{}"}), ("stop", {"refusal": "declined"}),
                                ("stop", {"content": "[1]"})):
            raw = json.dumps({"choices": [{"finish_reason": finish, "message": message}]}).encode()
            with self.subTest(finish=finish, message=message), patch.object(cmo_llm, "urlopen", return_value=io.BytesIO(raw)):
                with self.assertRaises(cmo_llm.InvalidProviderResponse):
                    self.survey()
        with patch.object(cmo_llm, "urlopen", side_effect=TimeoutError):
            with self.assertRaises(cmo_llm.ProviderError) as failure:
                self.survey()
        self.assertNotIsInstance(failure.exception, cmo_llm.InvalidProviderResponse)
