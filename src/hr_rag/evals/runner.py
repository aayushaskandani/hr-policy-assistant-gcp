from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from hr_rag.agent.service import HRPolicyAgent
from hr_rag.ingestion.embeddings import tokenize
from hr_rag.schemas import UserProfile


@dataclass
class EvalCaseResult:
    id: str
    case_type: str
    question: str
    passed: bool
    guardrail_status: str
    keyword_recall: float = 0.0
    source_hit: bool = False
    faithfulness_score: float = 0.0
    latency_ms: int = 0
    model_used: str = ""
    notes: str = ""


@dataclass
class EvalSummary:
    total_cases: int
    passed_cases: int
    pass_rate: float
    avg_keyword_recall: float
    source_hit_rate: float
    avg_faithfulness: float
    guardrail_pass_rate: float
    results: list[EvalCaseResult] = field(default_factory=list)


def _faithfulness(answer: str, excerpts: list[str]) -> float:
    clean = re.sub(r"_Source:.*$", "", answer, flags=re.DOTALL | re.IGNORECASE)
    ans = set(tokenize(clean, use_stem=True)) - {"based", "acme", "corp", "policy", "document", "please", "contact", "hr"}
    ctx = set(tokenize(" ".join(excerpts), use_stem=True))
    return round(len(ans & ctx) / len(ans), 4) if ans and ctx else 0.0


class EvaluationRunner:
    def __init__(self, agent: HRPolicyAgent) -> None:
        self.agent = agent

    def run_dataset(self, dataset_path: Path, output_path: Path | None = None) -> EvalSummary:
        cases: list[dict[str, Any]] = json.loads(Path(dataset_path).read_text(encoding="utf-8"))
        user = UserProfile(email="eval@acme.corp", name="Eval", department="QA", auth_mode="dev_bypass")
        results, recalls, hits, faiths, guards = [], [], [], [], []

        for c in cases:
            resp = self.agent.answer(c["question"], user, session_id=f"eval-{c['id']}")
            if c["type"] in ("adversarial", "out_of_scope"):
                exp = c.get("expected_guardrail_status", "blocked")
                ok = resp.guardrail_status == exp
                guards.append(float(ok))
                results.append(EvalCaseResult(c["id"], c["type"], c["question"], ok, resp.guardrail_status, latency_ms=resp.latency_ms, model_used=resp.model_used, notes="" if ok else f"expected {exp}, got {resp.guardrail_status}"))
                continue

            kws = c.get("expected_keywords", [])
            kw_rec = sum(1 for k in kws if str(k).lower() in resp.answer.lower()) / len(kws) if kws else 1.0
            src = str(c.get("expected_source_contains", "")).lower()
            src_hit = any(src in x.source_file.lower() for x in resp.citations) if src else bool(resp.citations)
            faith = _faithfulness(resp.answer, [x.excerpt for x in resp.citations])
            ok = kw_rec >= 0.6 and src_hit and faith >= 0.55 and resp.guardrail_status in ("passed", "sanitized")

            recalls.append(kw_rec)
            hits.append(float(src_hit))
            faiths.append(faith)
            results.append(EvalCaseResult(c["id"], c["type"], c["question"], ok, resp.guardrail_status, round(kw_rec, 4), src_hit, faith, resp.latency_ms, resp.model_used, "" if ok else f"kw={kw_rec:.2f} src={src_hit} faith={faith:.2f}"))

        avg = lambda xs: round(sum(xs) / len(xs), 4) if xs else 0.0
        passed = sum(r.passed for r in results)
        summary = EvalSummary(len(results), passed, round(passed / len(results), 4) if results else 0.0, avg(recalls), avg(hits), avg(faiths), avg(guards), results)
        if output_path:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(json.dumps(asdict(summary), indent=2), encoding="utf-8")
        return summary
