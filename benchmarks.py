"""
Stage D - Benchmarks that help the customer improve
------------------------------------------------------------
Definition : Each tenant's key funnel/quality/speed numbers shown
             against a peer benchmark (same industry, k-anonymity floor
             applied so no benchmark can be reverse-engineered to one
             competitor), with an EXPLICIT RECOMMENDED ACTION attached
             to every gap - the study guide's pitfall list names
             "benchmarks with no recommended action" directly, so a
             benchmark number here without a paired action is treated
             as an incomplete deliverable, not a finished one.
Source     : funnel_events.csv, tenants.csv
Decision   : Any tenant below the peer benchmark on a metric gets a
             specific, config-linked action (drawing on Stage C's
             findings where applicable), not a generic "improve your
             funnel" note.
"""

import pandas as pd
import numpy as np

funnel = pd.read_csv("funnel_events.csv", parse_dates=["applied_at", "hired_at"])
tenants = pd.read_csv("tenants.csv")

K_MIN_TENANTS = 3  # same k-anonymity reasoning as any peer benchmark: a
                     # 2-tenant "industry average" is just one competitor's
                     # real number with a label on it

STAGE_ORDER = ["applied", "screened", "shortlisted", "interviewed", "hired"]

print("=" * 70)
print("STAGE D: ACTIONABLE BENCHMARKS")
print("=" * 70)


def tenant_metrics(tenant_id):
    t_funnel = funnel[funnel.tenant_id == tenant_id]
    counts = {s: t_funnel.final_stage.isin(STAGE_ORDER[i:]).sum() for i, s in enumerate(STAGE_ORDER)}
    hired = t_funnel[t_funnel.final_stage == "hired"]
    tth = (hired.hired_at - hired.applied_at).dt.total_seconds() / 86400
    return {
        "applied_to_screened": counts["screened"] / counts["applied"] if counts["applied"] else None,
        "shortlist_to_hire": counts["hired"] / counts["shortlisted"] if counts["shortlisted"] else None,
        "median_tth_days": tth.median() if len(tth) else None,
    }


metrics = tenants[["tenant_id", "industry"]].copy()
for col in ["applied_to_screened", "shortlist_to_hire", "median_tth_days"]:
    metrics[col] = metrics.tenant_id.apply(lambda tid: tenant_metrics(tid)[col])

print("\n--- Industry cohort sizes (k-anonymity check before publishing any benchmark) ---")
cohort_sizes = tenants.groupby("industry")["tenant_id"].nunique()
print(cohort_sizes.to_string())
safe_industries = cohort_sizes[cohort_sizes >= K_MIN_TENANTS].index.tolist()
print(f"\nIndustries clearing the k>={K_MIN_TENANTS} floor: {safe_industries}")

benchmarks = metrics[metrics.industry.isin(safe_industries)].groupby("industry")[
    ["applied_to_screened", "shortlist_to_hire", "median_tth_days"]
].median()
print(f"\n--- Peer benchmarks (industry median, safe cohorts only) ---")
print(benchmarks.round(3).to_string())


def recommend_action(tenant_id, metric, gap_direction):
    """Attach a specific action, not a generic one - pulls in the config
    knob most responsible where Stage C already identified it."""
    t = tenants[tenants.tenant_id == tenant_id].iloc[0]
    median_threshold = tenants.auto_reject_score_threshold.median()
    if metric == "applied_to_screened":
        # only point at the threshold if it's MEANINGFULLY above peer median -
        # flagging a tenant that's a rounding error above median as needing a
        # threshold cut isn't a real actionable insight, just noise
        if t.auto_reject_score_threshold > median_threshold + 0.05:
            return (f"Lower auto_reject_score_threshold from {t.auto_reject_score_threshold:.2f} "
                     f"toward the platform median ({median_threshold:.2f})")
        elif t.require_cover_letter:
            return "Drop the mandatory cover-letter requirement - largest single lever for this stage"
        elif t.n_custom_screening_questions > tenants.n_custom_screening_questions.median():
            return "Reduce number of custom screening questions toward the platform median"
        else:
            return "Screening rate is close to peers on every config knob - gap is likely candidate-pool quality, not config"
    elif metric == "shortlist_to_hire":
        return "Review interviewer feedback rubric - low conversion here usually means a shortlist quality issue, not a volume issue"
    elif metric == "median_tth_days":
        return "Audit interview scheduling turnaround - this is usually a process bottleneck, not a sourcing one"
    return "Review this metric with your account manager"


print("\n--- Per-tenant benchmark comparison with REQUIRED recommended action ---")
report_rows = []
for _, row in metrics[metrics.industry.isin(safe_industries)].iterrows():
    industry_bench = benchmarks.loc[row.industry]
    for metric in ["applied_to_screened", "shortlist_to_hire", "median_tth_days"]:
        if row[metric] is None:
            continue
        higher_is_better = metric != "median_tth_days"
        below_benchmark = (row[metric] < industry_bench[metric]) if higher_is_better \
            else (row[metric] > industry_bench[metric])
        if below_benchmark:
            action = recommend_action(row.tenant_id, metric, "below")
            report_rows.append({
                "tenant_id": row.tenant_id, "metric": metric,
                "tenant_value": round(row[metric], 2), "peer_benchmark": round(industry_bench[metric], 2),
                "recommended_action": action,
            })

report_df = pd.DataFrame(report_rows)
print(report_df.to_string(index=False))

n_with_no_action = report_df["recommended_action"].isna().sum()
print(f"\nEvery flagged gap has a recommended_action populated: "
      f"{'YES' if n_with_no_action == 0 else f'NO - {n_with_no_action} missing'}")
assert n_with_no_action == 0, "FAIL: a benchmark gap with no action is exactly the pitfall the study guide names"

report_df.to_csv("actionable_benchmarks.csv", index=False)
print("\nDECISION THIS FEEDS: this table is what an account manager hands to a")
print("customer in a renewal or QBR conversation - every gap comes with a next")
print("step already attached, not a number the customer has to interpret alone.")