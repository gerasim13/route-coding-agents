---
name: usage
description: Show AI Router token usage and known API cost by period or workflow ID. Use only when invoking /ai-router:usage or auditing routed spend.
argument-hint: "[day|week|all] [workflow-id]"
disable-model-invocation: true
metadata:
  author: gerasim13
  version: "1.0.0"
  tags:
    - usage
    - cost-control
    - accounting
---

# Show routed usage

Report external model calls, success/failure counts, token breakdowns, and known billed API costs recorded by the `ai-router` ledger.

## Purpose

Use this skill ONLY when the user explicitly invokes `/ai-router:usage` or asks for AI Router spending, routed token counts, or per-workflow cost attribution.

Do not use this skill to diagnose offline routes or VPN failures (use `/ai-router:doctor`) or to launch coding workflows (use `/ai-router:start-workflow`).

## Prerequisites

- `ai-router` MCP server enabled with readable local accounting logs under `${AI_ROUTER_HOME:-~/.config/ai-coding-router}`.
- `ai-router` MCP `usage` tool loadable via `ToolSearch`.

## Instructions

1. Parse `$ARGUMENTS`:
   - Window defaults to `day` when omitted (valid values: `day`, `week`, `all`).
   - Optional second positional argument specifies a single `workflow-id` filter.
2. Use `ToolSearch` to load the `ai-router` MCP `usage` tool.
3. Invoke `usage` once with the parsed window and optional `workflow-id`.
4. Present a structured breakdown covering:
   - Total calls and pass/fail counts grouped by route alias;
   - External token totals broken down into input, output, reasoning, and cache-read/write tokens;
   - Known API cost in USD for metered routes;
   - Explicit separation between metered external API costs and subscription-backed / unknown-price routes (e.g., native Claude and Codex subscription runs).
5. State explicitly that native Claude workflow tokens are inspected via `/workflows` and that neither Claude nor Codex exposes a reliable remaining subscription-quota API—never estimate or infer remaining quota percentage.

## Examples

- **Should trigger — daily summary**:
  `/ai-router:usage` -> queries `window="day"`, shows today's calls, token breakdown, and known API spend.
- **Should trigger — weekly spend for one workflow**:
  `/ai-router:usage week workflow-abc123` -> filters ledger records over the past 7 days to `workflow-abc123`.
- **Should trigger — full audit**:
  `/ai-router:usage all` -> aggregates all recorded routed runs across routes.
- **Should NOT trigger — route connectivity failure**:
  *"Why is DeepSeek returning 503?"* -> run `/ai-router:doctor fresh` instead of `usage`.

## Limitations

- Ledger tracks routed external calls and local invocations executed through `ai-router`; ad-hoc manual CLI commands outside the router or `router-run --json` do not appear.
- Subscription-backed routes (Claude Code native workflows, Codex subscription) show token usage without an exact dollar charge or remaining quota balance.
- Corrupt or truncated JSONL lines in the accounting log are skipped cleanly rather than reconstructed.

## Troubleshooting

- **Zero calls shown for a recent task**: Confirm the task ran inside `/ai-router:start-workflow`, `/ai-router:workflow`, or `scripts/router-run --json`; native edits outside the router are not metered in `ai-router` usage.
- **Missing pricing (`unknown cost`) on a metered route**: Add or update per-million-token pricing fields for that model alias in the local `ai-router` config and re-run `/ai-router:usage`.
- **Specific `workflow-id` returns empty**: Run `/ai-router:usage week` without the filter to copy the exact registered `workflow-id`, or inspect `/workflows` for native session IDs.
- **Invalid period argument**: Supply one of `day`, `week`, or `all` as the first token before `[workflow-id]`.
