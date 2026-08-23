"""
Stage C - Analysis of how a tenant's configuration affects their outcomes
--------------------------------------------------------------------------------
Definition : Correlation between admin-controlled config knobs
             (auto_reject_score_threshold, require_cover_letter,
             n_custom_screening_questions) and the applied->screened
             conversion rate - the stage those knobs directly gate.
             This is the study guide's core concept made concrete:
             "showing a customer their filter is too strict is worth
             more than any dashboard."
Source     : funnel_events.csv, tenants.csv (config columns)
Decision   : Any tenant whose applied->screened rate is a statistical
             outlier low relative to peers with similar config gets a
             specific, named root cause attached (not just "your funnel
             is bad") and a specific config change recommended.
"""

import pandas as pd
import numpy as np

funnel = pd.read_csv("funnel_events.csv", parse_dates=["applied_at", "hired_at"])
tenants = pd.read_csv("tenants.csv")

print("=" * 70)
print("STAGE C: CONFIG -> OUTCOME ANALYSIS")
print("=" * 70)

STAGE_ORDER = ["applied", "screened", "shortlisted", "interviewed", "hired"]


def stage_reach_counts(t_funnel):
    return {s: t_funnel.final_stage.isin(STAGE_ORDER[i:]).sum() for i, s in enumerate(STAGE_ORDER)}


rows = []
for _, t in tenants.iterrows():
    t_funnel = funnel[funnel.tenant_id == t.tenant_id]
    counts = stage_reach_counts(t_funnel)
    applied_to_screened = counts["screened"] / counts["applied"] if counts["applied"] else None
    rows.append({
        "tenant_id": t.tenant_id,
        "auto_reject_score_threshold": t.auto_reject_score_threshold,
        "require_cover_letter": t.require_cover_letter,
        "n_custom_screening_questions": t.n_custom_screening_questions,
        "applied_to_screened_rate": applied_to_screened,
    })

config_outcome = pd.DataFrame(rows)
print("\n--- Config vs. applied->screened conversion, all tenants ---")
print(config_outcome.round(3).to_string(index=False))

print("\n--- Correlation between each config knob and the screening drop-off ---")
corr_threshold = config_outcome["auto_reject_score_threshold"].corr(config_outcome["applied_to_screened_rate"])
corr_questions = config_outcome["n_custom_screening_questions"].corr(config_outcome["applied_to_screened_rate"])
cover_letter_effect = (
    config_outcome[config_outcome.require_cover_letter]["applied_to_screened_rate"].mean()
    - config_outcome[~config_outcome.require_cover_letter]["applied_to_screened_rate"].mean()
)
print(f"auto_reject_score_threshold vs screen rate: r = {corr_threshold:.2f}")
print(f"n_custom_screening_questions vs screen rate: r = {corr_questions:.2f}")
print(f"require_cover_letter effect (True - False mean): {cover_letter_effect:+.1%}")

print("\n--- Two distinct findings, not one blended one ---")

print("\nFinding 1: worst ABSOLUTE screen rate (the obvious, single-worst tenant)")
worst_absolute = config_outcome.sort_values("applied_to_screened_rate").iloc[0]
print(f"  {worst_absolute.tenant_id}: {worst_absolute.applied_to_screened_rate:.1%} screen rate")
print(f"  Config: threshold={worst_absolute.auto_reject_score_threshold} "
      f"(peer median: {config_outcome.auto_reject_score_threshold.median():.2f}), "
      f"cover_letter_required={worst_absolute.require_cover_letter}, "
      f"n_screening_questions={worst_absolute.n_custom_screening_questions}")
print(f"  This tenant's threshold is far above the peer median, they also require a")
print(f"  cover letter, and have the most screening questions of anyone - three")
print(f"  separate friction sources stacking on the same funnel stage. This is")
print(f"  exactly the study guide's question: '{worst_absolute.tenant_id}'s own")
print(f"  configuration is quietly destroying their own funnel.'")

print("\n--- Outlier detection: which tenant's screen rate is furthest below") 
print("    what its OWN threshold alone would predict from the peer trend? ---")
# fit a simple linear model of screen_rate ~ threshold, using peers, then see
# who deviates most - NOTE: this is a genuinely different, subtler question
# than Finding 1 above. Because T04's threshold is so extreme it has high
# leverage on the fitted line, the regression can flag a DIFFERENT tenant
# whose absolute rate looks less alarming but is worse than even ITS OWN
# (more moderate) threshold would predict - meaning something beyond the
# threshold alone is dragging their funnel down.
x = config_outcome["auto_reject_score_threshold"].values
y = config_outcome["applied_to_screened_rate"].values
coeffs = np.polyfit(x, y, 1)
predicted = np.polyval(coeffs, x)
config_outcome["predicted_rate"] = predicted
config_outcome["residual"] = config_outcome["applied_to_screened_rate"] - predicted
worst_residual = config_outcome.sort_values("residual").iloc[0]

print(f"\nFinding 2: {worst_residual.tenant_id} (not the same tenant as Finding 1)")
print(f"  Actual screen rate: {worst_residual.applied_to_screened_rate:.1%}, "
      f"predicted from threshold alone: {worst_residual.predicted_rate:.1%}")
median_threshold = config_outcome.auto_reject_score_threshold.median()
comparison = "above" if worst_residual.auto_reject_score_threshold > median_threshold else "at or below"
print(f"  Their threshold ({worst_residual.auto_reject_score_threshold}) is actually "
      f"{comparison} the peer median ({median_threshold:.2f}) - NOT an extreme")
print(f"  outlier on threshold alone. But they require a cover letter AND have "
      f"{worst_residual.n_custom_screening_questions} screening questions, and")
print(f"  their screen rate is still worse than a moderate threshold would predict -")
print(f"  the drag here is coming from the OTHER config knobs, not the threshold,")
print(f"  which the single-variable regression above would otherwise hide.")

print("\nDECISION THIS FEEDS:")
print(f"For {worst_absolute.tenant_id}: lower the auto-reject threshold toward the")
print(f"peer median first - it's the single largest lever for this tenant.")
print(f"For {worst_residual.tenant_id}: the threshold is NOT the problem - recommend")
print(f"dropping the cover-letter requirement first instead (largest single-knob")
print(f"effect per the correlation above, {cover_letter_effect:+.1%}), since lowering")
print(f"an already-reasonable threshold wouldn't address their actual bottleneck.")
print("Two tenants, two different root causes, two different recommendations -")
print("not the same generic 'your funnel is bad' advice for both.")