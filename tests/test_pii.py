from support_agent.pii import Vault, detect, luhn_ok, redact


def test_detects_email_phone_ssn_card():
    kinds = {f.kind for f in detect("mail jane@example.com, call 561-888-0011, ssn 123-45-6789, card 4111 1111 1111 1111")}
    assert kinds == {"email", "phone", "ssn", "card"}


def test_card_requires_luhn():
    assert luhn_ok("4111111111111111") and not luhn_ok("4111111111111112")
    assert not any(f.kind == "card" for f in detect("ref 1234 5678 9012 3456"))


def test_redact_is_irreversible():
    assert redact("jane@example.com said hi") == "[EMAIL REDACTED] said hi"


def test_vault_round_trip_and_stability():
    v = Vault()
    t = v.pseudonymise("email jane@example.com again jane@example.com")
    import re
    toks = re.findall(r"<email:[0-9a-f]{8}>", t)
    assert "jane@example.com" not in t and len(toks) == 2 and len(set(toks)) == 1
    assert v.reveal({"email": toks[0]}) == {"email": "jane@example.com"}
    assert v.conceal({"items": ["mail sam@example.com"]})["items"][0].startswith("mail <email:")
