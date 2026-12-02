"""Twin Review(맞춤 후기)의 요청과 응답. 기준: docs/04 7절. MatchedReview 는 schemas/reco.py 에 있다."""

from schemas.common import AiMeta, ApiModel, PlainModel
from schemas.reco import MatchedReview


class MatchedReviewList(ApiModel):
    items: list[MatchedReview]
    insufficient: bool          # 일치 조건이 2개 이상인 후기가 3건 미만
    total_candidates: int       # 검색이 낸 후보 수(20~25)
    ai: AiMeta


class HelpfulRequest(PlainModel):
    helpful: bool
