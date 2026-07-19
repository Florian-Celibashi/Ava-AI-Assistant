from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import sys
from typing import Any

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from backend.context_index import ContextIndex, build_context_index


DEFAULT_CONTEXT_PATH = REPOSITORY_ROOT / "backend" / "context.json"
DEFAULT_CASES_PATH = REPOSITORY_ROOT / "tests" / "retrieval_cases.json"


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    query: str
    expected_text: str
    first_relevant_rank: int | None
    top_score: float

    @property
    def hit_at_1(self) -> bool:
        return self.first_relevant_rank == 1

    @property
    def hit_at_3(self) -> bool:
        return self.first_relevant_rank is not None and self.first_relevant_rank <= 3

    @property
    def reciprocal_rank(self) -> float:
        if self.first_relevant_rank is None:
            return 0.0
        return 1.0 / self.first_relevant_rank


def load_cases(cases_path: Path) -> list[dict[str, Any]]:
    with cases_path.open("r", encoding="utf-8") as handle:
        cases = json.load(handle)

    if not isinstance(cases, list) or not cases:
        raise ValueError("retrieval evaluation cases must be a non-empty list")

    required_keys = {"id", "query", "expected_text"}
    for case in cases:
        if not isinstance(case, dict) or not required_keys.issubset(case):
            raise ValueError(f"invalid retrieval evaluation case: {case!r}")
    return cases


def evaluate_cases(
    index: ContextIndex,
    cases: list[dict[str, Any]],
    *,
    top_k: int = 3,
) -> tuple[list[CaseResult], dict[str, float | int]]:
    if top_k < 3:
        raise ValueError("top_k must be at least 3 to calculate hit@3")

    results: list[CaseResult] = []
    for case in cases:
        hits = index.search(str(case["query"]), top_k=top_k)
        expected_text = str(case["expected_text"]).casefold()
        first_relevant_rank = next(
            (
                rank
                for rank, hit in enumerate(hits, start=1)
                if expected_text in hit.text.casefold()
            ),
            None,
        )
        results.append(
            CaseResult(
                case_id=str(case["id"]),
                query=str(case["query"]),
                expected_text=str(case["expected_text"]),
                first_relevant_rank=first_relevant_rank,
                top_score=hits[0].score if hits else 0.0,
            )
        )

    count = len(results)
    metrics: dict[str, float | int] = {
        "case_count": count,
        "hit_at_1": sum(result.hit_at_1 for result in results) / count,
        "hit_at_3": sum(result.hit_at_3 for result in results) / count,
        "mean_reciprocal_rank": sum(result.reciprocal_rank for result in results) / count,
    }
    return results, metrics


def _format_percent(value: float | int) -> str:
    return f"{float(value) * 100:.1f}%"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run Ava's deterministic, API-free retrieval benchmark.",
    )
    parser.add_argument("--context", type=Path, default=DEFAULT_CONTEXT_PATH)
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES_PATH)
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--require-hit-at-3", type=float, default=1.0)
    parser.add_argument("--require-mrr", type=float, default=0.85)
    args = parser.parse_args()

    index = build_context_index(args.context)
    cases = load_cases(args.cases)
    results, metrics = evaluate_cases(index, cases, top_k=args.top_k)

    if args.as_json:
        print(json.dumps({"metrics": metrics, "cases": [asdict(result) for result in results]}, indent=2))
    else:
        print(
            "Ava retrieval benchmark: "
            f"{metrics['case_count']} cases | "
            f"hit@1 {_format_percent(metrics['hit_at_1'])} | "
            f"hit@3 {_format_percent(metrics['hit_at_3'])} | "
            f"MRR {float(metrics['mean_reciprocal_rank']):.3f}"
        )
        for result in results:
            rank = result.first_relevant_rank if result.first_relevant_rank is not None else "miss"
            print(f"- {result.case_id}: rank={rank} query={result.query!r}")

    quality_bar_met = (
        float(metrics["hit_at_3"]) >= args.require_hit_at_3
        and float(metrics["mean_reciprocal_rank"]) >= args.require_mrr
    )
    return 0 if quality_bar_met else 1


if __name__ == "__main__":
    raise SystemExit(main())
