"""Deterministic synthetic data for the DataPivot telecom project domain.

The generator is pure: it uses a local ``random.Random(seed)`` instance and
returns plain dictionaries suitable for CSV/MySQL loading. No global random
state is touched, so repeated calls with the same config are byte-identical.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from app.demo_data import names

END_DATE = date(2026, 11, 30)


@dataclass(frozen=True)
class SeedConfig:
    scale: float = 1.0
    months: int = 24
    seed: int = 20261130


@dataclass(frozen=True)
class SeedStats:
    orgs: int
    customers: int
    suppliers: int
    projects: int
    contracts: int
    subcontracts: int
    progress: int
    settlements: int
    payments: int
    costs: int


def _count(base: int, scale: float) -> int:
    return max(1, round(base * scale))


def _month_start(value: date, offset: int) -> date:
    total = value.year * 12 + (value.month - 1) + offset
    return date(total // 12, total % 12 + 1, 1)


def _random_date(rng: random.Random, start: date, end: date) -> date:
    delta = max(0, (end - start).days)
    return start + timedelta(days=rng.randint(0, delta))


def _random_datetime(rng: random.Random, start: date, end: date) -> datetime:
    value = _random_date(rng, start, end)
    return datetime.combine(
        value,
        time(hour=rng.randint(0, 23), minute=rng.randint(0, 59), second=rng.randint(0, 59)),
    )


def _manager_name(rng: random.Random) -> str:
    return rng.choice(names.MANAGER_SURNAMES) + rng.choice(names.MANAGER_GIVEN)


def _amount(rng: random.Random, low: float, high: float) -> float:
    return round(rng.uniform(low, high), 2)


def _make_orgs(rng: random.Random, count: int, start: date, end: date) -> list[dict]:
    rows: list[dict] = []
    per_region = max(1, count // len(names.REGIONS))
    index = 0
    for region_code, _region_name in names.REGIONS:
        for _ in range(per_region):
            index += 1
            rows.append(
                {
                    "org_id": f"ORG{index:04d}",
                    "org_name": f"{names.REGIONS[(index - 1) % len(names.REGIONS)][1]}"
                    f"{names.ORG_SUFFIXES[index % len(names.ORG_SUFFIXES)]}",
                    "org_type": "branch" if index % 2 else "business_unit",
                    "parent_id": None,
                    "region_code": region_code,
                    "business_line": names.BUSINESS_LINES[index % len(names.BUSINESS_LINES)],
                    "status": "active",
                    "created_at": _random_datetime(rng, start, end),
                    "updated_at": _random_datetime(rng, start, end),
                }
            )
    return rows


def _make_customers(rng: random.Random, count: int, start: date, end: date) -> list[dict]:
    rows: list[dict] = []
    for index in range(1, count + 1):
        prefix = names.CUSTOMER_PREFIXES[index % len(names.CUSTOMER_PREFIXES)]
        region_code = names.REGIONS[index % len(names.REGIONS)][0]
        rows.append(
            {
                "customer_id": f"CUS{index:04d}",
                "customer_name": f"{prefix}{region_code}分公司",
                "customer_type": names.CUSTOMER_TYPES[index % len(names.CUSTOMER_TYPES)],
                "industry": names.INDUSTRIES[index % len(names.INDUSTRIES)],
                "region_code": region_code,
                "contact_name": _manager_name(rng),
                "contact_phone": f"1{rng.randint(3000000000, 9999999999)}",
                "status": "active",
                "created_at": _random_datetime(rng, start, end),
                "updated_at": _random_datetime(rng, start, end),
            }
        )
    return rows


def _make_suppliers(rng: random.Random, count: int, start: date, end: date) -> list[dict]:
    rows: list[dict] = []
    for index in range(1, count + 1):
        rows.append(
            {
                "supplier_id": f"SUP{index:04d}",
                "supplier_name": f"{names.REGIONS[index % len(names.REGIONS)][1]}"
                f"{names.SUPPLIER_SUFFIXES[index % len(names.SUPPLIER_SUFFIXES)]}"
                f"{index:03d}",
                "supplier_type": names.SUPPLIER_TYPES[index % len(names.SUPPLIER_TYPES)],
                "region_code": names.REGIONS[index % len(names.REGIONS)][0],
                "status": "active",
                "created_at": _random_datetime(rng, start, end),
                "updated_at": _random_datetime(rng, start, end),
            }
        )
    return rows


def _make_projects(
    rng: random.Random,
    count: int,
    orgs: list[dict],
    customers: list[dict],
    start: date,
    end: date,
) -> list[dict]:
    rows: list[dict] = []
    for index in range(1, count + 1):
        org = orgs[index % len(orgs)]
        customer = customers[index % len(customers)]
        planned_start = _random_date(rng, start, end)
        planned_end = planned_start + timedelta(days=rng.randint(60, 720))
        status = names.PROJECT_STATUSES[index % len(names.PROJECT_STATUSES)]
        actual_start = planned_start if status != "planning" else None
        actual_end = None if status in {"planning", "in_progress"} else planned_end
        rows.append(
            {
                "project_id": f"PRJ{index:05d}",
                "project_code": f"GC-2026-{index:05d}",
                "project_name": f"{customer['customer_name']}"
                f"{names.PROJECT_TYPES[index % len(names.PROJECT_TYPES)]}项目{index:03d}",
                "org_id": org["org_id"],
                "region_code": org["region_code"],
                "business_line": org["business_line"],
                "customer_id": customer["customer_id"],
                "project_type": names.PROJECT_TYPES[index % len(names.PROJECT_TYPES)],
                "status": status,
                "planned_start_date": planned_start,
                "planned_end_date": planned_end,
                "actual_start_date": actual_start,
                "actual_end_date": actual_end,
                "budget_cost": _amount(rng, 100_000, 8_000_000),
                "manager_name": _manager_name(rng),
                "created_at": _random_datetime(rng, start, end),
                "updated_at": _random_datetime(rng, start, end),
            }
        )
    return rows


def _make_contracts(
    rng: random.Random, count: int, projects: list[dict], start: date, end: date
) -> list[dict]:
    rows: list[dict] = []
    for index in range(1, count + 1):
        project = projects[(index - 1) % len(projects)]
        rows.append(
            {
                "contract_id": f"CON{index:05d}",
                "contract_code": f"HT-2026-{index:05d}",
                "project_id": project["project_id"],
                "customer_id": project["customer_id"],
                "contract_type": names.CONTRACT_TYPES[index % len(names.CONTRACT_TYPES)],
                "sign_date": _random_date(rng, start, end),
                "contract_amount": _amount(rng, 100_000, 12_000_000),
                "tax_rate": round(rng.choice([0.06, 0.09, 0.13]), 4),
                "status": names.CONTRACT_STATUSES[index % len(names.CONTRACT_STATUSES)],
                "owner_org_id": project["org_id"],
                "owner_name": _manager_name(rng),
                "created_at": _random_datetime(rng, start, end),
                "updated_at": _random_datetime(rng, start, end),
            }
        )
    return rows


def _make_subcontracts(
    rng: random.Random,
    count: int,
    projects: list[dict],
    suppliers: list[dict],
    start: date,
    end: date,
) -> list[dict]:
    rows: list[dict] = []
    for index in range(1, count + 1):
        project = projects[(index - 1) % len(projects)]
        supplier = suppliers[(index - 1) % len(suppliers)]
        rows.append(
            {
                "subcontract_id": f"SUB{index:05d}",
                "project_id": project["project_id"],
                "supplier_id": supplier["supplier_id"],
                "sign_date": _random_date(rng, start, end),
                "subcontract_amount": _amount(rng, 50_000, 5_000_000),
                "status": names.CONTRACT_STATUSES[index % len(names.CONTRACT_STATUSES)],
                "created_at": _random_datetime(rng, start, end),
                "updated_at": _random_datetime(rng, start, end),
            }
        )
    return rows


def _make_progress(
    rng: random.Random, count: int, projects: list[dict], start: date, end: date
) -> list[dict]:
    months = (end.year - start.year) * 12 + (end.month - start.month) + 1
    count = min(count, len(projects) * months)
    rows: list[dict] = []
    for index in range(count):
        project = projects[index % len(projects)]
        slot = index // len(projects)
        month_start = _month_start(start, slot)
        last_day = (_month_start(start, slot + 1) - timedelta(days=1)).day
        report_date = month_start.replace(day=min(1 + (index * 7) % 28, last_day))
        if report_date > end:
            report_date = end
        planned = round(min(1.0, max(0.0, rng.uniform(0.0, 1.0))), 4)
        actual = round(min(1.0, max(0.0, planned + rng.uniform(-0.2, 0.15))), 4)
        rows.append(
            {
                "progress_id": f"PRG{index + 1:06d}",
                "project_id": project["project_id"],
                "report_date": report_date,
                "planned_progress": planned,
                "actual_progress": actual,
                "output_value": _amount(rng, 10_000, 2_000_000),
                "reported_by": _manager_name(rng),
                "created_at": _random_datetime(rng, start, end),
                "updated_at": _random_datetime(rng, start, end),
            }
        )
    return rows


def _make_settlements(
    rng: random.Random, count: int, contracts: list[dict], start: date, end: date
) -> list[dict]:
    rows: list[dict] = []
    count = min(count, len(contracts) * 4)
    for index in range(1, count + 1):
        contract = contracts[(index - 1) % len(contracts)]
        settlement_date = _random_date(rng, start, end)
        amount = round(
            float(contract["contract_amount"]) * rng.uniform(0.12, 0.28), 2
        )
        status = "approved" if index % 3 else "submitted"
        rows.append(
            {
                "settlement_id": f"SET{index:06d}",
                "project_id": contract["project_id"],
                "contract_id": contract["contract_id"],
                "settlement_date": settlement_date,
                "settlement_amount": amount,
                "revenue_amount": round(amount * rng.uniform(0.85, 1.0), 2),
                "status": status,
                "approved_date": settlement_date if status == "approved" else None,
                "created_at": _random_datetime(rng, start, end),
                "updated_at": _random_datetime(rng, start, end),
            }
        )
    return rows


def _make_payments(
    rng: random.Random,
    count: int,
    contracts: list[dict],
    settlements: list[dict],
    start: date,
    end: date,
) -> list[dict]:
    rows: list[dict] = []
    count = min(count, len(settlements) * 2)
    for index in range(1, count + 1):
        contract = contracts[(index - 1) % len(contracts)]
        settlement = settlements[(index - 1) % len(settlements)]
        rows.append(
            {
                "payment_id": f"PAY{index:06d}",
                "project_id": contract["project_id"],
                "contract_id": contract["contract_id"],
                "settlement_id": settlement["settlement_id"],
                "payment_date": _random_date(rng, start, end),
                "payment_amount": round(
                    float(settlement["settlement_amount"]) * rng.uniform(0.25, 0.55), 2
                ),
                "payment_type": names.PAYMENT_TYPES[index % len(names.PAYMENT_TYPES)],
                "payer_name": f"{names.CUSTOMER_PREFIXES[index % len(names.CUSTOMER_PREFIXES)]}"
                f"客户{index:03d}",
                "status": names.PAYMENT_STATUSES[index % len(names.PAYMENT_STATUSES)],
                "created_at": _random_datetime(rng, start, end),
                "updated_at": _random_datetime(rng, start, end),
            }
        )
    return rows


def _make_costs(
    rng: random.Random,
    count: int,
    projects: list[dict],
    suppliers: list[dict],
    start: date,
    end: date,
) -> list[dict]:
    rows: list[dict] = []
    count = min(count, len(projects) * 20)
    for index in range(1, count + 1):
        project = projects[(index - 1) % len(projects)]
        supplier = suppliers[(index - 1) % len(suppliers)]
        rows.append(
            {
                "cost_id": f"CST{index:06d}",
                "project_id": project["project_id"],
                "cost_date": _random_date(rng, start, end),
                "cost_type": names.COST_TYPES[index % len(names.COST_TYPES)],
                "amount": round(
                    float(project["budget_cost"]) * rng.uniform(0.05, 0.35), 2
                ),
                "supplier_id": supplier["supplier_id"],
                "description": f"{project['project_name']}成本{index:05d}",
                "created_at": _random_datetime(rng, start, end),
                "updated_at": _random_datetime(rng, start, end),
            }
        )
    return rows


def generate_seed(config: SeedConfig) -> tuple[dict[str, list[dict]], SeedStats]:
    rng = random.Random(config.seed)
    start = _month_start(END_DATE, -(max(1, config.months) - 1))

    orgs = _make_orgs(rng, _count(20, config.scale), start, END_DATE)
    customers = _make_customers(rng, _count(120, config.scale), start, END_DATE)
    suppliers = _make_suppliers(rng, _count(40, config.scale), start, END_DATE)
    projects = _make_projects(rng, _count(100, config.scale), orgs, customers, start, END_DATE)
    contracts = _make_contracts(rng, _count(500, config.scale), projects, start, END_DATE)
    subcontracts = _make_subcontracts(
        rng, _count(300, config.scale), projects, suppliers, start, END_DATE
    )
    progress = _make_progress(rng, _count(50_000, config.scale), projects, start, END_DATE)
    settlements = _make_settlements(
        rng, _count(20_000, config.scale), contracts, start, END_DATE
    )
    payments = _make_payments(
        rng, _count(80_000, config.scale), contracts, settlements, start, END_DATE
    )
    costs = _make_costs(
        rng, _count(150_000, config.scale), projects, suppliers, start, END_DATE
    )

    stats = SeedStats(
        orgs=len(orgs),
        customers=len(customers),
        suppliers=len(suppliers),
        projects=len(projects),
        contracts=len(contracts),
        subcontracts=len(subcontracts),
        progress=len(progress),
        settlements=len(settlements),
        payments=len(payments),
        costs=len(costs),
    )
    rows = {
        "org": orgs,
        "customer": customers,
        "supplier": suppliers,
        "project": projects,
        "contract": contracts,
        "subcontract": subcontracts,
        "project_progress": progress,
        "settlement": settlements,
        "payment": payments,
        "cost": costs,
    }
    return rows, stats
