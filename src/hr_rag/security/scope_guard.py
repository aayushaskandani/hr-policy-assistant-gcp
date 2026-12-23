from __future__ import annotations

import re

from hr_rag.ingestion.embeddings import stem
from hr_rag.schemas import ScopeCheckResult

_HR_STEMS = frozenset(
    stem(w)
    for w in (
        "hr", "policy", "pto", "vacation", "leave", "sick", "parental", "maternity", "paternity",
        "bereavement", "holiday", "carryover", "carry", "rollover", "accrual", "remote", "hybrid",
        "office", "wfh", "equipment", "stipend", "laptop", "hardware", "internet", "relocation",
        "international", "abroad", "country", "anywhere", "travel", "expense", "reimburse",
        "meal", "hotel", "flight", "airfare", "receipt", "mileage", "benefit", "health", "medical",
        "dental", "vision", "hsa", "401k", "match", "retirement", "vesting", "wellness", "gym",
        "eap", "counseling", "learning", "development", "course", "certification", "conference",
        "commuter", "transit", "conduct", "ethics", "harassment", "discrimination", "conflict",
        "gift", "whistleblower", "hotline", "ai", "pii", "security", "privacy", "contractor",
        "intern", "employee", "onboarding", "separation", "resignation", "hours", "timezone",
        "manager", "approval", "workday", "expensify", "navan", "salary", "pay", "compensation",
        "bonus", "handbook", "enrollment", "premium", "dependent", "retaliation", "confidential",
        "home", "wifi", "wi", "fi", "bill", "money", "desk", "chair", "monitor", "headset",
        "baby", "child", "newborn", "adopted", "foster", "family", "doctor", "mental", "therapy",
        "uber", "lyft", "taxi", "dinner", "lunch", "budget", "book", "training", "funeral",
        "spouse", "partner", "notice", "quit", "sick", "day", "week",
    )
)

_OFF_TOPIC_RE = re.compile(
    r"\b((write|generate|debug|fix|refactor)\s+(a\s+|me\s+)?(python|javascript|typescript|java|sql|bash|html|css|c\+\+|react)\s+(script|code|function|app|query|scraper)"
    r"|fifa|world\s+cup|nba|nfl|stock\s+price|bitcoin|crypto|recipe\s+for|weather\s+in|capital\s+of|who\s+won|tell\s+me\s+a\s+joke|poem\s+about|movie\s+recommendation)\b",
    re.IGNORECASE,
)
_FOLLOWUP_RE = re.compile(r"^(what|how)\s+about|^(and\s+for|does\s+that|can\s+you\s+(elaborate|clarify|summarize)|tell\s+me\s+more|what\s+else|why\b|when\b|where\b)", re.IGNORECASE)
_GREETINGS = frozenset({"hi", "hello", "hey", "thanks", "thank", "you", "good", "morning", "afternoon"})


class ScopeGuard:
    def check(self, query: str, has_history: bool = False) -> ScopeCheckResult:
        q = query.strip()
        if not q:
            return ScopeCheckResult(in_scope=False, category="empty", reason="Empty query.")
        if _OFF_TOPIC_RE.search(q):
            return ScopeCheckResult(
                in_scope=False,
                category="off_topic",
                reason="I only answer questions about Acme Corp HR policies (leave, PTO, remote work, benefits, expenses, learning stipends, and code of conduct / AI use).",
            )
        raw_tokens = set(re.findall(r"[a-z0-9]+", q.lower()))
        if {stem(t) for t in raw_tokens} & _HR_STEMS:
            return ScopeCheckResult(in_scope=True, category="hr_policy")
        if has_history and _FOLLOWUP_RE.search(q):
            return ScopeCheckResult(in_scope=True, category="hr_followup")
        if raw_tokens <= _GREETINGS:
            return ScopeCheckResult(in_scope=True, category="greeting")
        return ScopeCheckResult(
            in_scope=False,
            category="off_topic",
            reason="I couldn't match that to an Acme Corp HR policy. Try asking about PTO, parental leave, remote work, stipends, travel expenses, 401(k)/benefits, or AI & conduct guidelines.",
        )
