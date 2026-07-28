import json
from unittest.mock import AsyncMock

import bot

SAMPLE_DATA = {
    "candidates": [{"name_en": "Ivan Ivanov", "name_local": "Иван", "role": "TV host", "score": 9}],
    "top5": ["Ivan Ivanov"],
    "top5_reasoning": "best",
    "classification": {"news_style": [], "interview": [], "expert": []},
    "quick_takeaway": "test first",
}


# ---- SearchFlow navigation ----


async def test_process_geo_advances_to_reference(new_state, fake_message):
    fake_message.text = "Poland"
    await bot.process_geo(fake_message, new_state)
    data = await new_state.get_data()
    assert data["geo"] == "Poland"
    assert data["vertical"] == bot.DEFAULT_VERTICAL
    assert await new_state.get_state() == bot.SearchFlow.reference.state


async def test_back_from_reference_returns_to_geo(new_state, fake_message):
    await new_state.set_state(bot.SearchFlow.reference)
    await bot.back_from_reference(fake_message, new_state)
    assert await new_state.get_state() == bot.SearchFlow.geo.state


async def test_back_from_count_returns_to_reference(new_state, fake_message):
    await new_state.set_state(bot.SearchFlow.count)
    await bot.back_from_count(fake_message, new_state)
    assert await new_state.get_state() == bot.SearchFlow.reference.state


async def test_back_from_geo_cancels_to_main_menu(new_state, fake_message):
    await new_state.set_state(bot.SearchFlow.geo)
    await bot.back_from_geo(fake_message, new_state)
    assert await new_state.get_state() is None


# ---- reference skip via inline button ----


async def test_reference_skip_callback_advances_to_count(new_state, make_callback):
    await new_state.set_state(bot.SearchFlow.reference)
    cb = make_callback("skip")
    await bot.process_reference_skip(cb, new_state)
    data = await new_state.get_data()
    assert data["reference"] is None
    assert await new_state.get_state() == bot.SearchFlow.count.state
    cb.message.delete.assert_awaited_once()
    cb.answer.assert_awaited_once()


async def test_process_reference_stores_text(new_state, fake_message):
    await new_state.set_state(bot.SearchFlow.reference)
    fake_message.text = "Famous Person"
    await bot.process_reference(fake_message, new_state)
    data = await new_state.get_data()
    assert data["reference"] == "Famous Person"
    assert await new_state.get_state() == bot.SearchFlow.count.state


# ---- count step ----


async def test_count_button_triggers_run_search(new_state, make_callback, monkeypatch):
    await new_state.set_state(bot.SearchFlow.count)
    await new_state.update_data(geo="Poland", vertical="crypto")
    called = {}

    async def fake_run_search(message, state, count):
        called["count"] = count

    monkeypatch.setattr(bot, "run_search", fake_run_search)
    cb = make_callback("count:5")
    await bot.process_count_button(cb, new_state)
    assert called["count"] == 5
    cb.message.delete.assert_awaited_once()


async def test_count_button_answers_callback_before_running_long_search(new_state, make_callback, monkeypatch):
    # Telegram callback queries expire after ~60s; answering must happen before the
    # potentially multi-minute run_search call, not after (regression: previously
    # callback.answer() ran after run_search and raised "query is too old").
    order = []

    async def fake_run_search(message, state, count):
        order.append("run_search")

    monkeypatch.setattr(bot, "run_search", fake_run_search)
    await new_state.set_state(bot.SearchFlow.count)
    cb = make_callback("count:5")
    cb.answer.side_effect = lambda *a, **kw: order.append("answer")
    await bot.process_count_button(cb, new_state)
    assert order == ["answer", "run_search"]


async def test_count_custom_callback_prompts_for_number(new_state, make_callback):
    await new_state.set_state(bot.SearchFlow.count)
    cb = make_callback("count:custom")
    await bot.process_count_custom(cb, new_state)
    cb.message.delete.assert_awaited_once()
    cb.message.answer.assert_awaited_once()
    data = await new_state.get_data()
    assert "count_prompt_id" in data


async def test_process_count_text_rejects_non_numeric(new_state, fake_message, monkeypatch):
    await new_state.set_state(bot.SearchFlow.count)
    called = {"ran": False}

    async def fake_run_search(message, state, count):
        called["ran"] = True

    monkeypatch.setattr(bot, "run_search", fake_run_search)
    fake_message.text = "abc"
    await bot.process_count_text(fake_message, new_state)
    assert called["ran"] is False
    fake_message.answer.assert_awaited()


async def test_process_count_text_rejects_zero_and_negative(new_state, fake_message, monkeypatch):
    await new_state.set_state(bot.SearchFlow.count)
    called = {"ran": False}

    async def fake_run_search(message, state, count):
        called["ran"] = True

    monkeypatch.setattr(bot, "run_search", fake_run_search)
    for bad in ("0", "-3"):
        fake_message.text = bad
        await bot.process_count_text(fake_message, new_state)
    assert called["ran"] is False


async def test_process_count_text_accepts_valid_number_and_deletes_prompt(new_state, fake_message, monkeypatch):
    await new_state.set_state(bot.SearchFlow.count)
    await new_state.update_data(count_prompt_id=42)
    called = {}

    async def fake_run_search(message, state, count):
        called["count"] = count

    monkeypatch.setattr(bot, "run_search", fake_run_search)
    monkeypatch.setattr(bot.bot, "delete_message", AsyncMock())
    fake_message.text = "7"
    await bot.process_count_text(fake_message, new_state)
    assert called["count"] == 7


# ---- cancel ----


async def test_cmd_cancel_clears_state(new_state, fake_message):
    await new_state.set_state(bot.SearchFlow.geo)
    await new_state.update_data(geo="Poland")
    await bot.cmd_cancel(fake_message, new_state)
    assert await new_state.get_state() is None
    assert await new_state.get_data() == {}


# ---- feedback flow ----


async def test_feedback_requires_prior_search(new_state, fake_message):
    bot.last_context.pop(fake_message.chat.id, None)
    await bot.cmd_feedback(fake_message, new_state)
    assert await new_state.get_state() is None
    fake_message.answer.assert_awaited()


async def test_feedback_starts_when_context_exists(new_state, fake_message):
    bot.last_context[fake_message.chat.id] = {"geo": "Poland", "vertical": "crypto"}
    await bot.cmd_feedback(fake_message, new_state)
    assert await new_state.get_state() == bot.FeedbackFlow.name.state


async def test_process_feedback_name_advances_to_result(new_state, fake_message):
    await new_state.set_state(bot.FeedbackFlow.name)
    fake_message.text = "Ivan Ivanov"
    await bot.process_feedback_name(fake_message, new_state)
    data = await new_state.get_data()
    assert data["name"] == "Ivan Ivanov"
    assert await new_state.get_state() == bot.FeedbackFlow.result.state


async def test_back_from_feedback_result_returns_to_name(new_state, fake_message):
    await new_state.set_state(bot.FeedbackFlow.result)
    await bot.back_from_feedback_result(fake_message, new_state)
    assert await new_state.get_state() == bot.FeedbackFlow.name.state


async def test_process_feedback_result_saves_and_clears(new_state, make_callback, monkeypatch):
    saved = {}

    def fake_add_feedback(chat_id, name, geo, vertical, result):
        saved.update(chat_id=chat_id, name=name, geo=geo, vertical=vertical, result=result)

    monkeypatch.setattr(bot.db, "add_feedback", fake_add_feedback)
    cb = make_callback("fb:зашла")
    bot.last_context[cb.message.chat.id] = {"geo": "Poland", "vertical": "crypto"}
    await new_state.set_state(bot.FeedbackFlow.result)
    await new_state.update_data(name="Ivan Ivanov")

    await bot.process_feedback_result(cb, new_state)

    assert saved == {
        "chat_id": cb.message.chat.id,
        "name": "Ivan Ivanov",
        "geo": "Poland",
        "vertical": "crypto",
        "result": "зашла",
    }
    assert await new_state.get_state() is None


# ---- run_search end-to-end (with faked AI + parsing) ----


async def test_run_search_happy_path(new_state, fake_message, monkeypatch):
    calls = {"n": 0}

    async def fake_run_with_web_search(prompt):
        calls["n"] += 1
        if calls["n"] == 1:
            return "geo analysis text"
        return json.dumps(SAMPLE_DATA)

    monkeypatch.setattr(bot, "run_with_web_search", fake_run_with_web_search)
    await new_state.update_data(geo="Poland", vertical="crypto", reference=None, exclusions=[])

    await bot.run_search(fake_message, new_state, count=5)

    assert calls["n"] == 2
    fake_message.answer_document.assert_awaited_once()
    args, _ = fake_message.answer_document.call_args
    assert args[0].filename == "celebs_Poland_crypto.xlsx"
    assert await new_state.get_state() is None
    assert bot.last_context[fake_message.chat.id] == {"geo": "Poland", "vertical": "crypto"}


async def test_run_search_handles_invalid_json_gracefully(new_state, fake_message, monkeypatch):
    calls = {"n": 0}

    async def fake_run_with_web_search(prompt):
        calls["n"] += 1
        if calls["n"] == 1:
            return "geo analysis text"
        return "not valid json"

    monkeypatch.setattr(bot, "run_with_web_search", fake_run_with_web_search)
    await new_state.update_data(geo="Poland", vertical="crypto", reference=None, exclusions=[])

    await bot.run_search(fake_message, new_state, count=5)

    fake_message.answer_document.assert_not_awaited()
    last_call_text = fake_message.answer.call_args_list[-1].args[0]
    assert "распарсить" in last_call_text


async def test_run_search_handles_geo_step_error_gracefully(new_state, fake_message, monkeypatch):
    async def failing_run_with_web_search(prompt):
        raise RuntimeError("insufficient_quota")

    monkeypatch.setattr(bot, "run_with_web_search", failing_run_with_web_search)
    await new_state.update_data(geo="Poland", vertical="crypto", reference=None, exclusions=[])

    await bot.run_search(fake_message, new_state, count=5)

    fake_message.answer_document.assert_not_awaited()
    last_call_text = fake_message.answer.call_args_list[-1].args[0]
    assert "Ошибка" in last_call_text


async def test_run_search_handles_candidates_step_error_gracefully(new_state, fake_message, monkeypatch):
    calls = {"n": 0}

    async def fake_run_with_web_search(prompt):
        calls["n"] += 1
        if calls["n"] == 1:
            return "geo analysis text"
        raise RuntimeError("insufficient_quota")

    monkeypatch.setattr(bot, "run_with_web_search", fake_run_with_web_search)
    await new_state.update_data(geo="Poland", vertical="crypto", reference=None, exclusions=[])

    await bot.run_search(fake_message, new_state, count=5)

    fake_message.answer_document.assert_not_awaited()
    last_call_text = fake_message.answer.call_args_list[-1].args[0]
    assert "Ошибка" in last_call_text
