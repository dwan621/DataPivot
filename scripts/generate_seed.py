"""Load deterministic synthetic telecom project data into the MySQL source DB."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.demo_data.generator import SeedConfig, generate_seed  # noqa: E402

TABLE_ORDER = [
    "org",
    "customer",
    "supplier",
    "project",
    "contract",
    "subcontract",
    "project_progress",
    "settlement",
    "payment",
    "cost",
]

DEFAULT_DSN = os.getenv(
    "MYSQL_SOURCE_URL",
    "mysql+pymysql://datapivot_src:datapivot_src@127.0.0.1:13308/datapivot_source",
)


def _chunks(rows: list[dict], size: int = 2000):
    for start in range(0, len(rows), size):
        yield rows[start : start + size]


def load(dsn: str, rows: dict[str, list[dict]]) -> None:
    engine = create_engine(dsn, pool_pre_ping=True)
    with engine.begin() as connection:
        connection.execute(text("SET FOREIGN_KEY_CHECKS=0"))
        for table in reversed(TABLE_ORDER):
            connection.execute(text(f"TRUNCATE TABLE {table}"))
        connection.execute(text("SET FOREIGN_KEY_CHECKS=1"))

        for table in TABLE_ORDER:
            data = rows[table]
            if not data:
                continue
            columns = list(data[0].keys())
            placeholders = ", ".join(f":{column}" for column in columns)
            statement = text(
                f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"
            )
            for chunk in _chunks(data):
                connection.execute(statement, chunk)
    engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dsn", default=DEFAULT_DSN)
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--months", type=int, default=24)
    parser.add_argument("--seed", type=int, default=20261130)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    config = SeedConfig(scale=args.scale, months=args.months, seed=args.seed)
    rows, stats = generate_seed(config)
    print(f"generated: {stats}")

    if args.dry_run:
        print("dry-run: not writing to MySQL")
        return

    load(args.dsn, rows)
    print(f"loaded into {args.dsn.split('@')[-1]}")


if __name__ == "__main__":
    main()
