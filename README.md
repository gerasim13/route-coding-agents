# route-coding-agents / AI Router

AI Router turns multi-model coding delegation into a durable sequence of
visible Claude Code Dynamic Workflows:

- one adaptive entry point that compiles a visible planning graph from a rough task;
- one persistent, versioned macro ArchitectureContract for the campaign;
- architecture validation before any tactical detail, reopened only by
  evidence against a named invariant;
- only the next one or two tasks detailed at a time;
- deterministic planning bounds: twelve total model calls per architecture
  graph, one macro repair, one tactical repair, one provider failover per node,
  120 seconds per external attempt, and eight native-agent turns by default;
- at most two complete planning graphs per cycle: initial plus one finalizing
  pass after one consolidated user-authority question;
- risk-gated adversarial grill for strong/frontier architecture;
- one digest-bound route plan and one native execution approval card per wave;
- a compact inspection result backed by a private exact-rule artifact; every
  model-backed node receives only its exact scoped root/nested rules and must
  return a matching context receipt;
- local request-capacity preflight that skips routes whose context window or
  request-body budget cannot fit the assembled prompt;
- one inspectable workflow agent for every model call;
- a non-blocking hook that validates the router's own registered actions
  without intercepting ordinary Claude tools or unrelated native Workflows;
- compact/resume recovery from durable MCP state;
- batched deterministic test-suite nodes with per-command evidence, plus independent verification after every worker;
- visible low-cost log compression before strong root-cause diagnosis;
- escalation from routine to strong and frontier models;
- reset to the appropriate initial tier for each new task;
- zero tolerance for pre-existing, flaky, timed-out, or otherwise failing tests;
- routed token and known API-cost accounting.

Supported routes are native Claude workers, the official Codex subscription
client, corporate LiteLLM, MiniMax, direct DeepSeek, and OpenRouter as an active
metered pool. Low-cost models handle discovery, dependency mapping, test
inventory, and log evidence. Strong and frontier roles remain
provider-independent. Claude Haiku/Sonnet/Opus and Codex Luna/Terra/Sol map to
routine/strong/frontier work, with low/medium/high effort where the client
supports it. At the hardest Claude step, the `best` alias selects Fable when
the account has access and otherwise Opus. Every escalation ladder ends at a
frontier model. Kimi K3 remains confirmation- and budget-gated. Antigravity is
deliberately excluded.

## Install the Claude plugin

From Claude Code:

```text
/plugin marketplace add gerasim13/route-coding-agents
/plugin install ai-router@ai-router-marketplace
```

Or from a terminal:

```bash
claude plugin marketplace add gerasim13/route-coding-agents
claude plugin install ai-router@ai-router-marketplace --scope user
```

Start a new Claude session, then run:

```text
/ai-router:doctor fresh
/ai-router:start-workflow <rough software goal>
```

`/ai-router:start-workflow` first performs a free local inspection and
zero-token risk classification. The inspection returns a bounded repository
map and digest-only manifest; exact applicable root and nested `AGENTS.md`,
`CLAUDE.md`, `CONTEXT.md`, and explicit Markdown imports remain in a private
MCP artifact. Every model-backed node receives only its scoped
`RepositoryContextContract` and must return its digest receipt. Strong and
frontier planning automatically creates low-cost dependency-map and
test-inventory agents when the controller supplied no discovery nodes. Each
automatic discovery node gets one fair-share low-cost primary and one
provider-independent strong fallback; a weak-model failure cannot terminate
planning by itself.

The first registered Planning Workflow contains only needed discovery, a macro
architecture draft, an independent fundamental-blocker grill, a near-wave plan
for one or two tasks, and an independent critic. It locks a persistent
ArchitectureContract. Each Execution Workflow implements and calibrates one
short wave. If future milestones remain, ordinary “continue” compiles the next
planning wave in the same session and reuses the locked contract without
another macro grill. Concrete evidence against one named invariant triggers a
bounded amendment. Corporate LiteLLM, MiniMax, DeepSeek, OpenRouter, Codex, and
Claude receive explicit visible roles instead of sitting behind a passive
backup chain. Within any wave, one genuine user-authority question may feed one
finalizing planning graph; technical uncertainty becomes explicit assumptions.
MCP verifies the returned RoutePlan digest before compiling each registered
Execution Workflow. Use
`/ai-router:workflow <precise software task>` as the expert fast path.

Use `/workflows` before and after approval to inspect planning, workers,
deterministic checks, calibrators, diagnosticians, verifiers, repairs, prompts,
results, time, and Claude tokens. Plugin hooks validate only AI Router's own
registered Workflow script digest and routed delegate contract. They never
block `Bash`, edits, Agents, direct Codex use, or an unrelated native Workflow;
leaving the registered graph simply forfeits router verification for that
work. Compact and resume restore the exact
controller action, locked architecture, wave index, and calibration evidence
from durable state. A concrete `BLOCKED` result keeps this
state available for inspection without locking the worktree. After a plugin upgrade, ordinary
“continue” detects an old workflow protocol and recompiles the registered graph
inside the same session.
Use `/ai-router:usage` for routed external usage and known API cost.

Claude Auto mode is intentionally rejected before a registered Workflow
launch: its background classifier can otherwise block visible
Agent-to-external-MCP delegation only after the graph has started and spent
tokens. Switch only the current Claude session out of Auto mode (for example
with Shift+Tab), then relaunch the same registered `scriptPath`; no replanning
or new router session is required.

## Install the portable skill

Codex, OpenCode, Warp, and other Agent Skills clients can use the same routing policy without claiming Claude's native workflow UI:

```bash
DISABLE_TELEMETRY=1 npx skills add gerasim13/route-coding-agents \
  --skill route-coding-agents --global \
  --agent claude-code codex opencode warp --yes
```

Provider keys and private endpoints remain under `~/.config/ai-coding-router/` and are never committed. After first installation, add the read-only OpenCode verifier profile and keep a timestamped backup:

```bash
plugins/ai-router/bin/router-configure
plugins/ai-router/bin/router-doctor --network
```

## Development verification

```bash
python3 -m unittest discover -s plugins/ai-router/tests -v
claude plugin validate .
python3 ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py .
```

See [SKILL.md](SKILL.md) for the portable protocol and [the adaptive workflow design](docs/plans/2026-07-23-adaptive-start-workflow.md) for the full architecture and decision log.

## Security properties

- official subscription clients and documented provider APIs only;
- no cookie, OAuth-session, or account-rotation tricks;
- no hidden model retries;
- no worker Git-history mutation or publication;
- no automatic extra worktrees;
- secrets excluded from plans, prompts, and accounting logs;
- no successful result while any mandatory test is failing;
- explicit premium-route approval and budget cap.

## License

MIT
