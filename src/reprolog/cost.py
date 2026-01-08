"""Public list-price cost ledger loader, calculator, and spend reconciliation."""

from __future__ import annotations

import csv
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import yaml

from reprolog.schemas import PricesTable, ReproId, ReproManifest, SpendLedgerEntry


@dataclass(frozen=True)
class CostReconciliation:
    """Reconciled ledger totals vs manifest cost summary."""

    matched: bool
    ledger_list_usd: float
    ledger_list_inr: float
    ledger_cash_inr: float
    manifest_list_usd: float
    manifest_list_inr: float
    manifest_cash_inr: float
    drift_inr: float


def load_prices_table(prices_path: Path = Path("prices.yaml")) -> PricesTable:
    """Load dated Contract C5 list-price table."""
    raw = yaml.safe_load(prices_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Expected YAML mapping in {prices_path}")
    return PricesTable.model_validate(raw)


def load_spend_ledger(csv_path: Path) -> list[SpendLedgerEntry]:
    """Read spend.csv rows into validated SpendLedgerEntry objects."""
    if not csv_path.exists():
        return []
    entries: list[SpendLedgerEntry] = []
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            if not row:
                continue
            entries.append(
                SpendLedgerEntry(
                    date=row["date"],
                    repro_id=row["repro_id"],  # type: ignore[arg-type]
                    model_id=row["model_id"],
                    input_tokens=int(row["input_tokens"]),
                    cached_tokens=int(row["cached_tokens"]),
                    output_tokens=int(row["output_tokens"]),
                    gpu_hours=float(row["gpu_hours"]),
                    wall_minutes=float(row["wall_minutes"]),
                    list_cost_usd=float(row["list_cost_usd"]),
                    list_cost_inr=float(row["list_cost_inr"]),
                    cash_paid_inr=float(row["cash_paid_inr"]),
                    notes=row.get("notes", ""),
                )
            )
    return entries


def write_spend_ledger(entries: Sequence[SpendLedgerEntry], csv_path: Path) -> None:
    """Write validated SpendLedgerEntry rows deterministically to spend.csv."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "date",
        "repro_id",
        "model_id",
        "input_tokens",
        "cached_tokens",
        "output_tokens",
        "gpu_hours",
        "wall_minutes",
        "list_cost_usd",
        "list_cost_inr",
        "cash_paid_inr",
        "notes",
    ]
    with csv_path.open("w", encoding="utf-8", newline="\n") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for entry in entries:
            writer.writerow(entry.model_dump(mode="json"))


def price_ledger_entries(
    entries: Sequence[SpendLedgerEntry],
    prices: PricesTable,
) -> list[SpendLedgerEntry]:
    """Recompute list USD/INR on each spend entry from prices.yaml."""
    out: list[SpendLedgerEntry] = []
    for e in entries:
        usd, inr = prices.compute_cost(
            e.model_id,
            input_tokens=e.input_tokens,
            cached_tokens=e.cached_tokens,
            output_tokens=e.output_tokens,
            gpu_hours=e.gpu_hours,
        )
        out.append(e.model_copy(update={"list_cost_usd": usd, "list_cost_inr": inr}))
    return out


def reconcile_manifest_cost(
    manifest: ReproManifest,
    entries: Sequence[SpendLedgerEntry],
    *,
    tolerance_inr: float = 0.05,
) -> CostReconciliation:
    """Verify spend.csv entries for manifest.repro_id match manifest.cost totals."""
    repro_id: ReproId = manifest.repro_id
    filtered = [e for e in entries if e.repro_id == repro_id]
    if not filtered:
        matched = (
            manifest.cost.list_cost_inr <= tolerance_inr
            and manifest.cost.cash_paid_inr <= tolerance_inr
        )
        return CostReconciliation(
            matched=matched,
            ledger_list_usd=0.0,
            ledger_list_inr=0.0,
            ledger_cash_inr=0.0,
            manifest_list_usd=manifest.cost.list_cost_usd,
            manifest_list_inr=manifest.cost.list_cost_inr,
            manifest_cash_inr=manifest.cost.cash_paid_inr,
            drift_inr=round(manifest.cost.list_cost_inr, 6),
        )

    tot_usd = round(sum(e.list_cost_usd for e in filtered), 6)
    tot_inr = round(sum(e.list_cost_inr for e in filtered), 4)
    tot_cash = round(sum(e.cash_paid_inr for e in filtered), 4)
    drift = round(abs(tot_inr - manifest.cost.list_cost_inr), 6)
    cash_drift = round(abs(tot_cash - manifest.cost.cash_paid_inr), 6)
    matched = drift <= tolerance_inr and cash_drift <= tolerance_inr
    return CostReconciliation(
        matched=matched,
        ledger_list_usd=tot_usd,
        ledger_list_inr=tot_inr,
        ledger_cash_inr=tot_cash,
        manifest_list_usd=manifest.cost.list_cost_usd,
        manifest_list_inr=manifest.cost.list_cost_inr,
        manifest_cash_inr=manifest.cost.cash_paid_inr,
        drift_inr=drift,
    )
