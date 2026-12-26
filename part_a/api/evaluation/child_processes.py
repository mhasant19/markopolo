"""Runs the payment mock and the app as separate processes, the way they really run."""

import os
import subprocess
import sys
import time
from pathlib import Path

import httpx
from sqlalchemy import URL

PROJECT_FOLDER = Path(__file__).parent.parent
MODEL_MOCK = PROJECT_FOLDER / "evaluation" / "model_mock.py"
PAYMENT_MOCK = PROJECT_FOLDER.parents[1] / "task" / "data" / "mock_payments.py"

# Not the usual ports, so a running dev stack is never hit by accident.
MOCK_PORT, MODEL_MOCK_PORT, APP_PORT = 19000, 19001, 18000
MOCK_URL, APP_URL = f"http://127.0.0.1:{MOCK_PORT}", f"http://127.0.0.1:{APP_PORT}"

# Throwaway values. They are not the ones of any deployment.
WEBHOOK_KEY, ADMIN_PASSWORD = "evaluation-webhook-key", "evaluation-admin-password"

# Nothing listens there, so a model at this address is unavailable at once.
NOWHERE = "http://127.0.0.1:9"

_MODELS = ("PRIMARY", "POLICY_JUDGE_1", "POLICY_JUDGE_2", "FALLBACK")
UNAVAILABLE_MODELS = {
    f"LLM_{model}_{setting}": value
    for model in _MODELS
    for setting, value in (("BASE_URL", NOWHERE), ("MODEL", model), ("API_KEY", "none"))
}


MOCK_MODELS = {
    f"LLM_{model}_{setting}": value
    for model in _MODELS
    for setting, value in (
        ("BASE_URL", f"http://127.0.0.1:{MODEL_MOCK_PORT}"),
        ("MODEL", model),
        ("API_KEY", "none"),
    )
}


class ChildProcess:
    """A process that is stopped when the `with` block ends, whatever happened in it."""

    def __init__(
        self, command: list[str], ready_url: str, environment: dict[str, str], log_file: Path
    ) -> None:
        self._command = command
        self._ready_url = ready_url
        self._environment = os.environ | environment
        self._log_file = log_file
        self._process: subprocess.Popen | None = None

    def __enter__(self) -> "ChildProcess":
        self.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.kill()

    def start(self) -> None:
        """Start the process and wait until it answers."""

        with self._log_file.open("ab") as log:
            self._process = subprocess.Popen(
                self._command,
                cwd=PROJECT_FOLDER,
                env=self._environment,
                stdout=log,
                stderr=subprocess.STDOUT,
            )

        for _ in range(200):
            if self._process.poll() is not None:
                raise RuntimeError(f"{self._command} stopped. See {self._log_file}")

            try:
                httpx.get(self._ready_url, timeout=1)
                return
            except httpx.HTTPError:
                time.sleep(0.1)

        raise RuntimeError(f"{self._command} did not answer. See {self._log_file}")

    def kill(self) -> None:
        """End the process at once. It gets no chance to finish anything."""

        self._process.kill()
        self._process.wait()


def run_payment_mock(log_folder: Path) -> ChildProcess:
    return ChildProcess(
        [sys.executable, str(PAYMENT_MOCK)],
        f"{MOCK_URL}/refunds",
        {"PORT": str(MOCK_PORT)},
        log_folder / "payments.log",
    )


def run_model_mock(log_folder: Path) -> ChildProcess:
    return ChildProcess(
        [sys.executable, str(MODEL_MOCK)],
        f"http://127.0.0.1:{MODEL_MOCK_PORT}",
        {"PORT": str(MODEL_MOCK_PORT)},
        log_folder / "models.log",
    )


def run_app(database_url: URL, models: dict[str, str], log_folder: Path) -> ChildProcess:
    """Run the app on the test database, with the settings of its models as given."""

    settings = {
        "DATABASE_URL": database_url.render_as_string(hide_password=False),
        "PAYMENTS_BASE_URL": MOCK_URL,
        "WEBHOOK_SECRET_KEY": WEBHOOK_KEY,
        "ADMIN_PASSWORD": ADMIN_PASSWORD,
    }

    return ChildProcess(
        [sys.executable, "-m", "uvicorn", "src.main:app", "--port", str(APP_PORT)],
        f"{APP_URL}/health",
        settings | models,
        log_folder / "app.log",
    )


def read_provider_refunds() -> list[dict]:
    """Ask the payment mock for every refund it has paid."""

    return httpx.get(f"{MOCK_URL}/refunds", timeout=10).json()["refunds"]
