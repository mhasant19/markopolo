import json
from pathlib import Path

from evaluation.model_performance import ModelPerformances
from src.config.settings import Settings


def _build_performances() -> ModelPerformances:
    models = {
        f"llm_{role}_{name}": value
        for role, model in (
            ("primary", "model-a"),
            ("policy_judge_1", "model-a"),
            ("policy_judge_2", "model-b"),
            ("fallback", "model-c"),
        )
        for name, value in (("base_url", "http://x"), ("model", model), ("api_key", "key"))
    }

    return ModelPerformances(
        Settings(
            database_url="postgresql+psycopg://x",
            payments_base_url="http://x",
            webhook_secret_key="one",
            admin_password="two",
            **models,
        )
    )


def test_each_model_is_scored_by_what_the_case_expects(tmp_path: Path) -> None:
    performances = _build_performances()
    judges = [{"model": "model-a", "verdict": "allowed"}, {"model": "model-b", "verdict": None}]
    reading = {"intent": {"intent": "cancellation", "language": "bangla"}}

    performances.add_message(
        {"outcome": "executed", "language": "english", "action_type": "cancellation"},
        [("model-a + model-b, judge prompt v1", {"judges": judges}), ("model-a, reader", reading)],
    )
    # A human may decide after any verdict, so this says nothing about the judges.
    performances.add_message(
        {"outcome": "needs_human"}, [("model-a + model-b", {"judges": judges})]
    )

    log_file = tmp_path / "app.log"
    log_entries = [
        {"message": "The model answered", "model": "model-a", "latency_ms": 500, "cost_usd": "0.1"},
        {"message": "The model answered", "model": "model-a", "latency_ms": 1500, "cost_usd": None},
        {"message": "The model is unavailable", "model": "model-c", "reason": "status 401"},
        {"message": "The model is unavailable", "model": "model-c", "reason": "TimeoutError"},
        {"message": "The judge's reply cannot be used", "model": "model-b", "reason": "no quote"},
    ]
    log_file.write_text("not json\n" + "\n".join(json.dumps(entry) for entry in log_entries))
    performances.add_log(log_file)

    assert performances.build_table().splitlines()[2:] == [
        "| model-a | Reader, Policy judge 1 | 0 of 1 | 1 of 1 | 0 | 0 | 2 | 1.00 s | USD 0.10000 |",
        "| model-b | Policy judge 2 | none checked | 0 of 1 | 0 | 1 | 0 | - | - |",
        "| model-c | Fallback | none checked | none checked | 1 | 0 | 0 | - | - |",
    ]
