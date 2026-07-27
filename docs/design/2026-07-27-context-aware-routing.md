# Context-Aware Model Routing and Bounded Repository Context

Date: 2026-07-27

Status: implemented baseline in AI Router 0.10.0

This design extends the `RepositoryContextContract`, routing, and failure
behavior from `2026-07-25-persistent-architecture-contract.md`. It does not
replace the persistent `ArchitectureContract`, rolling one-or-two-task waves,
visible Claude Workflow agents, or the existing capability and effort tiers.

## Implementation status

AI Router 0.10.0 implements the failure-prevention path required by the
observed workflow:

- `inspect_workspace` returns a compact digest manifest and stores exact rule
  text in a private versioned MCP artifact;
- planning compilation hydrates that artifact and constructs one exact scoped
  rule bundle per visible node, without duplicating the full inspection;
- broad or strong work with no hand-authored discovery list automatically
  creates low-cost scoped discovery agents;
- final request envelopes are checked against conservative per-route token and
  byte capacities before a model-backed call;
- predictable and provider-reported context overflow is recoverable routing
  evidence rather than model unavailability;
- planning, failover, evidence, replan, and final-repair cycles have explicit
  call-count bounds; and
- thrown workflow-agent errors are converted to visible structured failure and
  routed escalation instead of terminating the graph.

The initial release uses conservative family fallbacks plus optional verified
local overrides. Live provider metadata discovery, learned effective limits,
cross-wave evidence caching, and multi-level semantic merge remain follow-up
optimizations. They are not required for the reproduced 27-rule failure:
the regression fixture now compiles into five scoped discovery prompts, each
below 150 KB, while preserving every exact rule once in its applicable scope.

## Understanding summary

- AI Router must account for the actual context and request limits of every
  resolved model before it launches a routed agent.
- A workflow must not stop merely because a repository inspection, prompt, or
  provider request exceeds one model's input capacity.
- Exact applicable `AGENTS.md`, `CLAUDE.md`, `CONTEXT.md`, and explicitly
  imported repository rules remain mandatory and must never be replaced by a
  model-written summary.
- Large repository analysis must use scoped visible discovery agents and
  hierarchical evidence merging instead of sending one complete repository
  snapshot to one model.
- Context size is a hard routing constraint independent of task complexity,
  model quality, reasoning effort, provider health, and price.
- Ordinary preflight must be local, non-generating, cached, and fast. Visible
  context-adaptation agents appear only when the request requires semantic
  partitioning or compression.
- Provider context overflow is recoverable routing evidence, not proof that a
  model is unavailable or incapable of solving the task.

## Observed failure

The motivating workflow ran `inspect_workspace` against a large Kithara
worktree. The inspection produced 287,190 characters. Claude persisted the
tool result instead of returning it inline, then refused to read the saved
file as one value because it estimated 118,507 tokens against a 25,000-token
tool-read limit.

Of those 287,190 characters, 270,647 came from 27 descendant repository-rule
files. The main session worked around the failure by removing the full
`RepositoryContextContract`, and the compiled planning workflow consequently
used `no-repository-context`. The workflow could start, but its agents no
longer had the exact repository rules the router is required to enforce.

The pre-0.10 implementation had three related defects:

1. route records contain capability, provider, model, and effort but no
   context, input, output, or request-body capacity;
2. delegated prompts share one provider-independent 1 MB byte limit;
3. planning prompts can contain `SPEC.inspection.repository_context` and then
   prepend the same repository context again.

The failure therefore occurred in orchestration before a target model could
make an informed attempt. Selecting a larger model alone cannot fix it.

## Assumptions

- The router runs for one developer across several concurrent worktrees and
  may inspect monorepositories with thousands of tracked files and many nested
  instruction files.
- Exact model limits are drift-prone. Provider metadata may be missing,
  stale, or wrong, especially behind a corporate LiteLLM proxy.
- Verified local overrides may supersede provider metadata.
- Source code and ordinary repository content may be sent to providers the
  user configured. Secrets, credentials, `.env` files, production data, and
  unrelated repository content remain excluded.
- Native Claude and Codex agents and OpenCode-backed delegated agents may read
  the current worktree under their existing profiles.
- Exact repository rules may be deduplicated by digest and cached, but their
  semantic content may not be summarized or truncated.
- Code, logs, repository evidence, and prior agent reports may be partitioned
  or compressed when exact paths, uncertainty, and provenance are preserved.
- OpenRouter remains an ordinary metered pool. Premium specialist routes keep
  their explicit approval and dollar cap.
- Existing campaign state and the locked `ArchitectureContract` survive the
  protocol upgrade. The next calibration or planning wave may be recompiled
  without creating another worktree or chat session.

## Non-goals

- Do not make one model ingest the complete repository merely because its
  advertised context window is large.
- Do not probe every model with paid generation requests before normal work.
- Do not introduce a universal fixed number of discovery agents or repository
  slices.
- Do not summarize mandatory repository rules to make them fit.
- Do not treat prompt overflow as provider unavailability, an architecture
  contradiction, or an ordinary worker failure.
- Do not replace Claude Workflow visibility with a hidden scheduler.

## Chosen approach

Use a hybrid context-aware router:

1. build the complete request envelope;
2. perform a local capacity preflight;
3. route directly when an adequate model fits;
4. deterministically remove duplication and scope repository context;
5. build a visible map/merge discovery graph when semantic partitioning is
   necessary;
6. select a sufficient long-context route when that is cheaper or necessary;
7. recover from provider-reported overflow through the same context planner.

### Rejected: always select the largest window

This is simple but expensive. It does not protect against request-body limits,
tool-result limits, hidden system/tool overhead, incorrect provider metadata,
or waste from irrelevant repository content.

### Rejected: always summarize the prompt

This lowers input size but can erase repository rules, architectural
constraints, negative evidence, and uncertainty. It also adds a generation
call to the healthy path.

## Model capacity catalog

Capacity belongs to the resolved provider/model combination, not merely to a
route alias:

```text
ModelCapacity
  provider
  model
  context_window_tokens
  max_input_tokens
  max_output_tokens
  max_request_bytes
  tokenizer
  safety_margin
  source
  confidence
  updated_at
```

Capacity sources are merged in this order:

1. a verified explicit override;
2. cached provider or proxy model metadata;
3. a conservative provider-family fallback.

An unknown value remains unknown. A route with unknown capacity may accept a
small request under its conservative fallback but cannot receive an
oversized request merely because it is healthy.

Provider metadata is cached with a multi-hour TTL. A provider-reported
overflow can lower the observed effective limit until metadata or an override
changes. The catalog never raises a configured hard limit from one successful
small request.

## Request envelope and preflight

Preflight runs only after the router has assembled the actual request:

- system and role instructions;
- exact scoped repository rules;
- task objective and evidence;
- tool definitions;
- structured-output schema;
- native or external wrapper;
- requested output reserve.

The effective token budget is:

```text
usable_input =
  min(max_input_tokens,
      context_window_tokens
        - reserved_output_tokens
        - system_tool_schema_overhead)
  * safety_margin
```

The byte payload is independently checked against `max_request_bytes`.
Different providers may have a request-body limit smaller than the model
window.

Use the provider/model tokenizer when it is locally available. Otherwise use a
conservative estimator suitable for mixed source code, JSON, and non-English
text. Estimation uncertainty is included in the safety margin.

Route selection order becomes:

1. provider health and authorization;
2. request fit;
3. required task capability;
4. required provider independence;
5. premium approval and budget;
6. price, remaining pool capacity, recent fair-share usage, and latency.

A strong short-window model is not tried when the request cannot fit. A
long-context routine model is not used for frontier reasoning merely because
it can accept the prompt.

Cached preflight is local and has a target overhead below 50 ms. It does not
create a visible workflow node unless it changes the graph or route.

## Bounded repository context

`inspect_workspace` no longer returns a monolithic repository context. It
produces three separate artifacts.

### RepoMap

A small inline value containing:

- canonical worktree, branch, baseline, and workspace fingerprint;
- tracked and changed-file counts with bounded relevant samples;
- repository markers and language/package summaries;
- candidate deterministic checks;
- paths and scopes of instruction files without their full content.

### RuleManifest

A durable manifest containing:

- path and absolute source;
- scope and precedence;
- content digest;
- import edges;
- protected/sensitive classification;
- architecture-contract digest when applicable.

The full manifest is referenced by identifier and digest. It is not copied
into every tool result or prompt.

### RuleBundle

The exact contents of only the rules applicable to one model-backed node's
scope. A bundle includes the expected `context_receipt`.

The root rules apply to every repository-reading node. Nested rules apply only
to nodes authorized to inspect or modify their subtree. A macro architecture
node that consumes evidence rather than source files receives root rules and
the evidence contract; it does not inherit every implementation rule in every
descendant directory.

## Scoped discovery and evidence merge

For a broad repository question, the router first partitions the work
deterministically from the goal, repository markers, rule scopes, and relevant
paths. Each visible discovery agent receives:

- one bounded objective;
- allowed paths;
- exact root and applicable nested rules;
- the compact RepoMap subset;
- required evidence and uncertainty schema.

There is no artificial global agent-count limit. The repository structure and
dependency graph determine safe fan-out.

Discovery output is an `EvidencePack`:

```text
claim
source_path
line_or_symbol
source_digest
rule_digests
architecture_impact
uncertainty
```

The merge phase preserves provenance and contradictions. It does not turn
conflicting reports into one confident statement. When many slices exist,
merge is hierarchical so no aggregator receives the entire fan-out at once.

The macro architect receives the merged evidence needed to validate ownership,
lifecycle, dependency direction, data flow, compatibility, migration,
concurrency, rollback, and feasibility. It does not receive unrelated
implementation detail or a full source snapshot.

Exact rules never pass through a summarizer. Code, logs, and discovery reports
may be compressed only with their paths, digests, negative evidence, and
uncertainty retained.

## Context cache

Context artifacts are cached by:

```text
workspace fingerprint
objective digest
allowed paths
rule digests
relevant file digests
context strategy version
```

Repeated calibration reuses valid RepoMaps, RuleManifests, RuleBundles, and
EvidencePacks. Only changed scopes are rebuilt. A rule-digest change
invalidates every dependent bundle. A source-file change invalidates only
evidence packs that cite that file or depend on its scoped fingerprint.

The cache is an optimization, never a source of truth. Every generation
validates the current rule and source digests before use.

## Overflow recovery

Introduce distinct statuses:

- `PREFLIGHT_OVERFLOW`;
- `PROVIDER_OVERFLOW`;
- `CONTEXT_ADAPTED`;
- `CAPACITY_UNKNOWN`.

Preflight or provider overflow transitions through:

```text
DEDUPE -> SCOPE -> MAP_MERGE -> LONG_CONTEXT_ROUTE
```

The router may skip steps that cannot reduce the current envelope or would
cost more than an already available sufficient route.

Overflow does not consume the worker's semantic failure cycle, lower a model's
capability rating, reopen architecture, or become `UNAVAILABLE`. The same
`prompt_digest + route + strategy` combination cannot run twice, which
prevents retry loops.

The workflow blocks only when:

- the exact mandatory context alone exceeds every available adequate model;
- it cannot be divided into independent scopes;
- no authorized long-context route fits;
- or a required premium route lacks approval.

The blocker must report the exact required size, available budgets, attempted
strategies, and smallest user action that can unblock it.

## Workflow visibility

Normal direct routing remains visually quiet. When adaptation occurs, the
workflow exposes a `Context adaptation` phase with inspectable nodes:

- `Context preflight`;
- `Context map`;
- one node per visible discovery slice;
- hierarchical `Context merge`;
- route-selection result.

A workflow card reports:

```text
estimated input
effective route budget
exact-rule size
selected strategy
slice count
selected and fallback routes
cache status
```

Every generation remains a visible model-backed node. Deterministic
measurement, hashing, manifest construction, and cache lookup do not become
fake agents.

## Doctor and usage reporting

`doctor` reports route health and capacity separately:

- `AVAILABLE`;
- `UNAVAILABLE`;
- `CAPACITY_UNKNOWN`;
- `METADATA_STALE`.

It shows the resolved provider/model, context window, effective input and
output limits, request-byte limit, metadata source, confidence, and age. Normal
checks remain non-generating and cached.

Usage records add:

- estimated and actual input tokens;
- effective limit and metadata source;
- prompt bytes;
- exact-rule tokens/bytes;
- adaptation strategy;
- slice and merge counts;
- compression ratio;
- cache hit/miss;
- overflow classification;
- route change and reason;
- known API cost.

This makes context overhead and token savings visible by workflow, role,
provider, and model.

## Reliability, security, and maintenance

- A provider overflow is parsed from structured provider errors and narrowly
  matched transport responses. Generic HTTP 400 or 413 is not automatically
  assumed to be model overflow.
- Prompt and cache artifacts retain the existing redaction and protected-path
  checks.
- Request estimation never requires sending prompt contents to another
  service.
- Capacity parsing is provider-adapter-specific, while selection consumes one
  normalized `ModelCapacity`.
- Explicit overrides are configuration data, not scattered route constants.
- Prompt assembly has one repository-context insertion point.
- Stored context artifacts are versioned so a protocol upgrade can invalidate
  incompatible cache entries safely.

## Compatibility and rollout

The workflow protocol and stored context schema receive new versions. Existing
campaign state is upgraded without discarding:

- the original goal and approved scope;
- user decisions;
- locked `ArchitectureContract`;
- completed wave history;
- usage and deterministic check evidence.

An old compiled planning workflow is not mutated in place. The next
calibration or planning transition recompiles a workflow using the new context
protocol. Execution checkpoints continue only when their embedded context
contract is compatible; otherwise the nearest unfinished node is recompiled.

Rollout updates the source plugin, personal marketplace entry, global Claude
installation, generated skills, and documentation without replacing provider
keys.

## Verification strategy

### Unit tests

- capacity normalization from overrides, provider metadata, and fallbacks;
- token and byte budgets with output and tool-schema reserves;
- unknown and stale capacity behavior;
- route filtering by fit before price and fair-share;
- repository-rule scope and import resolution;
- exactly one repository-context insertion per prompt;
- cache invalidation from rule and source digest changes;
- provider error classification;
- duplicate retry rejection.

### Regression fixture

Reproduce the observed repository shape:

- 27 rule files;
- approximately 270k characters of exact rule content;
- approximately 287k characters in the legacy inspection;
- several independent repository scopes.

The new inspection must return a bounded RepoMap, durable RuleManifest, exact
scoped RuleBundles, and valid receipts without creating one 118k-token
tool-readable value.

### Integration tests

Use fake providers with different:

- context windows;
- input/output limits;
- byte limits;
- metadata quality;
- structured and unstructured overflow errors.

Prove direct fit, scoped fit, map/merge, long-context selection, cache reuse,
VPN-dependent failover, and terminal blocker evidence.

Compile and run mock Planning and Execution Workflows to prove that visible
context-adaptation nodes appear only when required and that normal workflows
remain unchanged.

### Installed-plugin verification

After source tests pass:

1. update the plugin version and install the exact source state;
2. run source and installed-cache test suites;
3. run non-generating doctor checks;
4. compile a workflow against the large regression fixture;
5. run only explicitly approved bounded generation smoke checks.

## Risks

### Incorrect advertised limits

Mitigation: safety margins, verified overrides, explicit metadata confidence,
and learned lower observed limits after real overflow.

### Semantic loss during evidence compression

Mitigation: exact citations and digests, explicit uncertainty, hierarchical
merge, preservation of conflicting evidence, and independent verification for
architecture-changing claims.

### Excessive map fan-out

Mitigation: deterministic scope partitioning, cache reuse, dependency-aware
concurrency, and route selection based on expected total cost. There is no
arbitrary agent limit, but irrelevant slices are not created.

### New context machinery becomes hidden orchestration

Mitigation: deterministic operations remain local and measurable; every
semantic generation, retry, compression, and merge is a visible workflow
agent.

### Exact rule bundles remain large

Mitigation: strict scoped applicability, digest deduplication, long-context
routing, and a precise terminal blocker only when exact indivisible rules
alone exceed every authorized route.

## Decision log

1. **Use a hybrid capacity-aware router.**
   - Rejected: always choose the largest-window model.
   - Rejected: always summarize the request.
   - Reason: preserve correctness while avoiding unnecessary frontier and
     long-context cost.

2. **Treat context size as a hard route constraint.**
   - Rejected: attempt the preferred model and react only after failure.
   - Reason: predictable overflow wastes time, tokens, and visible workflow
     attempts.

3. **Measure the final request envelope.**
   - Rejected: estimate only the user prompt or repository evidence.
   - Reason: wrappers, schemas, tools, system prompts, and output reserve
     consume real capacity.

4. **Use one normalized capacity catalog with explicit provenance.**
   - Rejected: hardcode all current model windows in route-selection logic.
   - Reason: provider catalogs and proxy limits change independently.

5. **Split inspection into RepoMap, RuleManifest, and RuleBundle.**
   - Rejected: return every descendant rule inline.
   - Reason: the legacy monolith caused the observed failure and duplicated
     irrelevant context.

6. **Keep repository rules exact and scoped.**
   - Rejected: summarize rules to fit smaller models.
   - Reason: repository compliance is a correctness contract, not optional
     evidence.

7. **Analyze large repositories through visible map/merge agents.**
   - Rejected: send a full codebase snapshot to one long-context model.
   - Reason: scoped agents reduce irrelevant tokens and preserve workflow
     visibility and provider choice.

8. **Let repository structure determine fan-out.**
   - Rejected: a universal maximum number of discovery agents.
   - Reason: independent safe work should remain parallel, while hierarchical
     merge bounds each individual prompt.

9. **Classify overflow as recoverable context evidence.**
   - Rejected: map overflow to `UNAVAILABLE`, `MALFORMED`, or a worker failure.
   - Reason: overflow says nothing about semantic capability or architecture.

10. **Keep healthy-path preflight local and visually quiet.**
    - Rejected: create a model-backed planning node for every size check.
    - Reason: normal routing must not gain token cost or visible noise.

11. **Expose semantic context adaptation as workflow nodes.**
    - Rejected: hide summarization, map/merge, or retries inside the MCP
      adapter.
    - Reason: every generation must remain inspectable.

12. **Upgrade existing campaigns without resetting architecture.**
    - Rejected: require a new session, worktree, or complete re-plan.
    - Reason: the persistent campaign contract already contains accepted
      architecture and user decisions.
