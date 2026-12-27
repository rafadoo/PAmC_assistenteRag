"""Ponte opcional com o localStorage do navegador."""


from __future__ import annotations

from pathlib import Path

_BUILD = Path(__file__).parent / "build"
_component = None

if _BUILD.exists():
    try:
        from streamlit.components.v1 import declare_component

        _component = declare_component("frontend_token_storage", path=str(_BUILD))
    except Exception:  # componente indisponível: usar apenas estado da sessão
        _component = None


def read_or_write_token(token: str) -> str | None:
    """Persiste o token no navegador e devolve o valor restaurado."""
    if _component is None:
        return None
    try:
        restored = _component(token=token or "")
    except Exception:
        return None
    return restored or None
