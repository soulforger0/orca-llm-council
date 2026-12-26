#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import tempfile
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "orca-council" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import council


PROSE_CEILING_WORDS = 1200
REREAD_WORDS_PER_CRUX = 150
CRUXES_PER_CASE = 2
MIN_NET_REDUCTION_GATE = 30.0
MAX_PARSE_FAILURE_GATE = 5.0

SCENARIOS: tuple[dict[str, Any], ...] = (
    {
        "id": "case-01-postgres-clickhouse",
        "topic": "analytics-store-migration",
        "domain": "analytics storage migration from Postgres to ClickHouse at 20M events per day",
        "shared_urls": [
            "https://clickhouse.com/docs/en/operations/system-tables/parts",
            "https://www.postgresql.org/docs/17/ddl-partitioning.html",
            "https://engineering.example.org/benchmarks/olap-2026-q4",
        ],
        "shared_files": [
            "src/analytics/ingest_pipeline.py:42-98",
            "infra/terraform/analytics_cluster.yml:18-64",
        ],
        "contradiction_a": "partitioned Postgres stays under 220 ms p95 aggregation latency at 20M daily rows with monthly BRIN indexes",
        "contradiction_b": "partitioned Postgres degrades past 1,450 ms p95 on rolling 90-day cohort joins once daily ingest crosses 15M rows",
        "minority_objection": "Minority objection: migrating to ClickHouse breaks strict read-after-write idempotency on late-arriving billing corrections during ReplacingMergeTree background merges.",
        "minority_falsifier": "Observable falsifier: if a 14-day shadow replay of late billing mutations shows zero duplicate-row drift under FINAL queries within 300 ms p95, withdraw the ClickHouse objection.",
    },
    {
        "id": "case-02-gold-allocation",
        "topic": "sovereign-gold-allocation",
        "domain": "multi-asset treasury allocation to gold under elevated ten-year TIPS real yields",
        "shared_urls": [
            "https://fred.stlouisfed.org/series/DFII10",
            "https://www.gold.org/goldhub/research/gold-demand-trends",
            "https://www.bis.org/publ/qtrpdf/r_qt2609.htm",
        ],
        "shared_files": [
            "models/portfolio/macro_regime.py:110-168",
            "reports/treasury/risk_budget.md:14-49",
        ],
        "contradiction_a": "sovereign central-bank purchases above 900 tonnes annually establish a structural price floor independent of US real rates",
        "contradiction_b": "sovereign central-bank buying slows sharply whenever ten-year TIPS yields rise more than 75 bps inside two quarters",
        "minority_objection": "Minority objection: holding unhedged physical gold ETFs increases portfolio tail variance for non-USD liabilities when dollar liquidity tightens simultaneously with equity drawdowns.",
        "minority_falsifier": "Observable falsifier: if rolling 60-day gold-to-equity correlation remains below -0.15 across the next two VIX spikes above 35, the liquidity-correlation objection is falsified.",
    },
    {
        "id": "case-03-queue-backpressure",
        "topic": "webhook-queue-backpressure",
        "domain": "webhook delivery queue backpressure and dead-letter retry isolation",
        "shared_urls": [
            "https://datatracker.ietf.org/doc/html/rfc9110",
            "https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter",
            "https://docs.example.org/webhooks/delivery-sla-2026",
        ],
        "shared_files": [
            "src/webhooks/dispatcher.ts:88-142",
            "src/webhooks/retry_policy.ts:15-61",
        ],
        "contradiction_a": "per-tenant token buckets eliminate noisy-neighbor head-of-line blocking without splitting worker pools",
        "contradiction_b": "shared worker pools still starve healthy tenants when slow downstream endpoints hold sockets open past 25 seconds",
        "minority_objection": "Minority objection: shortening HTTP connect and read timeouts below 5 seconds triggers false-positive retries on bank webhook receivers that validate payloads synchronously.",
        "minority_falsifier": "Observable falsifier: if 99.5% of bank tenant acknowledgments complete under 3.8 seconds across a 30-day trace window, the synchronous-receiver objection does not hold.",
    },
    {
        "id": "case-04-k8s-failover",
        "topic": "k8s-multi-region-failover",
        "domain": "active-passive versus active-active Kubernetes multi-region failover",
        "shared_urls": [
            "https://kubernetes.io/docs/concepts/architecture/multi-cluster",
            "https://sre.google/sre-book/managing-critical-state",
            "https://cloud.example.org/postmortems/region-evac-2026",
        ],
        "shared_files": [
            "deploy/k8s/failover_controller.go:54-129",
            "docs/runbooks/regional_failover.md:22-75",
        ],
        "contradiction_a": "DNS weighted failover with warm standby clusters achieves a 4-minute recovery time objective at half the compute cost",
        "contradiction_b": "stale recursive resolver caches keep 18% of mobile clients pinned to the failed region for over 15 minutes",
        "minority_objection": "Minority objection: active-active regional writes double cross-region replication conflict risk during gray network partitions where health checks flap asymmetrically.",
        "minority_falsifier": "Observable falsifier: if chaos partition drills demonstrate deterministic fencing with zero split-brain ledger writes under 40% packet loss, retract the active-active warning.",
    },
    {
        "id": "case-05-llm-quantization",
        "topic": "inference-fp8-quantization",
        "domain": "serving frontier reasoning models with FP8 versus INT4 weight quantization",
        "shared_urls": [
            "https://arxiv.org/abs/2402.17764",
            "https://docs.vllm.ai/en/latest/quantization/fp8.html",
            "https://benchmarks.example.org/inference/quant-eval-2026",
        ],
        "shared_files": [
            "serving/vllm/quant_config.yaml:1-44",
            "evals/accuracy/long_context_suite.py:72-135",
        ],
        "contradiction_a": "INT4 group-128 quantization preserves 99.1% of coding benchmark accuracy while cutting GPU memory footprint by 48%",
        "contradiction_b": "INT4 quantization degrades multi-step citation fidelity by 6.4 points once context length exceeds 48K tokens",
        "minority_objection": "Minority objection: FP8 KV-cache compression introduces silent numerical drift on financial table extraction tasks that standard perplexity scores completely miss.",
        "minority_falsifier": "Observable falsifier: if exact-match numeric extraction on 500 audited financial filings stays within 0.2% of BF16 baseline under FP8 KV-cache, the drift objection is refuted.",
    },
    {
        "id": "case-06-api-rate-limiter",
        "topic": "edge-rate-limiting-gateway",
        "domain": "distributed edge rate limiting with Redis Lua versus local token gossip",
        "shared_urls": [
            "https://redis.io/docs/latest/develop/use/patterns/distributed-locks",
            "https://blog.cloudflare.com/counting-things-a-lot-of-different-things",
            "https://architecture.example.org/gateway/rate-limit-rfc",
        ],
        "shared_files": [
            "gateway/middleware/limiter.rs:33-112",
            "gateway/scripts/token_bucket.sh:1-38",
        ],
        "contradiction_a": "centralized Redis Lua counters enforce strict global quotas within 1.8 ms median overhead per API call",
        "contradiction_b": "centralized Redis round-trips add 14 ms tail latency across edge PoPs and create a single regional blast radius",
        "minority_objection": "Minority objection: asynchronous local gossip permits brief 3x burst overruns that violate downstream partner billing caps during coordinated credential-stuffing attacks.",
        "minority_falsifier": "Observable falsifier: if adversarial burst replays across 12 PoPs stay within 1.15x of contractual partner limits under 200 ms gossip intervals, drop the burst-overrun objection.",
    },
    {
        "id": "case-07-zero-trust-identity",
        "topic": "zero-trust-workload-identity",
        "domain": "migrating static service API keys to SPIFFE short-lived SVIDs",
        "shared_urls": [
            "https://spiffe.io/docs/latest/spiffe-about/overview",
            "https://csrc.nist.gov/pubs/sp/800/207/final",
            "https://security.example.org/audits/identity-2026",
        ],
        "shared_files": [
            "security/auth/svid_verifier.go:19-86",
            "deploy/spire/agent_config.toml:10-55",
        ],
        "contradiction_a": "15-minute SVID rotation removes credential exfiltration windows without measurable CPU overhead on TLS handshakes",
        "contradiction_b": "15-minute rotation triggers thundering-herd SPIRE server contention whenever 4,000 ephemeral batch jobs start on the hour",
        "minority_objection": "Minority objection: legacy partner SFTP and mainframe bridges cannot refresh short-lived certificates automatically and will fail silently unless exempt vaults remain maintained.",
        "minority_falsifier": "Observable falsifier: if every registered legacy bridge completes automated certificate reload across three consecutive 15-minute rotations in staging, the legacy-bridge objection fails.",
    },
    {
        "id": "case-08-cold-chain-resilience",
        "topic": "cold-chain-supplier-diversification",
        "domain": "pharmaceutical cold-chain dual-sourcing across sea and air corridors",
        "shared_urls": [
            "https://www.who.int/publications/m/item/model-guidance-storage-transport",
            "https://www.iata.org/en/programs/cargo/pharma",
            "https://ops.example.org/supply/cold-chain-audit-2026",
        ],
        "shared_files": [
            "supply/models/corridor_sim.py:45-128",
            "supply/policies/excursion_limits.json:1-40",
        ],
        "contradiction_a": "shifting 65% of biologics volume to active-cooled ocean containers reduces lane freight cost by 34% with acceptable stability margins",
        "contradiction_b": "port congestion variance pushes 11% of active ocean shipments past their 21-day dry-ice and battery autonomy threshold",
        "minority_objection": "Minority objection: dual-sourcing regional customs brokers adds cold-storage handoff transfers where 70% of historical temperature excursions actually occur.",
        "minority_falsifier": "Observable falsifier: if continuous IoT logger telemetry on dual-broker pilot lanes records excursion rates below 0.3% over 120 shipments, the handoff-risk objection is falsified.",
    },
    {
        "id": "case-09-adaptive-clinical-trial",
        "topic": "adaptive-phase2-trial-design",
        "domain": "Bayesian response-adaptive randomization versus fixed balanced Phase 2 trials",
        "shared_urls": [
            "https://www.fda.gov/regulatory-information/search-fda-guidance-documents/adaptive-design-clinical-trials-drugs-and-biologics-guidance-industry",
            "https://www.ema.europa.eu/en/adaptive-pathways",
            "https://biostats.example.org/simulations/bar-drift-2026",
        ],
        "shared_files": [
            "biostats/sim/bayesian_trial.py:60-144",
            "protocols/phase2/interim_rules.md:12-67",
        ],
        "contradiction_a": "Bayesian adaptive allocation trims expected sample size by 22% when one treatment arm outperforms control early",
        "contradiction_b": "time-trend drift in patient baseline severity inflates Type I error above 0.08 under unstratified adaptive allocation",
        "minority_objection": "Minority objection: adaptive randomization delays site drug-supply forecasting and causes pharmacy stockouts at smaller community clinics when arm weights swing rapidly.",
        "minority_falsifier": "Observable falsifier: if interactive response supply simulations keep clinic stockout probability under 0.5% across 10,000 trial trajectories, the supply-chain objection is refuted.",
    },
    {
        "id": "case-10-grid-battery-storage",
        "topic": "grid-lfp-versus-iron-air-storage",
        "domain": "utility-scale 4-hour LFP batteries paired with 100-hour iron-air storage",
        "shared_urls": [
            "https://www.nrel.gov/docs/fy25osti/atb-utility-scale-battery.pdf",
            "https://www.eia.gov/electricity/annual",
            "https://grid.example.org/models/multi-day-dunkelflaute-2026",
        ],
        "shared_files": [
            "grid/dispatch/storage_optimizer.py:92-175",
            "grid/tariffs/capacity_market.yaml:5-58",
        ],
        "contradiction_a": "four-hour LFP fleets already cover 92% of evening peak ramps at lower levelized cost of storage than multi-day chemistries",
        "contradiction_b": "multi-day winter wind lulls leave four-hour LFP fleets depleted on day two, forcing $1,200/MWh gas peaker dispatch",
        "minority_objection": "Minority objection: iron-air round-trip efficiency near 42% forces oversized upstream solar curtailment capacity that local substation transformers cannot interconnect before 2029.",
        "minority_falsifier": "Observable falsifier: if regional interconnection queue studies confirm transformer headroom for 1.8x recharge capacity at zero curtailment penalty by 2027, retract the efficiency objection.",
    },
)

SLOT_SPECS: tuple[tuple[str, str, str, str], ...] = (
    ("slot-1", "openai", "primary-mechanics", "codex/gpt-6.3-astra"),
    ("slot-2", "google", "comparative-baseline", "antigravity/gemini-4-neon"),
    ("slot-3", "anthropic", "practical-implications", "antigravity/claude-opus-5-5"),
    ("slot-4", "openai", "adversarial-skeptic", "codex/gpt-6.2-sol"),
)


def _expand_domain_paragraph(
    topic_phrase: str,
    focus: str,
    evidence_note: str,
    seed_idx: int,
    sentence_count: int = 4,
) -> str:
    sentences = [
        f"Across {topic_phrase}, the {focus} track evaluated operational telemetry, historical baselines, and boundary conditions gathered during late 2026.",
        f"Detailed inspection of {evidence_note} confirms that marginal performance depends heavily on workload distribution, tail concurrency, and scheduled maintenance windows rather than single-point averages.",
        f"Teams frequently overlook second-order coupling when translating laboratory benchmarks into production rollouts, especially where retry queues, regional variance, and reconciliation interact under peak stress.",
        f"Sensitivity sweeps across conservative, baseline, and aggressive demand trajectories show that reversible staged rollouts preserve option value while bounding worst-case regressions.",
        f"Cross-checking independent measurement streams narrowed parameter uncertainty for scenario {seed_idx}, though long-horizon regime shifts still require explicit monitoring guardrails and pre-committed rollback thresholds.",
    ]
    return " ".join(sentences[:sentence_count])


def _build_slot_memo_and_ledger(
    scenario: dict[str, Any],
    case_idx: int,
    slot_idx: int,
) -> tuple[str, dict[str, Any]]:
    sid, family, lens_id, _ = SLOT_SPECS[slot_idx]
    domain = scenario["domain"]
    u0, u1, u2 = scenario["shared_urls"]
    f0, f1 = scenario["shared_files"]
    unique_url = f"https://notes.example.org/{scenario['topic']}/{lens_id}-2026"
    unique_file = f"docs/{scenario['topic']}/{lens_id}_appendix.md:{10 + slot_idx * 15}-{40 + slot_idx * 15}"

    if slot_idx == 0:
        c2_text = f"Primary benchmark evidence indicates that {scenario['contradiction_a']}."
        q2_ans = f"Baseline telemetry supports the view that {scenario['contradiction_a']}."
        rival_text = "Rival view: sustained tail-load growth could still outpace incremental tuning and force an earlier structural migration."
        falsifier_text = "Falsifier: three consecutive weekly p99 regressions above target SLA despite tuned parameters would flip this recommendation."
    elif slot_idx == 1:
        c2_text = f"Comparative stress testing contradicts the optimistic baseline and shows that {scenario['contradiction_b']}."
        q2_ans = f"Comparative testing disagrees with the conservative baseline because {scenario['contradiction_b']}."
        rival_text = "Rival view: tighter workload shaping and query caching might delay the inflection point by twelve months."
        falsifier_text = "Falsifier: production shadow traces holding below half the stress threshold for 60 days would falsify the comparative warning."
    elif slot_idx == 2:
        c2_text = f"Operational rollout costing indicates that staged adoption over two quarters caps migration downtime while balancing {domain} constraints."
        q2_ans = f"Operational budgets favor phased validation before full cutover given the divergence between baseline stability and peak-load tail risks."
        rival_text = "Rival view: running dual systems during a prolonged phased cutover could cost more in engineering attention than a direct weekend switch."
        falsifier_text = "Falsifier: dual-run operational overhead exceeding 25% of team sprint capacity for two sprints would reverse the phased preference."
    else:
        c2_text = f"Red-team audit confirms that unstated tail interactions dominate downside outcomes in {domain}."
        q2_ans = f"The core risk sits outside average benchmarks: {scenario['minority_objection']}"
        rival_text = scenario["minority_objection"]
        falsifier_text = scenario["minority_falsifier"]

    c1_text = f"Authoritative documentation for {domain} establishes strict boundary invariants as of 2026-12-26 ({u0}, {f0})."
    c3_text = f"Resource scaling models estimate a 1.6x to 2.4x operating cost spread between baseline and peak demand regimes ({u1}, {f1})."
    c4_text = f"Working assumptions treat current staffing capacity, compliance scope, and vendor SLA tiers as fixed over the next four quarters ({u2})."
    c5_text = f"Net synthesis judgment weights verifiable tail-risk resilience above nominal best-case throughput ({unique_url}, {unique_file})."

    sent_budget = (3, 4, 4, 5)[slot_idx]
    p1 = _expand_domain_paragraph(domain, f"{lens_id} primary architecture", f"{u0} and {f0}", case_idx + 1, sent_budget)
    p2 = _expand_domain_paragraph(domain, f"{lens_id} comparative stress testing", f"{u1} and {f1}", case_idx + 1, sent_budget)
    p3 = _expand_domain_paragraph(domain, f"{lens_id} operational governance", f"{u2} and {unique_url}", case_idx + 1, sent_budget)
    p4 = _expand_domain_paragraph(domain, f"{lens_id} failure boundary modeling", f"{f0} and {unique_file}", case_idx + 1, sent_budget)
    p5 = _expand_domain_paragraph(domain, f"{lens_id} verification instrumentation", f"{u0} and {u2}", case_idx + 1, sent_budget)
    p6 = _expand_domain_paragraph(domain, f"{lens_id} rollback economics", f"{u1} and {unique_file}", case_idx + 1, max(3, sent_budget - 1))

    q1_ans = f"Core mechanics for {domain} are governed by documented throughput, state consistency, and recovery boundaries verified on 2026-12-26."
    q3_ans = f"The decisive reversal condition is whether tail-load error rates and recovery windows stay inside budget during a controlled 30-day shadow drill."

    gap_1 = f"Live production telemetry beyond Q4 2026 snapshots was unavailable for {lens_id} in {scenario['topic']}."
    gap_2 = f"Third-party vendor internal incident logs outside public postmortems could not be audited directly for {sid} ({family})."

    memo_lines = [
        f"# Stage 1 Memo: {scenario['topic']} ({sid}, {lens_id})",
        "",
        f"As-of date: 2026-12-26 | Track: {lens_id} | Family: {family}",
        "",
        "## Core Claims",
        f"- **C1 (fact):** {c1_text} {p1}",
        f"- **C2 (fact):** {c2_text} Source: {u1}, {f0}, dated 2026-12-26. {p2}",
        f"- **C3 (estimate):** {c3_text} {p3}",
        f"- **C4 (assumption):** {c4_text} {p4}",
        f"- **C5 (judgment):** {c5_text} {p5}",
        "",
        "## Detailed Operational Context",
        p6,
        "",
        "## Shared Decision Questions",
        f"- **Q1:** {q1_ans}",
        f"- **Q2:** {q2_ans}",
        f"- **Q3:** {q3_ans}",
        "",
        "## Strongest Rival Case & Falsifier",
        f"- {rival_text}",
        f"- {falsifier_text}",
        "",
        "## Gaps",
        f"- {gap_1}",
        f"- {gap_2}",
        "",
    ]
    memo_text = "\n".join(memo_lines)

    ledger = {
        "position": f"{lens_id}: balance baseline stability against tail-load risks.",
        "confidence": "medium",
        "answers": {
            "Q1": f"Core invariants for {scenario['topic']} verified on 2026-12-26.",
            "Q2": council._first_sentences(q2_ans, max_sentences=1, max_words=16),
            "Q3": "30-day controlled shadow drill settles tail-load reversal threshold.",
        },
        "claims": [
            {"id": "C1", "text": council._first_sentences(c1_text, max_sentences=1, max_words=14), "type": "fact", "load_bearing": True, "source": u0, "as_of": "2026-12-26", "confidence": "high"},
            {"id": "C2", "text": council._first_sentences(c2_text, max_sentences=1, max_words=14), "type": "fact", "load_bearing": True, "source": u1, "as_of": "2026-12-26", "confidence": "high"},
            {"id": "C3", "text": council._first_sentences(c3_text, max_sentences=1, max_words=14), "type": "estimate", "load_bearing": True, "source": f1, "as_of": "2026-12-26", "confidence": "medium"},
            {"id": "C4", "text": council._first_sentences(c4_text, max_sentences=1, max_words=14), "type": "assumption", "load_bearing": False, "source": u2, "as_of": "2026-12-26", "confidence": "medium"},
            {"id": "C5", "text": council._first_sentences(c5_text, max_sentences=1, max_words=14), "type": "judgment", "load_bearing": True, "source": unique_url, "as_of": "2026-12-26", "confidence": "medium"},
        ],
        "falsifiers": [council._first_sentences(falsifier_text, max_sentences=1, max_words=18)],
        "gaps": [council._first_sentences(gap_1, max_sentences=1, max_words=14)],
    }
    return memo_text, ledger


def _truncate_at_word_limit(text: str, max_words: int) -> str:
    matches = list(council._WORD_TOKEN_RE.finditer(text))
    if len(matches) <= max_words:
        return text
    return text[: matches[max_words - 1].end()]


def _pointer_has_valid_line(rdir: Path, pointer: str, memo_line_counts: dict[str, int]) -> bool:
    if ":" not in pointer:
        return False
    rel_path, line_str = pointer.rsplit(":", 1)
    if not line_str.isdigit():
        return False
    line_no = int(line_str)
    if line_no <= 0:
        return False
    total = memo_line_counts.get(rel_path)
    if total is None:
        mpath = rdir / rel_path
        if not mpath.is_file():
            return False
        total = len(mpath.read_text(encoding="utf-8").splitlines())
        memo_line_counts[rel_path] = total
    return line_no <= total


def _sample_plan_for_scenario(scenario: dict[str, Any]) -> dict[str, Any]:
    slots = []
    for sid, fam, lens_id, seat_ref in SLOT_SPECS:
        agent, model = seat_ref.split("/", 1)
        slots.append({
            "slot_id": sid,
            "role": "researcher" if sid == "slot-1" else "investigator",
            "is_host": False,
            "author_family": fam,
            "seat": {"agent": agent, "model": model, "effort": "high", "family": fam},
            "memo_relpath": f"stage1/{sid}.md",
            "blind": True,
            "lens": {"id": lens_id, "question": f"Investigate {lens_id} for {scenario['domain']}."},
        })
    return {
        "topology": "hybrid",
        "depth": "standard",
        "stakes": "medium",
        "freshness": "recent",
        "critique_enabled": False,
        "quorum": {"min_memos": 3, "min_families": 2},
        "slots": slots,
        "review_plan": [],
        "chair": {"mode": "host", "family": "google"},
        "brief_spec": {
            "shared_questions": [
                "Q1: What are the verified core mechanics and invariants?",
                "Q2: Where do baseline performance and tail-load stress diverge?",
                "Q3: What observable check settles the decisive risk or falsifier?",
            ]
        },
    }


def run_pilot() -> dict[str, Any]:
    case_results: list[dict[str, Any]] = []
    variant_a_total_memos = 0
    variant_a_prose_breach_memos = 0
    variant_a_breach_memos = 0
    variant_a_parse_failures = 0
    variant_a_prose_words_all: list[int] = []
    variant_a_ledger_words_all: list[int] = []
    variant_a_combined_words_all: list[int] = []

    variant_b_net_reductions: list[float] = []
    variant_b_raw_reductions: list[float] = []
    variant_b_dedup_ratios: list[float] = []
    variant_b_missed_dissent = 0
    variant_b_parse_failures = 0

    with tempfile.TemporaryDirectory() as tmp:
        tmp_root = Path(tmp)
        for case_idx, scenario in enumerate(SCENARIOS):
            plan = _sample_plan_for_scenario(scenario)
            state = council.init_run_dir(
                topic=scenario["topic"],
                run_id=scenario["id"],
                question=f"Evaluate {scenario['domain']}.",
                plan=plan,
                base_dir=tmp_root,
            )
            rdir = Path(state["run_dir"])
            case_a_breaches = 0
            case_a_parse_fails = 0

            for slot_idx, (sid, _, _, _) in enumerate(SLOT_SPECS):
                memo_text, ledger = _build_slot_memo_and_ledger(scenario, case_idx, slot_idx)
                mpath = Path(state["slots"][sid]["memo_path"])
                mpath.write_text(memo_text, encoding="utf-8")
                council.record_run_update(rdir, slot_id=sid, status="succeeded")

                mval = council.validate_memo_file(
                    mpath,
                    shared_questions=plan["brief_spec"]["shared_questions"],
                    depth="standard",
                )
                if mval["grade"] != "COMPLETE":
                    raise RuntimeError(
                        f"Pilot fixture {scenario['id']}/{sid} did not grade COMPLETE: {mval['issues']}"
                    )

                prose_words = len(council._WORD_TOKEN_RE.findall(memo_text))
                ledger_block = "\n\n```json\n" + json.dumps(ledger, indent=2) + "\n```\n"
                ledger_words = len(council._WORD_TOKEN_RE.findall(ledger_block))
                combined_text = memo_text + ledger_block
                combined_words = len(council._WORD_TOKEN_RE.findall(combined_text))

                variant_a_total_memos += 1
                variant_a_prose_words_all.append(prose_words)
                variant_a_ledger_words_all.append(ledger_words)
                variant_a_combined_words_all.append(combined_words)

                if prose_words > PROSE_CEILING_WORDS:
                    variant_a_prose_breach_memos += 1
                if combined_words > PROSE_CEILING_WORDS:
                    variant_a_breach_memos += 1
                    case_a_breaches += 1

                truncated = _truncate_at_word_limit(combined_text, PROSE_CEILING_WORDS)
                try:
                    parsed = council.extract_json_payload(truncated)
                    if not isinstance(parsed, dict) or "claims" not in parsed:
                        raise ValueError("incomplete ledger")
                except (ValueError, council.CouncilError):
                    variant_a_parse_failures += 1
                    case_a_parse_fails += 1

            parse_failed = False
            digest: dict[str, Any] | None = None
            memo_line_counts: dict[str, int] = {}
            expected_claim_ids = {"C1", "C2", "C3", "C4", "C5"}
            try:
                digest = council.build_stage1_digest(rdir)
                reloaded_json = json.loads(Path(digest["digest_json_path"]).read_text(encoding="utf-8"))
                digest_md = Path(digest["digest_md_path"]).read_text(encoding="utf-8")
                claims_list = reloaded_json.get("claims") or []
                claims_complete = len(claims_list) == len(SLOT_SPECS) * len(expected_claim_ids) and all(
                    {c["id"] for c in claims_list if c["slot_id"] == sid} == expected_claim_ids
                    for sid, _, _, _ in SLOT_SPECS
                )
                pointers_valid = (
                    all(
                        isinstance(c.get("line"), int)
                        and c["line"] > 0
                        and _pointer_has_valid_line(rdir, str(c.get("pointer") or ""), memo_line_counts)
                        for c in claims_list
                    )
                    and all(
                        _pointer_has_valid_line(rdir, str(ans.get("pointer") or ""), memo_line_counts)
                        for q in reloaded_json.get("question_join") or []
                        for ans in q.get("answers") or []
                    )
                    and all(
                        _pointer_has_valid_line(rdir, str(item.get("pointer") or ""), memo_line_counts)
                        for item in reloaded_json.get("dissent_and_falsifiers") or []
                    )
                    and all(
                        _pointer_has_valid_line(rdir, str(item.get("pointer") or ""), memo_line_counts)
                        for item in reloaded_json.get("gaps") or []
                    )
                )
                if (
                    reloaded_json["metrics"]["accepted_slots"] != len(SLOT_SPECS)
                    or len(reloaded_json["question_join"]) != 3
                    or any(q["missing_slots"] for q in reloaded_json["question_join"])
                    or not claims_complete
                    or not pointers_valid
                ):
                    parse_failed = True
            except (OSError, ValueError, KeyError, council.CouncilError):
                parse_failed = True
                digest_md = ""

            if parse_failed or digest is None:
                variant_b_parse_failures += 1
                variant_b_missed_dissent += 1
                case_results.append({
                    "id": scenario["id"],
                    "parse_failed": True,
                })
                continue

            metrics = digest["metrics"]
            full_words = int(metrics["full_memo_words"])
            digest_words = int(metrics["digest_words"])
            reread_words = REREAD_WORDS_PER_CRUX * CRUXES_PER_CASE
            net_chair_words = digest_words + reread_words
            raw_red = round((1.0 - digest_words / full_words) * 100.0, 1) if full_words > 0 else 0.0
            net_red = round((1.0 - net_chair_words / full_words) * 100.0, 1) if full_words > 0 else 0.0

            dissent_entries = digest["dissent_and_falsifiers"]
            has_obj = any(
                d["slot_id"] == "slot-4"
                and d["pointer"].startswith("stage1/slot-4.md:")
                and scenario["minority_objection"] in d["text"]
                for d in dissent_entries
            )
            has_fals = any(
                d["slot_id"] == "slot-4"
                and d["pointer"].startswith("stage1/slot-4.md:")
                and scenario["minority_falsifier"] in d["text"]
                for d in dissent_entries
            )
            in_md = (
                scenario["minority_objection"] in digest_md
                and scenario["minority_falsifier"] in digest_md
            )
            minority_preserved = bool(has_obj and has_fals and in_md)
            if not minority_preserved:
                variant_b_missed_dissent += 1

            mentions = int(metrics["source_mentions"])
            unique_src = int(metrics["unique_sources"])
            dedup_pct = round((1.0 - unique_src / mentions) * 100.0, 1) if mentions > 0 else 0.0

            variant_b_raw_reductions.append(raw_red)
            variant_b_net_reductions.append(net_red)
            variant_b_dedup_ratios.append(dedup_pct)

            case_results.append({
                "id": scenario["id"],
                "full_memo_words": full_words,
                "digest_words": digest_words,
                "reread_words": reread_words,
                "net_chair_words": net_chair_words,
                "raw_reduction_pct": raw_red,
                "net_reduction_pct": net_red,
                "source_mentions": mentions,
                "unique_sources": unique_src,
                "source_dedup_pct": dedup_pct,
                "minority_dissent_preserved": minority_preserved,
                "variant_a_ceiling_breaches": case_a_breaches,
                "variant_a_truncation_parse_failures": case_a_parse_fails,
            })

    total_cases = len(SCENARIOS)
    mean_net_red = round(sum(variant_b_net_reductions) / max(1, len(variant_b_net_reductions)), 1)
    min_net_red = min(variant_b_net_reductions) if variant_b_net_reductions else 0.0
    max_net_red = max(variant_b_net_reductions) if variant_b_net_reductions else 0.0
    mean_raw_red = round(sum(variant_b_raw_reductions) / max(1, len(variant_b_raw_reductions)), 1)
    mean_dedup = round(sum(variant_b_dedup_ratios) / max(1, len(variant_b_dedup_ratios)), 1)
    b_parse_fail_pct = round((variant_b_parse_failures / max(1, total_cases)) * 100.0, 1)

    a_breach_pct = round((variant_a_breach_memos / max(1, variant_a_total_memos)) * 100.0, 1)
    a_parse_fail_pct = round((variant_a_parse_failures / max(1, variant_a_total_memos)) * 100.0, 1)

    ship_gate_passed = (
        mean_net_red >= MIN_NET_REDUCTION_GATE
        and min_net_red >= MIN_NET_REDUCTION_GATE
        and variant_b_missed_dissent == 0
        and b_parse_fail_pct < MAX_PARSE_FAILURE_GATE
    )

    return {
        "cases_evaluated": total_cases,
        "memos_per_case": len(SLOT_SPECS),
        "assumptions": {
            "workload_kind": "synthetic_template_regression",
            "workload_note": "Synthetic 40-memo template workload with fixed 300w/case reread budget; reduction percentages are workload-length sensitive.",
            "variant_a_truncation_mode": "simulated_1200w_truncation",
            "prose_ceiling_words": PROSE_CEILING_WORDS,
            "reread_words_per_crux": REREAD_WORDS_PER_CRUX,
            "cruxes_per_case": CRUXES_PER_CASE,
            "total_reread_words_per_case": REREAD_WORDS_PER_CRUX * CRUXES_PER_CASE,
        },
        "variant_a_embedded_ledger": {
            "truncation_mode": "simulated_1200w_truncation",
            "memos_evaluated": variant_a_total_memos,
            "mean_prose_words": round(sum(variant_a_prose_words_all) / max(1, len(variant_a_prose_words_all)), 1),
            "min_prose_words": min(variant_a_prose_words_all) if variant_a_prose_words_all else 0,
            "max_prose_words": max(variant_a_prose_words_all) if variant_a_prose_words_all else 0,
            "prose_only_ceiling_breaches": variant_a_prose_breach_memos,
            "mean_ledger_words": round(sum(variant_a_ledger_words_all) / max(1, len(variant_a_ledger_words_all)), 1),
            "mean_combined_words": round(sum(variant_a_combined_words_all) / max(1, len(variant_a_combined_words_all)), 1),
            "min_combined_words": min(variant_a_combined_words_all) if variant_a_combined_words_all else 0,
            "max_combined_words": max(variant_a_combined_words_all) if variant_a_combined_words_all else 0,
            "ceiling_breach_memos": variant_a_breach_memos,
            "ceiling_breach_rate_pct": a_breach_pct,
            "truncation_parse_failures": variant_a_parse_failures,
            "truncation_parse_failure_rate_pct": a_parse_fail_pct,
            "simulated_1200w_truncation_parse_failures": variant_a_parse_failures,
            "simulated_1200w_truncation_parse_failure_rate_pct": a_parse_fail_pct,
        },
        "variant_b_deterministic_digest": {
            "mean_raw_reduction_pct": mean_raw_red,
            "mean_net_reduction_pct": mean_net_red,
            "min_net_reduction_pct": min_net_red,
            "max_net_reduction_pct": max_net_red,
            "minority_dissent_preserved_cases": total_cases - variant_b_missed_dissent,
            "missed_minority_dissent": variant_b_missed_dissent,
            "mean_source_dedup_pct": mean_dedup,
            "parse_failures": variant_b_parse_failures,
            "parse_failure_rate_pct": b_parse_fail_pct,
        },
        "ship_gate": {
            "passed": ship_gate_passed,
            "thresholds": {
                "min_net_reduction_pct": MIN_NET_REDUCTION_GATE,
                "max_missed_minority_dissent": 0,
                "max_parse_failure_rate_pct": MAX_PARSE_FAILURE_GATE,
            },
        },
        "cases": case_results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline 10-case paired pilot for council.py digest")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit machine-readable JSON report")
    args = parser.parse_args(argv)

    report = run_pilot()
    if args.as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        va = report["variant_a_embedded_ledger"]
        vb = report["variant_b_deterministic_digest"]
        gate = report["ship_gate"]
        print(f"Digest Paired Pilot (synthetic template workload: {report['cases_evaluated']} cases x {report['memos_per_case']} memos)")
        print(
            f"Variant A (embedded JSON ledger, simulated_1200w_truncation): "
            f"mean {va['mean_prose_words']}w prose + {va['mean_ledger_words']}w ledger = {va['mean_combined_words']}w "
            f"(range {va['min_combined_words']}-{va['max_combined_words']}w), "
            f"ceiling breach {va['ceiling_breach_memos']}/{va['memos_evaluated']} ({va['ceiling_breach_rate_pct']}%), "
            f"simulated_1200w_truncation parse failure {va['truncation_parse_failures']}/{va['memos_evaluated']} ({va['truncation_parse_failure_rate_pct']}%)"
        )
        print(
            f"Variant B (deterministic digest + {report['assumptions']['total_reread_words_per_case']}w rereads/case): "
            f"mean net reduction {vb['mean_net_reduction_pct']}% (min {vb['min_net_reduction_pct']}%, max {vb['max_net_reduction_pct']}%; raw {vb['mean_raw_reduction_pct']}%), "
            f"minority dissent preserved {vb['minority_dissent_preserved_cases']}/{report['cases_evaluated']} (missed {vb['missed_minority_dissent']}), "
            f"source dedup {vb['mean_source_dedup_pct']}%, "
            f"parse failure {vb['parse_failures']}/{report['cases_evaluated']} ({vb['parse_failure_rate_pct']}%)"
        )
        print(f"Ship Gate: {'PASS' if gate['passed'] else 'FAIL'}")

    return 0 if report["ship_gate"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
