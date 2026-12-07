"""Utilitários compartilhados sem dependência de domínio."""

from __future__ import annotations


def normalize_tags(tags: list[str] | None) -> list[str]:
    """Apara, remove vazias e duplicatas preservando a ordem e a caixa."""
    if not tags:
        return []
    result: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        cleaned = str(tag).strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            result.append(cleaned)
    return result
