"""Reset demo application data and rebuild a clean demo state.

This is destructive and intended for the local demo environment only. It keeps
the database schema (alembic_version) but truncates every public table, then
re-runs the account seed and the demo seed.
"""

from sqlalchemy import text

from app.config import get_settings
from app.db import get_engine
from app.demo_seed import seed_demo
from app.integrations.doris import DorisClient
from app.seed import seed

DORIS_DEMO_TABLES = [
    "ods_project",
    "ods_contract",
    "ods_project_progress",
    "ods_settlement",
    "ods_payment",
    "ods_cost",
    "dwd_project",
    "dws_project_monthly",
]


def _truncate_doris() -> None:
    doris = DorisClient(get_settings())
    for table in DORIS_DEMO_TABLES:
        try:
            doris.execute(f"TRUNCATE TABLE {table}")
        except Exception:
            # Table may not exist yet on a first run.
            continue


def reset_demo() -> None:
    engine = get_engine()
    with engine.begin() as connection:
        tables = list(
            connection.execute(
                text(
                    "SELECT tablename FROM pg_tables "
                    "WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
                )
            ).scalars()
        )
        if tables:
            quoted = ", ".join(f'"{table}"' for table in tables)
            connection.execute(text(f"TRUNCATE TABLE {quoted} RESTART IDENTITY CASCADE"))

    print(f"demo reset: truncated {len(tables)} tables")
    _truncate_doris()
    seed()
    print("demo reset: accounts and roles rebuilt")
    seed_demo()
    print("demo reset complete")
    print("login: admin / 123456")


if __name__ == "__main__":
    try:
        reset_demo()
    except Exception as exc:  # pragma: no cover - operational entry point
        raise SystemExit(f"demo reset failed: {exc}") from exc
