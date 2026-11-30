from app.demo_data.generator import SeedConfig, generate_seed


def test_seed_is_reproducible_and_consistent():
    rows_a, stats_a = generate_seed(SeedConfig(scale=0.01, months=6, seed=20261130))
    rows_b, stats_b = generate_seed(SeedConfig(scale=0.01, months=6, seed=20261130))

    assert rows_a == rows_b
    assert stats_a == stats_b
    assert stats_a.projects >= 1
    assert all(float(row["budget_cost"]) >= 0 for row in rows_a["project"])

    project_ids = {row["project_id"] for row in rows_a["project"]}
    assert all(row["project_id"] in project_ids for row in rows_a["contract"])
    assert all(row["amount"] > 0 for row in rows_a["cost"])


def test_seed_counts_scale_with_config():
    _, small = generate_seed(SeedConfig(scale=0.01, months=6, seed=1))
    _, large = generate_seed(SeedConfig(scale=0.02, months=6, seed=1))
    assert large.projects >= small.projects
    assert large.payments >= small.payments


def test_seed_dates_within_window():
    from datetime import date

    rows, _ = generate_seed(SeedConfig(scale=0.01, months=6, seed=20261130))
    start = date(2026, 6, 1)
    end = date(2026, 11, 30)
    for row in rows["settlement"]:
        assert start <= row["settlement_date"] <= end


def test_progress_rows_are_unique_per_project_date():
    rows, _ = generate_seed(SeedConfig(scale=0.2, months=12, seed=20261130))
    keys = [
        (row["project_id"], row["report_date"]) for row in rows["project_progress"]
    ]
    assert len(keys) == len(set(keys))
