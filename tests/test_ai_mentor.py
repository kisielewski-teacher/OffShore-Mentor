"""Testy opcjonalnego Mentora AI (bez sieci: klient jest atrapą)."""
from types import SimpleNamespace

import pytest

from planner import ai_mentor
from planner.ai_mentor import SimulationSummary, ask_ai_mentor


def _summary(**kw):
    base = dict(n_faults=30, planned=19, unplanned=11, cost_pln=1_922_000.0, lost_mwh=12_928.0,
                hs_thr=1.5, wind_thr=15.0, n_vessels=3, weather="Losowa (syntetyczna)",
                reasons={"BUSY": 7, "NO_WINDOW": 4})
    base.update(kw)
    return SimulationSummary(**base)


class FakeClient:
    def __init__(self, response=None, error=None):
        self.calls = []
        self._response, self._error = response, error
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self._error:
            raise self._error
        return self._response


def _resp(text="Odpowiedź", stop="end_turn", blocks=None):
    content = blocks if blocks is not None else [SimpleNamespace(type="text", text=text)]
    return SimpleNamespace(content=content, stop_reason=stop)


def test_summary_text_contains_all_key_numbers():
    t = _summary().to_text()
    for part in ("19", "11", "1,922,000", "12,928", "1.5", "15", "BUSY: 7", "Losowa"):
        assert part in t


def test_summary_without_reasons():
    assert "brak" in _summary(reasons={}).to_text()


def test_happy_path_returns_model_text_and_sends_expected_request():
    c = FakeClient(_resp("Dlaczego statki były zajęte?"))
    out = ask_ai_mentor(_summary(), "Dlaczego tyle usterek się nie udało?", client=c)
    assert out == "Dlaczego statki były zajęte?"
    call = c.calls[0]
    assert call["model"] == "claude-opus-5-5" and call["max_tokens"] > 0
    assert call["system"] and "po polsku" in call["system"]
    user = call["messages"][0]["content"]
    assert "Pytanie ucznia: Dlaczego tyle usterek się nie udało?" in user and "1,922,000" in user


def test_empty_question_does_not_call_api():
    c = FakeClient(_resp())
    for q in ("", "   ", None):
        assert "Wpisz pytanie" in ask_ai_mentor(_summary(), q, client=c)
    assert c.calls == []


def test_long_question_is_truncated():
    c = FakeClient(_resp())
    ask_ai_mentor(_summary(), "x" * 5000, client=c)
    user = c.calls[0]["messages"][0]["content"]
    assert user.count("x") == ai_mentor.MAX_QUESTION_CHARS


def test_refusal_is_reported_politely():
    out = ask_ai_mentor(_summary(), "pytanie", client=FakeClient(_resp(stop="refusal", blocks=[])))
    assert "nie może odpowiedzieć" in out


def test_no_text_blocks():
    c = FakeClient(_resp(blocks=[SimpleNamespace(type="thinking", thinking="")]))
    assert "nie zwrócił odpowiedzi" in ask_ai_mentor(_summary(), "pytanie", client=c)


def test_truncated_answer_is_marked():
    out = ask_ai_mentor(_summary(), "pytanie", client=FakeClient(_resp("Początek", stop="max_tokens")))
    assert out.startswith("Początek") and out.endswith("…")


def _named_error(name, msg="boom"):
    return type(name, (Exception,), {})(msg)


@pytest.mark.parametrize(
    "name,fragment",
    [
        ("AuthenticationError", "poświadczeń"),
        ("PermissionDeniedError", "poświadczeń"),
        ("RateLimitError", "przeciążony"),
        ("APIConnectionError", "Brak połączenia"),
        ("APITimeoutError", "Brak połączenia"),
        ("InternalServerError", "InternalServerError"),
    ],
)
def test_api_errors_become_friendly_messages_not_exceptions(name, fragment):
    out = ask_ai_mentor(_summary(), "pytanie", client=FakeClient(error=_named_error(name)))
    assert fragment in out


def test_unexpected_exception_never_escapes():
    out = ask_ai_mentor(_summary(), "pytanie", client=FakeClient(error=RuntimeError("x")))
    assert "RuntimeError" in out


def test_no_sdk_installed(monkeypatch):
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *a, **k):
        if name == "anthropic":
            raise ImportError
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    assert not ai_mentor.ai_available()
    assert "requirements-ai" in ask_ai_mentor(_summary(), "pytanie")


def test_no_credentials_with_real_sdk_is_handled(monkeypatch):
    pytest.importorskip("anthropic")
    for var in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(var, raising=False)
    # adres nieosiągalny: nawet gdy na komputerze jest profil logowania, nie wyjdzie żadne prawdziwe żądanie
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    out = ask_ai_mentor(_summary(), "pytanie")
    assert isinstance(out, str) and out


def test_prompt_treats_question_as_data():
    p = ai_mentor.SYSTEM_PROMPT.lower()
    assert "daną" in p and "nie zmieniaj roli" in p
