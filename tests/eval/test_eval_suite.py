import datetime
import json
from pathlib import Path
import sys
import time
from typing import Any, Dict, List
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tests.eval.utils import EvaluationRunner, load_scenarios

SPEC_PATH = Path(__file__).parent / "scenarios.yaml"
REPORT_PATH = Path(__file__).parent / "latest_eval_report.json"


@pytest.fixture(scope="session")
def eval_runner() -> EvaluationRunner:
    """Provides a configured EvaluationRunner instance and syncs the Langfuse dataset."""
    runner = EvaluationRunner()
    with open(SPEC_PATH, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    meta = data.get("metadata", {})
    runner.sync_langfuse_dataset(
        dataset_name=meta.get("dataset_name", "eval_dataset"),
        description=meta.get("suite_name", "Evaluation"),
        scenarios=data.get("scenarios", []),
    )
    return runner


@pytest.fixture(scope="session")
def run_name() -> str:
    """Generates a unique run name for the evaluation session."""
    return f"eval_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"


@pytest.fixture(scope="session")
def eval_report_collector(run_name: str) -> Any:
    """Collects per-scenario and per-turn evaluation and Langfuse token telemetry and writes a JSON report."""
    records: List[Dict[str, Any]] = []
    yield records
    if records:
        updated_scenarios = {r["scenario_id"] for r in records}
        merged_records: List[Dict[str, Any]] = []
        if REPORT_PATH.exists() and len(updated_scenarios) < 6:
            try:
                prev_data = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
                for prev_turn in prev_data.get("turns", []):
                    if prev_turn.get("scenario_id") not in updated_scenarios:
                        merged_records.append(prev_turn)
            except Exception:
                pass
        merged_records.extend(records)

        scenario_order = ["onboarding", "sql_analytics", "ml_analysis", "db_mutations", "robustness", "data_ingestion"]
        merged_records.sort(
            key=lambda x: (
                scenario_order.index(x["scenario_id"]) if x["scenario_id"] in scenario_order else 99,
                x["turn_id"],
            )
        )

        total_turns = len(merged_records)
        passed_turns = sum(1 for r in merged_records if r["passed"])
        total_input_tokens = sum(r["telemetry"]["input_tokens"] for r in merged_records)
        total_output_tokens = sum(r["telemetry"]["output_tokens"] for r in merged_records)
        total_tokens = sum(r["telemetry"]["total_tokens"] for r in merged_records)
        total_llm_calls = sum(r["telemetry"]["llm_calls"] for r in merged_records)
        total_cost_usd = round(sum(r["telemetry"]["cost_usd"] for r in merged_records), 6)
        total_duration_s = round(sum(r["duration_s"] for r in merged_records), 2)

        report_data = {
            "run_name": run_name,
            "timestamp": datetime.datetime.now().isoformat(),
            "model": "gemini-flash-lite-latest",
            "pricing_per_1m_tokens_usd": {"input": 0.10, "output": 0.40},
            "summary": {
                "total_turns": total_turns,
                "passed_turns": passed_turns,
                "pass_rate": round(passed_turns / total_turns, 4) if total_turns else 0.0,
                "total_duration_s": total_duration_s,
                "avg_duration_s": round(total_duration_s / total_turns, 2) if total_turns else 0.0,
                "total_input_tokens": total_input_tokens,
                "total_output_tokens": total_output_tokens,
                "total_tokens": total_tokens,
                "total_llm_calls": total_llm_calls,
                "total_cost_usd": total_cost_usd,
            },
            "turns": merged_records,
        }
        REPORT_PATH.write_text(json.dumps(report_data, indent=2, ensure_ascii=False), encoding="utf-8")


@pytest.mark.parametrize("scenario", load_scenarios(SPEC_PATH), ids=lambda s: s["id"])
def test_evaluation_scenario(
    scenario: Dict[str, Any],
    eval_runner: EvaluationRunner,
    run_name: str,
    eval_report_collector: List[Dict[str, Any]],
) -> None:
    """Executes all turns of a thematic evaluation scenario in a persistent user session."""
    title = scenario.get("title", scenario.get("id", "session"))
    session_id = eval_runner.create_session(title)

    for turn in scenario.get("turns", []):
        turn_id = turn["turn_id"]
        action = turn.get("action", "query")
        if action == "upload":
            actual = eval_runner.execute_upload(session_id, turn["file_path"], user_query=turn.get("user_query"))
        else:
            actual = eval_runner.execute_turn(session_id, turn["user_query"])
        eval_res = eval_runner.evaluate_turn(turn, actual)

        # Allow brief flush propagation before querying Langfuse observations
        if actual.get("trace_id"):
            time.sleep(0.6)
        telemetry = eval_runner.fetch_trace_telemetry(actual.get("trace_id"))

        eval_runner.record_langfuse_telemetry(
            trace_id=actual["trace_id"],
            eval_scores=eval_res,
            scenario_id=scenario["id"],
            turn_id=turn_id,
            run_name=run_name,
            session_id=session_id,
            token_telemetry=telemetry,
        )

        eval_report_collector.append(
            {
                "scenario_id": scenario["id"],
                "turn_id": turn_id,
                "action": action,
                "user_query": turn.get("user_query") or f"Upload: {turn.get('file_path')}",
                "expected_route": turn.get("expected_route", "tools" if action != "upload" else "upload"),
                "tools_called": actual.get("tools_called", []),
                "duration_s": actual.get("duration_s", 0.0),
                "trace_id": actual.get("trace_id"),
                "routing_score": eval_res["routing_score"],
                "tool_score": eval_res["tool_score"],
                "metadata_score": eval_res["metadata_score"],
                "assertions_score": eval_res["assertions_score"],
                "passed": eval_res["passed"],
                "assertion_failures": eval_res["assertion_failures"],
                "telemetry": telemetry,
            }
        )

        assert eval_res["passed"], (
            f"Scenario '{scenario['id']}' Turn {turn_id} failed: "
            f"routing={eval_res['routing_score']}, "
            f"tools={eval_res['tool_score']} (called={actual['tools_called']}), "
            f"metadata={eval_res['metadata_score']} (keys={list(actual['metadata'].keys())}), "
            f"failures={eval_res['assertion_failures']}"
        )


if __name__ == "__main__":
    args = ["-v", str(Path(__file__))] + sys.argv[1:]
    sys.exit(pytest.main(args))
