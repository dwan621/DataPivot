from __future__ import annotations

import io
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.integrations.doris import DorisClient
from app.integrations.doris_ddl import OdsColumnSpec, build_ods_ddl
from app.integrations.object_store import ObjectStore
from app.modules.ingestion.file_models import FileAsset

CSV_ENCODINGS = ("utf-8-sig", "gbk")


@dataclass(frozen=True)
class FileColumn:
    name: str
    dtype: str
    nullable: bool
    sample: str | None


@dataclass(frozen=True)
class FileSchema:
    columns: list[FileColumn]
    encoding: str
    row_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "encoding": self.encoding,
            "row_count": self.row_count,
            "columns": [
                {
                    "name": column.name,
                    "dtype": column.dtype,
                    "nullable": column.nullable,
                    "sample": column.sample,
                }
                for column in self.columns
            ],
        }


@dataclass(frozen=True)
class FileImportResult:
    rows_written: int
    target_table: str


def _is_blank(value: object) -> bool:
    if value is None:
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def _infer_dtype(values: list[object]) -> str:
    non_blank = [value for value in values if not _is_blank(value)]
    if not non_blank:
        return "string"
    try:
        [int(str(value)) for value in non_blank]
        return "int"
    except (TypeError, ValueError):
        pass
    try:
        [float(str(value)) for value in non_blank]
        return "float"
    except (TypeError, ValueError):
        pass
    try:
        [pd.Timestamp(value) for value in non_blank]
        return "date"
    except (TypeError, ValueError):
        return "string"


def _read_frame(data: bytes, filename: str, encoding: str | None = None) -> pd.DataFrame:
    lower = filename.lower()
    if lower.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(data))
    if encoding:
        return pd.read_csv(io.BytesIO(data), encoding=encoding)
    last_error: Exception | None = None
    for candidate in CSV_ENCODINGS:
        try:
            return pd.read_csv(io.BytesIO(data), encoding=candidate)
        except UnicodeDecodeError as exc:
            last_error = exc
    raise ApiError("encoding_error", f"无法识别文件编码: {last_error}", status_code=400)


def _detect_encoding(data: bytes, filename: str) -> str:
    if filename.lower().endswith((".xlsx", ".xls")):
        return "excel"
    for candidate in CSV_ENCODINGS:
        try:
            data.decode(candidate)
            return candidate
        except UnicodeDecodeError:
            continue
    raise ApiError("encoding_error", "文件编码不是 UTF-8/GBK", status_code=400)


def infer_file_schema(data: bytes, filename: str) -> FileSchema:
    encoding = _detect_encoding(data, filename)
    frame = _read_frame(data, filename, encoding if encoding != "excel" else None)
    columns = []
    for name in frame.columns:
        values = frame[name].tolist()
        sample = next(
            (str(value) for value in values if not _is_blank(value)),
            None,
        )
        columns.append(
            FileColumn(
                name=str(name),
                dtype=_infer_dtype(values),
                nullable=any(_is_blank(value) for value in values),
                sample=sample,
            )
        )
    return FileSchema(columns=columns, encoding=encoding, row_count=len(frame))


def _doris_type(dtype: str) -> str:
    if dtype == "int":
        return "BIGINT"
    if dtype == "float":
        return "DECIMAL(18,2)"
    if dtype == "date":
        return "DATE"
    return "VARCHAR(512)"


def _normalize(value: object) -> object:
    if _is_blank(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.isoformat(sep=" ")
    if hasattr(value, "item"):
        return value.item()
    return value


def _records(frame: pd.DataFrame) -> list[dict[str, object]]:
    return [
        {str(key): _normalize(value) for key, value in record.items()}
        for record in frame.to_dict(orient="records")
    ]


class FileService:
    def __init__(self, db: Session, object_store: ObjectStore, doris: DorisClient) -> None:
        self.db = db
        self.object_store = object_store
        self.doris = doris

    def upload(
        self,
        filename: str,
        data: bytes,
        content_type: str,
        uploaded_by: str | None,
    ) -> FileAsset:
        schema = infer_file_schema(data, filename)
        object_key = f"files/{uuid.uuid4().hex}/{filename}"
        self.object_store.put(object_key, data, content_type)
        asset = FileAsset(
            filename=filename,
            content_type=content_type,
            size_bytes=len(data),
            object_key=object_key,
            encoding=schema.encoding,
            schema=schema.to_dict(),
            status="uploaded",
            uploaded_by=uploaded_by,
        )
        self.db.add(asset)
        self.db.commit()
        self.db.refresh(asset)
        return asset

    def get_asset(self, file_id: str) -> FileAsset:
        try:
            key = uuid.UUID(file_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的文件 ID", status_code=400) from exc
        asset = self.db.get(FileAsset, key)
        if asset is None:
            raise ApiError("not_found", "文件不存在", status_code=404)
        return asset

    def preview(self, file_id: str, limit: int = 50) -> list[dict[str, object]]:
        asset = self.get_asset(file_id)
        data = self.object_store.get(asset.object_key)
        encoding = None if asset.encoding == "excel" else asset.encoding
        frame = _read_frame(data, asset.filename, encoding)
        return _records(frame.head(limit))

    def import_to_ods(
        self,
        file_id: str,
        mapping: dict[str, str],
        target_table: str,
    ) -> FileImportResult:
        asset = self.get_asset(file_id)
        data = self.object_store.get(asset.object_key)
        encoding = None if asset.encoding == "excel" else asset.encoding
        frame = _read_frame(data, asset.filename, encoding)
        schema = infer_file_schema(data, asset.filename)
        column_types = {column.name: column.dtype for column in schema.columns}
        identity = {column.name: column.name for column in schema.columns}
        effective = mapping or identity
        target_columns = list(effective.keys()) + ["dt"]

        if not self.doris.table_exists(target_table):
            ddl = build_ods_ddl(
                target_table,
                [
                    OdsColumnSpec(
                        target, _doris_type(column_types.get(source, "string")), True
                    )
                    for target, source in effective.items()
                ],
            )
            self.doris.create_table(ddl)

        rows = []
        for record in _records(frame):
            row = {target: record.get(source) for target, source in effective.items()}
            partition = next(
                (
                    str(record[source])[:10]
                    for source in effective.values()
                    if source.endswith(("_date", "_at"))
                    and record.get(source) is not None
                ),
                datetime.now(UTC).date().isoformat(),
            )
            row["dt"] = partition
            rows.append(row)
        written = self.doris.stream_load(target_table, rows, target_columns)
        asset.status = "imported"
        self.db.commit()
        return FileImportResult(rows_written=written, target_table=target_table)
