import pytest
from pydantic import ValidationError

from agents_common.settings import BaseAgentSettings


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("OPENAI_APIKEY", "OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_TEMPERATURE"):
        monkeypatch.delenv(var, raising=False)


def _settings() -> BaseAgentSettings:
    return BaseAgentSettings(_env_file=None)  # type: ignore[call-arg]


def test_defaults_with_openai_apikey(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_APIKEY", "sk-test")
    s = _settings()
    assert s.openai_api_key.get_secret_value() == "sk-test"
    assert s.openai_model == "gpt-6-luna"
    assert s.openai_timeout_seconds == 20
    assert s.openai_max_retries == 2
    assert s.openai_temperature == 0.2
    assert s.openai_max_output_tokens == 1200
    assert s.log_level == "INFO"


def test_accepts_openai_api_key_alias(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-alias")
    monkeypatch.setenv("OPENAI_MODEL", "outro-modelo")
    s = _settings()
    assert s.openai_api_key.get_secret_value() == "sk-alias"
    assert s.openai_model == "outro-modelo"


def test_missing_key_is_error() -> None:
    with pytest.raises(ValidationError):
        _settings()


def test_blank_key_is_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_APIKEY", "   ")
    with pytest.raises(ValidationError):
        _settings()


def test_blank_temperature_disables_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_APIKEY", "sk-test")
    monkeypatch.setenv("OPENAI_TEMPERATURE", "")
    assert _settings().openai_temperature is None


def test_key_not_exposed_in_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_APIKEY", "sk-secret-value")
    assert "sk-secret-value" not in repr(_settings())
