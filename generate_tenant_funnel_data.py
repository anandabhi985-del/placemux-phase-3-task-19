"""
Illustrative enterprise tenant + funnel dataset generator
-----------------------------------------------------------
No production data access is available for this task, so this is a
small, clearly-labeled illustrative dataset, used only to demonstrate the
enterprise-reporting / config-outcome / benchmarking pipeline end-to-end.
Numbers are placeholders, not a claim about any real PlaceMux customer.

Simulates several enterprise tenants, each with their own admin-configured
settings (auto-reject score threshold, whether a cover letter is
required, number of custom screening questions), and a hiring funnel
(applied -> screened -> shortlisted -> interviewed -> hired) whose
conversion rates are influenced by those settings.

One tenant (T04) is DELIBERATELY given a self-sabotaging config (a very
high auto-reject threshold + a mandatory cover letter) so Stage C's
config-outcome analysis has a real, findable problem to surface - the
exact "is their own configuration quietly destroying their funnel?"
question the study guide names directly.
"""

import pandas as pd
import numpy as np

np.random.seed(19)

tenants = pd.DataFrame({
    "tenant_id": [f"T{i:02d}" for i in range(10)],
    "tenant_name": [f"Enterprise-{chr(65+i)}" for i in range(10)],
    "industry": (["Tech"] * 4 + ["Retail"] * 3 + ["Healthcare"] * 3),
    "plan_cost_monthly_usd": np.random.choice([2000, 3500, 5000], 10, p=[0.3, 0.4, 0.3]),
    # config knobs an admin actually controls
    "auto_reject_score_threshold": np.round(np.random.uniform(0.25, 0.55, 10), 2),
    "require_cover_letter": np.random.choice([True, False], 10, p=[0.3, 0.7]),
    "n_custom_screening_questions": np.random.randint(0, 5, 10),
})
# T04: deliberately self-sabotaging config, per the generator's stated purpose
tenants.loc[tenants.tenant_id == "T04", "auto_reject_score_threshold"] = 0.82
tenants.loc[tenants.tenant_id == "T04", "require_cover_letter"] = True
tenants.loc[tenants.tenant_id == "T04", "n_custom_screening_questions"] = 6

funnel_rows = []
sim_start = pd.Timestamp("2026-05-01")

for _, t in tenants.iterrows():
    n_jobs = np.random.randint(8, 20)
    for j in range(n_jobs):
        job_id = f"{t.tenant_id}-J{j:02d}"
        posted_at = sim_start + pd.Timedelta(days=int(np.random.randint(0, 60)))
        n_applicants = np.random.randint(15, 60)

        # friction from config: higher auto-reject threshold and requiring a
        # cover letter both reduce applied->screened conversion; extra
        # screening questions add a smaller additional drag
        base_screen_rate = 0.75
        threshold_drag = (t.auto_reject_score_threshold - 0.4) * 0.9  # >0 drags rate down
        cover_letter_drag = 0.12 if t.require_cover_letter else 0.0
        question_drag = t.n_custom_screening_questions * 0.02
        screen_rate = np.clip(base_screen_rate - threshold_drag - cover_letter_drag - question_drag, 0.05, 0.95)

        shortlist_rate = np.clip(np.random.normal(0.35, 0.05), 0.05, 0.8)
        interview_rate = np.clip(np.random.normal(0.55, 0.08), 0.05, 0.9)
        hire_rate = np.clip(np.random.normal(0.35, 0.08), 0.05, 0.9)

        for c in range(n_applicants):
            candidate_id = f"{job_id}-C{c:03d}"
            applied_at = posted_at + pd.Timedelta(days=int(np.random.randint(0, 20)))
            stage = "applied"
            timestamps = {"applied": applied_at}

            if np.random.rand() < screen_rate:
                stage = "screened"
                timestamps["screened"] = applied_at + pd.Timedelta(days=int(np.random.randint(1, 5)))
                if np.random.rand() < shortlist_rate:
                    stage = "shortlisted"
                    timestamps["shortlisted"] = timestamps["screened"] + pd.Timedelta(days=int(np.random.randint(1, 4)))
                    if np.random.rand() < interview_rate:
                        stage = "interviewed"
                        timestamps["interviewed"] = timestamps["shortlisted"] + pd.Timedelta(days=int(np.random.randint(2, 8)))
                        if np.random.rand() < hire_rate:
                            stage = "hired"
                            timestamps["hired"] = timestamps["interviewed"] + pd.Timedelta(days=int(np.random.randint(2, 10)))

            funnel_rows.append({
                "tenant_id": t.tenant_id, "job_id": job_id, "candidate_id": candidate_id,
                "final_stage": stage, "applied_at": applied_at,
                "hired_at": timestamps.get("hired"),
            })

funnel = pd.DataFrame(funnel_rows)

tenants.to_csv("tenants.csv", index=False)
funnel.to_csv("funnel_events.csv", index=False)

print("Illustrative enterprise dataset generated (not production data).")
print(f"tenants: {len(tenants)}, funnel rows (candidate x job): {len(funnel)}")
print(f"\nT04's config (deliberately self-sabotaging):")
print(tenants[tenants.tenant_id == "T04"][
    ["auto_reject_score_threshold", "require_cover_letter", "n_custom_screening_questions"]
].to_string(index=False))