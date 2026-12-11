"""Consent rules: matching contacts, keyword replies, and the two modes - the same for any business."""

from agentforge_core.consent import contact_hint, decide, detect_reply, normalise_contact


def test_the_same_person_matches_across_formats():
    assert normalise_contact("+91 98765 43210") == normalise_contact("098765-43210") == "9876543210"
    assert normalise_contact("Asha.Rao@Example.COM") == "asha.rao@example.com"
    assert normalise_contact("n/a") is None and normalise_contact("") is None
    assert contact_hint("9876543210") == "••••3210" and contact_hint("asha@x.com") == "a***@x.com"


def test_only_short_keyword_replies_count():
    assert detect_reply("STOP") == "opted_out" and detect_reply("Unsubscribe me") == "opted_out"
    assert detect_reply("START") == "consented"
    assert detect_reply("please stop calling me about the late delivery!!") is None  # a complaint for a person
    assert detect_reply("Thanks, see you Tuesday") is None


def test_service_messages_need_no_opt_out_marketing_needs_consent():
    store_entries = [{"channel": "sms", "purpose": "any", "status": "opted_out", "source": "replied STOP",
                      "updated_at": "2026-11-01"}]
    assert decide(store_entries, "sms", "service", "opt_out_only")[0] is False      # retail: opted out of SMS
    assert decide(store_entries, "email", "service", "opt_out_only")[0] is True     # email still fine
    clinic = [{"channel": "any", "purpose": "marketing", "status": "consented", "source": "form", "updated_at": "2026-01-02"}]
    assert decide(clinic, "whatsapp", "marketing", "require_consent") == (True, "consented")
    assert decide([], "whatsapp", "marketing", "require_consent")[0] is False
    newer = clinic + [{"channel": "whatsapp", "purpose": "any", "status": "opted_out", "source": "replied STOP",
                       "updated_at": "2026-11-05"}]
    assert decide(newer, "whatsapp", "marketing", "require_consent")[0] is False   # the latest entry wins
