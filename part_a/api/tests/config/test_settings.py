"""Checks that the app refuses to start on incomplete settings."""

import pytest
from pydantic import ValidationError

from src.config.settings import Settings

COMPLETE_ENVIRONMENT = {
    "DATABASE_URL": "postgresql+psycopg://user:password@localhost/database",
    "PAYMENTS_BASE_URL": "http://localhost:9000",
    "LLM_PRIMARY_BASE_URL": "http://primary.test/v1",
    "LLM_PRIMARY_MODEL": "test/primary",
    "LLM_POLICY_JUDGE_1_BASE_URL": "http://judge-1.test/v1",
    "LLM_POLICY_JUDGE_1_MODEL": "test/judge-1",
    "LLM_POLICY_JUDGE_2_BASE_URL": "http://judge-2.test/v1",
    "LLM_POLICY_JUDGE_2_MODEL": "test/judge-2",
    "LLM_FALLBACK_BASE_URL": "http://fallback.test/v1",
    "LLM_FALLBACK_MODEL": "test/fallback",
    "WEBHOOK_SECRET_KEY": "the-webhook-key",
    "ADMIN_PASSWORD": "the-admin-password",
    "LLM_PRIMARY_API_KEY": "the-primary-llm-key",
    "LLM_POLICY_JUDGE_1_API_KEY": "the-judge-1-llm-key",
    "LLM_POLICY_JUDGE_2_API_KEY": "the-judge-2-llm-key",
    "LLM_FALLBACK_API_KEY": "the-fallback-llm-key",
}


@pytest.fixture(autouse=True)
def complete_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in COMPLETE_ENVIRONMENT.items():
        monkeypatch.setenv(name, value)


def test_complete_settings_are_accepted() -> None:
    assert Settings(_env_file=None).payments_base_url == "http://localhost:9000"


@pytest.mark.parametrize("name", COMPLETE_ENVIRONMENT)
def test_an_empty_value_is_refused(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    monkeypatch.setenv(name, "")

    with pytest.raises(ValidationError, match=name.lower()):
        Settings(_env_file=None)


def test_one_secret_cannot_serve_both_purposes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADMIN_PASSWORD", COMPLETE_ENVIRONMENT["WEBHOOK_SECRET_KEY"])

    with pytest.raises(ValidationError, match="must be different") as raised:
        Settings(_env_file=None)

    # The error is printed at start-up, so it must not show any secret.
    assert "the-webhook-key" not in str(raised.value)
    assert "the-primary-llm-key" not in str(raised.value)
    assert "the-fallback-llm-key" not in str(raised.value)


def test_brand_passwords_are_read_as_json(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BRAND_ADMIN_PASSWORDS", '{"aurora": "the-aurora-password"}')

    passwords = Settings(_env_file=None).brand_admin_passwords

    assert passwords["aurora"].get_secret_value() == "the-aurora-password"


@pytest.mark.parametrize("same_as", ["ADMIN_PASSWORD", "WEBHOOK_SECRET_KEY"])
def test_brand_password_cannot_open_anything_else(
    monkeypatch: pytest.MonkeyPatch, same_as: str
) -> None:
    passwords = f'{{"aurora": "{COMPLETE_ENVIRONMENT[same_as]}"}}'
    monkeypatch.setenv("BRAND_ADMIN_PASSWORDS", passwords)

    with pytest.raises(ValidationError, match="must be different"):
        Settings(_env_file=None)


@pytest.mark.parametrize(
    ("name", "same_as"),
    [
        ("LLM_POLICY_JUDGE_2_MODEL", "LLM_POLICY_JUDGE_1_MODEL"),
        ("LLM_FALLBACK_MODEL", "LLM_POLICY_JUDGE_1_MODEL"),
        ("LLM_FALLBACK_MODEL", "LLM_POLICY_JUDGE_2_MODEL"),
    ],
)
def test_policy_judges_and_fallback_must_be_three_different_models(
    monkeypatch: pytest.MonkeyPatch, name: str, same_as: str
) -> None:
    monkeypatch.setenv(name, COMPLETE_ENVIRONMENT[same_as])

    with pytest.raises(ValidationError, match="three different models"):
        Settings(_env_file=None)


def test_primary_model_may_also_be_a_policy_judge(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reading a message and judging a policy are different jobs, so one model may do both."""

    monkeypatch.setenv("LLM_PRIMARY_MODEL", COMPLETE_ENVIRONMENT["LLM_POLICY_JUDGE_1_MODEL"])

    assert Settings(_env_file=None).llm_primary_model == "test/judge-1"
