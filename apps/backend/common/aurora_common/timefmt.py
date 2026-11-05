"""Formatação de datas idêntica à do `Date.toISOString()` do JavaScript."""

from datetime import datetime, timezone


def to_js_iso(moment: datetime) -> str:
    """`2026-09-15T03:29:00.123Z` — UTC, milissegundos truncados, sufixo `Z`.

    O `pg` do Node devolvia `Date` e o Express serializava assim; o frontend
    faz `new Date(iso)`, então manter o formato evita qualquer surpresa.
    """
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
