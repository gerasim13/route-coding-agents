---
name: doctor
description: Diagnose AI Router plugin, provider, VPN, Codex, and OpenCode readiness without generating model output. Use when invoking /ai-router:doctor or debugging missing routes.
argument-hint: "[fresh]"
disable-model-invocation: true
metadata:
  author: gerasim13
  version: "1.0.0"
  tags:
    - diagnostics
    - healthcheck
    - ai-router
---

# Diagnose the router

Inspect AI Router plugin readiness, local tool binaries, VPN connectivity, and configured provider health without spending generation tokens on routed models.

## Purpose

Use this skill ONLY when the user explicitly invokes `/ai-router:doctor` or asks why configured `ai-router` routes, VPN endpoints, Codex, OpenCode, or plugin hooks are failing.

Do not use this skill to start implementation workflows (use `/ai-router:start-workflow`) or inspect token/cost ledgers (use `/ai-router:usage`).

## Prerequisites

- `ai-router` MCP server and plugin binaries present (`${CLAUDE_PLUGIN_ROOT}/bin/router-doctor`).
- Read-only `ai-router` MCP tools loadable via `ToolSearch`: `route_catalog`, `health`.
- Private provider endpoints/configs initialized locally via `${CLAUDE_PLUGIN_ROOT}/bin/router-configure` (never printed or leaked to output).

## Instructions

1. Parse `$ARGUMENTS`: enable `fresh=true` ONLY when `$ARGUMENTS` contains `fresh`, VPN connectivity changed recently, or a cached route just failed unexpectedly.
2. Use `ToolSearch` to load `ai-router` MCP tools `route_catalog` and `health`.
3. Call `route_catalog` to list all configured route aliases, capacity tiers, and premium vs non-premium classifications.
4. Run `health` across all **non-premium** routes (passing `fresh=true` if step 1 requires cache bypass).
5. Run `"${CLAUDE_PLUGIN_ROOT}/bin/router-doctor"` via shell (adding `--network` when `fresh` or VPN diagnostics are requested) and inspect every failing prerequisite check.
6. Redact strictly: never print API keys, bearer tokens, proxy credentials, private config file contents, or raw environment variables.
7. Disclose clearly that invoking `/ai-router:doctor` uses the current Claude session turns even though the underlying route probes do not trigger billable routed generation.
8. Summarize route health + failing prerequisites cleanly, and conclude every green report with the exact copyable command: `/ai-router:start-workflow <rough software goal>`.

## Examples

- **Should trigger — routine pre-flight check**:
  `/ai-router:doctor` -> loads `route_catalog` + `health` using the 120s cache, runs `router-doctor`, prints non-premium route status, ends with `/ai-router:start-workflow <rough software goal>`.
- **Should trigger — VPN or corporate LiteLLM proxy check**:
  `/ai-router:doctor fresh` -> bypasses cache (`fresh=true`) after connecting/disconnecting corporate VPN and checks live TLS/endpoint reachability.
- **Should NOT trigger — token spend check**:
  `/ai-router:usage day` or *"How much did yesterday's workflow cost?"* -> handle via `/ai-router:usage`, not `doctor`.

## Limitations

- Non-premium health probes skip paid premium/frontier endpoints unless explicitly inspected elsewhere, so green `doctor` output does not check OpenRouter billing balance.
- Health results cache for 120 seconds by default unless `fresh` is passed.
- Running the command consumes tokens in the active host Claude session even though external model probes are non-generating.

## Troubleshooting

- **Corporate LiteLLM route fails immediately**: Confirm corporate VPN is active, then re-run `/ai-router:doctor fresh`; verify `${AI_ROUTER_HOME:-~/.config/ai-coding-router}/providers.private.json` declares the endpoint without malformed JSON.
- **`router-doctor` reports missing `codex` or `opencode` binary**: Ensure both CLIs are on `PATH` and authenticated via their official login commands; run `${CLAUDE_PLUGIN_ROOT}/bin/router-configure` to regenerate read-only verifier profiles.
- **Hook / workflow template mismatch warning**: If `Claude Workflow resume-deterministic templates` or hook matcher checks fail, update or reinstall the `ai-router` plugin and re-run `/ai-router:doctor`.
- **Route healthy locally but skipped during workflow planning**: Check `AI Router local model-capacity catalog` output—the assembled prompt may exceed that route's usable input-token budget, causing intentional preflight skip rather than a health failure.
