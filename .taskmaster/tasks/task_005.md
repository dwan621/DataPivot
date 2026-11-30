# Task ID: 5

**Title:** Deterministic parameterized synthetic data generator (~500k fact rows)

**Status:** pending

**Dependencies:** 4

**Priority:** high

**Description:** Build a seeded synthetic data generator that produces realistic, referentially consistent telecom project data with configurable volume and a default of about 500,000 fact rows.

**Details:**

Implement `python -m datapivot.seed.synth --seed 42 --projects 500 --target-facts 500000 --batch 5000`. Use Python's random.Random(seed) (and numpy Generator) for reproducibility. Generate orgs (5-10), customers (50-100), projects (500 default), contracts, monthly progress, settlements, receipts (payment rate distributions by customer credit level, with overdue/late cases), and costs by type. Enforce FK consistency and business plausibility (receipt total <= settlement amount <= contract amount; project dates ordered). Bulk insert with SQLAlchemy Core `executemany` in batches inside transactions. Emit a summary JSON (row counts, date range, total amounts) to MinIO/reports. Include `--dry-run` printing counts. Deterministic same seed -> same business keys.

**Test Strategy:**

Unit tests assert referential integrity, amount invariants, date ordering and identical output checksums for the same seed. Run the 500k-row default against Docker MySQL and assert insertion completes under a documented time budget and row counts match the summary. Verify a second run with a different seed yields different data but the same invariants.

## Subtasks

### 5.1. Create CLI entrypoint, config object and deterministic RNG core for datapivot.seed.synth

**Status:** pending  
**Dependencies:** None  

Build the `python -m datapivot.seed.synth` entrypoint with argparse options (--seed, --projects, --target-facts, --batch, --dry-run, --dsn) and a deterministic random-number core that guarantees identical output for identical seeds.

**Details:**

Create package datapivot/seed/synth/ with __init__.py and __main__.py, plus cli.py containing parse_args/build_config and a SynthConfig dataclass (seed=42, projects=500, target_facts=500000, batch=5000, dry_run=False, dsn from env DATAPIVOT_MYSQL_DSN). Implement rng.py with a RNGBundle holding random.Random(seed) plus numpy.random.default_rng(seed) and per-entity derived streams via random.Random(f'{seed}:{entity}') so adding a generator does not shift other streams. Add deterministic helpers: weighted_choice, jitter_int, date_between with a fixed anchor date (e.g. 2020-01-01..2024-12-31) computed from the passed date range, and stable_business_key(prefix, index) formatted zero-padded (e.g. PRJ-000123) so business keys are seed- and index-derived only. Validate arguments (projects >= 1, batch >= 1, target-facts >= 0) and exit non-zero with a clear message. Register a console/logging setup that prints a run plan header (seed, projects, target facts, batch, dry-run).

### 5.2. Implement MySQL schema binding and batched transactional bulk-insert writer

**Status:** pending  
**Dependencies:** 5.1  

Map generated records onto the MySQL 8.4 source schema (task 4) with SQLAlchemy Core tables and write them in configurable batches inside explicit transactions, respecting FK order.

**Details:**

Create datapivot/seed/synth/schema.py defining SQLAlchemy Core MetaData with Table objects (org, customer, project, contract, project_progress, settlement, receipt, cost) mirroring deploy/mysql/init/01_schema.sql columns/types, and a WRITE_ORDER list ordered by dependency (org -> customer -> project -> contract -> progress/settlement -> receipt/cost). Create writer.py with BulkWriter(engine, batch_size) exposing add(table_name, rows) that buffers rows and flushes with conn.execute(table.insert(), chunk) via executemany in chunks of --batch inside a single begin() block (or one transaction per table), plus flush_all() and a row-count accounting dict. Ensure explicit primary keys are supplied so no auto-increment lookups are needed, and set updated_at/created_at defaults in Python. Add an engine factory that builds the SQLAlchemy Engine from DSN with pool_pre_ping and utf8mb4 charset, and wraps writes in error handling that rolls back and reports the failing table/row index. Support a DryRunWriter with the same interface that only counts rows.

### 5.3. Generate dimension entities: orgs, customers, projects and contracts with plausible invariants

**Status:** pending  
**Dependencies:** 5.1  

Implement generators for organizations (5-10), customers (50-100), projects (500 default) and contracts, enforcing cross-entity FK consistency, ordered dates and amount plausibility.

**Details:**

Create datapivot/seed/synth/dimensions.py. Orgs: 5-10 rows with name/region (华北, 华东, 华南, 西南...)/level. Customers: 50-100 rows with industry and credit_level drawn from {A, B, C, D} via weighted distribution, name composed deterministically from a fixed syllable/word catalogue. Projects: exactly --projects rows, org_id/customer_id drawn from already generated IDs, category (传输网, 无线网, 核心网, 管道, 机房), status weighted (planning/in_progress/completed/suspended), budget_amount log-uniform between 100k and 50M, start_date and end_date generated so start < end with duration 30-730 days and both inside the configured date range; project_no via stable_business_key. Contracts: 1-2 per project with sign_date >= project.start_date - 30 days and contract_no unique; keep contract.amount = round(budget_amount * factor) so contract amount <= project budget relationship is explicit and later fact invariants (settled <= contract) have a valid ceiling. Every generator returns list[dict] rows ready for BulkWriter and must not read global random state.

### 5.4. Generate fact entities: progress, settlements, receipts and costs calibrated to --target-facts

**Status:** pending  
**Dependencies:** 5.2, 5.3  

Implement the monthly progress, settlement, receipt and cost generators that scale to roughly 500,000 fact rows while honouring amount and ordering invariants and realistic payment behaviour.

**Details:**

Create datapivot/seed/synth/facts.py. project_progress: one row per project per month between start and end date with cumulative completion_pct 0-100 non-decreasing and a milestone label at 25/50/75/100. settlement: monthly settlement rows whose sum per project is <= contract.amount and <= project.budget_amount, allocated as a fraction of contract value over the project duration. receipt: derived from settlements with a payment-rate distribution per customer.credit_level (A: high on-time rate, D: frequent partial/overdue), guaranteeing sum(receipt.amount) <= settlement.settled_amount, and marking some receipts late/overdue with due_date < receipt_date or unpaid remainder flagged via status. cost: rows per project per month by cost type (材料, 人工, 分包, 设备, 管理费) with amounts summing plausibly below settled amounts. Add a volume controller that computes the natural row counts and then adjusts per-project fact density (progress interval months, settlements per project, receipts per settlement) using the deterministic RNG to land within +/-5% of --target-facts, defaulting to ~500k, and assert the final summed count. Progress must flush before settlement, settlement before receipt, using the BulkWriter batch sizes.

### 5.5. Emit summary JSON report, dry-run counts and end-to-end determinism/performance tests

**Status:** pending  
**Dependencies:** 5.4  

Produce the run summary artifact (row counts, date range, total amounts) to MinIO/reports, support --dry-run count output, and add the end-to-end test suite covering determinism, integrity and the 500k-row performance budget.

**Details:**

Create datapivot/seed/synth/report.py that builds a summary dict: per-table row counts, min/max date range per fact table, total contract/settlement/receipt/cost amounts, seed, projects, target_facts, batch size, elapsed seconds, and a sha256 checksum over the canonical JSON of a sample of business keys plus totals. Upload it to s3://datapivot-artifacts/reports/synth-summary-<seed>.json via the existing MinIO/S3 client abstraction, with a --no-upload / local path fallback that writes to ./reports when MinIO is unavailable, and log the summary to stdout. Wire --dry-run in cli.py to run all generators with DryRunWriter and print a table of counts plus the projected total facts without connecting to MySQL or MinIO. Add integration tests: run the full pipeline twice against Docker MySQL with seed 42 and assert identical summary checksums and identical row counts, assert FK integrity and amount invariants via SQL, and run the 500k default asserting completion within a documented time budget (e.g. < 10 minutes) recorded in the test docstring/README.
