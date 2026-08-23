# Task 19 — White-Label Configurability & Admin Control Plane

Data Analyst · PlaceMux · Phase 3, Sprint D

## Where I started

 I built the reporting/config-analysis/benchmarking pipeline against a small
illustrative dataset of enterprise tenants and their hiring funnels. I
deliberately gave one tenant (T04) a self-sabotaging admin config — a
very high auto-reject threshold, a mandatory cover letter, and the most
custom screening questions of anyone on the platform — since without a
real problem baked in, there'd be nothing genuine for the config-outcome
analysis to find.

**Two explicit design decisions, made before writing any code** (the
study guide asks for this under "alternative approaches"):

1. **Automated periodic report, not a self-serve portal.** A periodic
   report is a fixed, versioned artifact — when a customer disputes a
   number, both sides are looking at the same static snapshot, not a
   live query that could return something different five minutes later.
   A self-serve portal is a better long-term product, but it needs its
   own access-control and query-safety work that's out of scope for what
   I can responsibly ship alone in this task.
2. **Both absolute and peer-benchmarked metrics, not one or the other.**
   "19 days time-to-hire" means nothing on its own — "19 days vs. a
   15-day peer benchmark" tells the customer whether to worry. Stage B
   builds the honest absolute numbers first; Stage D adds the benchmark
   layer on top, since a benchmark built on shaky absolute numbers is
   worse than no benchmark.

**What "good" means for this task, in my own words:** an enterprise
customer should be able to look at this report and know both what value
they got and specifically what to change to get more — not just a
dashboard full of numbers to interpret alone.

## Stage B — enterprise-facing report

File: `02_enterprise_report.py`

Funnel (counts reaching each stage), quality (shortlist-to-hire
conversion), time-to-hire (median, hired candidates only), and ROI
(estimated hire value against platform cost, with the $4,500-per-hire
assumption stated explicitly rather than buried in the formula). I added
a sanity check that funnel counts are strictly non-increasing down the
stages — a case where they weren't would mean the funnel logic itself is
broken, not a real finding to report.

## Stage C — config-outcome analysis

File: `03_config_outcome.py`

This is the study guide's core concept made concrete: "showing a customer
their filter is too strict is worth more than any dashboard." I found
two distinct findings, not one blended one. T04 has the worst *absolute*
screen rate (11.7%) and three stacking friction sources (threshold, cover
letter, screening questions) — the obvious case. But a residual analysis
against a fitted threshold-only trend line surfaced a second, subtler
case: T06's threshold is actually near the peer median, so it's *not*
their threshold causing the problem — their drag comes from the other two
config knobs instead, something a threshold-only view would miss
entirely. I caught and fixed a bug here where my first draft's diagnosis
text said T06's threshold was "far above" the peer median when it
actually wasn't — worth mentioning if asked, since getting the direction
of a claim right matters as much as finding the pattern.

## Stage D — actionable benchmarks

File: `04_benchmarks.py`

Every published benchmark clears a k-anonymity floor of 3 tenants per
industry cohort first. I made "every gap has a recommended action" a hard
assertion, not a suggestion, since the study guide's pitfall list names
"benchmarks with no recommended action" directly. I also had to tighten
the recommendation logic after noticing my first version was recommending
"lower your threshold from 0.41 toward 0.41" for a tenant that was only
a rounding error above the peer median — that's not a real actionable
insight, just noise, so I added a minimum-gap threshold before that
specific recommendation fires, and fall through to other config knobs
or a "this isn't a config problem" message instead.

## Stage E — wiring it together + breaking it on purpose

File: `05_end_to_end_and_break_test.py`

Part 1 presents T04's actual report exactly as the customer would
receive it — funnel, the specific config diagnosis, and the recommended
action, with a note that every number traces back to
`funnel_events.csv` and `tenants.csv` directly.

Break-tests:
- A tenant with zero hires must report ROI as "undefined," not a
  fabricated -100% — a -100% would look like a real measured result
  instead of what it actually is, no hiring activity to measure.
- Same logic for quality (zero shortlists): must not silently show 0%.
- A benchmark request for a k-anonymity-unsafe industry cohort (1 tenant)
  must be refused, not computed.

Both pass.

## What I'd change with real data access

1. All numbers here are on illustrative data — the funnel/ROI/config
   logic and the benchmark suppression rules are real, the values are
   placeholders.
2. The $4,500-per-hire value assumption is a stated placeholder; a real
   deployment needs this validated per-tenant or per-industry rather than
   applied uniformly.
3. The config-outcome correlations here are observational across 10
   tenants — a real version would want more tenants and ideally an actual
   before/after natural experiment (a tenant who changed their config
   mid-period) rather than only a cross-sectional comparison.

## Files

- `01_generate_tenant_funnel_data.py` — mock tenants (with admin config
  knobs) and their hiring funnels, including one deliberately
  self-sabotaging config
- `02_enterprise_report.py` — Stage A design decisions + Stage B: funnel,
  quality, time-to-hire, ROI
- `03_config_outcome.py` — Stage C: config-to-outcome correlation +
  two-tenant root-cause diagnosis
- `04_benchmarks.py` — Stage D: k-anonymity-floored peer benchmarks with
  required recommended actions
- `05_end_to_end_and_break_test.py` — Stage E: customer-facing
  presentation + failure-path tests