"""
Stage A - design decisions
--------------------------------------------------------------------------------
DECISION 1: Automated periodic report vs. self-serve analytics portal.
CHOSEN: automated periodic report (this script's output).
REJECTED: self-serve portal.
WHY: a periodic report is a fixed, versioned artifact - when a customer
disputes a number, both sides are looking at the same static snapshot,
not a live query that could return a different answer five minutes
later depending on filters someone touched. A self-serve portal is a
better LONG-TERM product (and worth building eventually - flagged as a
real follow-up, not dismissed), but it needs its own access-control,
UI, and query-safety work that's out of scope for what a data analyst
can responsibly ship alone in this task. Renewal conversations run on
a fixed number both parties can point to, which is what a periodic
report gives you.

DECISION 2: Absolute metrics vs. benchmarked-against-peers metrics.
CHOSEN: both, shown together, not one or the other.
REJECTED: absolute-only.
WHY: "your time-to-hire is 19 days" tells a customer nothing about
whether that's good. "19 days, vs a 15-day industry benchmark" tells
them whether to be worried. Stage D builds the benchmark layer - Stage
B's job is to make sure the absolute numbers underneath it are honest
and traceable first, since a benchmark built on shaky absolute numbers
is worse than no benchmark at all.
"""

"""
Stage B - Enterprise-facing reporting (funnel, quality, time-to-hire, ROI)
--------------------------------------------------------------------------------
Definition : Four linked numbers a customer needs to judge value:
             - Funnel: conversion rate at each stage (applied -> screened
               -> shortlisted -> interviewed -> hired)
             - Quality: shortlist-to-hire conversion (a proxy for "are
               the people who get this far actually good fits")
             - Time-to-hire: applied_at to hired_at, for hired candidates
             - ROI: estimated value of hires made, against what the
               tenant paid for the platform that period
Source     : funnel_events.csv (final_stage per candidate, timestamps),
             tenants.csv (plan_cost_monthly_usd)
Decision   : This report is what the customer's renewal decision is
             based on - the study guide's brainstorm question "would
             this report make them renew?" is the bar every number here
             has to clear, not just technical correctness.
"""

import pandas as pd
import numpy as np

funnel = pd.read_csv("funnel_events.csv", parse_dates=["applied_at", "hired_at"])
tenants = pd.read_csv("tenants.csv")

STAGE_ORDER = ["applied", "screened", "shortlisted", "interviewed", "hired"]

print("=" * 70)
print("STAGE B: ENTERPRISE-FACING REPORT")
print("=" * 70)


def build_report(tenant_id):
    t_funnel = funnel[funnel.tenant_id == tenant_id]
    t_info = tenants[tenants.tenant_id == tenant_id].iloc[0]

    # --- funnel: count of candidates who REACHED each stage (>=) ---
    stage_reached_counts = {}
    for i, stage in enumerate(STAGE_ORDER):
        later_stages = STAGE_ORDER[i:]
        stage_reached_counts[stage] = t_funnel.final_stage.isin(later_stages).sum()

    n_applied = stage_reached_counts["applied"]

    # --- quality proxy: shortlist -> hire conversion ---
    n_shortlisted = stage_reached_counts["shortlisted"]
    n_hired = stage_reached_counts["hired"]
    quality_conversion = n_hired / n_shortlisted if n_shortlisted else None

    # --- time to hire ---
    hired = t_funnel[t_funnel.final_stage == "hired"]
    tth_days = (hired.hired_at - hired.applied_at).dt.total_seconds() / 86400

    # --- ROI: crude but defensible estimate. Value per hire is stated as an
    # explicit assumption (not invented per-tenant), so the calc is
    # auditable, not a black box ---
    ASSUMED_VALUE_PER_HIRE_USD = 4500  # stated assumption: avg recruiter-hours
                                          # saved x blended hourly cost, documented
                                          # here rather than buried in the formula
    n_months_observed = 2  # matches the ~60-day simulation window
    total_platform_cost = t_info.plan_cost_monthly_usd * n_months_observed
    total_hire_value = n_hired * ASSUMED_VALUE_PER_HIRE_USD
    roi_pct = (total_hire_value - total_platform_cost) / total_platform_cost * 100 if total_platform_cost else None

    return {
        "tenant_id": tenant_id,
        "funnel": stage_reached_counts,
        "quality_shortlist_to_hire": quality_conversion,
        "median_time_to_hire_days": round(tth_days.median(), 1) if len(tth_days) else None,
        "n_hires": n_hired,
        "platform_cost_usd": total_platform_cost,
        "estimated_hire_value_usd": total_hire_value,
        "roi_pct": round(roi_pct, 0) if roi_pct is not None else None,
    }


print("\n--- Full report for one tenant (T00), as the customer would see it ---")
r = build_report("T00")
print(f"Tenant: {r['tenant_id']}")
print(f"\nFUNNEL (candidates reaching each stage):")
for stage in STAGE_ORDER:
    print(f"  {stage:14s}: {r['funnel'][stage]}")
print(f"\nQUALITY (shortlist -> hire conversion): "
      f"{r['quality_shortlist_to_hire']:.1%}" if r['quality_shortlist_to_hire'] else "  n/a")
print(f"TIME-TO-HIRE (median, hired candidates): {r['median_time_to_hire_days']} days")
print(f"\nROI:")
print(f"  Hires made: {r['n_hires']}")
print(f"  Platform cost (2mo): ${r['platform_cost_usd']:,}")
print(f"  Estimated hire value (@ ${4500}/hire, stated assumption): ${r['estimated_hire_value_usd']:,}")
print(f"  ROI: {r['roi_pct']:+.0f}%")

print("\n--- Sanity check: funnel counts must be strictly non-increasing down the stages ---")
for stage_a, stage_b in zip(STAGE_ORDER[:-1], STAGE_ORDER[1:]):
    ok = r["funnel"][stage_a] >= r["funnel"][stage_b]
    print(f"  {stage_a} ({r['funnel'][stage_a]}) >= {stage_b} ({r['funnel'][stage_b]}): "
          f"{'OK' if ok else 'BROKEN - investigate funnel logic'}")

print("\n--- All-tenant summary (for reconciliation / spot-checking) ---")
all_reports = [build_report(tid) for tid in tenants.tenant_id]
summary = pd.DataFrame([{
    "tenant_id": r["tenant_id"], "n_applied": r["funnel"]["applied"],
    "n_hired": r["n_hires"], "roi_pct": r["roi_pct"],
    "median_tth_days": r["median_time_to_hire_days"],
} for r in all_reports])
print(summary.to_string(index=False))
summary.to_csv("all_tenant_reports_summary.csv", index=False)