from prompts import build_prompt_1, build_prompt_2


def test_build_prompt_1_includes_geo_and_vertical():
    prompt = build_prompt_1("Poland", "crypto")
    assert "Poland" in prompt
    assert "crypto" in prompt


def test_build_prompt_2_includes_count():
    prompt = build_prompt_2("Poland", "crypto", "geo context", None, [], 7)
    assert "Подобрать 7 кандидатов" in prompt


def test_build_prompt_2_without_reference_or_exclusions_omits_blocks():
    prompt = build_prompt_2("Poland", "crypto", "geo context", None, [], 5)
    assert "Референс" not in prompt
    assert "Уже использованы ранее" not in prompt


def test_build_prompt_2_with_reference_includes_it():
    prompt = build_prompt_2("Poland", "crypto", "geo context", "John Doe", [], 5)
    assert "Референс" in prompt
    assert "John Doe" in prompt


def test_build_prompt_2_with_exclusions_lists_names():
    prompt = build_prompt_2("Poland", "crypto", "geo context", None, ["Alice", "Bob"], 5)
    assert "Уже использованы ранее" in prompt
    assert "Alice" in prompt
    assert "Bob" in prompt


def test_build_prompt_2_embeds_geo_context():
    prompt = build_prompt_2("Poland", "crypto", "UNIQUE_CONTEXT_MARKER", None, [], 5)
    assert "UNIQUE_CONTEXT_MARKER" in prompt
