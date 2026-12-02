import assert from "node:assert/strict";
import test from "node:test";
import { categoryFromQuestion } from "../src/pages/pick-category.ts";

test("질문의 제품 종류와 흔히 쓰는 별칭을 찾는다", () => {
  const examples = [
    ["아침에 쓸 30달러 이하 선크림 추천해 줘", "SUNSCREEN"],
    ["가벼운 수분크림 추천해 줘", "MOISTURIZER"],
    ["아이 크림을 찾고 있어", "EYE_CARE"],
    ["스킨 바꾸려는데 추천해 줘", "TONER"],
    ["앰플 추천해 줘", "SERUM"],
    ["세안제를 추천해 줘", "CLEANSER"],
    ["겨울에 쓸 마스크팩", "MASK"],
    ["트리트먼트 추천", "TREATMENT"],
    ["선물할 세트 추천", "SET"],
    ["a light EYE CREAM", "EYE_CARE"],
  ];
  for (const [question, category] of examples) {
    assert.equal(categoryFromQuestion(question), category, question);
  }
});

test("같이 쓰거나 제외할 제품을 추천 대상으로 세지 않는다", () => {
  assert.equal(categoryFromQuestion("아침 보습제 위에 쓸 선크림"), "SUNSCREEN");
  assert.equal(categoryFromQuestion("토너 말고 세럼으로 추천해 줘"), "SERUM");
});

test("종류가 모호하거나 둘 이상이면 선택을 기다린다", () => {
  for (const question of ["", "산뜻한 거 추천해 줘", "세럼이나 토너", "스킨케어 추천"]) {
    assert.equal(categoryFromQuestion(question), undefined, question);
  }
});
