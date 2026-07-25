"""Unit tests for the dynamic persona engine, industry intelligence, and memory."""

from app.services import (
    industry_service,
    memory_service,
    mock_customer,
    persona_engine,
)


def test_industry_profiles_load():
    industries = industry_service.list_industries()
    assert "SaaS" in industries
    profile = industry_service.get_industry_profile("saas")  # case-insensitive
    assert profile and "buyer_language" in profile


def test_compose_persona_injects_industry():
    persona = persona_engine.compose_persona("skeptical", industry="Healthcare")
    assert persona["industry"] == "Healthcare"
    assert persona.get("industry_profile"), "industry intelligence should be attached"
    # Industry objections are merged into the persona's objections.
    assert any("HIPAA" in o for o in persona["common_objections"])


def test_synthesize_persona_from_temperament():
    persona = persona_engine.synthesize_persona("budget", "Retail")
    assert persona["temperament"] == "budget"
    assert persona["industry"] == "Retail"
    assert persona["id"].startswith("dynamic_")


def test_memory_digest_only_when_window_exceeded():
    short = [{"role": "salesperson", "content": "hi"}] * 3
    assert memory_service.build_digest(short, window=6) is None

    long = [
        {"role": "salesperson", "content": "We can offer a discount at 500 dollars"},
        {"role": "customer", "content": "hmm"},
    ] * 6
    digest = memory_service.build_digest(long, window=4)
    assert digest and "CONVERSATION MEMORY" in digest
    assert "500" in digest  # price extraction


def test_mock_customer_is_dynamic_and_non_repetitive():
    persona = persona_engine.compose_persona("skeptical", industry="Banking")
    sales = [
        "Hi, I sell an AI CRM.",
        "It automates follow-up and reporting.",
        "We are SOC 2 compliant.",
        "Pricing is 500 dollars per month.",
        "I can discount 10 percent this quarter.",
        "Can we start a pilot?",
    ]
    msgs: list[dict[str, str]] = []
    replies: list[str] = []
    for s in sales:
        msgs.append({"role": "salesperson", "content": s})
        r = mock_customer.generate_customer_reply(msgs, persona, "hard")
        replies.append(r)
        msgs.append({"role": "customer", "content": r})

    # Every reply is unique (no canned repetition) and non-empty.
    assert all(replies)
    assert len(set(replies)) == len(replies)
    # Uses industry intelligence somewhere in the conversation.
    joined = " ".join(replies).lower()
    assert "banking" in joined or "soc 2" in joined or "audit" in joined or "risk" in joined
