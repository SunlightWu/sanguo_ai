from app.retrieval import expand_query, lexical_terms


def test_lexical_terms_keeps_default_behavior() -> None:
    assert lexical_terms("先主是谁？") == ["先主是", "主是谁"]


def test_friend_question_expands_modern_wording_and_entity_alias() -> None:
    expansion = expand_query("诸葛亮跟谁是好友？")

    assert expansion.chapter_terms == ["诸葛亮"]
    assert "诸葛亮" in expansion.terms
    assert "亮" in expansion.terms
    assert "友善" in expansion.terms
    assert "相善" in expansion.terms
    assert "好合" in expansion.terms
    assert "友善" in expansion.semantic


def test_unrelated_question_is_not_expanded_as_friendship() -> None:
    expansion = expand_query("诸葛亮为什么北伐？")

    assert expansion.chapter_terms == []
    assert "友善" not in expansion.terms
    assert expansion.semantic == "诸葛亮为什么北伐？"


def test_personal_dislike_is_separate_from_battlefield_opposition() -> None:
    expansion = expand_query("诸葛亮和谁关系不好？")

    assert expansion.chapter_terms == ["诸葛亮"]
    assert "不善" in expansion.relation_terms
    assert "有隙" in expansion.relation_terms
    assert "交战" not in expansion.relation_terms


def test_military_opposition_has_its_own_expressions() -> None:
    expansion = expand_query("诸葛亮和谁交战？")

    assert expansion.chapter_terms == ["诸葛亮"]
    assert "交战" in expansion.relation_terms
    assert "不善" not in expansion.relation_terms
