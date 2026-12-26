#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import tempfile
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "orca-council" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import council


SIMULATED_TRUNCATION_WORDS = 1200
VALIDATOR_CEILING_MULTIPLIER = 1.4
REREAD_WORDS_PER_CRUX = 150
CRUXES_PER_CASE = 2
MIN_NET_REDUCTION_GATE = 30.0
MAX_PARSE_FAILURE_GATE = 5.0

STRATA: tuple[dict[str, Any], ...] = (
    {
        "name": "short_concise",
        "depth": "quick",
        "target_words": "350-450",
        "ship_gate_applicable": False,
    },
    {
        "name": "standard",
        "depth": "standard",
        "target_words": "900-1100",
        "ship_gate_applicable": True,
    },
    {
        "name": "deep",
        "depth": "deep",
        "target_words": "1300-1450",
        "ship_gate_applicable": True,
    },
)

SCENARIOS: tuple[dict[str, Any], ...] = (
    {
        "id": "case-01-postgres-clickhouse",
        "topic": "analytics-store-migration",
        "domain": "analytics storage migration from Postgres to ClickHouse at 20M events per day",
        "baseline_system": "monthly-partitioned Postgres 17 with BRIN and covering B-tree indexes",
        "candidate_system": "ClickHouse ReplicatedReplacingMergeTree with materialized rollup views",
        "primary_metric": "p95 rolling 90-day cohort aggregation latency",
        "tail_metric": "late-arriving billing correction consistency lag",
        "cost_driver": "NVMe storage replication and background merge CPU spikes",
        "operational_bottleneck": "dual-write backfill reconciliation during peak invoicing windows",
        "governance_constraint": "SOX financial audit trail immutability and deterministic restatements",
        "migration_stage": "14-day shadow ingestion tee with automated row-hash parity checks",
        "verification_probe": "FINAL query parity suite over 1.2M delayed invoice adjustments",
        "failure_scenario": "compaction backlog colliding with end-of-quarter finance close queries",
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
        "baseline_system": "USD cash and laddered short-duration TIPS liquidity reserve",
        "candidate_system": "5% to 8% strategic gold tranche held via allocated bullion and hedged ETFs",
        "primary_metric": "five-year real drawdown protection across stagflationary shocks",
        "tail_metric": "rolling 60-day equity-to-gold correlation during VIX spikes above 35",
        "cost_driver": "opportunity cost of forgone 2.1% TIPS carry plus custody and FX hedge roll",
        "operational_bottleneck": "rebalancing bandwidth limits when bullion spreads widen in stressed markets",
        "governance_constraint": "treasury committee investment policy caps on non-yielding commodities",
        "migration_stage": "quarterly 1.5% tranche scaling paired with explicit real-yield rebalancing bands",
        "verification_probe": "historical stress replay across 2008, 2020, and 2022 dollar-squeeze episodes",
        "failure_scenario": "simultaneous 100 bps real-yield surge and equity selloff triggering margin liquidation",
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
        "baseline_system": "shared worker pool with per-tenant token buckets and exponential backoff",
        "candidate_system": "tiered fast-slow tenant queues with circuit-broken dead-letter replay",
        "primary_metric": "healthy-tenant p99 webhook delivery latency during downstream incidents",
        "tail_metric": "false-positive duplicate delivery rate on synchronous bank receivers",
        "cost_driver": "idle worker headroom reserved for isolated slow-lane partitions",
        "operational_bottleneck": "socket descriptor exhaustion when slow endpoints stall TLS handshakes",
        "governance_constraint": "payment partner webhook SLA requiring signed idempotency keys and 24-hour replay",
        "migration_stage": "canary routing of the slowest 5% of endpoints into dedicated slow-lane consumers",
        "verification_probe": "30-day acknowledgment histogram audit segmented by financial institution tenant",
        "failure_scenario": "regional bank gateway degradation holding 4,000 open sockets for 30 seconds",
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
        "baseline_system": "weighted DNS failover into a warm standby Kubernetes cluster",
        "candidate_system": "active-active multi-region ingress with regional lease fencing",
        "primary_metric": "end-to-end client recovery time objective during full regional evacuation",
        "tail_metric": "cross-region write conflict rate under asymmetric gray network partitions",
        "cost_driver": "continuously provisioned dual-region compute and synchronous quorum bandwidth",
        "operational_bottleneck": "sticky mobile resolver caches honoring stale DNS answers past TTL expiry",
        "governance_constraint": "regional data residency rules and zero-split-brain financial ledger invariants",
        "migration_stage": "stateless read traffic active-active first while keeping write leases pinned regionally",
        "verification_probe": "scheduled chaos partition drill injecting 40% asymmetric packet loss",
        "failure_scenario": "partial transit brownout causing flapping health probes between two control planes",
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
        "baseline_system": "BF16 reference weights with unquantized KV cache on eight-GPU nodes",
        "candidate_system": "FP8 tensor-core serving versus INT4 group-128 weight-only quantization",
        "primary_metric": "tokens per second per dollar at 64K prompt length under 40 concurrent requests",
        "tail_metric": "exact-match numeric extraction drift on audited financial tables",
        "cost_driver": "GPU HBM capacity required to avoid KV-cache preemption and recomputation",
        "operational_bottleneck": "calibration dataset coverage for long-context retrieval and structured JSON output",
        "governance_constraint": "regulated research accuracy threshold capping silent numeric regressions below 0.2%",
        "migration_stage": "shadow routing of 10% production financial extraction traffic against BF16 reference",
        "verification_probe": "500-filing audited numeric extraction harness comparing FP8, INT4, and BF16",
        "failure_scenario": "long-context citation hallucination spike on 64K-token multi-document prompts",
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
        "baseline_system": "centralized regional Redis cluster executing atomic Lua sliding-window scripts",
        "candidate_system": "edge-local token buckets synchronized every 200 ms via peer gossip",
        "primary_metric": "p99 edge gateway middleware overhead across twelve global PoPs",
        "tail_metric": "coordinated burst overrun multiple against contractual partner billing caps",
        "cost_driver": "cross-region Redis replication links and failover sentinel clusters",
        "operational_bottleneck": "tail latency spikes when distant PoPs traverse congested transoceanic routes",
        "governance_constraint": "downstream vendor overage penalty clauses triggered above 1.2x peak quota",
        "migration_stage": "hybrid tiered limiter using local gossip for standard endpoints and Redis for billed APIs",
        "verification_probe": "adversarial twelve-PoP burst replay measuring aggregate partner cap overshoot",
        "failure_scenario": "botnet credential-stuffing wave hitting all edge PoPs simultaneously within 150 ms",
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
        "baseline_system": "quarterly-rotated static API keys distributed through secrets manager",
        "candidate_system": "SPIRE-issued 15-minute X.509 SVIDs with workload attestation",
        "primary_metric": "credential exposure window and authentication handshake p99 overhead",
        "tail_metric": "hourly batch-job issuance latency and legacy bridge reload failure rate",
        "cost_driver": "SPIRE server HA topology and sidecar agent fleet maintenance",
        "operational_bottleneck": "thundering-herd certificate signing requests at top-of-the-hour cron spikes",
        "governance_constraint": "zero-trust security audit mandate eliminating long-lived static bearer tokens",
        "migration_stage": "dual-accept verifier rollout starting with stateless Kubernetes services before batch fleets",
        "verification_probe": "three consecutive 15-minute automated reload cycles across every legacy bridge in staging",
        "failure_scenario": "4,000 ephemeral cron workers requesting SVIDs inside the same 10-second burst",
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
        "baseline_system": "single-broker dedicated air-freight lanes with 72-hour passive thermal shippers",
        "candidate_system": "dual-sourced active-cooled ocean containers paired with air surge capacity",
        "primary_metric": "landed freight cost per biologics pallet and end-to-end thermal compliance",
        "tail_metric": "temperature excursion rate during customs broker cold-storage handoffs",
        "cost_driver": "active container lease fees and emergency air re-routing during port congestion",
        "operational_bottleneck": "customs clearance queuing exceeding 21-day battery and dry-ice autonomy",
        "governance_constraint": "GDP pharmaceutical stability dossiers restricting cumulative excursion hours",
        "migration_stage": "120-shipment dual-broker pilot instrumented with continuous cellular IoT loggers",
        "verification_probe": "lot-level telemetry audit tracking dwell times across every tarmac and port handoff",
        "failure_scenario": "10-day maritime terminal strike stranding active reefers without shore power",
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
        "baseline_system": "fixed 1:1 balanced multi-center Phase 2 randomization with one interim futility look",
        "candidate_system": "Bayesian response-adaptive allocation updating arm weights every 40 patients",
        "primary_metric": "expected total enrollment size and power under early treatment separation",
        "tail_metric": "Type I error inflation under patient severity drift and clinic drug stockout rate",
        "cost_driver": "interactive response supply buffers and independent DMC simulation reviews",
        "operational_bottleneck": "delayed primary endpoint readouts lagging enrollment accrual velocity",
        "governance_constraint": "FDA and EMA statistical review requirements on family-wise error control",
        "migration_stage": "time-stratified adaptive simulation benchmarked against fixed-design operating characteristics",
        "verification_probe": "10,000-trajectory clinical supply and drift stress simulation across 35 clinic sites",
        "failure_scenario": "seasonal enrollment shift introducing healthier cohorts mid-trial as weights skew 3:1",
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
        "baseline_system": "standalone 4-hour lithium iron phosphate battery fleet backed by open-cycle gas peakers",
        "candidate_system": "hybrid 4-hour LFP plus 100-hour iron-air multi-day storage portfolio",
        "primary_metric": "levelized cost of firm winter evening and multi-day peak capacity",
        "tail_metric": "substation transformer headroom required for 42% round-trip recharge cycles",
        "cost_driver": "balance-of-plant footprint, transformer upgrades, and curtailment losses",
        "operational_bottleneck": "multi-year regional interconnection queue timelines for expanded recharge draw",
        "governance_constraint": "ISO winter resource adequacy accreditation rules and clean-capacity mandates",
        "migration_stage": "co-located 20 MW iron-air pilot at an existing decommissioned thermal substation",
        "verification_probe": "interconnection queue power-flow study testing 1.8x recharge draw without curtailment",
        "failure_scenario": "four-day freezing wind lull depleting LFP state of charge before solar recovery",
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

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def _count_duplicate_sentences(text: str) -> int:
    seen: set[str] = set()
    dups = 0
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("As-of date:"):
            continue
        cleaned = re.sub(r"^[-*+]\s+", "", stripped)
        for sent in _SENTENCE_SPLIT_RE.split(cleaned):
            norm = re.sub(r"\s+", " ", sent.strip().lower())
            if len(council._WORD_TOKEN_RE.findall(norm)) < 8:
                continue
            if norm in seen:
                dups += 1
            else:
                seen.add(norm)
    return dups


def _extract_prose_paragraphs(text: str) -> list[str]:
    paragraphs: list[str] = []
    in_fence = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not stripped:
            continue
        if (
            stripped.startswith("#")
            or stripped.startswith("As-of date:")
            or re.match(r"^(?:[-*+]|\d+\.)\s+", stripped)
        ):
            continue
        paragraphs.append(re.sub(r"\s+", " ", stripped.lower()))
    return paragraphs


def _build_standard_sections(
    scenario: dict[str, Any],
    slot_idx: int,
    unique_url: str,
    unique_file: str,
) -> list[str]:
    u0, u1, u2 = scenario["shared_urls"]
    f0, f1 = scenario["shared_files"]
    base = scenario["baseline_system"]
    cand = scenario["candidate_system"]
    p_metric = scenario["primary_metric"]
    t_metric = scenario["tail_metric"]
    cost = scenario["cost_driver"]
    bottleneck = scenario["operational_bottleneck"]
    gov = scenario["governance_constraint"]
    stage = scenario["migration_stage"]
    probe = scenario["verification_probe"]
    fail = scenario["failure_scenario"]

    if slot_idx == 0:
        return [
            "## Evidence Review and Mechanism Analysis",
            (
                f"Evaluating {base} against {cand} centers on how architectural fundamentals control {p_metric} under sustained production load. "
                f"Primary specifications in {u0} and implementation hooks in {f0} confirm that the incumbent stack achieves predictable median latency when workload patterns stay inside planned capacity bands. "
                f"However, internal telemetry cross-checked against {u2} shows that throughput margins narrow rapidly once background maintenance overlaps peak customer traffic. "
                f"Documenting exact steady-state operating envelopes prevents teams from mistaking clean benchmark configurations for durable production headroom."
            ),
            (
                f"A closer read of {f1} highlights why {cand} alters the resource profile rather than eliminating underlying physical trade-offs. "
                f"Moving work onto the candidate design lowers steady-state contention on the hot path while shifting engineering complexity toward {cost}. "
                f"Instrumenting both paths side by side during {stage} exposes hidden serialization delays that synthetic load generators rarely trigger. "
                f"Keeping baseline parameters explicitly pinned lets reviewers separate architectural upside from simple hardware overprovisioning."
            ),
            "## Comparative Tradeoffs and Constraint Coupling",
            (
                f"Cost and reliability trade-offs tighten wherever {bottleneck} intersects {gov}. "
                f"Under nominal operating profiles, incremental tuning on {base} preserves institutional familiarity and avoids near-term migration staffing outlays. "
                f"Yet the same incumbent setup leaves slim safety margins whenever unexpected demand bursts or schema evolutions arrive simultaneously. "
                f"Reviewers weighing capital outlay against latency stability should treat {u1} as the baseline reference for long-term capacity growth."
            ),
            (
                f"Coupling effects around {t_metric} deserve explicit tracking alongside headline throughput numbers in {unique_url}. "
                f"Small drifts in retry cadence, queue depth, or cache warm-up compound across dependent subsystems before aggregate averages cross alert thresholds. "
                f"Separating fast-path latency budgets from reconciliation budgets keeps temporary operational hiccups from cascading into customer-visible regressions. "
                f"The appendix notes in {unique_file} outline concrete metric counters that isolate mechanical bottlenecks from upstream traffic volatility."
            ),
            "## Implementation Sequence and Rollback Protocol",
            (
                f"A reversible deployment path begins with {stage} so production traffic validates assumptions without risking irreversible state divergence. "
                f"During the initial validation window, automated checks execute {probe} and publish variance reports directly against the {base} control group. "
                f"If {fail} degrades {p_metric} past agreed tolerances, operators retain a single-switch traffic rollback path that restores incumbent routing within minutes. "
                f"Only after two consecutive audit cycles clear every parity invariant should teams decommission legacy capacity and lock in target operating budgets."
            ),
        ]
    if slot_idx == 1:
        return [
            "## Evidence Review and Mechanism Analysis",
            (
                f"Comparative benchmarking puts pressure on optimistic steady-state projections by examining where {base} breaks down relative to {cand}. "
                f"Stress records linked from {u1} and {f0} demonstrate that average-case measurements mask sharp nonlinear latency cliffs once concurrency climbs past design knees. "
                f"While simple configurations hold steady on isolated tests, multi-tenant contention amplifies queue wait times and erodes the buffer promised by baseline sizing guides. "
                f"Measuring percentile distributions across full billing and operational cycles reveals a substantially narrower safe zone than point estimates suggest."
            ),
            (
                f"Cross-referencing {u0} with field logs in {f1} clarifies why comparative baselines must model degraded states rather than healthy equilibrium alone. "
                f"Whenever {bottleneck} coincides with routine maintenance, the incumbent design spends disproportionate compute recovering stale state instead of serving fresh requests. "
                f"The candidate architecture absorbs those bursts more gracefully on {p_metric}, though it introduces new tuning surfaces around {cost}. "
                f"Explicit side-by-side latency percentiles recorded in {unique_url} keep both alternatives anchored to identical workload traces."
            ),
            "## Comparative Tradeoffs and Constraint Coupling",
            (
                f"Decision makers face a direct clash between short-term simplicity and multi-quarter tail resilience under {gov}. "
                f"Staying with {base} minimizes immediate re-architecture risk, but forces recurring manual intervention as data volume and partner concurrency expand. "
                f"Adopting {cand} buys substantial headroom on {p_metric}, provided the engineering organization budgets upfront for observability and failover drills. "
                f"Comparative sensitivity checks in {u2} show that deferring migration past the inflection point doubles cutover difficulty because live traffic leaves smaller maintenance windows."
            ),
            (
                f"Secondary interactions involving {t_metric} frequently decide whether a comparative advantage survives real-world production incidents. "
                f"A design that wins median latency by 40% still fails operational acceptance if {fail} leaves downstream consumers reconciling inconsistent records for hours. "
                f"Comparing both systems against identical recovery objectives exposes hidden operational labor that raw infrastructure bills omit. "
                f"Worksheet comparisons archived in {unique_file} normalize infrastructure spend alongside on-call escalation hours for an apples-to-apples ranking."
            ),
            "## Implementation Sequence and Rollback Protocol",
            (
                f"Comparative validation should gate promotion on empirical stress outcomes rather than calendar milestones. "
                f"Running {stage} under replayed peak traffic tests whether {cand} genuinely clears the bottleneck documented in {u1} without shifting failures downstream. "
                f"Execution of {probe} supplies objective pass-fail evidence before any binding commitments touch customer-facing SLAs. "
                f"Pre-authored rollback runbooks ensure that if tail metrics diverge unfavorably, traffic reverts cleanly to {base} while preserving forensic traces for post-mortem review."
            ),
        ]
    if slot_idx == 2:
        return [
            "## Evidence Review and Mechanism Analysis",
            (
                f"Practical delivery planning translates architectural claims for {cand} into staffing hours, migration risk, and measurable budget envelopes. "
                f"Operational reviews of {f0} and {f1} indicate that engineering overhead concentrates in glue code, schema adapters, and compliance sign-offs rather than core component setup. "
                f"Teams adopting new infrastructure often underestimate how much effort goes into training on-call responders and updating runbooks to reflect {u0}. "
                f"Grounding the schedule in verified team velocity prevents aggressive cutover promises from colliding with routine product releases."
            ),
            (
                f"Budget modeling drawn from {u2} and {unique_url} isolates {cost} as the dominant variable separating disciplined migrations from runaway cloud invoices. "
                f"Running {base} alongside {cand} during dual-operation windows temporarily raises compute and licensing spend by 35% to 50% until old pipelines retire. "
                f"Establishing clear sunset criteria prevents indefinite dual-maintenance, which otherwise drains sprint capacity and doubles defect triage scope. "
                f"Clear ownership assignments across platform, security, and finance stakeholders keep procurement and compliance checkpoints moving in parallel."
            ),
            "## Comparative Tradeoffs and Constraint Coupling",
            (
                f"Phased adoption balances delivery predictability against the hidden tax of prolonged coexistence under {gov}. "
                f"A big-bang weekend cutover looks cheaper on paper, yet exposes the business to catastrophic downtime if {bottleneck} surfaces unexpectedly on Monday morning. "
                f"Conversely, stretching {stage} past two quarters breeds configuration drift between legacy and candidate stacks while eroding executive sponsorship. "
                f"Setting explicit exit thresholds tied to {p_metric} and {t_metric} keeps the transition bounded and auditable."
            ),
            (
                f"Day-two operability hinges on how smoothly frontline engineers diagnose {fail} without escalating to a handful of original system authors. "
                f"Standardized dashboards, alert routing, and automated chaos checks documented in {u1} and {unique_file} compress mean time to recovery after cutover. "
                f"Operational readiness reviews should verify that junior responders can execute rollback steps unassisted before final traffic shifts proceed. "
                f"Treating documentation and rehearsal as ship-blocking deliverables avoids paying permanent operational interest on an otherwise sound architecture."
            ),
            "## Implementation Sequence and Rollback Protocol",
            (
                f"Execution proceeds across three bounded milestones: instrumenting baseline parity, running {stage}, and completing phased tenant cutover. "
                f"Milestone two requires {probe} to pass unattended across consecutive operating cycles while staying inside approved budget variance caps. "
                f"Every deployment wave maintains automated circuit breakers that pause rollout progression if error budgets burn faster than 2% per day. "
                f"Once steady-state metrics hold for thirty days post-cutover, legacy {base} resources are archived on a fixed teardown calendar to capture projected savings."
            ),
        ]
    return [
        "## Evidence Review and Mechanism Analysis",
        (
            f"An adversarial review assumes the favorable case for {cand} already looks persuasive and hunts for structural blind spots that mainstream benchmarks skip. "
            f"Inspecting failure modes across {u0}, {u1}, and {f0} shows that vendor documentation emphasizes happy-path scaling while burying edge-case consistency caveats in footnotes. "
            f"Because {base} has accumulated years of defensive workarounds around {gov}, replacing it discards subtle operational guardrails that teams only notice after an outage. "
            f"Skeptical scrutiny forces explicit proof that newly introduced failure modes are strictly less severe than the incumbent pain points."
        ),
        (
            f"Forensic examination of {f1} and {unique_url} underscores how {t_metric} acts as an early warning signal for unpriced systemic risk. "
            f"Standard averages stay green even while small cohorts suffer silent corruption, delayed reconciliation, or contractual SLA breaches triggered by {bottleneck}. "
            f"When {fail} hits under high stress, recovery depends on deterministic invariants that optimistic prototype trials rarely exercise end to end. "
            f"Treating worst-case tail behavior as a first-class acceptance gate counters optimism bias before irreversible commitments are signed."
        ),
        "## Comparative Tradeoffs and Constraint Coupling",
        (
            f"The central downside asymmetry sits between predictable gradual degradation in {base} and sudden nonlinear failure in {cand}. "
            f"Gradual latency creep gives leadership months of warning to throttle load or add hardware, whereas silent state drift or billing violations surface only during external audits. "
            f"Escalating {cost} under stress can also erase projected savings right when business volumes peak and budget flexibility disappears. "
            f"Decision committees citing {u2} should demand explicit downside bounds rather than accepting median ROI projections at face value."
        ),
        (
            f"Governance coupling around {gov} amplifies seemingly minor technical compromises into material regulatory or partner exposure. "
            f"Even a low-probability defect during {fail} carries outsized reputational cost if automated monitors fail to halt propagation within seconds. "
            f"Cross-checking independent postmortems cataloged in {unique_file} confirms that multi-component transitions fail most often at boundary handoffs between old and new control planes. "
            f"Preserving an explicit minority dissent record ensures those boundary hazards remain visible throughout executive review."
        ),
        "## Implementation Sequence and Rollback Protocol",
        (
            f"Before authorizing full migration, skeptics require an adversarial verification gate anchored on {probe} under realistic fault injection. "
            f"Running {stage} without deliberately triggering {fail} proves only that normal days work, leaving the decisive tail hypothesis untested. "
            f"Acceptance requires automated kill switches that isolate defective batches, preserve audit logs, and restore {base} authority with zero manual data surgery. "
            f"If the candidate architecture cannot clear those red-team thresholds cleanly, the prudent call is targeted remediation on incumbent bottlenecks rather than a wholesale swap."
        ),
    ]


def _build_deep_sections(
    scenario: dict[str, Any],
    slot_idx: int,
    unique_url: str,
    unique_file: str,
) -> list[str]:
    domain = scenario["domain"]
    u0, u1, u2 = scenario["shared_urls"]
    f0, f1 = scenario["shared_files"]
    base = scenario["baseline_system"]
    cand = scenario["candidate_system"]
    p_metric = scenario["primary_metric"]
    t_metric = scenario["tail_metric"]
    cost = scenario["cost_driver"]
    bottleneck = scenario["operational_bottleneck"]
    gov = scenario["governance_constraint"]
    stage = scenario["migration_stage"]
    probe = scenario["verification_probe"]
    fail = scenario["failure_scenario"]

    if slot_idx == 0:
        return [
            "## Sensitivity Sweep and Regime Boundary Stress",
            (
                f"Extending the mechanical analysis across 0.5x, 1.5x, and 3.0x volume trajectories clarifies where {base} versus {cand} crosses economic break-even. "
                f"At 0.5x current load, incumbent infrastructure absorbs demand with minimal tuning and avoids fixed orchestration overhead tied to {cost}. "
                f"At 1.5x demand, {bottleneck} forces manual capacity interventions roughly every six weeks unless architectural offloading starts early. "
                f"By 3.0x volume, {p_metric} under the baseline degrades sharply enough that emergency migration would cost far more than planned execution."
            ),
            (
                f"Boundary stress simulations calibrated to {f0} also test compound events where {fail} coincides with elevated read traffic. "
                f"Recording queue saturation, memory pressure, and reconciliation lag simultaneously reveals which subsystem hits hard limits first. "
                f"Keeping a 25% headroom buffer on critical workers prevents minor retry storms from tipping the cluster into metastable collapse. "
                f"These sensitivity curves provide concrete numerical triggers for leadership rather than vague qualitative migration milestones."
            ),
            "## Governance Audit, Stakeholder Impact, and Long-Horizon Monitoring",
            (
                f"Sustaining architectural integrity over a twelve-quarter horizon requires explicit ownership of {gov} across platform and domain teams. "
                f"Quarterly architecture reviews should re-verify assumptions logged against {u0} and {u2} whenever upstream software versions or vendor tariffs shift. "
                f"Automated drift checks tied to {probe} alert owners before slow configuration creep erodes the performance margins won during initial rollout. "
                f"Publishing monthly scorecards for {p_metric} and {t_metric} keeps technical tradeoffs legible to non-engineering executives."
            ),
            (
                f"Stakeholder handoffs between product, reliability, and finance teams benefit from a single shared change calendar during {stage}. "
                f"Pre-agreeing who holds authority to halt promotion when anomalies surface removes political friction during high-stress incident bridges. "
                f"Post-cutover retrospectives archived alongside {unique_file} capture real cost actuals against pre-project forecasts to sharpen future capacity models. "
                f"Disciplined long-horizon instrumentation turns a one-off migration decision into a repeatable organizational capability."
            ),
        ]
    if slot_idx == 1:
        return [
            "## Sensitivity Sweep and Regime Boundary Stress",
            (
                f"Multi-regime comparative stress sweeps test whether the performance gap between {base} and {cand} holds under adverse macro and workload shifts. "
                f"Varying arrival burstiness, payload skew, and network jitter across twelve synthetic profiles exposes brittle configurations that single-point tests flatter. "
                f"In calm regimes, both architectures stay within SLA, narrowing the immediate payoff from switching away from incumbent tooling. "
                f"Under correlated tail bursts tied to {fail}, however, comparative divergence widens dramatically and dominates five-year expected outage cost."
            ),
            (
                f"Sensitivity checks referencing {u1} and {f1} further isolate how changes in {cost} alter total cost of ownership rankings. "
                f"If infrastructure unit prices rise 20% or team attrition delays rollout by two quarters, payback periods stretch by nearly a full year. "
                f"Conversely, faster organic demand growth pulls break-even forward because {bottleneck} hits incumbent limits months ahead of schedule. "
                f"Presenting break-even contours across demand and staffing axes equips decision makers to act promptly when external conditions shift."
            ),
            "## Governance Audit, Stakeholder Impact, and Long-Horizon Monitoring",
            (
                f"Comparative governance audits confirm that both options must satisfy identical evidence trails under {gov} rather than granting legacy systems informal exemptions. "
                f"External auditors evaluating {t_metric} expect deterministic lineage logs, reproducible configuration snapshots, and signed change approvals regardless of vendor stack. "
                f"Embedding automated compliance assertions directly into continuous deployment pipelines cuts manual audit preparation overhead after migration completes. "
                f"Shared benchmark repositories referenced at {unique_url} guarantee future reviewers can rerun exact comparative baselines without guesswork."
            ),
            (
                f"Long-horizon tracking for {domain} pairs saturation alerts in {f0} with actuals in {f1} so comparisons stay current. "
                f"Whenever quarterly telemetry diverges over 15% on {cost}, owners rerun {probe} instead of trusting stale assumptions. "
                f"Cross-training responders on both {base} fallbacks and {cand} runbooks protects continuity through team rotations. "
                f"Clear sunset dates after {stage} keep temporary harnesses lean once the strategic path is settled."
            ),
        ]
    if slot_idx == 2:
        return [
            "## Sensitivity Sweep and Regime Boundary Stress",
            (
                f"Delivery sensitivity analysis tests project schedules and budgets against hiring delays, vendor slippage, and competing product priorities. "
                f"A four-week slip in upstream compliance approval pushes {stage} across peak seasonal traffic, raising dual-run infrastructure outlays by 18%. "
                f"Modeling conservative, expected, and aggressive staffing curves demonstrates that reserving 15% contingency capacity protects critical-path milestones. "
                f"Without explicit buffer allocation, routine bug triage steals engineering focus from {probe} and pressures teams into skipping validation steps."
            ),
            (
                f"Operational load sweeps grounded in {f0} and {f1} quantify on-call burden before and after adopting {cand}. "
                f"Tracking alert volume per thousand requests alongside {p_metric} verifies that migration actually reduces human toil rather than relocating it. "
                f"If {bottleneck} persists in adjacent upstream services, shifting the core tier alone delivers only partial reliability relief until neighboring queues upgrade. "
                f"Sequencing dependency fixes ahead of final traffic cutover prevents disappointing post-launch incident rates."
            ),
            "## Governance Audit, Stakeholder Impact, and Long-Horizon Monitoring",
            (
                f"Stakeholder alignment across finance, legal, security, and customer support determines whether technical delivery translates into smooth commercial rollout. "
                f"Customer-facing teams need clear communication templates before {stage} begins so enterprise accounts understand maintenance windows and {gov} protections. "
                f"Procurement agreements should include exit clauses and usage-tier renegotiation checkpoints tied directly to {cost} milestones. "
                f"Transparent biweekly status briefs anchored on objective defect and latency counts build executive trust throughout the transition."
            ),
            (
                f"Post-migration governance establishes a 90-day stabilization audit verifying that {t_metric} and operational spend track within planned bands. "
                f"Runbook drills conducted sixty days after launch confirm that newly hired responders handle {fail} smoothly using documentation at {unique_file}. "
                f"Retiring deprecated monitoring rules, IAM policies, and fallback scripts on schedule eliminates lingering security surface area. "
                f"Closing the project with an audited benefits realization memo ensures lessons feed directly into the next infrastructure roadmap."
            ),
        ]
    return [
        "## Sensitivity Sweep and Regime Boundary Stress",
        (
            f"Red-team sensitivity modeling probes compound failure combinations that individual engineering teams typically classify as out of scope. "
            f"Simulating {fail} at the exact moment a routine software upgrade rolls out tests whether automated safeguards degrade safely or amplify cascading damage. "
            f"Under extreme skew, hidden assumptions inside {cand} regarding clock synchronization, retry budgets, or {cost} can fail simultaneously. "
            f"Stress sweeps calibrated against {u0} and {u1} expose thin margins that disappear once real customer behavior deviates from clean test fixtures."
        ),
        (
            f"Skeptical boundary checks also challenge the assumption that rollback to {base} remains trivial after partial traffic cutover. "
            f"Once schemas diverge or downstream partners adapt to new semantics, reverse migration often proves slower and riskier than forward repair. "
            f"Quantifying the exact point of no return during {stage} stops teams from relying on theoretical reversibility that vanishes in production. "
            f"Requiring live rollback rehearsals under load converts paper safety guarantees into verified operational resilience."
        ),
        "## Governance Audit, Stakeholder Impact, and Long-Horizon Monitoring",
        (
            f"Independent audit oversight under {gov} demands adversarial review checkpoints that remain structurally separate from the delivery team championing {cand}. "
            f"Incentive alignment matters because builders rewarded for shipping on schedule naturally discount low-frequency tail hazards tied to {t_metric}. "
            f"Maintaining an external sign-off gate on {probe} ensures unresolved minority objections receive documented disposition rather than quiet deferral. "
            f"Archival audit packets linked to {u2} and {unique_file} preserve exact falsification thresholds for future incident investigators."
        ),
        (
            f"Long-horizon risk governance institutes continuous canary probes that keep testing the rejected failure hypotheses long after launch celebration fades. "
            f"Because workload distributions and vendor defaults evolve silently, an objection falsified in Q1 can re-emerge in Q4 when {bottleneck} shifts under higher scale. "
            f"Automated anomaly detectors wired directly to pre-committed escalation paths protect downstream stakeholders before minor drifts grow into systemic outages. "
            f"Sustained skepticism paired with concrete observable falsifiers keeps institutional risk calibrated without paralyzing legitimate progress."
        ),
    ]


def _build_slot_memo_and_ledger(
    scenario: dict[str, Any],
    case_idx: int,
    slot_idx: int,
    stratum_name: str,
) -> tuple[str, dict[str, Any]]:
    sid, family, lens_id, _ = SLOT_SPECS[slot_idx]
    domain = scenario["domain"]
    u0, u1, u2 = scenario["shared_urls"]
    f0, f1 = scenario["shared_files"]
    unique_url = f"https://notes.example.org/{scenario['topic']}/{lens_id}-2026"
    unique_file = f"docs/{scenario['topic']}/{lens_id}_appendix.md:{10 + slot_idx * 15}-{40 + slot_idx * 15}"

    if slot_idx == 0:
        summary_line = (
            f"This primary-mechanics track evaluates {scenario['baseline_system']} versus {scenario['candidate_system']} "
            f"for {domain}, focusing on verified throughput boundaries, {scenario['primary_metric']}, and reversible staging."
        )
        c2_text = f"Primary benchmark evidence indicates that {scenario['contradiction_a']}."
        q2_ans = f"Baseline telemetry supports the view that {scenario['contradiction_a']}."
        rival_text = f"Rival view: sustained growth in {scenario['operational_bottleneck']} could outpace incremental tuning and force an earlier structural migration."
        falsifier_text = f"Falsifier: three consecutive weekly regressions in {scenario['primary_metric']} despite tuned parameters would flip this recommendation."
    elif slot_idx == 1:
        summary_line = (
            f"This comparative-baseline track stress-tests {scenario['baseline_system']} against {scenario['candidate_system']} "
            f"across degraded states, measuring where {scenario['operational_bottleneck']} breaks optimistic steady-state projections."
        )
        c2_text = f"Comparative stress testing contradicts the optimistic baseline and shows that {scenario['contradiction_b']}."
        q2_ans = f"Comparative testing disagrees with the conservative baseline because {scenario['contradiction_b']}."
        rival_text = f"Rival view: tighter workload shaping and selective caching around {scenario['baseline_system']} might delay the inflection point by twelve months."
        falsifier_text = f"Falsifier: production shadow traces holding below half the stress threshold during {scenario['failure_scenario']} for 60 days would falsify this comparative warning."
    elif slot_idx == 2:
        summary_line = (
            f"This practical-implications track costs delivery staffing, {scenario['cost_driver']}, and staged rollout sequencing "
            f"for {domain} while safeguarding {scenario['governance_constraint']}."
        )
        c2_text = f"Operational rollout costing indicates that {scenario['migration_stage']} caps cutover downtime while bounding {scenario['cost_driver']}."
        q2_ans = f"Operational budgets favor phased validation before full cutover given the divergence between baseline stability and peak-load tail risks."
        rival_text = "Rival view: running dual systems during a prolonged phased cutover could cost more in engineering attention than a direct weekend switch."
        falsifier_text = "Falsifier: dual-run operational overhead exceeding 25% of team sprint capacity for two sprints would reverse the phased preference."
    else:
        summary_line = (
            f"This adversarial-skeptic track challenges the consensus migration case for {domain} by auditing tail failure modes, "
            f"{scenario['tail_metric']}, and unpriced operational exposure during {scenario['failure_scenario']}."
        )
        c2_text = f"Red-team audit confirms that unstated tail interactions around {scenario['tail_metric']} dominate downside outcomes in {domain}."
        q2_ans = f"The core risk sits outside average benchmarks: {scenario['minority_objection']}"
        rival_text = scenario["minority_objection"]
        falsifier_text = scenario["minority_falsifier"]

    c1_text = f"Authoritative documentation for {domain} establishes strict boundary invariants as of 2026-12-26 ({u0}, {f0})."
    c3_text = f"Resource scaling models estimate a 1.6x to 2.4x spread in {scenario['cost_driver']} between baseline and peak demand regimes ({u1}, {f1})."
    c4_text = f"Working assumptions treat current staffing capacity, {scenario['governance_constraint']}, and vendor SLA tiers as fixed over the next four quarters ({u2})."
    c5_text = f"Net synthesis judgment weights verifiable tail-risk resilience on {scenario['tail_metric']} above nominal best-case throughput ({unique_url}, {unique_file})."

    q1_ans = f"Core mechanics for {domain} are governed by documented throughput, {scenario['primary_metric']}, and recovery boundaries verified on 2026-12-26."
    q3_ans = f"The decisive reversal condition is whether {scenario['verification_probe']} keeps {scenario['tail_metric']} inside budget during a controlled 30-day shadow drill."

    gap_1 = f"Live production telemetry beyond Q4 2026 snapshots was unavailable for {lens_id} in {scenario['topic']} (case {case_idx + 1})."
    gap_2 = f"Third-party vendor internal incident logs outside public postmortems could not be audited directly for {sid} ({family})."

    extra_sections: list[str] = []
    if stratum_name in ("standard", "deep"):
        extra_sections.extend(_build_standard_sections(scenario, slot_idx, unique_url, unique_file))
    if stratum_name == "deep":
        extra_sections.extend(_build_deep_sections(scenario, slot_idx, unique_url, unique_file))

    memo_lines = [
        f"# Stage 1 Memo: {scenario['topic']} ({sid}, {lens_id})",
        "",
        f"As-of date: 2026-12-26 | Track: {lens_id} | Family: {family} | Stratum: {stratum_name}",
        "",
        "## Executive Summary",
        summary_line,
        "",
        "## Core Claims",
        f"- **C1 (fact):** {c1_text}",
        f"- **C2 (fact):** {c2_text} Source: {u1}, {f0}, dated 2026-12-26.",
        f"- **C3 (estimate):** {c3_text}",
        f"- **C4 (assumption):** {c4_text}",
        f"- **C5 (judgment):** {c5_text}",
        "",
    ]
    if extra_sections:
        memo_lines.extend(extra_sections)
        memo_lines.append("")
    memo_lines.extend([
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
    ])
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


def _sample_plan_for_scenario(scenario: dict[str, Any], *, depth: str) -> dict[str, Any]:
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
        "depth": depth,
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


def _run_stratum(stratum: dict[str, Any]) -> dict[str, Any]:
    stratum_name = str(stratum["name"])
    depth = str(stratum["depth"])
    profile = council.DEPTH_PROFILES[depth]
    nominal_ceiling_words = int(profile["word_max"])
    validator_ceiling_words = int(nominal_ceiling_words * VALIDATOR_CEILING_MULTIPLIER)

    case_results: list[dict[str, Any]] = []
    variant_a_total_memos = 0
    variant_a_prose_nominal_breaches = 0
    variant_a_nominal_breaches = 0
    variant_a_validator_breaches = 0
    variant_a_validator_complete = 0
    variant_a_sim_1200_failures = 0
    variant_a_sim_nominal_failures = 0
    variant_a_prose_words_all: list[int] = []
    variant_a_ledger_words_all: list[int] = []
    variant_a_combined_words_all: list[int] = []
    lexical_ratios: list[float] = []
    total_duplicate_sentences = 0
    seen_prose_paragraphs: set[str] = set()
    total_prose_paragraphs = 0
    cross_case_duplicate_paragraphs = 0

    variant_b_full_words_all: list[int] = []
    variant_b_digest_words_all: list[int] = []
    variant_b_net_words_all: list[int] = []
    variant_b_net_reductions: list[float] = []
    variant_b_raw_reductions: list[float] = []
    variant_b_dedup_ratios: list[float] = []
    variant_b_missed_dissent = 0
    variant_b_parse_failures = 0

    with tempfile.TemporaryDirectory() as tmp:
        tmp_root = Path(tmp)
        for case_idx, scenario in enumerate(SCENARIOS):
            plan = _sample_plan_for_scenario(scenario, depth=depth)
            state = council.init_run_dir(
                topic=scenario["topic"],
                run_id=f"{stratum_name}-{scenario['id']}",
                question=f"Evaluate {scenario['domain']}.",
                plan=plan,
                base_dir=tmp_root,
            )
            rdir = Path(state["run_dir"])
            case_a_nominal = 0
            case_a_validator = 0
            case_a_sim_1200 = 0

            for slot_idx, (sid, _, _, _) in enumerate(SLOT_SPECS):
                memo_text, ledger = _build_slot_memo_and_ledger(scenario, case_idx, slot_idx, stratum_name)
                total_duplicate_sentences += _count_duplicate_sentences(memo_text)
                for para in _extract_prose_paragraphs(memo_text):
                    total_prose_paragraphs += 1
                    if para in seen_prose_paragraphs:
                        cross_case_duplicate_paragraphs += 1
                    else:
                        seen_prose_paragraphs.add(para)
                mpath = Path(state["slots"][sid]["memo_path"])
                mpath.write_text(memo_text, encoding="utf-8")
                council.record_run_update(rdir, slot_id=sid, status="succeeded")

                mval = council.validate_memo_file(
                    mpath,
                    shared_questions=plan["brief_spec"]["shared_questions"],
                    depth=depth,
                )
                if mval["grade"] != "COMPLETE":
                    raise RuntimeError(
                        f"Pilot fixture {stratum_name}/{scenario['id']}/{sid} did not grade COMPLETE: {mval['issues']}"
                    )
                lexical_ratios.append(float(mval["lexical_ratio"]))

                prose_words = int(mval["word_count"])
                ledger_block = "\n\n```json\n" + json.dumps(ledger, indent=2) + "\n```\n"
                ledger_words = len(council._WORD_TOKEN_RE.findall(ledger_block))
                combined_text = memo_text + ledger_block
                combined_path = tmp_root / f"{stratum_name}-{scenario['id']}-{sid}-combined.md"
                combined_path.write_text(combined_text, encoding="utf-8")
                combined_val = council.validate_memo_file(
                    combined_path,
                    shared_questions=plan["brief_spec"]["shared_questions"],
                    depth=depth,
                )
                combined_words = int(combined_val["word_count"])

                variant_a_total_memos += 1
                variant_a_prose_words_all.append(prose_words)
                variant_a_ledger_words_all.append(ledger_words)
                variant_a_combined_words_all.append(combined_words)

                if prose_words > nominal_ceiling_words:
                    variant_a_prose_nominal_breaches += 1
                if combined_words > nominal_ceiling_words:
                    variant_a_nominal_breaches += 1
                    case_a_nominal += 1
                if any(str(issue).startswith("exceeds_word_ceiling") for issue in combined_val["issues"]):
                    variant_a_validator_breaches += 1
                    case_a_validator += 1
                if combined_val["grade"] == "COMPLETE":
                    variant_a_validator_complete += 1

                for limit_words, is_1200 in ((SIMULATED_TRUNCATION_WORDS, True), (nominal_ceiling_words, False)):
                    truncated = _truncate_at_word_limit(combined_text, limit_words)
                    try:
                        parsed = council.extract_json_payload(truncated)
                        if not isinstance(parsed, dict) or "claims" not in parsed:
                            raise ValueError("incomplete ledger")
                    except (ValueError, council.CouncilError):
                        if is_1200:
                            variant_a_sim_1200_failures += 1
                            case_a_sim_1200 += 1
                        else:
                            variant_a_sim_nominal_failures += 1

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

            variant_b_full_words_all.append(full_words)
            variant_b_digest_words_all.append(digest_words)
            variant_b_net_words_all.append(net_chair_words)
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
                "variant_a_nominal_ceiling_breaches": case_a_nominal,
                "variant_a_validator_ceiling_breaches": case_a_validator,
                "variant_a_simulated_1200w_truncation_parse_failures": case_a_sim_1200,
            })

    total_cases = len(SCENARIOS)
    mean_net_red = round(sum(variant_b_net_reductions) / max(1, len(variant_b_net_reductions)), 1)
    min_net_red = min(variant_b_net_reductions) if variant_b_net_reductions else 0.0
    max_net_red = max(variant_b_net_reductions) if variant_b_net_reductions else 0.0
    mean_raw_red = round(sum(variant_b_raw_reductions) / max(1, len(variant_b_raw_reductions)), 1)
    mean_dedup = round(sum(variant_b_dedup_ratios) / max(1, len(variant_b_dedup_ratios)), 1)
    b_parse_fail_pct = round((variant_b_parse_failures / max(1, total_cases)) * 100.0, 1)

    a_nominal_pct = round((variant_a_nominal_breaches / max(1, variant_a_total_memos)) * 100.0, 1)
    a_validator_pct = round((variant_a_validator_breaches / max(1, variant_a_total_memos)) * 100.0, 1)
    a_sim_1200_pct = round((variant_a_sim_1200_failures / max(1, variant_a_total_memos)) * 100.0, 1)
    a_sim_nominal_pct = round((variant_a_sim_nominal_failures / max(1, variant_a_total_memos)) * 100.0, 1)

    gate_applicable = bool(stratum["ship_gate_applicable"])
    gate_passed = (
        mean_net_red >= MIN_NET_REDUCTION_GATE
        and min_net_red >= MIN_NET_REDUCTION_GATE
        and variant_b_missed_dissent == 0
        and b_parse_fail_pct < MAX_PARSE_FAILURE_GATE
    )

    return {
        "name": stratum_name,
        "depth": depth,
        "target_memo_words": stratum["target_words"],
        "nominal_ceiling_words": nominal_ceiling_words,
        "validator_ceiling_words": validator_ceiling_words,
        "mean_memo_words": round(sum(variant_a_prose_words_all) / max(1, len(variant_a_prose_words_all)), 1),
        "min_memo_words": min(variant_a_prose_words_all) if variant_a_prose_words_all else 0,
        "max_memo_words": max(variant_a_prose_words_all) if variant_a_prose_words_all else 0,
        "mean_lexical_ratio": round(sum(lexical_ratios) / max(1, len(lexical_ratios)), 3),
        "duplicate_sentence_count": total_duplicate_sentences,
        "prose_paragraph_count": total_prose_paragraphs,
        "distinct_prose_paragraphs": len(seen_prose_paragraphs),
        "cross_case_duplicate_paragraphs": cross_case_duplicate_paragraphs,
        "variant_a_embedded_ledger": {
            "memos_evaluated": variant_a_total_memos,
            "nominal_ceiling_words": nominal_ceiling_words,
            "validator_ceiling_words": validator_ceiling_words,
            "mean_prose_words": round(sum(variant_a_prose_words_all) / max(1, len(variant_a_prose_words_all)), 1),
            "min_prose_words": min(variant_a_prose_words_all) if variant_a_prose_words_all else 0,
            "max_prose_words": max(variant_a_prose_words_all) if variant_a_prose_words_all else 0,
            "prose_only_nominal_ceiling_breaches": variant_a_prose_nominal_breaches,
            "mean_ledger_words": round(sum(variant_a_ledger_words_all) / max(1, len(variant_a_ledger_words_all)), 1),
            "mean_combined_words": round(sum(variant_a_combined_words_all) / max(1, len(variant_a_combined_words_all)), 1),
            "min_combined_words": min(variant_a_combined_words_all) if variant_a_combined_words_all else 0,
            "max_combined_words": max(variant_a_combined_words_all) if variant_a_combined_words_all else 0,
            "nominal_ceiling_breaches": variant_a_nominal_breaches,
            "nominal_ceiling_breach_rate_pct": a_nominal_pct,
            "validator_ceiling_breaches": variant_a_validator_breaches,
            "validator_ceiling_breach_rate_pct": a_validator_pct,
            "validator_combined_complete_memos": variant_a_validator_complete,
            "simulated_truncation_stress_test_note": (
                "Hypothetical hard-truncation stress test at 1200w; validate_memo_file never truncates memos "
                f"and only flags exceeds_word_ceiling above 1.4x nominal word_max ({validator_ceiling_words}w for depth={depth})."
            ),
            "simulated_1200w_truncation_parse_failures": variant_a_sim_1200_failures,
            "simulated_1200w_truncation_parse_failure_rate_pct": a_sim_1200_pct,
            "simulated_nominal_truncation_parse_failures": variant_a_sim_nominal_failures,
            "simulated_nominal_truncation_parse_failure_rate_pct": a_sim_nominal_pct,
        },
        "variant_b_deterministic_digest": {
            "mean_full_memo_words": round(sum(variant_b_full_words_all) / max(1, len(variant_b_full_words_all)), 1),
            "mean_digest_words": round(sum(variant_b_digest_words_all) / max(1, len(variant_b_digest_words_all)), 1),
            "mean_net_chair_words": round(sum(variant_b_net_words_all) / max(1, len(variant_b_net_words_all)), 1),
            "mean_raw_reduction_pct": mean_raw_red,
            "mean_net_reduction_pct": mean_net_red,
            "min_net_reduction_pct": min_net_red,
            "max_net_reduction_pct": max_net_red,
            "minority_dissent_preserved_cases": total_cases - variant_b_missed_dissent,
            "missed_minority_dissent": variant_b_missed_dissent,
            "mean_source_dedup_pct": mean_dedup,
            "parse_failures": variant_b_parse_failures,
            "parse_failure_rate_pct": b_parse_fail_pct,
            "digest_recommended": (
                gate_passed
                if gate_applicable
                else (
                    mean_net_red > 0.0
                    and variant_b_missed_dissent == 0
                    and b_parse_fail_pct < MAX_PARSE_FAILURE_GATE
                )
            ),
        },
        "ship_gate": {
            "applicable": gate_applicable,
            "passed": gate_passed if gate_applicable else None,
            "note": (
                "Ship Gate stratum (must clear >=30% net reduction, 0 missed minority dissent, <5% parse failures)."
                if gate_applicable
                else "Informational length-sensitivity stratum: short concise memos incur digest overhead and should be read directly."
            ),
        },
        "cases": case_results,
    }


def run_pilot() -> dict[str, Any]:
    strata_reports: dict[str, dict[str, Any]] = {}
    for stratum in STRATA:
        strata_reports[str(stratum["name"])] = _run_stratum(stratum)

    total_cases = len(SCENARIOS)
    memos_per_case = len(SLOT_SPECS)

    short_rep = strata_reports["short_concise"]
    std_rep = strata_reports["standard"]
    deep_rep = strata_reports["deep"]

    std_passed = bool(std_rep["ship_gate"]["passed"])
    deep_passed = bool(deep_rep["ship_gate"]["passed"])
    overall_passed = std_passed and deep_passed

    short_vb = short_rep["variant_b_deterministic_digest"]
    std_vb = std_rep["variant_b_deterministic_digest"]
    deep_vb = deep_rep["variant_b_deterministic_digest"]

    short_net = short_vb["mean_net_reduction_pct"]
    std_net = std_vb["mean_net_reduction_pct"]
    deep_net = deep_vb["mean_net_reduction_pct"]

    short_dissent = int(short_vb["minority_dissent_preserved_cases"])

    recommended_strata: list[str] = []
    use_digest_for: list[str] = []
    read_directly_for: list[str] = []
    stratum_use_notes = {
        "standard": f"standard multi-memo runs (~800-1200w/memo; validated on {memos_per_case}-memo workloads as a conservative default)",
        "deep": f"deep multi-memo runs (~1000-1500w/memo; validated on {memos_per_case}-memo workloads as a conservative default)",
    }
    if short_vb["digest_recommended"]:
        recommended_strata.append("short_concise")
        use_digest_for.append(
            f"quick / short concise multi-memo runs (~350-450w/memo; validated on {memos_per_case}-memo workloads)"
        )
    else:
        read_directly_for.append(
            "quick / short concise memos (~350-450w/memo; negative net reduction because digest scaffolding outweighs savings)"
        )

    passed_clauses: list[str] = []
    failed_clauses: list[str] = []
    for sname, srep, svb in (
        ("standard", std_rep, std_vb),
        ("deep", deep_rep, deep_vb),
    ):
        clause = (
            f"{sname} ({svb['mean_net_reduction_pct']}% mean net reduction, "
            f"{int(svb['minority_dissent_preserved_cases'])}/{total_cases} minority dissent preserved, "
            f"{int(svb['parse_failures'])}/{total_cases} parse failures)"
        )
        if bool(srep["ship_gate"]["passed"]):
            recommended_strata.append(sname)
            use_digest_for.append(stratum_use_notes[sname])
            passed_clauses.append(clause)
        else:
            read_directly_for.append(f"{sname} runs (failed pilot ship gate)")
            failed_clauses.append(clause)

    short_clause = (
        f"short_concise / quick memos showed {short_net}% mean net change "
        f"({short_dissent}/{total_cases} minority dissent preserved)"
    )
    if passed_clauses and not failed_clauses:
        guidance_summary = (
            f"Use digest on {' and '.join(passed_clauses)} multi-memo runs "
            f"(validated on {memos_per_case}-memo workloads as a conservative default); "
            f"read short_concise / quick memos directly ({short_clause}, so digest scaffolding outweighs savings)."
        )
    elif passed_clauses and failed_clauses:
        guidance_summary = (
            f"Ship gate failed overall: do not recommend {' or '.join(failed_clauses)}; "
            f"only {' and '.join(passed_clauses)} cleared the gate on tested {memos_per_case}-memo workloads; "
            f"{short_clause}."
        )
    else:
        guidance_summary = (
            f"Ship gate failed: do not recommend digest for {' or '.join(failed_clauses)} "
            f"on tested {memos_per_case}-memo workloads; {short_clause}."
        )

    return {
        "cases_evaluated": total_cases,
        "memos_per_case": memos_per_case,
        "strata_evaluated": [str(s["name"]) for s in STRATA],
        "assumptions": {
            "workload_kind": "multi_strata_synthetic_domain_regression",
            "workload_note": (
                "Evaluates three memo-length strata across 10 scenarios (40 varied memos per stratum, zero repeated filler paragraphs) "
                "with a fixed 300w/case reread budget; net reduction scales strongly with memo length."
            ),
            "reread_words_per_crux": REREAD_WORDS_PER_CRUX,
            "cruxes_per_case": CRUXES_PER_CASE,
            "total_reread_words_per_case": REREAD_WORDS_PER_CRUX * CRUXES_PER_CASE,
            "validator_ceiling_multiplier": VALIDATOR_CEILING_MULTIPLIER,
            "variant_a_truncation_stress_test_words": SIMULATED_TRUNCATION_WORDS,
            "variant_a_truncation_note": (
                "simulated_1200w_truncation_parse_failures is a hypothetical hard-truncation stress test, "
                "not actual validate_memo_file behavior (validate_memo_file does not truncate and flags word count only above 1.4x word_max)."
            ),
        },
        "strata": strata_reports,
        "variant_a_embedded_ledger": std_rep["variant_a_embedded_ledger"],
        "variant_b_deterministic_digest": std_vb,
        "break_even_guidance": {
            "tested_memos_per_case": memos_per_case,
            "recommended_strata": recommended_strata,
            "use_digest_for": use_digest_for,
            "read_directly_for": read_directly_for,
            "measured_net_reduction_pct": {
                "short_concise": short_net,
                "standard": std_net,
                "deep": deep_net,
            },
            "summary": guidance_summary,
        },
        "ship_gate": {
            "passed": overall_passed,
            "evaluated_strata": ["standard", "deep"],
            "standard_passed": std_passed,
            "deep_passed": deep_passed,
            "short_concise_mean_net_reduction_pct": short_net,
            "thresholds": {
                "min_net_reduction_pct": MIN_NET_REDUCTION_GATE,
                "max_missed_minority_dissent": 0,
                "max_parse_failure_rate_pct": MAX_PARSE_FAILURE_GATE,
            },
        },
        "cases": std_rep["cases"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Multi-strata offline 10-case paired pilot for council.py digest")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit machine-readable JSON report")
    args = parser.parse_args(argv)

    report = run_pilot()
    if args.as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(
            f"Digest Multi-Strata Pilot ({report['cases_evaluated']} scenarios x {report['memos_per_case']} memos x "
            f"{len(report['strata_evaluated'])} length strata, 300w/case reread budget)"
        )
        for sname in report["strata_evaluated"]:
            srep = report["strata"][sname]
            va = srep["variant_a_embedded_ledger"]
            vb = srep["variant_b_deterministic_digest"]
            sg = srep["ship_gate"]
            gate_lbl = "INFO (read directly)" if not sg["applicable"] else ("PASS" if sg["passed"] else "FAIL")
            print(
                f"[{sname} | depth={srep['depth']} | mean {srep['mean_memo_words']}w/memo "
                f"(range {srep['min_memo_words']}-{srep['max_memo_words']}w, "
                f"dup_sentences={srep['duplicate_sentence_count']}, "
                f"dup_paragraphs={srep['cross_case_duplicate_paragraphs']})]"
            )
            print(
                f"  Variant A (embedded JSON ledger): mean {va['mean_prose_words']}w prose + {va['mean_ledger_words']}w ledger = "
                f"{va['mean_combined_words']}w (range {va['min_combined_words']}-{va['max_combined_words']}w), "
                f"nominal_ceiling_breaches (>{va['nominal_ceiling_words']}w) {va['nominal_ceiling_breaches']}/{va['memos_evaluated']} "
                f"({va['nominal_ceiling_breach_rate_pct']}%), "
                f"validator_ceiling_breaches (>{va['validator_ceiling_words']}w, 1.4x actual validate_memo_file rule) "
                f"{va['validator_ceiling_breaches']}/{va['memos_evaluated']} ({va['validator_ceiling_breach_rate_pct']}%), "
                f"hypothetical simulated_{va['nominal_ceiling_words']}w_truncation_parse_failures "
                f"{va['simulated_nominal_truncation_parse_failures']}/{va['memos_evaluated']} "
                f"({va['simulated_nominal_truncation_parse_failure_rate_pct']}%)"
            )
            print(
                f"  Variant B (deterministic digest + {report['assumptions']['total_reread_words_per_case']}w rereads/case): "
                f"full {vb['mean_full_memo_words']}w -> digest {vb['mean_digest_words']}w + 300w = {vb['mean_net_chair_words']}w, "
                f"mean net reduction {vb['mean_net_reduction_pct']}% (min {vb['min_net_reduction_pct']}%, max {vb['max_net_reduction_pct']}%; "
                f"raw {vb['mean_raw_reduction_pct']}%), "
                f"minority dissent preserved {vb['minority_dissent_preserved_cases']}/{report['cases_evaluated']} (missed {vb['missed_minority_dissent']}), "
                f"source dedup {vb['mean_source_dedup_pct']}%, "
                f"parse failure {vb['parse_failures']}/{report['cases_evaluated']} ({vb['parse_failure_rate_pct']}%) -> {gate_lbl}"
            )
        print(f"Break-Even Guidance: {report['break_even_guidance']['summary']}")
        print(f"Ship Gate (standard + deep): {'PASS' if report['ship_gate']['passed'] else 'FAIL'}")

    return 0 if report["ship_gate"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
