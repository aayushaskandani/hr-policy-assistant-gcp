"""Automated RAG evaluation pipeline (local deterministic metrics + optional LangSmith)."""

from hr_rag.evals.runner import EvaluationRunner

__all__ = ["EvaluationRunner"]
