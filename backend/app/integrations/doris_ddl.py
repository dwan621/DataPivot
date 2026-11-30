from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OdsColumnSpec:
    name: str
    dtype: str
    nullable: bool = True


def build_ods_ddl(
    table_name: str,
    columns: list[OdsColumnSpec],
    partition_column: str = "dt",
    buckets: int = 4,
) -> str:
    if not columns:
        raise ValueError("ODS table needs at least one column")
    column_lines = []
    for column in columns:
        suffix = "" if column.nullable else " NOT NULL"
        column_lines.append(f"  {column.name} {column.dtype}{suffix},")
    column_lines.extend(
        [
            "  ods_load_time DATETIME,",
            "  ods_batch_id VARCHAR(64),",
            "  ods_source VARCHAR(64),",
            f"  {partition_column} DATE NOT NULL",
        ]
    )
    key_column = next(
        (column.name for column in columns if column.name.endswith("_id")),
        columns[0].name,
    )
    body = "\n".join(column_lines)
    return (
        f"CREATE TABLE IF NOT EXISTS {table_name} (\n"
        f"{body}\n"
        f")\n"
        f"DUPLICATE KEY({key_column})\n"
        f"PARTITION BY RANGE({partition_column}) ()\n"
        f"DISTRIBUTED BY HASH({key_column}) BUCKETS {buckets}\n"
        f"PROPERTIES (\n"
        f'  "dynamic_partition.enable" = "true",\n'
        f'  "dynamic_partition.time_unit" = "MONTH",\n'
        f'  "dynamic_partition.start" = "-24",\n'
        f'  "dynamic_partition.end" = "3",\n'
        f'  "dynamic_partition.prefix" = "p",\n'
        f'  "dynamic_partition.create_history_partition" = "true",\n'
        f'  "replication_num" = "1"\n'
        f");"
    )
