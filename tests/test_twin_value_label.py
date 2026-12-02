"""고민(concerns)을 넣어 Twin 을 만들 때 요약에서 죽지 않는다 (목록 값)."""
from services.twin import value_label


def test_value_label_accepts_list_values():
    assert value_label("skin_concern", ["모공", "유분"]) == "고민: 모공, 유분"
    assert value_label("skin_concern", "모공") == "고민: 모공"
    assert value_label("avoid_ingredient", ["Fragrance", "Alcohol"]) == "향료 피함, 알코올 피함"
