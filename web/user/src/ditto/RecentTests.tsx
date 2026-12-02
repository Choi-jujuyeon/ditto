import { Link } from "react-router";
import { ui } from "@shared/i18n";
import { css } from "@shared/ditto/runtime";
import type { components } from "../api-types";
import { productName } from "../sample-copy";
import { briefImage, shortName } from "./data";

type Test = components["schemas"]["TwinTestOut"];
const KIND_WORDS: Record<Test["kind"], string> = { PRODUCT: "제품 하나 보기", COMBINATION: "겹쳐 바르기", ROUTINE: "루틴에 넣기", SET: "세트 보기", PROMOTION: "혜택 보기" };
const SUGGEST_WORDS: Record<Test["result"]["suggestion"], string> = { BUY: "걸리는 점을 찾지 못했어요", BUY_SINGLE_INSTEAD: "세트 대신 단품이 나아요", LOOK_FOR_OTHERS: "다른 제품도 보세요", HOLD: "조금 더 확인이 필요해요" };

export function RecentTests({ tests }: { tests: Test[] }) {
  if (!tests.length) return <div style={css("padding: 14px 18px")}>
    <div>{ui("아직 발라 본 기록이 없어요")}</div>
    <Link to="/try">{ui("발라 보기에서 제품을 골라 보세요")}</Link>
  </div>;
  return tests.map((test, index) => {
    const name = productName(test.product);
    return <div key={test.id} style={{ ...css("padding: 14px 18px; display: flex; align-items: center; gap: 12px"), borderTop: index ? "1.5px solid #E4E6F0" : undefined }}>
      <img src={briefImage(test.product.category)} alt="" style={css("height: 40px; max-width: 76px; flex-shrink: 0")} />
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={css("font-size: 23px; font-weight: 700; line-height: 1.5")}><span translate="no" title={name}>{shortName(name, 18)}</span> · {ui(KIND_WORDS[test.kind])}</div>
        <div style={css("font-size: 20px; line-height: 1.5; color: #4A4F73")}>{ui(SUGGEST_WORDS[test.result.suggestion])}</div>
      </div>
      <Link to={`/test/${encodeURIComponent(test.id)}`} style={css("display: inline-flex; align-items: center; min-height: 44px; font-size: 25px; font-weight: 700; color: #14194D")}>{ui("보기")}</Link>
    </div>;
  });
}
