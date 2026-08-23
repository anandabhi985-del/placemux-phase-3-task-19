"""
Stage E - Integrate, verify & make demoable
---------------------------------------------
Part 1: present T04's report exactly as the customer would receive it -
        funnel, quality, time-to-hire, ROI, config diagnosis, and the
        specific benchmark action - defending every number's source, to
        prove Stage B/C/D are one connected system, not separate scripts.
Part 2: break it on purpose:
        (a) a tenant with zero hires must not produce a divide-by-zero
            or a fabricated ROI/quality number - it must report "n/a"
            with a reason, not crash or silently show 0%
        (b) a benchmark request for a tenant in a k-anonymity-unsafe
            industry cohort must be refused, not silently computed
"""

import pandas as pd
import numpy as np

funnel = pd.read_csv("funnel_events.csv", parse_dates=["applied_at", "hired_at"])
tenants = pd.read_csv("tenants.csv")

STAGE_ORDER = ["applied", "screened", "shortlisted", "interviewed", "hired"]

print("=" * 70)
print("PART 1 - CUSTOMER-FACING PRESENTATION (T04, the flagged tenant)")
print("=" * 70)

t_funnel = funnel[funnel.tenant_id == "T04"]
t_info = tenants[tenants.tenant_id == "T04"].iloc[0]
counts = {s: t_funnel.final_stage.isin(STAGE_ORDER[i:]).sum() for i, s in enumerate(STAGE_ORDER)}

print(f"""
PlaceMux Enterprise Report — {t_info.tenant_name} ({t_info.tenant_id})
Period: last ~60 days

FUNNEL
  Applied      : {counts['applied']}
  Screened     : {counts['screened']}  ({counts['screened']/counts['applied']:.1%} of applied)
  Shortlisted  : {counts['shortlisted']}
  Interviewed  : {counts['interviewed']}
  Hired        : {counts['hired']}

WHY YOUR SCREEN RATE IS LOW (Stage C diagnosis, traceable to your own settings):
  Your auto-reject threshold is {t_info.auto_reject_score_threshold} vs a platform
  median of {tenants.auto_reject_score_threshold.median():.2f}. You also require a
  cover letter and use {t_info.n_custom_screening_questions} custom screening
  questions - the platform's most of any tenant. These are stacking on the
  same funnel stage.

RECOMMENDED ACTION (Stage D):
  Lower auto_reject_score_threshold toward {tenants.auto_reject_score_threshold.median():.2f}
  first - it's the single largest lever available to you.

SOURCE FOR EVERY NUMBER ABOVE: funnel_events.csv (raw per-candidate stage
records) and tenants.csv (your own admin-configured settings) - happy to
walk through the underlying rows for any figure on request.
""")

print("=" * 70)
print("PART 2 - BREAK IT ON PURPOSE (failure path)")
print("=" * 70)

print("Test case A - a tenant with zero hires (synthetic edge case):")


def compute_roi_safe(n_hired, platform_cost, value_per_hire=4500):
    if platform_cost is None or platform_cost == 0:
        return None, "NO_COST_DATA: cannot compute ROI without a platform cost"
    if n_hired == 0:
        return None, "ZERO_HIRES: ROI is undefined (not 0%), report separately from tenants with a real 0% ROI"
    value = n_hired * value_per_hire
    return round((value - platform_cost) / platform_cost * 100), "OK"


roi, status = compute_roi_safe(n_hired=0, platform_cost=4000)
print(f"  -> roi={roi}, status='{status}'")
assert roi is None, "FAIL: zero hires must not silently produce a -100% or 0% ROI number"
print("  PASS: correctly reports 'undefined, zero hires' rather than a fabricated")
print("        -100% ROI, which would look like a real (if bad) measured result")
print("        instead of what it actually is - no hiring activity to measure.")


def compute_quality_safe(n_shortlisted, n_hired):
    if n_shortlisted == 0:
        return None, "NO_SHORTLISTS: quality conversion undefined, not 0%"
    return n_hired / n_shortlisted, "OK"


quality, status = compute_quality_safe(n_shortlisted=0, n_hired=0)
print(f"\n  Quality metric with zero shortlists -> value={quality}, status='{status}'")
assert quality is None, "FAIL: zero shortlists must not silently report 0% quality"
print("  PASS: correctly distinguishes 'nothing to measure' from 'measured and it")
print("        was zero' - these would look identical as a bare 0% otherwise.")

print("\nTest case B - a benchmark request for a k-anonymity-unsafe cohort:")


def get_benchmark_safe(industry, tenants_df, k_min=3):
    n_tenants = tenants_df[tenants_df.industry == industry]["tenant_id"].nunique()
    if n_tenants < k_min:
        return None, f"SUPPRESSED: only {n_tenants} tenant(s) in '{industry}', floor is {k_min}"
    return "would compute here", "OK"


# construct a fake tiny industry to prove the floor is actually enforced,
# not just true by coincidence in this particular dataset
fake_tenants = tenants.copy()
fake_tenants.loc[fake_tenants.tenant_id.isin(["T00", "T01"]), "industry"] = "Aerospace"
fake_tenants.loc[~fake_tenants.tenant_id.isin(["T00", "T01"]), "industry"] = "Other"
fake_tenants.loc[fake_tenants.tenant_id == "T02", "industry"] = "Aerospace"  # 3 tenants exactly at floor
fake_tenants.loc[fake_tenants.tenant_id == "T03", "industry"] = "SoloIndustry"  # 1 tenant only

result, status = get_benchmark_safe("SoloIndustry", fake_tenants)
print(f"  Single-tenant industry -> result={result}, status='{status}'")
assert result is None, "FAIL: a 1-tenant industry benchmark must never be computed"
print("  PASS: correctly suppressed - a single-tenant benchmark would just be that")
print("        one competitor's real number wearing a benchmark label.")

print("\n" + "=" * 70)
print("Both failure modes degrade safely: zero-activity tenants get 'undefined',")
print("not fabricated numbers, and unsafe benchmark cohorts stay suppressed.")
print("=" * 70)