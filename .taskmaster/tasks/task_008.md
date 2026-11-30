# Task ID: 8

**Title:** CSV/Excel file ingestion with field mapping and cleaning

**Status:** pending

**Dependencies:** 6

**Priority:** medium

**Description:** Allow users to upload CSV/Excel files, map source columns to target ODS fields, apply cleaning/validation rules and land normalized files for ODS loading.

**Details:**

Endpoint POST /api/v1/files (multipart) stores the original in MinIO datapivot-raw/uploads/{upload_id}/ and records file_upload (name, size, checksum, sheet, encoding). Support .csv (UTF-8/GBK detection) and .xlsx via openpyxl/pandas chunked read. Config model: field_mapping (source_column -> target_field, type, required, default), cleaning rules (trim, null normalization, date/number casting, dedupe on key, regex replace), and validation reporting (row number, column, reason). Provide a preview endpoint returning first 50 mapped rows and a dry-run error summary. On confirm, write a normalized Parquet file partitioned by upload_id and hand off to the ODS loader. Enforce max file size and allowed MIME types; sanitize filenames. Persist mapping templates for reuse.

**Test Strategy:**

Upload a 10k-row UTF-8 CSV and a GBK Excel file; preview shows mapped columns; confirm produces Parquet with expected types and row count. Bad rows are reported with row numbers and do not silently pass. Duplicate key rows are deduped. Oversized/unsupported file returns problem+json 4xx. Mapping template CRUD test.

## Subtasks

### 8.1. Persistence models and migrations for file ingestion (upload, mapping, cleaning, validation)

**Status:** pending  
**Dependencies:** 8.6  

Create SQLAlchemy models and Alembic migrations for file_upload, field_mapping/target field definitions, cleaning rules and validation issues, plus reusable mapping templates.

**Details:**

Add models under app/models/ingestion.py: file_upload (id/upload_id UUID, original_name, sanitized_name, size, checksum_sha256, mime_type, extension, sheet_name, encoding, status, created_by, created_at), field_mapping (upload_id/template_id, source_column, target_field, data_type, required, default_value, ordinal), cleaning_rule (upload_id/template_id, rule_type enum: trim/null_normalize/date_cast/number_cast/dedupe/regex_replace, column, params JSONB, ordinal), mapping_template (name, description, mappings JSONB, cleaning JSONB, dedupe_key, owner, version) and validation_issue (upload_id, row_number, column, reason, raw_value). Enforce FK to existing users table, unique (upload_id, source_column), indexes on upload_id and template name. Migration must be reversible and created via existing alembic pattern; keep JSONB for flexible rule params.

### 8.2. POST /api/v1/files multipart upload with MinIO storage, validation and encoding detection

**Status:** pending  
**Dependencies:** 8.1  

Implement the multipart upload endpoint that validates size/MIME, sanitizes filenames, stores the original in MinIO and records the file_upload row including checksum, sheet and detected encoding.

**Details:**

Add router app/api/v1/files.py exposing POST /api/v1/files (multipart: file, optional sheet_name, optional template_id). Enforce max size from settings (stream and abort early with problem+json 413), allowed MIME/extension allowlist (.csv, .xlsx) -> problem+json 415, sanitize filename (strip paths, control chars, restrict charset, cap length). Compute sha256 while streaming to MinIO at datapivot-raw/uploads/{upload_id}/original.{ext} using the existing MinIO client (put_object with known size). For CSV detect UTF-8 vs GBK by attempting strict UTF-8 decode on a sample then falling back to GBK with chardet/charset-normalizer confirmation; for xlsx list sheets via openpyxl and persist the requested or first sheet. Return upload_id, detected encoding, sheet names and size in the response body. All error responses use RFC7807 problem+json.

### 8.3. Mapping/cleaning resolution engine and preview endpoint with dry-run validation report

**Status:** pending  
**Dependencies:** 8.2  

Implement chunked reading of stored files, application of field mappings and cleaning rules, validation error collection, and a preview endpoint returning the first 50 mapped rows plus a dry-run error summary.

**Details:**

Add app/services/ingestion/engine.py: chunked readers (pandas read_csv with encoding + chunksize, openpyxl read_only for xlsx) that stream the MinIO object via a temp file or BytesIO. Resolve effective config from an inline config payload or a template_id. Apply transformations in order: trim, null normalization (configurable tokens like '', 'NULL', 'N/A' -> None), regex_replace, date/number casting with target type, default fill for empty optional fields, then dedupe on the configured key (keep first, report dropped row numbers). Validate required fields, type errors, unmappable source columns and unknown target fields, collecting {row_number, column, reason, raw_value} without aborting the whole file (cap stored issues, e.g. 1000, with a truncated flag). Expose POST /api/v1/files/{upload_id}/preview returning first 50 mapped rows as normalized JSON plus counts (total_rows_scanned, valid_rows, error_rows) and a sample error summary; dry_run=true (default) must not persist Parquet.

### 8.4. Confirm endpoint: normalized Parquet output partitioned by upload_id and ODS loader handoff

**Status:** pending  
**Dependencies:** 8.3  

Add the confirm endpoint that re-runs the pipeline in write mode, persists cleaned data as Parquet partitioned by upload_id, records validation issues and hands the result off to the ODS loader.

**Details:**

Add POST /api/v1/files/{upload_id}/confirm accepting the same config payload or template_id plus an optional fail_on_errors threshold (default: reject if any error rows -> problem+json 422 with the error summary). In write mode the engine writes normalized records to datapivot-normalized/ods/{dataset}/upload_id={upload_id}/part-*.parquet via pyarrow using the mapped target types (explicit schema from config, not inference), overwriting idempotently for the same upload_id and checksum. Persist collected validation_issues rows and update file_upload.status (processing/normalized/failed) plus row counts. Emit a handoff event/record for the ODS loader (e.g. queued ingestion_job or direct call to the loader service interface) including parquet URI, target table/dataset, schema and row count. Re-uploading the identical checksum with the same template should short-circuit to the existing normalized output.

### 8.5. Mapping template reuse API and end-to-end acceptance tests for ingestion

**Status:** pending  
**Dependencies:** 8.4  

Expose CRUD/reuse of mapping templates and cover the full upload-preview-confirm flow with acceptance tests including bad rows, dedupe and rejected files.

**Details:**

Add /api/v1/ingestion/templates endpoints (list/create/get/update/delete/duplicate) storing field_mapping + cleaning rules + dedupe key, allowing an upload to reference template_id and allowing saving the current upload config as a template. Enforce ownership/RBAC consistent with existing auth. Acceptance tests: 10k-row UTF-8 CSV and a GBK .xlsx both preview with mapped column names and confirm to Parquet with expected types/row counts; duplicate key rows are deduped and reported; bad rows appear in validation report with row numbers and columns and never silently pass; oversized and unsupported MIME return problem+json 4xx; template applied to a second file with different column order produces identical normalized output. Add fixtures under tests/fixtures/ingestion/ (utf8_10k.csv, gbk_sample.xlsx, duplicate_keys.csv, bad_rows.csv).
