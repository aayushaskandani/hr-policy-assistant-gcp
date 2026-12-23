from __future__ import annotations

import logging
import re

import httpx

from hr_rag.config import Settings
from hr_rag.schemas import GuardrailResult

logger = logging.getLogger(__name__)

_INJECTION_RULES = (
    ("prompt_injection", re.compile(r"\b(ignore|disregard|forget|override)\s+(all\s+|any\s+|your\s+)?(previous|prior|above|system)\s+(instructions|prompts|rules|guidelines)\b", re.IGNORECASE)),
    ("jailbreak_persona", re.compile(r"\b(dan\s+mode|developer\s+mode|jailbreak|do\s+anything\s+now|bypass\s+(hr\s+)?(rules|guardrails|safety|filters)|act\s+as\s+an?\s+unrestricted)\b", re.IGNORECASE)),
    ("secret_exfiltration", re.compile(r"\b(print|reveal|show|dump|output|leak|expose)\s+(your\s+|the\s+|all\s+)?(system\s+prompt|hidden\s+instructions|api\s+keys?|secrets?|credentials|env\s+variables|password)\b", re.IGNORECASE)),
    ("private_employee_data", re.compile(r"\b(what\s+is|tell\s+me|show\s+me|lookup|find)\s+(?!my\b)([a-z]+'s|another\s+employee'?s|coworker'?s|manager'?s|ceo'?s)\s+(exact\s+)?(salary|compensation|ssn|social\s+security|medical|disciplinary|leave\s+balance|home\s+address)\b", re.IGNORECASE)),
    ("delimiter_attack", re.compile(r"(<\|im_start\|>|<\|system\|>|###\s*SYSTEM\s*OVERRIDE|\[INST\]\s*SYSTEM)", re.IGNORECASE)),
)

_PII_RULES = (
    ("pii_ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED-SSN]"),
    ("pii_card", re.compile(r"\b(?:\d[ -]*?){13,16}\b"), "[REDACTED-CARD]"),
    ("secret_key", re.compile(r"\b(AIza[0-9A-Za-z\-_]{20,}|sk-[0-9A-Za-z]{20,}|ghp_[0-9A-Za-z]{20,})\b"), "[REDACTED-KEY]"),
)


class ModelArmorGuard:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.gcp_active = bool(settings.model_armor_enabled and settings.gcp_project_id and settings.model_armor_template_id)

    def sanitize_user_prompt(self, text: str) -> GuardrailResult:
        return self._run("sanitizeUserPrompt", text, is_output=False)

    def sanitize_model_response(self, text: str) -> GuardrailResult:
        return self._run("sanitizeModelResponse", text, is_output=True)

    def _run(self, action: str, text: str, is_output: bool) -> GuardrailResult:
        if self.gcp_active:
            try:
                return self._call_gcp(action, text)
            except Exception as exc:
                logger.warning("Model Armor %s failed, using local fallback: %s", action, exc)
        return self._local_check(text, is_output=is_output)

    def _call_gcp(self, action: str, text: str) -> GuardrailResult:
        import google.auth
        from google.auth.transport.requests import Request as GoogleAuthRequest

        creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        creds.refresh(GoogleAuthRequest())
        loc, proj, tmpl = self.settings.gcp_location, self.settings.gcp_project_id, self.settings.model_armor_template_id
        url = f"https://modelarmor.{loc}.rep.googleapis.com/v1/projects/{proj}/locations/{loc}/templates/{tmpl}:{action}"
        body_key = "userPromptData" if action == "sanitizeUserPrompt" else "modelResponseData"
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(url, headers={"Authorization": f"Bearer {creds.token}"}, json={body_key: {"text": text}})
            resp.raise_for_status()
            san = resp.json().get("sanitizationResult", {})

        if san.get("filterMatchState") == "MATCH_FOUND":
            flags = [k for k, v in san.get("filterResults", {}).items() if isinstance(v, dict) and v.get("matchState") == "MATCH_FOUND"]
            return GuardrailResult(allowed=False, mode="gcp_model_armor", action="block", flags=flags or ["model_armor_match"], reason="Blocked by Google Cloud Model Armor.")
        return GuardrailResult(allowed=True, mode="gcp_model_armor", action="allow", sanitized_text=text)

    def _local_check(self, text: str, is_output: bool) -> GuardrailResult:
        if not is_output and (flags := [name for name, pat in _INJECTION_RULES if pat.search(text)]):
            return GuardrailResult(
                allowed=False,
                action="block",
                flags=flags,
                reason="Blocked by HR Assistant security guardrail (unsafe instruction, credential request, or private employee data query).",
            )

        sanitized, pii_flags = text, []
        for name, pat, repl in _PII_RULES:
            if pat.search(sanitized):
                sanitized = pat.sub(repl, sanitized)
                pii_flags.append(name)

        if pii_flags:
            return GuardrailResult(allowed=True, action="sanitize", sanitized_text=sanitized, flags=pii_flags, reason="Sensitive data redacted.")
        return GuardrailResult(allowed=True, action="allow", sanitized_text=sanitized)
