from __future__ import annotations

import csv
import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REGISTRY = ROOT / "ai_rumor_evidence_system" / "authority_subject_registry.csv"


@dataclass(frozen=True)
class AuthoritySubject:
    subject_name: str
    subject_type: str
    aliases: list[str]
    official_weibo: list[str]
    official_website: str
    primary_authorities: list[str]
    trust_level: str
    query_keywords: list[str]
    notes: str

    def to_public(self, matched_term: str) -> dict[str, Any]:
        data = asdict(self)
        data["matched_term"] = matched_term
        return data


def split_cell(value: str) -> list[str]:
    return [item.strip() for item in (value or "").replace("；", "|").replace("、", "|").split("|") if item.strip()]


def load_registry(path: Path = DEFAULT_REGISTRY) -> list[AuthoritySubject]:
    if not path.exists():
        return []
    rows: list[AuthoritySubject] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            rows.append(
                AuthoritySubject(
                    subject_name=row.get("subject_name", "").strip(),
                    subject_type=row.get("subject_type", "").strip(),
                    aliases=split_cell(row.get("aliases", "")),
                    official_weibo=split_cell(row.get("official_weibo", "")),
                    official_website=row.get("official_website", "").strip(),
                    primary_authorities=split_cell(row.get("primary_authorities", "")),
                    trust_level=row.get("trust_level", "").strip(),
                    query_keywords=split_cell(row.get("query_keywords", "")),
                    notes=row.get("notes", "").strip(),
                )
            )
    return rows


def match_subject_registry(text: str, facts: dict[str, Any] | None = None, limit: int = 5) -> list[dict[str, Any]]:
    facts = facts or {}
    haystack_parts = [text or ""]
    haystack_parts.extend(facts.get("subjects") or [])
    haystack_parts.extend(facts.get("locations") or [])
    haystack_parts.extend(facts.get("claim_sentences") or [])
    haystack = " ".join(str(item) for item in haystack_parts)
    matches: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in load_registry():
        terms = [item.subject_name, *item.aliases]
        matched_term = next((term for term in terms if term and term in haystack), "")
        if not matched_term or item.subject_name in seen:
            continue
        seen.add(item.subject_name)
        matches.append(item.to_public(matched_term))
        if len(matches) >= limit:
            break
    return matches


def registry_queries(matches: list[dict[str, Any]], max_queries: int = 8) -> list[str]:
    queries: list[str] = []
    for item in matches:
        subject = item.get("subject_name", "")
        for account in item.get("official_weibo") or []:
            account_query = account if account == subject else f"{account} {subject}"
            queries.append(f"{account_query} 辟谣")
            queries.append(f"{account_query} 通报")
        for authority in item.get("primary_authorities") or []:
            authority_query = authority if authority == subject else f"{authority} {subject}"
            queries.append(f"{authority_query} 通报")
        for keyword in item.get("query_keywords") or []:
            queries.append(f"{subject} {keyword}")
    deduped: list[str] = []
    for query in queries:
        query = " ".join(query.split())
        if query and query not in deduped:
            deduped.append(query)
    return deduped[:max_queries]


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Match user text against authority subject registry.")
    parser.add_argument("--text", required=True)
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()
    matches = match_subject_registry(args.text, limit=args.limit)
    print(json.dumps({"matches": matches, "queries": registry_queries(matches)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
