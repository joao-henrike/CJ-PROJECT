#!/usr/bin/env python3
"""Aplica migrations SQL versionadas com lock global no PostgreSQL."""

from __future__ import annotations

import os
import re
from pathlib import Path

import psycopg

MIGRATIONS_DIR = Path(os.environ.get("MIGRATIONS_DIR", "/migrations"))
MIGRATION_PATTERN = re.compile(r"^(?P<version>\d{3}_[A-Za-z0-9][A-Za-z0-9._-]*)\.sql$")
# Espaço próprio do projeto para evitar disputar locks de outras aplicações.
MIGRATION_LOCK_KEY = (0x42414E4B, 0x4155524F)


def migration_files() -> list[tuple[str, Path]]:
    files: list[tuple[str, Path]] = []
    for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        match = MIGRATION_PATTERN.fullmatch(path.name)
        if not match:
            raise RuntimeError(f"nome de migration invalido: {path.name}")
        files.append((match.group("version"), path))
    if not files:
        raise RuntimeError(f"nenhuma migration encontrada em {MIGRATIONS_DIR}")
    return files


def database_connect() -> psycopg.Connection:
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ.get("DB_PORT", "5432")),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        connect_timeout=10,
        application_name="banco-aurora-migrator",
        autocommit=True,
    )


def ensure_schema_migrations(conn: psycopg.Connection) -> None:
    with conn.transaction():
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version    VARCHAR(255) PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )


def applied_versions(conn: psycopg.Connection) -> set[str]:
    rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
    return {row[0] for row in rows}


def apply_migration(conn: psycopg.Connection, version: str, path: Path) -> None:
    sql = path.read_text(encoding="utf-8")
    if not sql.strip():
        raise RuntimeError(f"migration vazia: {path.name}")

    print(f"[migration] applying {version}")
    with conn.transaction():
        # O SQL é versionado e confiável no repositório; não recebe parâmetros
        # externos. Psycopg suporta múltiplas instruções neste caso.
        conn.execute(sql)
        conn.execute(
            "INSERT INTO schema_migrations(version) VALUES (%s)",
            (version,),
        )
    print(f"[migration] applied {version}")


def main() -> int:
    files = migration_files()

    with database_connect() as conn:
        conn.execute("SELECT pg_advisory_lock(%s, %s)", MIGRATION_LOCK_KEY)
        try:
            ensure_schema_migrations(conn)
            applied = applied_versions(conn)

            for version, path in files:
                if version in applied:
                    print(f"[migration] already applied {version}")
                    continue
                apply_migration(conn, version, path)

            print(f"[migration] database is up to date: {len(files)} version(s)")
            return 0
        finally:
            conn.execute("SELECT pg_advisory_unlock(%s, %s)", MIGRATION_LOCK_KEY)


if __name__ == "__main__":
    raise SystemExit(main())
