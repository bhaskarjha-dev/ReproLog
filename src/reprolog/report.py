"""TMLR Reproducibility Certification report renderer and deterministic SVG plot generator."""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from reprolog.links import build_pinned_repo_url, is_valid_pinned_sha
from reprolog.manifest import PreRegistrationStatus
from reprolog.schemas import (
    ClaimVerdict,
    ReproC2Results,
    ReproManifest,
)

plt.rcParams["svg.hashsalt"] = "reprolog-v1"
plt.rcParams["font.family"] = "DejaVu Sans"

REPORT_FILENAMES: dict[str, str] = {
    "holdout": "holdout.md",
    "kramak_bench": "kramak-bench.md",
    "probescope": "probescope.md",
}

_VERDICT_COLORS = {
    "replicated": "#1b7f4b",
    "gap-explained": "#b86b00",
    "not_replicated": "#b3261e",
}


def _clean_prose(text: str) -> str:
    return text.replace("\u2014", "-").replace("\u2192", "to").replace(" -> ", " to ")


def render_tmlr_report(
    manifest: ReproManifest,
    result: ReproC2Results,
    pre_reg: PreRegistrationStatus,
    *,
    svg_rel_prefix: str = "assets",
) -> str:
    """Render a TMLR Reproducibility Certification Markdown report."""
    host_is_sha = is_valid_pinned_sha(manifest.pinned_commit)
    prereg_is_sha = is_valid_pinned_sha(manifest.pre_reg_commit_sha)
    host_repo_ref = (
        f"[`{manifest.host_repo}`]({build_pinned_repo_url(manifest.host_repo_url, manifest.pinned_commit)})"
        if host_is_sha
        else f"`{manifest.host_repo}` ({manifest.host_repo_url}, working tree `{manifest.pinned_commit}`)"
    )
    prereg_ref = (
        f"[`{manifest.pre_reg_commit_sha}`]({build_pinned_repo_url(manifest.host_repo_url, manifest.pre_reg_commit_sha)})"
        if prereg_is_sha
        else f"`{manifest.pre_reg_commit_sha}`"
    )
    total_dev = sum(abs(d.measured_delta) for d in manifest.deviations)

    lines: list[str] = [
        f"# TMLR Reproducibility Certification Report: {manifest.paper_title} ({manifest.paper_arxiv})",
        "",
        "## 1. Metadata and Provenance",
        "",
        f"- **Target Paper:** {manifest.paper_title} (`{manifest.paper_arxiv}`)",
        f"- **Host Repository:** {host_repo_ref}",
        f"- **Pinned Host Commit:** `{manifest.pinned_commit}`",
        f"- **Pre-Registration Commit:** {prereg_ref}",
        f"- **Pre-Registration Timestamp:** `{manifest.pre_registered_at}` (First Run: `{manifest.first_run_started_at}`)",
        f"- **Protocol Lock (`PROTOCOL.md` SHA-256):** `{manifest.protocol_sha256}`",
        f"- **Claims/Tolerance Digest:** `{pre_reg.claims_tolerance_sha256}`",
        f"- **Pre-Registration Verification:** `{pre_reg.verified}` (`{pre_reg.mode}`)",
        f"- **Verification Level:** `{manifest.verification_level}`",
        f"- **Overall Reproduction Verdict:** `{result.overall_verdict}`",
        f"- **One-Command Rerun:** `{manifest.repro_command}`",
        "",
        "## 2. Abstract and Reproducibility Summary",
        "",
        (
            f"This report evaluates `{manifest.paper_arxiv}` inside `{manifest.host_repo}` under the shared "
            f"`PROTOCOL.md` (`v{manifest.protocol_version}`) methodology. Across {len(result.claim_verdicts)} "
            f"pre-registered primary claims, the aggregate verdict is `{result.overall_verdict}` at verification "
            f"level `{manifest.verification_level}`. Logged configuration and setup deviations total "
            f"{total_dev:.4f} in absolute measured metric impact across {len(manifest.deviations)} documented "
            f"entries ({result.undocumented_deviations_count} undocumented). The pre-registered failing-capable "
            f"extension (`{manifest.extension.extension_id}`) completed with outcome `passed={manifest.extension.passed}`."
        ),
        "",
        "| Claim ID | Metric | Observed [95% CI] | n | Rule | Reference / Band | Verdict |",
        "|---|---|---|---:|---|---|---|",
    ]

    for claim, cv in zip(manifest.claims, result.claim_verdicts, strict=True):
        ci_txt = f"{cv.observed:.4f} [{cv.ci_low:.4f}, {cv.ci_high:.4f}]"
        op = claim.tolerance.bound_operator
        if cv.tolerance_kind == "threshold":
            bound = (
                cv.reference_value + cv.tolerance_band
                if op == "le"
                else cv.reference_value - cv.tolerance_band
            )
            cmp_sym = "<=" if op == "le" else ">="
            ref_txt = f"{cmp_sym} {bound:.4f} (ref {cv.reference_value:.4f}, slack {cv.tolerance_band:.4f})"
        elif cv.tolerance_kind == "null":
            ref_txt = (
                f"<= {cv.tolerance_band:.4f} (paper {cv.reference_value:.4f})"
                if op == "le"
                else f"within [-{cv.tolerance_band:.4f}, +{cv.tolerance_band:.4f}]"
            )
        else:
            ref_txt = f"{cv.reference_value:.4f} (+/- {cv.tolerance_band:.4f})"
        lines.append(
            f"| `{cv.claim_id}` | `{cv.metric}` | {ci_txt} | {cv.n} | `{cv.tolerance_kind}` | "
            f"{ref_txt} | `{cv.verdict}` |"
        )

    lines.extend(
        [
            "",
            "## 3. Scope of Reproducibility and Pre-Registered Claims",
            "",
            "All claims, metrics, directions, and tolerance rules were locked prior to measurement:",
            "",
        ]
    )
    for claim, cv in zip(manifest.claims, result.claim_verdicts, strict=True):
        lines.append(
            f"- **`{claim.claim_id}` ({claim.metric}, `n={claim.n}`, `seed={claim.seed}`, `{cv.ci_method}`):** "
            f"{_clean_prose(claim.summary)} Expected direction: `{claim.expected_direction}`; "
            f"tolerance `{claim.tolerance.kind}` (reference `{claim.tolerance.reference_value:.4f}`, "
            f"band `{claim.tolerance.tolerance_band:.4f}`, operator `{claim.tolerance.bound_operator}`)."
        )

    lines.extend(
        [
            "",
            "## 4. Genuine Re-Implementation Architecture",
            "",
            "Host components re-implemented from paper specifications without blind script re-execution:",
            "",
            "| Host Module | Paper Component | Re-Implementation Notes |",
            "|---|---|---|",
        ]
    )
    for note in manifest.reimplementation_notes:
        if host_is_sha:
            mod_link = build_pinned_repo_url(
                manifest.host_repo_url, manifest.pinned_commit, note.module_path
            )
            mod_cell = f"[`{note.module_path}`]({mod_link})"
        else:
            mod_cell = f"`{note.module_path}` (`{manifest.pinned_commit}`)"
        lines.append(
            f"| {mod_cell} | {_clean_prose(note.paper_component)} | {_clean_prose(note.notes)} |"
        )

    lines.extend(
        [
            "",
            "## 5. Methodology Deviations and Measured Effects",
            "",
            f"Undocumented configuration diffs: `{result.undocumented_deviations_count}`. "
            "Every departure between the original paper setup and the host environment records its "
            "measured effect and 95% confidence interval:",
            "",
            "| Deviation ID | Parameter | Paper Setup | Host Setup | Measured Delta [95% CI] | Rationale |",
            "|---|---|---|---|---|---|",
        ]
    )
    for dev in manifest.deviations:
        lines.append(
            f"| `{dev.deviation_id}` | `{dev.parameter}` | {_clean_prose(dev.paper_val)} | "
            f"{_clean_prose(dev.repro_val)} | {dev.measured_delta:+.4f} [{dev.ci_low:+.4f}, {dev.ci_high:+.4f}] | "
            f"{_clean_prose(dev.rationale)} |"
        )

    lines.extend(
        [
            "",
            "## 6. Main Results and Statistical Verdicts",
            "",
        ]
    )
    for cv in result.claim_verdicts:
        lines.append(
            f"- **`{cv.claim_id}` (`{cv.verdict}`):** Observed `{cv.observed:.4f}` "
            f"(95% `{cv.ci_method}` CI `[{cv.ci_low:.4f}, {cv.ci_high:.4f}]`, `n={cv.n}`). "
            f"{_clean_prose(cv.rationale)}"
        )
    lines.extend(
        [
            "",
            f"![Verdict Forest Plot]({svg_rel_prefix}/verdict_forest.svg)",
            "",
            "## 7. Failing-Capable Extension Result",
            "",
            f"- **Extension ID:** `{manifest.extension.extension_id}`",
            f"- **Title:** {_clean_prose(manifest.extension.title)}",
            f"- **Falsification Criterion:** {_clean_prose(manifest.extension.falsification_criterion)}",
            (
                f"- **Measured Outcome:** `{manifest.extension.metric_name} = {manifest.extension.observed:.4f}` "
                f"[{manifest.extension.ci_low:.4f}, {manifest.extension.ci_high:.4f}] (`n={manifest.extension.n}`, "
                f"`passed={manifest.extension.passed}`)"
            ),
            f"- **Interpretation:** {_clean_prose(manifest.extension.summary)}",
            "",
            "## 8. Cost and Compute Ledger",
            "",
            f"- **Price Table Date:** `{manifest.cost.price_table_date}`",
            f"- **Hardware Profile:** {_clean_prose(manifest.cost.hardware_profile)}",
            f"- **Resolved Models:** {', '.join(f'`{m}`' for m in manifest.cost.resolved_models)}",
            f"- **List-Price Equivalent:** USD `{manifest.cost.list_cost_usd:.4f}` / INR `{manifest.cost.list_cost_inr:.2f}`",
            f"- **Actual Cash Paid:** INR `{manifest.cost.cash_paid_inr:.2f}`",
            f"- **Wall Time / GPU Hours:** `{manifest.cost.wall_minutes:.2f}` min / `{manifest.cost.gpu_hours:.4f}` GPU-h",
            "",
            "## 9. Threats to Validity and Non-Claims
",
            "",
            (
                "- Results apply strictly to the evaluated datasets, models, seeds, and host commit referenced "
                "above; broader generalization outside these cells is not claimed."
            ),
            (
                "- Entries tagged `v0` indicate deterministic offline fixture/replay or partial local baselines "
                "prior to full `V1` credentialed execution."
            ),
            (
                "- No external journal reproducibility-track submission or review outcome is claimed unless "
                "independently published and linked."
            ),
            "",
        ]
    )
    return "\n".join(lines)


def generate_svg_plots(
    pairs: Sequence[tuple[ReproManifest, ReproC2Results]],
    assets_dir: Path,
) -> list[Path]:
    """Generate deterministic vector SVG plots under reports/assets/."""
    assets_dir.mkdir(parents=True, exist_ok=True)
    generated: list[Path] = []

    # 1. Verdict forest plot across all claims (one scaled axis per claim so pp and [0,1] rates remain legible)
    rows: list[tuple[str, ClaimVerdict]] = []
    for manifest, res in pairs:
        for cv in res.claim_verdicts:
            rows.append((f"{manifest.repro_id}:{cv.claim_id}", cv))

    n_rows = max(1, len(rows))
    fig, axes = plt.subplots(
        nrows=n_rows,
        ncols=1,
        figsize=(9.2, max(4.2, 0.72 * n_rows + 1.2)),
        squeeze=False,
    )
    for row_idx, (label, cv) in enumerate(rows):
        ax = axes[row_idx][0]
        color = _VERDICT_COLORS.get(cv.verdict, "#333333")
        err_low = max(0.0, cv.observed - cv.ci_low)
        err_high = max(0.0, cv.ci_high - cv.observed)
        band_low = cv.reference_value - cv.tolerance_band
        band_high = cv.reference_value + cv.tolerance_band

        x_lo = min(cv.ci_low, band_low, cv.observed)
        x_hi = max(cv.ci_high, band_high, cv.observed)
        span = max(0.15, x_hi - x_lo)
        pad_left = 0.08 * span
        pad_right = 0.34 * span

        ax.axvspan(band_low, band_high, color="#cbd5e1", alpha=0.45, zorder=1)
        ax.axvline(cv.reference_value, color="#475569", linestyle="--", linewidth=1.0, zorder=2)
        ax.errorbar(
            cv.observed,
            0.0,
            xerr=[[err_low], [err_high]],
            fmt="o",
            color=color,
            ecolor=color,
            elinewidth=2.2,
            capsize=4,
            markersize=6.5,
            zorder=4,
        )
        ax.text(
            x_hi + 0.04 * span,
            0.0,
            f"{cv.verdict}  {cv.observed:.3f} [{cv.ci_low:.3f}, {cv.ci_high:.3f}]",
            va="center",
            ha="left",
            fontsize=8.2,
            color=color,
            fontweight="bold",
        )
        ax.set_xlim(x_lo - pad_left, x_hi + pad_right)
        ax.set_ylim(-0.6, 0.6)
        ax.set_yticks([0.0])
        ax.set_yticklabels([f"{label}\n({cv.metric})"], fontsize=8.0)
        ax.tick_params(axis="x", labelsize=7.5)
        ax.grid(axis="x", linestyle=":", alpha=0.4)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    axes[0][0].set_title(
        "ReproLog Claims: Observed Estimates, 95% CIs, and Tolerance Bands (gray = band, dashed = ref)",
        fontsize=10.0,
    )
    axes[-1][0].set_xlabel("Metric Value (per-claim native units)")
    fig.tight_layout(h_pad=0.65)
    forest_path = assets_dir / "verdict_forest.svg"
    fig.savefig(forest_path, format="svg", metadata={"Date": None})
    plt.close(fig)
    generated.append(forest_path)

    # 2. Deviation magnitude & cost summary bar chart
    fig2, (ax_dev, ax_cost) = plt.subplots(1, 2, figsize=(9.0, 3.6))
    names = [m.repro_id for m, _ in pairs]
    dev_totals = [r.deviations_measured_total_delta for _, r in pairs]
    list_inrs = [m.cost.list_cost_inr for m, _ in pairs]
    cash_inrs = [m.cost.cash_paid_inr for m, _ in pairs]

    ax_dev.bar(names, dev_totals, color=["#2563eb", "#0f766e", "#7c3aed"][: len(names)])
    ax_dev.set_title("Sum of Absolute Deviation Deltas")
    ax_dev.set_ylabel("Total |Delta|")
    ax_dev.grid(axis="y", linestyle=":", alpha=0.4)

    x_idx = list(range(len(names)))
    width = 0.35
    ax_cost.bar(
        [x - width / 2 for x in x_idx], list_inrs, width=width, label="List INR", color="#0284c7"
    )
    ax_cost.bar(
        [x + width / 2 for x in x_idx], cash_inrs, width=width, label="Cash INR", color="#16a34a"
    )
    ax_cost.set_xticks(x_idx)
    ax_cost.set_xticklabels(names)
    ax_cost.set_title("Compute Cost: List Price vs Cash Paid")
    ax_cost.set_ylabel("INR")
    ax_cost.legend(fontsize=8)
    ax_cost.grid(axis="y", linestyle=":", alpha=0.4)

    fig2.tight_layout()
    dev_cost_path = assets_dir / "deviations_cost_summary.svg"
    fig2.savefig(dev_cost_path, format="svg", metadata={"Date": None})
    plt.close(fig2)
    generated.append(dev_cost_path)

    return generated


def render_aggregate_report(
    pairs: Sequence[tuple[ReproManifest, ReproC2Results]],
) -> str:
    """Render docs/report.md summarizing all three hosted reproductions."""
    lines: list[str] = [
        "# ReproLog Summary Report",
        "",
        "Consolidated TMLR-format reproducibility status across Holdout, Kramak Bench, and ProbeScope.",
        "",
        "| Reproduction | Paper | Host Commit | Level | Overall Verdict | Extension Outcome | List INR / Cash INR | Report |",
        "|---|---|---|---|---|---|---:|---|",
    ]
    for manifest, res in pairs:
        rep_file = REPORT_FILENAMES[manifest.repro_id]
        short_sha = (
            manifest.pinned_commit[:12]
            if not manifest.pinned_commit.startswith("uncommitted-")
            else manifest.pinned_commit
        )
        cost_txt = f"{manifest.cost.list_cost_inr:.2f} / {manifest.cost.cash_paid_inr:.2f}"
        ext_txt = f"{manifest.extension.extension_id}: {manifest.extension.observed:.3f} (passed={manifest.extension.passed})"
        lines.append(
            f"| `{manifest.repro_id}` | `{manifest.paper_arxiv}` | `{short_sha}` | "
            f"`{manifest.verification_level}` | `{res.overall_verdict}` | {ext_txt} | {cost_txt} | "
            f"[{rep_file}](../reports/{rep_file}) |"
        )

    lines.extend(
        [
            "",
            "![ReproLog Verdict Forest](../reports/assets/verdict_forest.svg)",
            "",
            "![ReproLog Deviations and Cost](../reports/assets/deviations_cost_summary.svg)",
            "",
            "## Explicit Non-Claims",
            "",
            "- Replications verify pre-registered cells and logged host setups; universal scale generalization is not claimed.",
            "- No un-submitted or un-accepted journal reproducibility track outcome is claimed.",
            "- ReproLog itself is built with `AGENTS.md`, ADRs, and deterministic tests without any `Kramak` workflow dependency.",
            "",
        ]
    )
    return "\n".join(lines)
