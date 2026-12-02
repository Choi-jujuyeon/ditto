import unittest
from unittest.mock import patch

import cmo_llm
from cmo_brief import make_draft


class ProposalGrounding(unittest.TestCase):
    def test_feature_scope_in_local_and_model_drafts(self):
        cases = [
            ("보습감은 이 제품의 특징에서 제외해 주세요. 가벼운 선크림", ["lightweight"]),
            ("보습은 빼고 향이 없는 선크림을 제안해요.", ["low_scent"]),
            ("향료를 넣지 않은 선크림", ["low_scent"]),
            ("무향은 아닙니다. 보습을 강조한 크림", ["hydration"]),
            ("가볍지 않은 제형. 무향은 제외해 주세요.", []),
            ("기존 제품은 무향이지만 이번엔 수분 세럼을 원해요.", ["hydration"]),
            ("기존 제품보다 가벼운 선크림", ["lightweight"]),
            ("가벼운 선크림에서 보습은 제외해 주세요.", ["lightweight"]),
            ("가벼운 선크림에서 보습과 무향은 모두 제외해 주세요.", ["lightweight"]),
            ("제외할 특징: 보습과 무향. 가벼운 선크림", ["lightweight"]),
            ("기존 제품은 무향인데 신제품은 수분 세럼으로.", ["hydration"]),
        ]
        for text, expected in cases:
            for model in (None, "fixture"):
                with self.subTest(text=text, model=model), patch.object(cmo_llm, "configured_model", return_value=model), patch.object(
                    cmo_llm, "extract_brief", return_value={"featureTags": ["hydration", "lightweight", "long_wear"]}
                ):
                    self.assertEqual(make_draft(text)["brief"]["featureTags"], expected)

    def test_price_requires_explicit_supported_amount_in_original_idea(self):
        cases = [
            ("가격은 정하지 않았어요.", None),
            ("가격은 2만 원 이하입니다.", None),
            ("기존 제품은 23,000원. 신제품 가격은 미정.", None),
            ("2만 원 또는 3만 원 중에서 고를 예정.", None),
            ("경쟁사 제품보다 2천 원 저렴하게", None),
            ("기존 제품은 2만 원이고 출시가는 3만 원.", {"amount": 30000, "currency": "KRW"}),
            ("소비자가는 32,500원입니다.", {"amount": 32500, "currency": "KRW"}),
            ("한국 직장인 대상 2~3만 원 선크림", {"minAmount": 20000, "maxAmount": 30000, "currency": "KRW"}),
            ("판매가 15.5달러", {"amount": 15.5, "currency": "USD"}),
            ("50ml serum, retail price USD 19.99", {"amount": 19.99, "currency": "USD"}),
            ("가격은 19.99 USD 50ml 제품입니다.", {"amount": 19.99, "currency": "USD"}),
            ("Retail price $15–$20.", {"minAmount": 15, "maxAmount": 20, "currency": "USD"}),
            ("Retail price GBP 12–18.", {"minAmount": 12, "maxAmount": 18, "currency": "GBP"}),
            ("일본 출시가 JPY 2500.", {"amount": 2500, "currency": "JPY"}),
            ("일본 출시가 2,500엔.", {"amount": 2500, "currency": "JPY"}),
            ("한국 출시가 ₩23,000.", {"amount": 23000, "currency": "KRW"}),
            ("Under $20 for a 50ml product.", None),
            ("Retail price $20 or less.", None),
            ("Retail price $15–GBP 20.", None),
            ("Competitor price GBP 12. Our price is TBD.", None),
            ("Shipping cost £2. Retail price £12.", {"amount": 12, "currency": "GBP"}),
            ("50–100ml serum for sensitive skin", None),
        ]
        for text, expected in cases:
            for model in (None, "fixture"):
                with self.subTest(text=text, model=model), patch.object(cmo_llm, "configured_model", return_value=model), patch.object(
                    cmo_llm, "extract_brief", return_value={"price": {"amount": 23000, "currency": "KRW"}}
                ):
                    self.assertEqual(make_draft(text)["brief"]["price"], expected)
