from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows fallback
    fcntl = None


WORKFLOW_PROTOCOL_VERSION = 13


@dataclass(frozen=True)
class Route:
    alias: str
    engine: str
    capability: int
    provider: str
    premium: bool = False
    native: bool = False
    model: str | None = None
    effort: str | None = None


@dataclass(frozen=True)
class ModelCapacity:
    context_window_tokens: int
    max_input_tokens: int
    max_output_tokens: int
    max_request_bytes: int
    safety_margin: float
    source: str
    confidence: str


ROUTES: dict[str, Route] = {
    "cheap": Route("cheap", "opencode", 1, "deepseek"),
    "minimax": Route("minimax", "opencode", 1, "minimax"),
    "minimax-fast": Route(
        "minimax-fast", "opencode", 1, "minimax", model="MiniMax-M2.7-highspeed"
    ),
    "corporate-flash": Route(
        "corporate-flash",
        "opencode",
        1,
        "corporate-litellm",
        model="deepseek/deepseek-v4-flash",
    ),
    "openrouter-cheap": Route("openrouter-cheap", "opencode", 1, "openrouter"),
    "codex-luna": Route(
        "codex-luna", "codex", 1, "openai-subscription", model="gpt-5.6-luna", effort="low"
    ),
    "claude-haiku": Route(
        "claude-haiku", "claude", 1, "anthropic-subscription", native=True, model="haiku"
    ),
    "corporate-pro": Route("corporate-pro", "opencode", 2, "corporate-litellm"),
    "corporate-qwen": Route(
        "corporate-qwen",
        "opencode",
        2,
        "corporate-litellm",
        model="cloudru/Qwen3-Coder-Next",
    ),
    "corporate-minimax": Route(
        "corporate-minimax",
        "opencode",
        2,
        "corporate-litellm",
        model="cloudru/MiniMax-M3",
    ),
    "corporate-glm": Route(
        "corporate-glm",
        "opencode",
        2,
        "corporate-litellm",
        model="cloudru/GLM-5.1",
    ),
    "minimax-m3": Route(
        "minimax-m3", "opencode", 2, "minimax", model="MiniMax-M3"
    ),
    "deepseek-pro": Route(
        "deepseek-pro", "opencode", 2, "deepseek", model="deepseek-v4-pro"
    ),
    "openrouter-deepseek": Route(
        "openrouter-deepseek",
        "opencode",
        2,
        "openrouter",
        model="deepseek/deepseek-v4-pro",
    ),
    "codex-terra": Route(
        "codex-terra", "codex", 2, "openai-subscription", model="gpt-5.6-terra", effort="medium"
    ),
    "codex": Route(
        "codex", "codex", 2, "openai-subscription", model="gpt-5.6-terra", effort="medium"
    ),
    "claude-sonnet": Route(
        "claude-sonnet", "claude", 2, "anthropic-subscription", native=True, model="sonnet", effort="medium"
    ),
    "codex-sol": Route(
        "codex-sol", "codex", 3, "openai-subscription", model="gpt-5.6-sol", effort="high"
    ),
    "codex-high": Route(
        "codex-high", "codex", 3, "openai-subscription", model="gpt-5.6-sol", effort="high"
    ),
    "claude-opus": Route(
        "claude-opus", "claude", 3, "anthropic-subscription", native=True, model="opus", effort="high"
    ),
    "claude-best": Route(
        "claude-best", "claude", 3, "anthropic-subscription", native=True, model="best", effort="high"
    ),
    "openrouter-deepseek-frontier": Route(
        "openrouter-deepseek-frontier",
        "opencode",
        3,
        "openrouter",
        model="deepseek/deepseek-v4-pro",
    ),
    "kimi-k3": Route("kimi-k3", "opencode", 3, "openrouter", premium=True),
}

PROFILES = {"review", "verify", "build"}
ROLES = {
    "worker",
    "verifier",
    "repair",
    "frontier-replanner",
    "final-gate",
    "discovery",
    "planner",
    "architecture-drafter",
    "architecture-griller",
    "architecture-arbiter",
    "plan-griller",
    "plan-critic",
    "calibrator",
    "log-summarizer",
    "failure-triage",
    "dependency-mapper",
    "test-inventory",
    "diagnostician",
    "test-intent-verifier",
}
COMPLEXITY_LEVELS = {"routine": 1, "strong": 2, "frontier": 3}
DEFAULT_PLANNING_ROUTES = {
    "planners": {
        "routine": "minimax-fast",
        "strong": "corporate-minimax",
        "frontier": "claude-best",
    },
    "tactical_planners": {
        "routine": "openrouter-cheap",
        "strong": "openrouter-deepseek",
        "frontier": "codex-sol",
    },
    "critics": {
        "routine": "cheap",
        "strong": "minimax-m3",
        "frontier": "openrouter-deepseek-frontier",
    },
    "strong_griller": "deepseek-pro",
    "frontier_grillers": ["codex-sol", "openrouter-deepseek-frontier"],
}
DEFAULT_DISCOVERY_ROUTES = [
    "corporate-flash",
    "minimax-fast",
    "openrouter-cheap",
    "cheap",
    "codex-luna",
]
DISCOVERY_ESCALATION_ROUTES = [
    "corporate-pro",
    "minimax-m3",
    "openrouter-deepseek",
    "deepseek-pro",
    "codex-terra",
    "claude-sonnet",
]
DEFAULT_EXTERNAL_CAPACITY = ModelCapacity(
    context_window_tokens=64_000,
    max_input_tokens=48_000,
    max_output_tokens=8_000,
    max_request_bytes=750_000,
    safety_margin=0.75,
    source="conservative-provider-family-fallback",
    confidence="low",
)
DEFAULT_SUBSCRIPTION_CAPACITY = ModelCapacity(
    context_window_tokens=128_000,
    max_input_tokens=96_000,
    max_output_tokens=16_000,
    max_request_bytes=1_000_000,
    safety_margin=0.75,
    source="conservative-subscription-family-fallback",
    confidence="low",
)
DEFAULT_LONG_CONTEXT_CAPACITY = ModelCapacity(
    context_window_tokens=200_000,
    max_input_tokens=160_000,
    max_output_tokens=16_000,
    max_request_bytes=1_500_000,
    safety_margin=0.75,
    source="conservative-long-context-fallback",
    confidence="low",
)
CONTEXT_OVERFLOW_RE = re.compile(
    r"(?:maximum context|context (?:length|window)|too many (?:input )?tokens|"
    r"prompt (?:is )?too (?:large|long)|input token limit|request too large)",
    re.IGNORECASE,
)
AUTOMATIC_DISCOVERY_RULE_BUDGET_BYTES = 90_000
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
SECRET_PATH_RE = re.compile(r"(^|/)(\.env(?:\..*)?|[^/]*(?:credential|secret)[^/]*)($|/)", re.IGNORECASE)
GLOBAL_CLEAN_CHECK_RE = re.compile(
    r"(?:\bgit\s+status\b.{0,80}\bclean\b|\bclean\b.{0,40}\bworktree\b|\bworktree\b.{0,40}\bclean\b)",
    re.IGNORECASE,
)
ZERO_TOLERANCE_BYPASS_RE = re.compile(
    r"(?:"
    r"\bignore\b.{0,80}\b(?:fail|error)|"
    r"\b(?:fail|error).{0,80}\bignore\b|"
    r"\bpre[- ]existing\b.{0,80}\b(?:allow|ignore|skip|acceptable|ok(?:ay)?)\b|"
    r"\b(?:allow|skip)\b.{0,80}\bpre[- ]existing\b"
    r")",
    re.IGNORECASE,
)
FRONTIER_PLANNING_RE = re.compile(
    r"(?:"
    r"\barchitect(?:ure|ural)?\b|\bmigrat(?:e|ion)\b|\bschema\b|\bprotocol\b|"
    r"\bconcurren(?:cy|t)\b|\brace condition\b|\bdeadlock\b|\bdistributed\b|"
    r"\bsecurity\b|\bauth(?:entication|orization)?\b|\bencrypt(?:ion|ed)?\b|"
    r"\bbreaking change\b|\bpublic api\b|\bdata loss\b|\bcross[- ]system\b|"
    r"\blarge[- ]scale\b|\bentire (?:repo|codebase)\b|"
    r"архитект|миграц|схем|протокол|конкур|гонк|дедлок|распредел|"
    r"безопас|авторизац|аутентификац|шифров|публичн.{0,12}api|потер.{0,12}данн"
    r")",
    re.IGNORECASE,
)
ROUTINE_PLANNING_RE = re.compile(
    r"(?:"
    r"\btypo\b|\bspelling\b|\bcomment\b|\bformat(?:ting)?\b|\bdocs?\b|"
    r"\breadme\b|\brename\b|\bversion bump\b|\bsingle file\b|\bexactly\b|"
    r"\bone file\b|\btext file\b|"
    r"опечат|комментар|формат|документац|ридми|переимен|версии|один файл|"
    r"ровно|текстов.{0,8}файл"
    r")",
    re.IGNORECASE,
)


class PlanValidationError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


def _automatic_discovery_tasks(
    inspection: dict[str, Any],
    planning_mode: str,
) -> list[dict[str, Any]]:
    if planning_mode == "wave":
        return [
            {
                "id": "wave-evidence",
                "role": "dependency-mapper",
                "objective": (
                    "Collect only changed root-level evidence needed to choose "
                    "the next one or two dependency-ready tasks; do not descend "
                    "into a nested rule scope"
                ),
                "allowed_paths": ["."],
            }
        ]
    context = inspection.get("repository_context")
    sources = context.get("sources") if isinstance(context, dict) else []
    scope_bytes: dict[str, int] = {}
    if isinstance(sources, list):
        for source in sources:
            if not isinstance(source, dict):
                continue
            scope = str(source.get("scope") or ".")
            if scope == ".":
                continue
            scope_bytes[scope] = scope_bytes.get(scope, 0) + len(
                str(source.get("content") or "").encode("utf-8")
            )
    tasks: list[dict[str, Any]] = [
        {
            "id": "root-contracts",
            "role": "dependency-mapper",
            "objective": (
                "Map only root-level ownership, dependency direction, lifecycle, "
                "test entry points, and contract evidence that could invalidate "
                "the macro architecture; do not descend into a nested rule scope"
            ),
            "allowed_paths": ["."],
        }
    ]
    if not scope_bytes:
        tasks.append(
            {
                "id": "test-inventory",
                "role": "test-inventory",
                "objective": (
                    "Map relevant test oracles, affected checks, and the "
                    "zero-tolerance regression boundary without running tests"
                ),
                "allowed_paths": ["."],
            }
        )
        return tasks
    groups: list[list[str]] = []
    current: list[str] = []
    current_bytes = 0
    for scope, size in sorted(scope_bytes.items()):
        if current and current_bytes + size > AUTOMATIC_DISCOVERY_RULE_BUDGET_BYTES:
            groups.append(current)
            current = []
            current_bytes = 0
        current.append(scope)
        current_bytes += size
    if current:
        groups.append(current)
    for index, scopes in enumerate(groups, start=1):
        tasks.append(
            {
                "id": f"scoped-evidence-{index}",
                "role": "discovery",
                "objective": (
                    "Within only the listed rule scopes, map ownership, "
                    "dependencies, relevant test oracles, and evidence that could "
                    "invalidate the macro architecture. Preserve path provenance "
                    "and do not inspect outside the allowed scopes"
                ),
                "allowed_paths": scopes,
            }
        )
    return tasks


def _string_list(value: Any, field: str, errors: list[str], *, allow_empty: bool = True) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) and item.strip() for item in value):
        errors.append(f"{field} must be a list of non-empty strings")
        return []
    if not allow_empty and not value:
        errors.append(f"{field} must not be empty")
    return value


def _validate_route_ladder(routes: list[str], field: str, errors: list[str]) -> None:
    unknown = [route for route in routes if route not in ROUTES]
    if unknown:
        errors.append(f"{field} contains unknown routes: {', '.join(unknown)}")
        return
    levels = [ROUTES[route].capability for route in routes]
    if levels != sorted(levels):
        errors.append(f"{field} must be ordered from weaker to stronger capability")


def _validate_strong_frontier_ladder(routes: list[str], field: str, errors: list[str]) -> None:
    _validate_route_ladder(routes, field, errors)
    if not routes or not all(route in ROUTES for route in routes):
        return
    if ROUTES[routes[0]].capability < 2:
        errors.append(f"{field} must start at capability 2 or stronger")
    if ROUTES[routes[-1]].capability < 3:
        errors.append(f"{field} must end with a frontier-capability fallback")


def _validate_check_specs(value: Any, field: str, errors: list[str], *, allow_empty: bool = False) -> list[dict[str, str]]:
    if not isinstance(value, list) or (not allow_empty and not value):
        errors.append(f"{field} must be a non-empty list of check objects")
        return []
    result: list[dict[str, str]] = []
    for index, item in enumerate(value):
        prefix = f"{field}[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{prefix} must be an object")
            continue
        unknown = set(item).difference({"command", "rerun_command", "timeout_seconds"})
        if unknown:
            errors.append(f"{prefix} contains unknown fields: {', '.join(sorted(unknown))}")
        command = item.get("command")
        if not isinstance(command, str) or not command.strip():
            errors.append(f"{prefix}.command must be a non-empty string")
            continue
        rerun = item.get("rerun_command")
        if rerun is not None and (not isinstance(rerun, str) or not rerun.strip()):
            errors.append(f"{prefix}.rerun_command must be a non-empty string or null")
        timeout = item.get("timeout_seconds")
        if timeout is not None and (
            not isinstance(timeout, int) or isinstance(timeout, bool) or not 1 <= timeout <= 14_400
        ):
            errors.append(f"{prefix}.timeout_seconds must be between 1 and 14400")
        if ZERO_TOLERANCE_BYPASS_RE.search(command) or (
            isinstance(rerun, str) and ZERO_TOLERANCE_BYPASS_RE.search(rerun)
        ):
            errors.append(f"{prefix} violates zero-tolerance failure handling")
        result.append(item)
    return result


def _has_cycle(task_ids: set[str], dependencies: dict[str, list[str]]) -> bool:
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(task_id: str) -> bool:
        if task_id in visiting:
            return True
        if task_id in visited:
            return False
        visiting.add(task_id)
        for dependency in dependencies.get(task_id, []):
            if dependency in task_ids and visit(dependency):
                return True
        visiting.remove(task_id)
        visited.add(task_id)
        return False

    return any(visit(task_id) for task_id in task_ids)


def _validate_architecture_contract(
    value: Any,
    field: str,
    errors: list[str],
) -> dict[str, Any]:
    if not isinstance(value, dict):
        errors.append(f"{field} must be an object")
        return {}
    if value.get("schema_version") != 1:
        errors.append(f"{field}.schema_version must be 1")
    if value.get("status") != "LOCKED":
        errors.append(f"{field}.status must be LOCKED")
    version = value.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        errors.append(f"{field}.version must be a positive integer")
    if not isinstance(value.get("original_objective"), str) or not value[
        "original_objective"
    ].strip():
        errors.append(f"{field}.original_objective must be a non-empty string")
    risk_level = value.get("risk_level")
    if risk_level not in COMPLEXITY_LEVELS:
        errors.append(f"{field}.risk_level must be routine, strong, or frontier")
    planner_route = value.get("planner_route")
    if planner_route not in ROUTES:
        errors.append(f"{field}.planner_route must be a known route")
    elif risk_level in COMPLEXITY_LEVELS and (
        ROUTES[planner_route].capability < COMPLEXITY_LEVELS[risk_level]
    ):
        errors.append(f"{field}.planner_route is weaker than the contract risk")
    context_digest = value.get("repository_context_digest")
    if not isinstance(context_digest, str) or not context_digest:
        errors.append(f"{field}.repository_context_digest must be non-empty")
    _string_list(value.get("assumptions", []), f"{field}.assumptions", errors)

    envelope = value.get("architecture_envelope")
    if not isinstance(envelope, dict):
        errors.append(f"{field}.architecture_envelope must be an object")
        envelope = {}
    envelope_fields = {
        "boundaries": False,
        "state_owners": False,
        "dependency_directions": False,
        "lifecycles": False,
        "data_flows": False,
        "invariants": True,
        "falsification_oracles": True,
        "non_goals": False,
        "milestones": False,
    }
    unknown_envelope_fields = set(envelope).difference(envelope_fields)
    if unknown_envelope_fields:
        errors.append(
            f"{field}.architecture_envelope contains unknown fields: "
            f"{', '.join(sorted(unknown_envelope_fields))}"
        )
    for name, required in envelope_fields.items():
        _string_list(
            envelope.get(name, []),
            f"{field}.architecture_envelope.{name}",
            errors,
            allow_empty=not required,
        )

    grill = value.get("grill")
    if not isinstance(grill, dict):
        errors.append(f"{field}.grill must be an object")
        grill = {}
    expected_verdict = "SKIPPED" if risk_level == "routine" else "PASS"
    if grill.get("verdict") != expected_verdict:
        errors.append(f"{field}.grill.verdict must be {expected_verdict}")
    routes = _string_list(grill.get("routes", []), f"{field}.grill.routes", errors)
    roles = _string_list(grill.get("roles", []), f"{field}.grill.roles", errors)
    _validate_route_ladder(routes, f"{field}.grill.routes", errors)
    if len(routes) != len(roles):
        errors.append(f"{field}.grill.roles must contain one role per route")
    rounds = grill.get("rounds")
    if not isinstance(rounds, int) or isinstance(rounds, bool) or rounds < 0:
        errors.append(f"{field}.grill.rounds must be a non-negative integer")
    elif risk_level == "routine" and rounds != 0:
        errors.append(f"{field}.grill.rounds must be 0 for routine contracts")
    elif risk_level in {"strong", "frontier"} and rounds < 1:
        errors.append(f"{field}.grill.rounds must be positive for grilled contracts")
    evidence = grill.get("evidence")
    if not isinstance(evidence, list):
        errors.append(f"{field}.grill.evidence must be an array")
    return value


def validate_plan(plan: Any, *, check_directory: bool = True) -> dict[str, Any]:
    errors: list[str] = []
    if not isinstance(plan, dict):
        raise PlanValidationError(["plan must be an object"])

    if plan.get("schema_version") != 4:
        errors.append("schema_version must be 4")
    workflow_id = plan.get("workflow_id")
    if not isinstance(workflow_id, str) or not ID_RE.fullmatch(workflow_id):
        errors.append("workflow_id must match [A-Za-z0-9][A-Za-z0-9._-]{0,63}")
    if not isinstance(plan.get("objective"), str) or not plan["objective"].strip():
        errors.append("objective must be a non-empty string")

    working_directory = plan.get("working_directory")
    if not isinstance(working_directory, str) or not os.path.isabs(working_directory):
        errors.append("working_directory must be an absolute path")
    elif check_directory and not os.path.isdir(working_directory):
        errors.append("working_directory must exist")

    route_capacities = plan.get("route_capacities", {})
    if route_capacities:
        if not isinstance(route_capacities, dict):
            errors.append("route_capacities must be an object")
        else:
            for alias, capacity in route_capacities.items():
                if alias not in ROUTES or not isinstance(capacity, dict):
                    errors.append(f"route_capacities.{alias} is invalid")
                    continue
                for field in (
                    "usable_input_tokens",
                    "max_request_bytes",
                    "max_output_tokens",
                ):
                    value = capacity.get(field)
                    if (
                        not isinstance(value, int)
                        or isinstance(value, bool)
                        or value <= 0
                    ):
                        errors.append(
                            f"route_capacities.{alias}.{field} must be positive"
                        )
    execution_limits = plan.get("execution_limits", {})
    if execution_limits:
        if not isinstance(execution_limits, dict):
            errors.append("execution_limits must be an object")
        else:
            for field in (
                "evidence_failovers",
                "frontier_replan_cycles",
                "final_gate_repair_cycles",
            ):
                value = execution_limits.get(field)
                if (
                    not isinstance(value, int)
                    or isinstance(value, bool)
                    or not 1 <= value <= 10
                ):
                    errors.append(
                        f"execution_limits.{field} must be between 1 and 10"
                    )

    planning = plan.get("planning")
    if not isinstance(planning, dict):
        errors.append("planning must be an object")
        planning = {}
    planning_mode = planning.get("mode")
    if planning_mode not in {"adaptive", "fast-path"}:
        errors.append("planning.mode must be adaptive or fast-path")
    session_id = planning.get("session_id")
    if planning_mode == "adaptive" and (
        not isinstance(session_id, str) or not re.fullmatch(r"[a-f0-9]{32}", session_id)
    ):
        errors.append("planning.session_id must be a 32-character lowercase hex id in adaptive mode")
    if planning_mode == "fast-path" and session_id is not None and (
        not isinstance(session_id, str) or not re.fullmatch(r"[a-f0-9]{32}", session_id)
    ):
        errors.append("planning.session_id must be null or a 32-character lowercase hex id")
    if not isinstance(planning.get("discovery_performed"), bool):
        errors.append("planning.discovery_performed must be boolean")
    assumptions = _string_list(planning.get("assumptions", []), "planning.assumptions", errors)
    del assumptions
    campaign_fields = {
        "campaign_mode",
        "workflow_protocol_version",
        "architecture_contract",
        "campaign_complete_after_wave",
        "wave_index",
        "original_objective",
        "future_milestones",
    }
    campaign_plan = (
        planning.get("workflow_protocol_version") == WORKFLOW_PROTOCOL_VERSION
        or bool(campaign_fields.intersection(planning))
    )
    if campaign_plan:
        campaign_mode = planning.get("campaign_mode")
        if campaign_mode not in {"architecture", "wave", "amendment"}:
            errors.append(
                "planning.campaign_mode must be architecture, wave, or amendment"
            )
        if planning.get("workflow_protocol_version") != WORKFLOW_PROTOCOL_VERSION:
            errors.append(
                f"planning.workflow_protocol_version must be {WORKFLOW_PROTOCOL_VERSION}"
            )
        architecture_contract = _validate_architecture_contract(
            planning.get("architecture_contract"),
            "planning.architecture_contract",
            errors,
        )
        architecture_envelope = planning.get("architecture_envelope")
        if architecture_envelope != architecture_contract.get(
            "architecture_envelope"
        ):
            errors.append(
                "planning.architecture_envelope must exactly match the locked contract"
            )
        wave_index = planning.get("wave_index")
        if (
            not isinstance(wave_index, int)
            or isinstance(wave_index, bool)
            or wave_index < 1
        ):
            errors.append("planning.wave_index must be a positive integer")
        campaign_complete = planning.get("campaign_complete_after_wave")
        if not isinstance(campaign_complete, bool):
            errors.append("planning.campaign_complete_after_wave must be boolean")
        future_milestones = _string_list(
            planning.get("future_milestones", []),
            "planning.future_milestones",
            errors,
        )
        if campaign_complete is True and future_milestones:
            errors.append(
                "planning.future_milestones must be empty when the campaign completes"
            )
        if campaign_complete is False and not future_milestones:
            errors.append(
                "planning.future_milestones must name later work for an intermediate wave"
            )
        original_objective = planning.get("original_objective")
        if (
            not isinstance(original_objective, str)
            or not original_objective.strip()
        ):
            errors.append("planning.original_objective must be a non-empty string")
        elif (
            architecture_contract.get("original_objective")
            != original_objective
        ):
            errors.append(
                "planning.original_objective must match the locked contract"
            )
    grill = planning.get("grill")
    if not isinstance(grill, dict):
        errors.append("planning.grill must be an object")
        grill = {}
    grill_level = grill.get("level")
    if grill_level not in COMPLEXITY_LEVELS:
        errors.append("planning.grill.level must be routine, strong, or frontier")
    grill_required = grill.get("required")
    if not isinstance(grill_required, bool):
        errors.append("planning.grill.required must be boolean")
        grill_required = False
    grill_signals = _string_list(
        grill.get("signals", []), "planning.grill.signals", errors
    )
    grill_routes = _string_list(
        grill.get("routes", []), "planning.grill.routes", errors
    )
    grill_roles = _string_list(
        grill.get("roles", []), "planning.grill.roles", errors
    )
    open_grill_blockers = _string_list(
        grill.get("open_blockers", []), "planning.grill.open_blockers", errors
    )
    grill_rounds = grill.get("rounds")
    if not isinstance(grill_rounds, int) or isinstance(grill_rounds, bool) or grill_rounds < 0:
        errors.append("planning.grill.rounds must be a non-negative integer")
        grill_rounds = 0
    _validate_route_ladder(grill_routes, "planning.grill.routes", errors)
    if len(grill_roles) != len(grill_routes):
        errors.append("planning.grill.roles must contain one role per grill route")
    if len(set(grill_roles)) != len(grill_roles):
        errors.append("planning.grill.roles must be distinct")
    if grill_required:
        if grill_level == "routine":
            errors.append("required planning.grill.level must be strong or frontier")
        if not grill_signals:
            errors.append("planning.grill.signals must explain why grill is required")
        if not grill_routes:
            errors.append("planning.grill.routes must not be empty when grill is required")
        if grill_rounds < 1:
            errors.append("planning.grill.rounds must be at least 1 when grill is required")
        if open_grill_blockers:
            errors.append("planning.grill.open_blockers must be empty before execution")
        if grill.get("verdict") != "PASS":
            errors.append("planning.grill.verdict must be PASS before execution")
        if grill_level == "strong" and all(route in ROUTES for route in grill_routes):
            if any(ROUTES[route].capability < 2 for route in grill_routes):
                errors.append("planning.grill.routes must be strong capability or higher")
        if grill_level == "frontier" and all(route in ROUTES for route in grill_routes):
            if len(grill_routes) < 2:
                errors.append("frontier grill requires at least two routes")
            if any(ROUTES[route].capability < 3 for route in grill_routes):
                errors.append("frontier grill routes must all use frontier capability")
            providers = {ROUTES[route].provider for route in grill_routes}
            if len(providers) < 2:
                errors.append("frontier grill routes must use independent providers")
    else:
        if grill_level != "routine":
            errors.append("planning.grill.required must be true for strong or frontier grill")
        if grill_signals or grill_routes or grill_roles or grill_rounds != 0 or open_grill_blockers:
            errors.append("skipped planning.grill must not contain work or blockers")
        if grill.get("verdict") != "SKIPPED":
            errors.append("skipped planning.grill.verdict must be SKIPPED")
    planner_route = planning.get("planner_route")
    critic_route = planning.get("critic_route")
    for field, route in (("planning.planner_route", planner_route), ("planning.critic_route", critic_route)):
        if route not in ROUTES:
            errors.append(f"{field} must be a known route")
    if planner_route in ROUTES and critic_route in ROUTES:
        if ROUTES[planner_route].provider == ROUTES[critic_route].provider:
            errors.append("planning planner and critic must use independent providers")
    if grill_required and planner_route in ROUTES and grill_routes and all(
        route in ROUTES for route in grill_routes
    ):
        if not any(
            ROUTES[route].provider != ROUTES[planner_route].provider
            for route in grill_routes
        ):
            errors.append("planning grill must include a provider independent from the planner")
    if planning.get("critic_verdict") != "PASS":
        errors.append("planning.critic_verdict must be PASS before execution")

    approval = plan.get("approval", {})
    if not isinstance(approval, dict):
        errors.append("approval must be an object")
        approval = {}
    premium_routes = _string_list(approval.get("premium_routes", []), "approval.premium_routes", errors)
    max_budget = approval.get("max_api_budget_usd")
    if max_budget is not None and (not isinstance(max_budget, (int, float)) or isinstance(max_budget, bool) or max_budget <= 0):
        errors.append("approval.max_api_budget_usd must be null or a positive number")

    tasks = plan.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        errors.append("tasks must be a non-empty list")
        tasks = []
    elif campaign_plan and len(tasks) > 2:
        errors.append("persistent campaign waves must contain at most two tasks")

    task_ids: set[str] = set()
    dependencies: dict[str, list[str]] = {}
    premium_used: set[str] = set()
    task_complexities: list[int] = []

    for index, task in enumerate(tasks):
        prefix = f"tasks[{index}]"
        if not isinstance(task, dict):
            errors.append(f"{prefix} must be an object")
            continue
        task_id = task.get("id")
        if not isinstance(task_id, str) or not ID_RE.fullmatch(task_id):
            errors.append(f"{prefix}.id is invalid")
            continue
        if task_id in task_ids:
            errors.append(f"duplicate task id: {task_id}")
        task_ids.add(task_id)
        if not isinstance(task.get("objective"), str) or not task["objective"].strip():
            errors.append(f"{prefix}.objective must be a non-empty string")
        if not isinstance(task.get("expected_artifact"), str) or not task["expected_artifact"].strip():
            errors.append(f"{prefix}.expected_artifact must be a non-empty string")
        permission = task.get("permission")
        if permission not in {"review", "build"}:
            errors.append(f"{prefix}.permission must be review or build")
        complexity = task.get("complexity")
        if complexity not in COMPLEXITY_LEVELS:
            errors.append(f"{prefix}.complexity must be routine, strong, or frontier")
        else:
            task_complexities.append(COMPLEXITY_LEVELS[complexity])

        deps = _string_list(task.get("dependencies", []), f"{prefix}.dependencies", errors)
        dependencies[task_id] = deps
        _string_list(task.get("non_goals", []), f"{prefix}.non_goals", errors)
        allowed_paths = _string_list(task.get("allowed_paths", []), f"{prefix}.allowed_paths", errors, allow_empty=False)
        for allowed_path in allowed_paths:
            normalized = allowed_path.replace("\\", "/")
            if os.path.isabs(allowed_path) or normalized.startswith("../") or "/../" in normalized:
                errors.append(f"{prefix}.allowed_paths must stay inside working_directory: {allowed_path}")
            if SECRET_PATH_RE.search(normalized):
                errors.append(f"{prefix}.allowed_paths contains a protected path: {allowed_path}")
        acceptance_checks = _string_list(
            task.get("acceptance_checks", []), f"{prefix}.acceptance_checks", errors, allow_empty=False
        )
        if any(ZERO_TOLERANCE_BYPASS_RE.search(check) for check in acceptance_checks):
            errors.append(f"{prefix}.acceptance_checks violates zero-tolerance failure handling")

        routes = _string_list(task.get("routes", []), f"{prefix}.routes", errors, allow_empty=False)
        verifier_routes = _string_list(task.get("verifier_routes", []), f"{prefix}.verifier_routes", errors, allow_empty=False)
        diagnosis_routes = _string_list(
            task.get("diagnosis_routes", []), f"{prefix}.diagnosis_routes", errors, allow_empty=False
        )
        test_intent_routes = _string_list(
            task.get("test_intent_verifier_routes", []),
            f"{prefix}.test_intent_verifier_routes",
            errors,
            allow_empty=False,
        )
        _validate_route_ladder(routes, f"{prefix}.routes", errors)
        _validate_route_ladder(verifier_routes, f"{prefix}.verifier_routes", errors)
        _validate_strong_frontier_ladder(diagnosis_routes, f"{prefix}.diagnosis_routes", errors)
        _validate_strong_frontier_ladder(
            test_intent_routes, f"{prefix}.test_intent_verifier_routes", errors
        )
        if routes and test_intent_routes and all(
            route in ROUTES for route in routes + test_intent_routes
        ):
            for route_index, worker_route in enumerate(routes):
                intent_route = test_intent_routes[min(route_index, len(test_intent_routes) - 1)]
                if ROUTES[intent_route].capability < ROUTES[worker_route].capability:
                    errors.append(
                        f"{prefix}.test_intent_verifier_routes becomes weaker than the worker "
                        f"at escalation step {route_index + 1}"
                    )
                    break
                if ROUTES[worker_route].provider == ROUTES[intent_route].provider:
                    errors.append(
                        f"{prefix} worker and test-intent verifier must use independent providers "
                        f"at escalation step {route_index + 1}"
                    )
                    break
        test_plan = task.get("test_plan")
        if not isinstance(test_plan, dict):
            errors.append(f"{prefix}.test_plan must be an object")
            test_plan = {}
        _validate_check_specs(test_plan.get("targeted"), f"{prefix}.test_plan.targeted", errors)
        _validate_check_specs(test_plan.get("affected"), f"{prefix}.test_plan.affected", errors)
        if routes and verifier_routes and all(route in ROUTES for route in routes + verifier_routes):
            if complexity in COMPLEXITY_LEVELS and ROUTES[routes[0]].capability != COMPLEXITY_LEVELS[complexity]:
                errors.append(
                    f"{prefix}.routes must start at capability {COMPLEXITY_LEVELS[complexity]} "
                    f"for {complexity} complexity"
                )
            if ROUTES[routes[-1]].capability < 3:
                errors.append(f"{prefix}.routes must end with a frontier-capability fallback")
            if ROUTES[verifier_routes[-1]].capability < 3:
                errors.append(f"{prefix}.verifier_routes must end with a frontier-capability verifier")
            for route_index, worker_route in enumerate(routes):
                verifier_route = verifier_routes[min(route_index, len(verifier_routes) - 1)]
                if ROUTES[verifier_route].capability < ROUTES[worker_route].capability:
                    errors.append(f"{prefix}.verifier_routes becomes weaker than the worker at escalation step {route_index + 1}")
                    break
                if ROUTES[worker_route].provider == ROUTES[verifier_route].provider:
                    errors.append(f"{prefix} worker and verifier must use independent providers at escalation step {route_index + 1}")
                    break
        if routes and routes[0] == "openrouter-cheap" and not approval.get("allow_openrouter_primary", False):
            errors.append(f"{prefix}.routes cannot start with OpenRouter unless allow_openrouter_primary is approved")
        premium_used.update(
            route
            for route in routes + verifier_routes + diagnosis_routes + test_intent_routes
            if route in ROUTES and ROUTES[route].premium
        )

    for task_id, deps in dependencies.items():
        for dependency in deps:
            if dependency == task_id:
                errors.append(f"task {task_id} cannot depend on itself")
            elif dependency not in task_ids:
                errors.append(f"task {task_id} depends on unknown task {dependency}")
    if _has_cycle(task_ids, dependencies):
        errors.append("task dependencies contain a cycle")
    if grill_level in COMPLEXITY_LEVELS and task_complexities:
        required_level = max(task_complexities)
        if planner_route in ROUTES and ROUTES[planner_route].capability < required_level:
            errors.append(
                "planning.planner_route is weaker than the highest task complexity"
            )
        if critic_route in ROUTES and ROUTES[critic_route].capability < required_level:
            errors.append(
                "planning.critic_route is weaker than the highest task complexity"
            )
        if COMPLEXITY_LEVELS[grill_level] < required_level:
            errors.append(
                "planning.grill.level cannot be lower than the highest task complexity"
            )
        if required_level >= 2 and not grill_required:
            errors.append("strong or frontier tasks require a completed planning grill")

    final_gate = plan.get("final_gate")
    if not isinstance(final_gate, dict):
        errors.append("final_gate must be an object")
    else:
        final_routes = _string_list(final_gate.get("routes", []), "final_gate.routes", errors, allow_empty=False)
        final_verifiers = _string_list(final_gate.get("verifier_routes", []), "final_gate.verifier_routes", errors, allow_empty=False)
        final_diagnosis_routes = _string_list(
            final_gate.get("diagnosis_routes", []),
            "final_gate.diagnosis_routes",
            errors,
            allow_empty=False,
        )
        _validate_route_ladder(final_routes, "final_gate.routes", errors)
        _validate_route_ladder(final_verifiers, "final_gate.verifier_routes", errors)
        _validate_strong_frontier_ladder(
            final_diagnosis_routes, "final_gate.diagnosis_routes", errors
        )
        final_checks = _string_list(
            final_gate.get("acceptance_checks", []),
            "final_gate.acceptance_checks",
            errors,
            allow_empty=False,
        )
        if any(GLOBAL_CLEAN_CHECK_RE.search(check) for check in final_checks):
            errors.append(
                "final_gate.acceptance_checks must not require a globally clean worktree; "
                "compare the approved scope against the pre-workflow baseline"
            )
        if any(ZERO_TOLERANCE_BYPASS_RE.search(check) for check in final_checks):
            errors.append("final_gate.acceptance_checks violates zero-tolerance failure handling")
        final_test_plan = final_gate.get("test_plan")
        if not isinstance(final_test_plan, dict):
            errors.append("final_gate.test_plan must be an object")
            final_test_plan = {}
        _validate_check_specs(
            final_test_plan.get("regression"), "final_gate.test_plan.regression", errors
        )
        if final_routes and final_verifiers and all(route in ROUTES for route in final_routes + final_verifiers):
            if ROUTES[final_routes[-1]].capability < 3:
                errors.append("final_gate.routes must end with a frontier-capability fallback")
            if ROUTES[final_verifiers[-1]].capability < 3:
                errors.append("final_gate.verifier_routes must end with a frontier-capability verifier")
            for route_index, worker_route in enumerate(final_routes):
                verifier_route = final_verifiers[min(route_index, len(final_verifiers) - 1)]
                if ROUTES[verifier_route].capability < ROUTES[worker_route].capability:
                    errors.append(
                        "final_gate.verifier_routes becomes weaker than the repair worker "
                        f"at escalation step {route_index + 1}"
                    )
                    break
                if ROUTES[worker_route].provider == ROUTES[verifier_route].provider:
                    errors.append(
                        "final_gate repair worker and verifier must use independent providers "
                        f"at escalation step {route_index + 1}"
                    )
                    break
        premium_used.update(
            route
            for route in final_routes + final_verifiers + final_diagnosis_routes
            if route in ROUTES and ROUTES[route].premium
        )

    premium_used.update(
        route
        for route in (planner_route, critic_route, *grill_routes)
        if route in ROUTES and ROUTES[route].premium
    )

    missing_approvals = sorted(premium_used.difference(premium_routes))
    if missing_approvals:
        errors.append(f"premium routes lack approval: {', '.join(missing_approvals)}")
    if premium_used and max_budget is None:
        errors.append("premium routes require approval.max_api_budget_usd")

    if errors:
        raise PlanValidationError(errors)
    return plan


def state_directory() -> Path:
    configured = os.environ.get("AI_ROUTER_STATE_DIR", "")
    if not configured or "${" in configured:
        configured = str(Path.home() / ".local" / "state" / "ai-router")
    path = Path(configured).expanduser()
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        path.chmod(0o700)
    except OSError:
        pass
    return path


def _atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    descriptor = os.open(temp, flags, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


def plan_summary(plan: dict[str, Any], plan_id: str) -> dict[str, Any]:
    tasks = []
    regression_checks = plan["final_gate"]["test_plan"]["regression"]
    deterministic_command_count = len(regression_checks)
    deterministic_check_suite_nodes = 1 if regression_checks else 0
    for task in plan["tasks"]:
        targeted_checks = task["test_plan"]["targeted"]
        affected_checks = task["test_plan"]["affected"]
        deterministic_command_count += len(targeted_checks) + len(affected_checks)
        if targeted_checks:
            deterministic_check_suite_nodes += 1
        targeted_keys = {
            (
                check["command"],
                check.get("rerun_command"),
                check.get("timeout_seconds", 3600),
            )
            for check in targeted_checks
        }
        if any(
            (
                check["command"],
                check.get("rerun_command"),
                check.get("timeout_seconds", 3600),
            )
            not in targeted_keys
            for check in affected_checks
        ):
            deterministic_check_suite_nodes += 1
        tasks.append(
            {
                "id": task["id"],
                "permission": task["permission"],
                "complexity": task["complexity"],
                "dependencies": task["dependencies"],
                "routes": task["routes"],
                "verifier_routes": task["verifier_routes"],
                "diagnosis_routes": task["diagnosis_routes"],
                "test_intent_verifier_routes": task["test_intent_verifier_routes"],
                "worker_ladder": [route_summary(route) for route in task["routes"]],
                "verifier_ladder": [route_summary(route) for route in task["verifier_routes"]],
                "diagnosis_ladder": [route_summary(route) for route in task["diagnosis_routes"]],
                "test_intent_verifier_ladder": [
                    route_summary(route) for route in task["test_intent_verifier_routes"]
                ],
                "acceptance_checks": task["acceptance_checks"],
                "test_plan": task["test_plan"],
            }
        )
    grill = plan["planning"]["grill"]
    planning_agents = (
        int(plan["planning"].get("discovery_agent_count") or 0)
        + 2
        + len(grill["routes"]) * grill["rounds"]
    )
    unresolved = {task["id"]: set(task["dependencies"]) for task in plan["tasks"]}
    completed: set[str] = set()
    dependency_waves = 0
    while unresolved:
        ready = {task_id for task_id, dependencies in unresolved.items() if dependencies <= completed}
        if not ready:
            break
        dependency_waves += 1
        completed.update(ready)
        for task_id in ready:
            unresolved.pop(task_id)
    execution_agents = (
        len(tasks) * 2
        + deterministic_check_suite_nodes
        + dependency_waves
        + 1
    )
    return {
        "plan_id": plan_id,
        "workflow_id": plan["workflow_id"],
        "objective": plan["objective"],
        "working_directory": plan["working_directory"],
        "execution_limits": plan.get("execution_limits", {}),
        "planning": {
            **plan["planning"],
            "grill": {
                **plan["planning"]["grill"],
                "route_details": [
                    route_summary(route) for route in plan["planning"]["grill"]["routes"]
                ],
            },
            "planner": route_summary(plan["planning"]["planner_route"]),
            "critic": route_summary(plan["planning"]["critic_route"]),
        },
        "tasks": tasks,
        "final_gate": plan["final_gate"],
        "final_gate_worker_ladder": [route_summary(route) for route in plan["final_gate"]["routes"]],
        "final_gate_verifier_ladder": [route_summary(route) for route in plan["final_gate"]["verifier_routes"]],
        "final_gate_diagnosis_ladder": [
            route_summary(route) for route in plan["final_gate"]["diagnosis_routes"]
        ],
        "minimum_planning_model_agents": planning_agents,
        "deterministic_command_count": deterministic_command_count,
        "deterministic_check_suite_nodes": deterministic_check_suite_nodes,
        "dependency_wave_count": dependency_waves,
        "minimum_execution_visible_agents": execution_agents,
        "minimum_visible_agents": planning_agents + execution_agents,
        "minimum_visible_model_agents": execution_agents,
        "premium_routes": plan.get("approval", {}).get("premium_routes", []),
        "max_api_budget_usd": plan.get("approval", {}).get("max_api_budget_usd"),
    }


def route_summary(alias: str) -> dict[str, Any]:
    route = ROUTES[alias]
    return {
        "alias": alias,
        "provider": route.provider,
        "model": resolved_model(alias),
        "effort": route.effort,
        "capability": route.capability,
        "premium": route.premium,
        "native_claude_workflow": route.native,
        "capacity": model_capacity(alias),
    }


def _json_digest(value: Any) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def classify_planning_tier(objective: str, inspection: dict[str, Any]) -> tuple[str, list[str]]:
    tracked = inspection.get("tracked_file_count")
    changed = inspection.get("changed_file_count")
    tracked_count = tracked if isinstance(tracked, int) and not isinstance(tracked, bool) else 0
    changed_count = changed if isinstance(changed, int) and not isinstance(changed, bool) else 0
    signals: list[str] = []

    if FRONTIER_PLANNING_RE.search(objective):
        signals.append("objective contains architecture, contract, migration, concurrency, or security risk")
        return "frontier", signals
    if tracked_count >= 5_000 or changed_count >= 50:
        signals.append(
            f"repository breadth is high ({tracked_count} tracked, {changed_count} currently changed)"
        )
        return "frontier", signals
    if ROUTINE_PLANNING_RE.search(objective) and tracked_count <= 200 and changed_count <= 10:
        signals.append("bounded mechanical or single-artifact objective")
        signals.append(f"small inspected scope ({tracked_count} tracked, {changed_count} changed)")
        return "routine", signals
    signals.append("substantive software task without frontier-risk signals")
    return "strong", signals


def validate_planning_request(request: Any) -> dict[str, Any]:
    errors: list[str] = []
    if not isinstance(request, dict):
        raise PlanValidationError(["planning request must be an object"])
    normalized = json.loads(json.dumps(request))
    normalized["workflow_protocol_version"] = WORKFLOW_PROTOCOL_VERSION
    normalized.setdefault("planning_cycle", 1)
    normalized.setdefault("planning_pass", 1)
    normalized.setdefault("planning_mode", "architecture")
    normalized.setdefault("wave_index", 0)
    normalized.setdefault("architecture_contract", None)
    normalized.setdefault("calibration_evidence", None)
    normalized.setdefault("max_planning_passes", 2)
    normalized.setdefault("decision_policy", "ask_once_for_user_authority")
    if (
        not isinstance(normalized["planning_cycle"], int)
        or isinstance(normalized["planning_cycle"], bool)
        or normalized["planning_cycle"] < 1
    ):
        errors.append("planning_cycle must be a positive integer")
    if (
        not isinstance(normalized["planning_pass"], int)
        or isinstance(normalized["planning_pass"], bool)
        or normalized["planning_pass"] not in {1, 2}
    ):
        errors.append("planning_pass must be 1 or 2")
    if (
        not isinstance(normalized["max_planning_passes"], int)
        or isinstance(normalized["max_planning_passes"], bool)
        or normalized["max_planning_passes"] != 2
    ):
        errors.append("max_planning_passes must be 2")
    if not isinstance(normalized["decision_policy"], str) or normalized[
        "decision_policy"
    ] not in {"ask_once_for_user_authority", "finalize_with_assumptions"}:
        errors.append("decision_policy is invalid")
    planning_mode = normalized["planning_mode"]
    if planning_mode not in {"architecture", "wave", "amendment"}:
        errors.append("planning_mode must be architecture, wave, or amendment")
    architecture_contract = normalized["architecture_contract"]
    if planning_mode in {"wave", "amendment"} and not isinstance(
        architecture_contract,
        dict,
    ):
        errors.append(f"{planning_mode} planning requires an ArchitectureContract")
    if planning_mode == "wave" and isinstance(architecture_contract, dict):
        if architecture_contract.get("status") != "LOCKED":
            errors.append("wave planning requires a locked ArchitectureContract")
    if planning_mode == "amendment" and isinstance(architecture_contract, dict):
        if architecture_contract.get("status") != "AMENDMENT_REQUIRED":
            errors.append(
                "amendment planning requires an ArchitectureContract marked "
                "AMENDMENT_REQUIRED"
            )
        contradiction = architecture_contract.get("contradiction")
        if not isinstance(contradiction, dict) or not contradiction:
            errors.append(
                "amendment planning requires concrete named-invariant contradiction evidence"
            )
    if (
        not isinstance(normalized["wave_index"], int)
        or isinstance(normalized["wave_index"], bool)
        or normalized["wave_index"] < 0
    ):
        errors.append("wave_index must be a non-negative integer")
    session_id = normalized.get("session_id")
    if not isinstance(session_id, str) or not re.fullmatch(r"[a-f0-9]{32}", session_id):
        errors.append("session_id must be a 32-character lowercase hex id")
    objective = normalized.get("objective")
    if not isinstance(objective, str) or not objective.strip():
        errors.append("objective must be a non-empty string")
    working_directory = normalized.get("working_directory")
    if not isinstance(working_directory, str) or not os.path.isabs(working_directory):
        errors.append("working_directory must be an absolute path")
    elif not os.path.isdir(working_directory):
        errors.append("working_directory must exist")
    inspection = normalized.get("inspection")
    if not isinstance(inspection, dict):
        errors.append("inspection must be the object returned by inspect_workspace")
        inspection = {}
    elif working_directory and inspection.get("worktree") != str(Path(working_directory).resolve()):
        errors.append("inspection.worktree must match working_directory")
    tasks = normalized.setdefault("discovery_tasks", [])
    if not isinstance(tasks, list):
        errors.append("discovery_tasks must be an array")
        tasks = []
    preliminary_tier, _ = classify_planning_tier(
        objective if isinstance(objective, str) else "",
        inspection,
    )
    if not tasks and preliminary_tier != "routine":
        tasks = _automatic_discovery_tasks(inspection, planning_mode)
        normalized["discovery_tasks"] = tasks
        normalized["automatic_discovery"] = True
    else:
        normalized["automatic_discovery"] = False
    try:
        recent_route_usage = {
            route: int(bucket.get("calls", 0))
            for route, bucket in UsageStore().aggregate("week").get("by_route", {}).items()
        }
    except (OSError, ValueError):
        recent_route_usage = {}
    normalized["route_usage"] = recent_route_usage
    fair_discovery_routes = sorted(
        DEFAULT_DISCOVERY_ROUTES,
        key=lambda route: (
            recent_route_usage.get(route, 0),
            DEFAULT_DISCOVERY_ROUTES.index(route),
        ),
    )
    fair_discovery_escalations = sorted(
        DISCOVERY_ESCALATION_ROUTES,
        key=lambda route: (
            recent_route_usage.get(route, 0),
            DISCOVERY_ESCALATION_ROUTES.index(route),
        ),
    )
    task_ids: set[str] = set()
    for index, task in enumerate(tasks):
        field = f"discovery_tasks[{index}]"
        if not isinstance(task, dict):
            errors.append(f"{field} must be an object")
            continue
        task_id = task.get("id")
        if not isinstance(task_id, str) or not ID_RE.fullmatch(task_id):
            errors.append(f"{field}.id must be a safe identifier")
        elif task_id in task_ids:
            errors.append(f"{field}.id must be unique")
        else:
            task_ids.add(task_id)
        if not isinstance(task.get("objective"), str) or not task["objective"].strip():
            errors.append(f"{field}.objective must be non-empty")
        role = task.setdefault("role", "discovery")
        if role not in {"discovery", "dependency-mapper", "test-inventory"}:
            errors.append(
                f"{field}.role must be discovery, dependency-mapper, or test-inventory"
            )
        allowed_paths = task.setdefault("allowed_paths", ["."])
        if (
            not isinstance(allowed_paths, list)
            or not allowed_paths
            or not all(isinstance(path, str) and path.strip() for path in allowed_paths)
        ):
            errors.append(f"{field}.allowed_paths must be a non-empty string array")
            allowed_paths = ["."]
        for allowed_path in allowed_paths:
            normalized_path = allowed_path.replace("\\", "/")
            if (
                normalized_path.startswith("/")
                or normalized_path == ".."
                or normalized_path.startswith("../")
                or "/../" in normalized_path
                or SECRET_PATH_RE.search(normalized_path)
            ):
                errors.append(f"{field}.allowed_paths contains unsafe path {allowed_path}")
        task["allowed_paths"] = list(dict.fromkeys(allowed_paths))
        explicit_routes = task.get("routes")
        legacy_route = task.get("route")
        if explicit_routes is None:
            if legacy_route is None:
                primary = fair_discovery_routes[index % len(fair_discovery_routes)]
                escalation = next(
                    route
                    for route in fair_discovery_escalations
                    if ROUTES[route].provider != ROUTES[primary].provider
                )
                explicit_routes = [primary, escalation]
            else:
                explicit_routes = [legacy_route]
        if (
            not isinstance(explicit_routes, list)
            or not explicit_routes
            or not all(isinstance(route, str) for route in explicit_routes)
        ):
            errors.append(f"{field}.routes must be a non-empty route array")
            explicit_routes = []
        for route in explicit_routes:
            if route not in ROUTES:
                errors.append(f"{field}.routes contains unknown route {route}")
            elif ROUTES[route].premium:
                errors.append(
                    f"{field}.routes cannot use a premium route during automatic discovery"
                )
        task["routes"] = list(dict.fromkeys(explicit_routes))
        task.pop("route", None)
    initial_tier, tier_signals = classify_planning_tier(
        objective if isinstance(objective, str) else "",
        inspection,
    )
    if planning_mode == "wave" and isinstance(architecture_contract, dict):
        contract_tier = architecture_contract.get("risk_level")
        if contract_tier in COMPLEXITY_LEVELS:
            initial_tier = contract_tier
        tier_signals = [
            "reusing a persistent locked ArchitectureContract; macro drafting and grill are skipped"
        ]
    normalized["initial_planning_tier"] = initial_tier
    normalized["tier_signals"] = tier_signals

    routes = normalized.setdefault("routes", {})
    if not isinstance(routes, dict):
        errors.append("routes must be an object")
        routes = {}
        normalized["routes"] = routes
    legacy_planner = routes.pop("planner", None)
    legacy_critic = routes.pop("critic", None)
    planners = routes.setdefault(
        "planners",
        (
            {tier: legacy_planner for tier in COMPLEXITY_LEVELS}
            if legacy_planner is not None
            else dict(DEFAULT_PLANNING_ROUTES["planners"])
        ),
    )
    tactical_planners = routes.setdefault(
        "tactical_planners",
        dict(DEFAULT_PLANNING_ROUTES["tactical_planners"]),
    )
    critics = routes.setdefault(
        "critics",
        (
            {tier: legacy_critic for tier in COMPLEXITY_LEVELS}
            if legacy_critic is not None
            else dict(DEFAULT_PLANNING_ROUTES["critics"])
        ),
    )
    routes.setdefault("strong_griller", DEFAULT_PLANNING_ROUTES["strong_griller"])
    routes.setdefault(
        "frontier_grillers",
        list(DEFAULT_PLANNING_ROUTES["frontier_grillers"]),
    )
    for field, mapping in (
        ("planners", planners),
        ("tactical_planners", tactical_planners),
        ("critics", critics),
    ):
        if not isinstance(mapping, dict):
            errors.append(f"routes.{field} must be an object keyed by planning tier")
            continue
        for tier, capability in COMPLEXITY_LEVELS.items():
            route = mapping.get(tier)
            if route not in ROUTES:
                errors.append(f"routes.{field}.{tier} is unknown")
            elif ROUTES[route].capability < capability:
                errors.append(
                    f"routes.{field}.{tier} must use capability {capability} or stronger"
                )
            elif ROUTES[route].premium:
                errors.append(f"routes.{field}.{tier} cannot use a premium route automatically")
    strong_griller = routes.get("strong_griller")
    if strong_griller not in ROUTES:
        errors.append("routes.strong_griller is unknown")
    elif ROUTES[strong_griller].premium:
        errors.append("routes.strong_griller cannot use a premium route automatically")
    frontier_grillers = routes.get("frontier_grillers")
    if not isinstance(frontier_grillers, list) or len(frontier_grillers) < 2:
        errors.append("routes.frontier_grillers must contain at least two routes")
        frontier_grillers = []
    elif any(route not in ROUTES for route in frontier_grillers):
        errors.append("routes.frontier_grillers contains an unknown route")
    if isinstance(planners, dict) and isinstance(critics, dict):
        for tier in COMPLEXITY_LEVELS:
            planner = planners.get(tier)
            critic = critics.get(tier)
            if (
                planner in ROUTES
                and critic in ROUTES
                and ROUTES[planner].provider == ROUTES[critic].provider
            ):
                errors.append(f"{tier} planner and critic must use independent providers")
    if strong_griller in ROUTES and ROUTES[strong_griller].capability < 2:
        errors.append("routes.strong_griller must be strong capability or higher")
    if frontier_grillers and all(route in ROUTES for route in frontier_grillers):
        if any(ROUTES[route].capability < 3 for route in frontier_grillers):
            errors.append("frontier grillers must use frontier capability")
        if len({ROUTES[route].provider for route in frontier_grillers}) < 2:
            errors.append("frontier grillers must use independent providers")
    normalized.setdefault("context", {})
    if not isinstance(normalized["context"], (dict, list, str)):
        errors.append("context must be an object, array, or string")
    normalized.setdefault("planning_budget_usd", None)
    budget = normalized["planning_budget_usd"]
    if budget is not None and (
        not isinstance(budget, (int, float))
        or isinstance(budget, bool)
        or budget <= 0
    ):
        errors.append("planning_budget_usd must be null or positive")
    normalized.pop("planning_timeout_seconds", None)
    normalized.setdefault("planning_node_timeout_seconds", 120)
    planning_timeout = normalized["planning_node_timeout_seconds"]
    if (
        not isinstance(planning_timeout, int)
        or isinstance(planning_timeout, bool)
        or not 30 <= planning_timeout <= 300
    ):
        errors.append(
            "planning_node_timeout_seconds must be between 30 and 300"
        )
    normalized.setdefault("planning_native_max_turns", 8)
    native_max_turns = normalized["planning_native_max_turns"]
    if (
        not isinstance(native_max_turns, int)
        or isinstance(native_max_turns, bool)
        or not 4 <= native_max_turns <= 16
    ):
        errors.append("planning_native_max_turns must be between 4 and 16")
    normalized.setdefault(
        "planning_model_call_budget",
        (
            min(24, max(7, len(tasks) + 3))
            if planning_mode == "wave"
            else min(24, max(12, len(tasks) + 6))
        ),
    )
    model_call_budget = normalized["planning_model_call_budget"]
    if (
        not isinstance(model_call_budget, int)
        or isinstance(model_call_budget, bool)
        or not 4 <= model_call_budget <= 24
    ):
        errors.append("planning_model_call_budget must be between 4 and 24")
    normalized["planning_limits"] = {
        "external_node_timeout_seconds": (
            planning_timeout if isinstance(planning_timeout, int) else 120
        ),
        "native_max_turns": (
            native_max_turns if isinstance(native_max_turns, int) else 8
        ),
        "model_call_budget": (
            model_call_budget if isinstance(model_call_budget, int) else 12
        ),
        "macro_rounds": 0 if planning_mode == "wave" else 2,
        "tactical_corrections": 1,
        "provider_failovers_per_node": 1,
    }
    normalized["route_capacities"] = {
        alias: model_capacity(alias)
        for alias in ROUTES
    }
    if errors:
        raise PlanValidationError(errors)
    return normalized


def compile_planning_workflow(request: dict[str, Any], template_path: Path) -> dict[str, Any]:
    request = validate_planning_request(request)
    template = template_path.read_text(encoding="utf-8")
    spec_marker = "/*__AI_ROUTER_PLANNING_SPEC__*/ null"
    meta_marker = "/*__AI_ROUTER_PLANNING_META__*/ null"
    if template.count(spec_marker) != 1 or template.count(meta_marker) != 1:
        raise RuntimeError("planning workflow template markers are missing or duplicated")
    compilation_id = uuid.uuid4().hex
    round_number = int(request.get("round", 1))
    workflow_id = f"planning-{request['session_id'][:8]}-r{round_number}"
    planning_mode = request["planning_mode"]
    if planning_mode == "wave":
        phases = [
            {"title": "Discover", "detail": "Collect only new evidence needed for the nearest dependency boundary"},
            {"title": "Near-wave plan", "detail": "Reuse the locked architecture and detail only the next one or two executable tasks"},
            {"title": "Critique", "detail": "Independently verify immediate executability, routing, checks, context, and cost"},
        ]
    else:
        architecture_detail = (
            "Amend only the named contract clauses contradicted by execution evidence"
            if planning_mode == "amendment"
            else "Establish the smallest sufficient architecture contract and its named invariants"
        )
        phases = [
            {"title": "Discover", "detail": "Run only bounded evidence collection for potential macro blockers"},
            {"title": "Architecture", "detail": architecture_detail},
            {"title": "Architecture grill", "detail": "Try to falsify only material macro contracts without tactical detail"},
            {"title": "Near-wave plan", "detail": "Detail only the next one or two executable tasks"},
            {"title": "Critique", "detail": "Independently verify immediate executability, routing, checks, context, and cost"},
        ]
    workflow_meta = {
        "name": workflow_id,
        "description": (
            f"Visible {planning_mode} ArchitectureContract and rolling-wave RoutePlan "
            f"workflow: {request['objective']}"
        ),
        "phases": phases,
    }
    source = template.replace(
        meta_marker,
        json.dumps(workflow_meta, ensure_ascii=False, separators=(",", ":")),
    )
    source = source.replace(
        spec_marker,
        json.dumps(request, ensure_ascii=False, separators=(",", ":")),
    )
    workflow_dir = state_directory() / "workflows"
    workflow_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    script_path = workflow_dir / f"{compilation_id}-{workflow_id}.js"
    descriptor = os.open(script_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(source)
    script_sha256 = hashlib.sha256(source.encode("utf-8")).hexdigest()
    payload = {
        "compilation_id": compilation_id,
        "session_id": request["session_id"],
        "workflow_id": workflow_id,
        "status": "compiled",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "script_path": str(script_path),
        "script_sha256": script_sha256,
        "request_digest": _json_digest(request),
        "protocol_version": WORKFLOW_PROTOCOL_VERSION,
    }
    _atomic_json(
        state_directory() / "planning-compilations" / f"{compilation_id}.json",
        payload,
    )
    return {
        "compilation_id": compilation_id,
        "session_id": request["session_id"],
        "workflow_id": workflow_id,
        "script_path": str(script_path),
        "script_sha256": script_sha256,
        "discovery_agents": len(request["discovery_tasks"]),
        "initial_planning_tier": request["initial_planning_tier"],
        "tier_signals": request["tier_signals"],
        "planning_routes": request["routes"],
        "protocol_version": WORKFLOW_PROTOCOL_VERSION,
        "planning_pass": request["planning_pass"],
        "planning_mode": request["planning_mode"],
        "wave_index": request["wave_index"],
        "decision_policy": request["decision_policy"],
        "instruction": "Launch the native Workflow tool with scriptPath exactly as returned.",
    }


def prepare_plan(plan: dict[str, Any]) -> dict[str, Any]:
    validate_plan(plan)
    plan_id = uuid.uuid4().hex
    digest = _json_digest(plan)
    payload = {
        "plan_id": plan_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "pending-approval",
        "plan_digest": digest,
        "plan": plan,
    }
    path = state_directory() / "plans" / f"{plan_id}.json"
    _atomic_json(path, payload)
    summary = plan_summary(plan, plan_id)
    summary["plan_digest"] = digest
    summary["session_id"] = plan["planning"].get("session_id")
    return summary


def _validate_repository_context_for_compile(
    context: Any,
    field: str,
    errors: list[str],
) -> None:
    if not isinstance(context, dict) or context.get("schema_version") != 1:
        errors.append(f"{field} is missing or invalid")
        return
    sources = context.get("sources")
    if not isinstance(sources, list):
        errors.append(f"{field}.sources must be an array")
        return
    manifest_sources = []
    for index, source in enumerate(sources):
        if not isinstance(source, dict):
            errors.append(f"{field}.sources[{index}] is invalid")
            continue
        absolute_path = source.get("absolute_path")
        expected_digest = source.get("sha256")
        if not isinstance(absolute_path, str) or not isinstance(expected_digest, str):
            errors.append(f"{field}.sources[{index}] has no path or digest")
            continue
        path = Path(absolute_path)
        try:
            actual_digest = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            errors.append(f"{field}.sources[{index}] is unavailable: {path}")
            continue
        if actual_digest != expected_digest:
            errors.append(f"{field}.sources[{index}] changed after planning: {path}")
        manifest_sources.append(
            {
                "path": source.get("path"),
                "scope": source.get("scope"),
                "precedence": source.get("precedence"),
                "sha256": expected_digest,
            }
        )
    manifest = {
        "schema_version": 1,
        "worktree": context.get("worktree"),
        "target_paths": context.get("target_paths"),
        "architecture_contract_digest": context.get(
            "architecture_contract_digest"
        ),
        "sources": manifest_sources,
    }
    if _json_digest(manifest) != context.get("manifest_digest"):
        errors.append(f"{field}.manifest_digest does not match")


def _validate_execution_repository_context(plan: dict[str, Any]) -> None:
    planning = plan.get("planning")
    protocol = (
        planning.get("workflow_protocol_version")
        if isinstance(planning, dict)
        else None
    )
    strict = protocol == WORKFLOW_PROTOCOL_VERSION
    if not strict and "repository_context" not in plan:
        return
    errors: list[str] = []
    _validate_repository_context_for_compile(
        plan.get("repository_context"),
        "repository_context",
        errors,
    )
    for index, task in enumerate(plan.get("tasks") or []):
        _validate_repository_context_for_compile(
            task.get("repository_context") if isinstance(task, dict) else None,
            f"tasks[{index}].repository_context",
            errors,
        )
    if errors:
        raise PlanValidationError(errors)


def compile_workflow(plan_id: str, template_path: Path) -> dict[str, Any]:
    if not re.fullmatch(r"[a-f0-9]{32}", plan_id):
        raise PlanValidationError(["plan_id is invalid"])
    plan_path = state_directory() / "plans" / f"{plan_id}.json"
    if not plan_path.is_file():
        raise PlanValidationError(["prepared plan was not found"])
    payload = json.loads(plan_path.read_text(encoding="utf-8"))
    if payload.get("status") not in {"pending-approval", "compiled"}:
        raise PlanValidationError(["prepared plan is not compilable"])
    plan = validate_plan(payload.get("plan"))
    _validate_execution_repository_context(plan)
    template = template_path.read_text(encoding="utf-8")
    plan_marker = "/*__AI_ROUTER_PLAN__*/ null"
    meta_marker = "/*__AI_ROUTER_META__*/ null"
    if template.count(plan_marker) != 1 or template.count(meta_marker) != 1:
        raise RuntimeError("workflow template markers are missing or duplicated")
    workflow_meta = {
        "name": f"ai-router-{plan['workflow_id']}",
        "description": f"Visible multi-model route, verify, and escalation workflow: {plan['objective']}",
        "phases": [
            {"title": "Execute", "detail": "Run approved task workers; independent tasks may run concurrently"},
            {"title": "Check", "detail": "Run deterministic targeted and affected checks under a worktree lease"},
            {"title": "Triage", "detail": "Route non-green logs through a visible cheap evidence summarizer before diagnosis"},
            {"title": "Verify", "detail": "Independently inspect every worker and any existing-test changes"},
            {"title": "Calibrate", "detail": "After each dependency wave, compare current evidence with the architecture and replan in scope when drift is confirmed"},
            {"title": "Escalate", "detail": "Diagnose every failure, repair at the evidence-appropriate tier, and replan at frontier"},
            {"title": "Final gate", "detail": "Run the complete mandatory regression suite, then verify the combined worktree"},
        ],
    }
    source = template.replace(meta_marker, json.dumps(workflow_meta, ensure_ascii=False, separators=(",", ":")))
    source = source.replace(plan_marker, json.dumps(plan, ensure_ascii=False, separators=(",", ":")))
    workflow_dir = state_directory() / "workflows"
    workflow_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    script_path = workflow_dir / f"{plan_id}-{plan['workflow_id']}.js"
    descriptor = os.open(script_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(source)
    script_sha256 = hashlib.sha256(source.encode("utf-8")).hexdigest()
    payload["status"] = "compiled"
    payload["compiled_at"] = datetime.now(timezone.utc).isoformat()
    payload["script_path"] = str(script_path)
    payload["script_sha256"] = script_sha256
    _atomic_json(plan_path, payload)
    return {
        "plan_id": plan_id,
        "workflow_id": plan["workflow_id"],
        "session_id": plan["planning"].get("session_id"),
        "plan_digest": payload.get("plan_digest") or _json_digest(plan),
        "script_path": str(script_path),
        "script_sha256": script_sha256,
        "tasks": len(plan["tasks"]),
        "protocol_version": WORKFLOW_PROTOCOL_VERSION,
        "instruction": "Launch the native Workflow tool with scriptPath exactly as returned.",
    }


class UsageStore:
    def __init__(self, root: Path | None = None):
        self.root = root or state_directory()
        self.path = self.root / "usage.jsonl"

    def append(self, record: dict[str, Any]) -> None:
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        line = json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
        descriptor = os.open(self.path, flags, 0o600)
        with os.fdopen(descriptor, "a", encoding="utf-8") as handle:
            if fcntl is not None:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            handle.write(line)
            handle.flush()
            if fcntl is not None:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)

    def aggregate(self, period: str = "day", workflow_id: str | None = None) -> dict[str, Any]:
        if period not in {"day", "week", "all"}:
            raise ValueError("period must be day, week, or all")
        now = datetime.now(timezone.utc)
        cutoff = None
        if period == "day":
            cutoff = now - timedelta(days=1)
        elif period == "week":
            cutoff = now - timedelta(days=7)

        records: list[dict[str, Any]] = []
        if self.path.is_file():
            with self.path.open("r", encoding="utf-8") as handle:
                if fcntl is not None:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_SH)
                for line in handle:
                    try:
                        record = json.loads(line)
                        timestamp = datetime.fromisoformat(record["timestamp"])
                    except (json.JSONDecodeError, KeyError, ValueError):
                        continue
                    if cutoff and timestamp < cutoff:
                        continue
                    if workflow_id and record.get("workflow_id") != workflow_id:
                        continue
                    records.append(record)
                if fcntl is not None:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)

        by_route: dict[str, dict[str, Any]] = {}
        by_role: dict[str, dict[str, Any]] = {}
        by_provider: dict[str, dict[str, Any]] = {}
        totals = {"input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0, "cache_read_tokens": 0}
        context_totals = {
            "prompt_bytes": 0,
            "estimated_input_tokens": 0,
            "preflight_overflows": 0,
            "provider_overflows": 0,
        }
        verdicts = {"pass": 0, "fail": 0, "blocked": 0}
        total_cost = 0.0
        known_cost_records = 0
        for record in records:
            if record.get("event") == "verdict":
                verdict = record.get("verdict")
                if verdict in verdicts:
                    verdicts[verdict] += 1
                continue
            if record.get("event") != "delegate":
                continue
            route = record.get("route", "unknown")
            bucket = by_route.setdefault(route, {"calls": 0, "completed": 0, "failed": 0, "cost_usd": 0.0})
            role_bucket = by_role.setdefault(
                record.get("role", "unknown"),
                {"calls": 0, "completed": 0, "failed": 0, "cost_usd": 0.0},
            )
            provider_bucket = by_provider.setdefault(
                record.get("provider", "unknown"),
                {"calls": 0, "completed": 0, "failed": 0, "cost_usd": 0.0},
            )
            for current in (bucket, role_bucket, provider_bucket):
                current["calls"] += 1
                if record.get("status") == "completed":
                    current["completed"] += 1
                else:
                    current["failed"] += 1
            usage = record.get("usage") or {}
            for key in totals:
                value = usage.get(key)
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    totals[key] += int(value)
            for key in ("prompt_bytes", "estimated_input_tokens"):
                value = record.get(key)
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    context_totals[key] += int(value)
            overflow = record.get("overflow_classification")
            if overflow == "PREFLIGHT_OVERFLOW":
                context_totals["preflight_overflows"] += 1
            elif overflow == "PROVIDER_OVERFLOW":
                context_totals["provider_overflows"] += 1
            cost = record.get("cost_usd")
            if isinstance(cost, (int, float)) and not isinstance(cost, bool):
                total_cost += float(cost)
                for current in (bucket, role_bucket, provider_bucket):
                    current["cost_usd"] += float(cost)
                known_cost_records += 1

        return {
            "period": period,
            "workflow_id": workflow_id,
            "external_calls": sum(bucket["calls"] for bucket in by_route.values()),
            "usage": totals,
            "context": context_totals,
            "known_external_cost_usd": round(total_cost, 8),
            "cost_records": known_cost_records,
            "verdicts": verdicts,
            "by_route": by_route,
            "by_role": by_role,
            "by_provider": by_provider,
            "note": "Native Claude workflow tokens are shown by /workflows. Subscription remaining quota is not available through a reliable API.",
        }


def _number(value: Any) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def parse_agent_jsonl(stdout: str, engine: str) -> dict[str, Any]:
    events: list[dict[str, Any]] = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            events.append(value)

    texts: list[str] = []
    usage = {"input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0, "cache_read_tokens": 0}
    cost_usd: float | None = None

    if engine == "codex":
        for event in events:
            item = event.get("item")
            if event.get("type") == "item.completed" and isinstance(item, dict) and item.get("type") == "agent_message":
                text = item.get("text")
                if isinstance(text, str) and text.strip():
                    texts.append(text)
            candidate = event.get("usage")
            if isinstance(candidate, dict):
                usage = {
                    "input_tokens": int(candidate.get("input_tokens") or 0),
                    "output_tokens": int(candidate.get("output_tokens") or 0),
                    "reasoning_tokens": int(candidate.get("reasoning_tokens") or 0),
                    "cache_read_tokens": int(candidate.get("cached_input_tokens") or candidate.get("cache_read_tokens") or 0),
                }
    else:
        seen_parts: set[str] = set()
        seen_text_parts: set[str] = set()
        seen_cost_parts: set[str] = set()
        for event in events:
            part = event.get("part")
            if not isinstance(part, dict):
                part = event.get("properties", {}).get("part") if isinstance(event.get("properties"), dict) else None
            if isinstance(part, dict):
                part_id = str(part.get("id") or f"{event.get('type')}:{len(seen_parts)}")
                if (
                    part.get("type") == "text"
                    and isinstance(part.get("text"), str)
                    and part.get("text", "").strip()
                    and part_id not in seen_text_parts
                ):
                    texts.append(part["text"])
                    seen_text_parts.add(part_id)
                tokens = part.get("tokens")
                if isinstance(tokens, dict) and part_id not in seen_parts:
                    seen_parts.add(part_id)
                    usage["input_tokens"] += int(tokens.get("input") or tokens.get("input_tokens") or 0)
                    usage["output_tokens"] += int(tokens.get("output") or tokens.get("output_tokens") or 0)
                    usage["reasoning_tokens"] += int(tokens.get("reasoning") or tokens.get("reasoning_tokens") or 0)
                    cache = tokens.get("cache")
                    if isinstance(cache, dict):
                        usage["cache_read_tokens"] += int(cache.get("read") or 0)
                    else:
                        usage["cache_read_tokens"] += int(tokens.get("cache_read") or 0)
                part_cost = _number(part.get("cost"))
                if part_cost is not None and part_id not in seen_cost_parts:
                    cost_usd = (cost_usd or 0.0) + part_cost
                    seen_cost_parts.add(part_id)
            if isinstance(event.get("result"), str) and event["result"].strip():
                texts.append(event["result"])

    if not texts:
        plain_lines = [line for line in stdout.splitlines() if line.strip() and not line.lstrip().startswith("{")]
        if plain_lines:
            texts.append("\n".join(plain_lines[-200:]))
    output = texts[-1] if texts else ""
    return {"output": output, "usage": usage, "cost_usd": cost_usd, "event_count": len(events)}


def parse_model_json_object(text: str) -> dict[str, Any] | None:
    stripped = text.strip()
    candidates = [stripped]
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", stripped, re.IGNORECASE | re.DOTALL)
    if fenced:
        candidates.append(fenced.group(1))
    first_brace = stripped.find("{")
    last_brace = stripped.rfind("}")
    if 0 <= first_brace < last_brace:
        candidates.append(stripped[first_brace : last_brace + 1])
    for candidate in candidates:
        try:
            value = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    return None


def _private_config() -> dict[str, Any]:
    path = Path(os.environ.get("AI_ROUTER_PRIVATE_CONFIG", Path.home() / ".config" / "ai-coding-router" / "providers.private.json"))
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def model_capacity(alias: str) -> dict[str, Any]:
    if alias not in ROUTES:
        raise ValueError(f"unknown route: {alias}")
    route = ROUTES[alias]
    fallback = (
        DEFAULT_LONG_CONTEXT_CAPACITY
        if alias == "kimi-k3"
        else DEFAULT_SUBSCRIPTION_CAPACITY
        if route.native or route.engine == "codex"
        else DEFAULT_EXTERNAL_CAPACITY
    )
    resolved = {
        "context_window_tokens": fallback.context_window_tokens,
        "max_input_tokens": fallback.max_input_tokens,
        "max_output_tokens": fallback.max_output_tokens,
        "max_request_bytes": fallback.max_request_bytes,
        "safety_margin": fallback.safety_margin,
        "source": fallback.source,
        "confidence": fallback.confidence,
    }
    config = _private_config()
    overrides = config.get("model_capacities")
    if not isinstance(overrides, dict):
        overrides = {}
    model_key = f"{route.provider}:{resolved_model(alias)}"
    override = overrides.get(alias)
    if not isinstance(override, dict):
        override = overrides.get(model_key)
    if isinstance(override, dict):
        integer_fields = (
            "context_window_tokens",
            "max_input_tokens",
            "max_output_tokens",
            "max_request_bytes",
        )
        for field in integer_fields:
            value = override.get(field)
            if isinstance(value, int) and not isinstance(value, bool) and value > 0:
                resolved[field] = value
        safety_margin = override.get("safety_margin")
        if (
            isinstance(safety_margin, (int, float))
            and not isinstance(safety_margin, bool)
            and 0.25 <= float(safety_margin) <= 0.95
        ):
            resolved["safety_margin"] = float(safety_margin)
        resolved["source"] = "verified-explicit-override"
        resolved["confidence"] = "high"
    usable = min(
        int(resolved["max_input_tokens"]),
        max(
            1,
            int(resolved["context_window_tokens"])
            - int(resolved["max_output_tokens"])
            - 4_000,
        ),
    )
    resolved["usable_input_tokens"] = int(
        usable * float(resolved["safety_margin"])
    )
    resolved["provider"] = route.provider
    resolved["model"] = resolved_model(alias)
    return resolved


def estimate_request_envelope(
    prompt: str,
    *,
    schema_bytes: int = 0,
    wrapper_bytes: int = 2_000,
) -> dict[str, int]:
    prompt_bytes = len(prompt.encode("utf-8"))
    total_bytes = prompt_bytes + max(0, schema_bytes) + max(0, wrapper_bytes)
    return {
        "prompt_bytes": prompt_bytes,
        "request_bytes": total_bytes,
        "estimated_input_tokens": (total_bytes + 2) // 3,
    }


def request_preflight(
    alias: str,
    prompt: str,
    *,
    schema_bytes: int = 0,
    wrapper_bytes: int = 2_000,
) -> dict[str, Any]:
    capacity = model_capacity(alias)
    envelope = estimate_request_envelope(
        prompt,
        schema_bytes=schema_bytes,
        wrapper_bytes=wrapper_bytes,
    )
    token_fit = (
        envelope["estimated_input_tokens"] <= capacity["usable_input_tokens"]
    )
    byte_fit = envelope["request_bytes"] <= capacity["max_request_bytes"]
    return {
        "fits": token_fit and byte_fit,
        "token_fit": token_fit,
        "byte_fit": byte_fit,
        **envelope,
        "capacity": capacity,
    }


def resolved_model(alias: str) -> str:
    route = ROUTES[alias]
    if route.model:
        return route.model
    mapping = {
        "corporate-pro": ("extra_litellm", "smart_model"),
        "minimax": ("minimax", "cheap_model"),
        "cheap": ("deepseek", "cheap_model"),
        "openrouter-cheap": ("openrouter", "cheap_model"),
        "kimi-k3": ("openrouter", "smart_model"),
    }
    provider, field = mapping[alias]
    return str(_private_config().get(provider, {}).get(field) or alias)


def router_runner(plugin_root: Path) -> Path:
    override = os.environ.get("AI_ROUTER_RUNNER", "")
    return Path(override).expanduser() if override else plugin_root / "bin" / "router-run"


def run_delegate(arguments: dict[str, Any], plugin_root: Path, store: UsageStore | None = None) -> dict[str, Any]:
    route_alias = arguments.get("route")
    if route_alias not in ROUTES:
        raise ValueError(f"unknown route: {route_alias}")
    route = ROUTES[route_alias]
    if route.native:
        raise ValueError(f"{route_alias} is native to Claude Workflow and must not be delegated through MCP")
    profile = arguments.get("profile")
    if profile not in PROFILES:
        raise ValueError("profile must be review, verify, or build")
    role = arguments.get("role")
    if role not in ROLES:
        raise ValueError(f"role must be one of: {', '.join(sorted(ROLES))}")
    record_verdict_from_output = arguments.get("record_verdict_from_output", False)
    if not isinstance(record_verdict_from_output, bool):
        raise ValueError("record_verdict_from_output must be a boolean")
    if record_verdict_from_output and role not in {"verifier", "test-intent-verifier", "final-gate"}:
        raise ValueError("record_verdict_from_output is only valid for verifier roles")
    working_directory = arguments.get("working_directory")
    if not isinstance(working_directory, str) or not os.path.isabs(working_directory) or not os.path.isdir(working_directory):
        raise ValueError("working_directory must be an existing absolute path")
    prompt = arguments.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt must be non-empty")
    workflow_id = arguments.get("workflow_id")
    task_id = arguments.get("task_id")
    if not isinstance(workflow_id, str) or not ID_RE.fullmatch(workflow_id):
        raise ValueError("workflow_id is invalid")
    if not isinstance(task_id, str) or not ID_RE.fullmatch(task_id):
        raise ValueError("task_id is invalid")

    timeout_seconds = arguments.get("timeout_seconds", 3600)
    if not isinstance(timeout_seconds, int) or isinstance(timeout_seconds, bool) or not 30 <= timeout_seconds <= 14400:
        raise ValueError("timeout_seconds must be between 30 and 14400")

    preflight = request_preflight(route_alias, prompt)
    if not preflight["fits"]:
        result = {
            "status": "context_overflow",
            "overflow_classification": "PREFLIGHT_OVERFLOW",
            "workflow_id": workflow_id,
            "task_id": task_id,
            "role": role,
            "route": route_alias,
            "provider": route.provider,
            "model": resolved_model(route_alias),
            "profile": profile,
            "duration_ms": 0,
            "return_code": None,
            "output": "",
            "usage": {},
            "cost_usd": None,
            "event_count": 0,
            "error": (
                "request does not fit the resolved route capacity: "
                f"estimated_input_tokens={preflight['estimated_input_tokens']} "
                f"usable_input_tokens={preflight['capacity']['usable_input_tokens']} "
                f"request_bytes={preflight['request_bytes']} "
                f"max_request_bytes={preflight['capacity']['max_request_bytes']}"
            ),
            "preflight": preflight,
            "verdict_recorded": False,
        }
        usage_store = store or UsageStore()
        usage_store.append(
            {
                "event": "delegate",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "workflow_id": workflow_id,
                "task_id": task_id,
                "role": role,
                "route": route_alias,
                "provider": route.provider,
                "model": result["model"],
                "profile": profile,
                "status": "context_overflow",
                "overflow_classification": "PREFLIGHT_OVERFLOW",
                "duration_ms": 0,
                "usage": {},
                "cost_usd": None,
                "prompt_bytes": preflight["prompt_bytes"],
                "estimated_input_tokens": preflight["estimated_input_tokens"],
                "effective_input_limit": preflight["capacity"]["usable_input_tokens"],
                "capacity_source": preflight["capacity"]["source"],
                "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
            }
        )
        return result

    readiness = health([route_alias], plugin_root)
    readiness_result = readiness["routes"][0]
    if not readiness_result["available"]:
        result = {
            "status": "unavailable",
            "workflow_id": workflow_id,
            "task_id": task_id,
            "role": role,
            "route": route_alias,
            "provider": route.provider,
            "model": resolved_model(route_alias),
            "profile": profile,
            "duration_ms": 0,
            "return_code": None,
            "output": "",
            "usage": {},
            "cost_usd": None,
            "event_count": 0,
            "error": readiness_result["detail"],
            "readiness": readiness_result,
            "verdict_recorded": False,
        }
        usage_store = store or UsageStore()
        usage_store.append(
            {
                "event": "delegate",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "workflow_id": workflow_id,
                "task_id": task_id,
                "role": role,
                "route": route_alias,
                "provider": route.provider,
                "model": result["model"],
                "profile": profile,
                "status": "unavailable",
                "duration_ms": 0,
                "usage": {},
                "cost_usd": None,
                "prompt_bytes": preflight["prompt_bytes"],
                "estimated_input_tokens": preflight["estimated_input_tokens"],
                "effective_input_limit": preflight["capacity"]["usable_input_tokens"],
                "capacity_source": preflight["capacity"]["source"],
                "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
            }
        )
        return result

    command = [
        str(router_runner(plugin_root)),
        "--profile",
        profile,
        "--model",
        route_alias,
        "--dir",
        working_directory,
        "--json",
    ]
    if profile == "build":
        command.append("--worktree-confirmed")
    if route.premium:
        budget = arguments.get("budget_usd")
        if not isinstance(budget, (int, float)) or isinstance(budget, bool) or budget <= 0:
            raise ValueError("premium route requires positive budget_usd")
        command.extend(["--confirm-premium", "--budget-usd", str(budget)])

    started = time.monotonic()
    status = "failed"
    return_code: int | None = None
    stdout = ""
    stderr = ""
    try:
        completed = subprocess.run(
            command,
            input=prompt,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout_seconds,
            check=False,
            env=os.environ.copy(),
        )
        return_code = completed.returncode
        stdout = completed.stdout
        stderr = completed.stderr
        if return_code == 0:
            status = "completed"
        elif "UNAVAILABLE" in stderr:
            status = "unavailable"
        elif CONTEXT_OVERFLOW_RE.search(stderr):
            status = "context_overflow"
        else:
            status = "failed"
    except subprocess.TimeoutExpired as error:
        status = "timed_out"
        stdout = error.stdout or ""
        stderr = error.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", errors="replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", errors="replace")

    parsed = parse_agent_jsonl(stdout, route.engine)
    duration_ms = int((time.monotonic() - started) * 1000)
    result = {
        "status": status,
        "workflow_id": workflow_id,
        "task_id": task_id,
        "role": role,
        "route": route_alias,
        "provider": route.provider,
        "model": resolved_model(route_alias),
        "profile": profile,
        "duration_ms": duration_ms,
        "return_code": return_code,
        "output": parsed["output"],
        "usage": parsed["usage"],
        "cost_usd": parsed["cost_usd"],
        "event_count": parsed["event_count"],
        "error": stderr.strip()[-4000:] if status != "completed" else None,
        "overflow_classification": (
            "PROVIDER_OVERFLOW" if status == "context_overflow" else None
        ),
        "preflight": preflight,
        "readiness": readiness_result,
        "verdict_recorded": False,
    }
    usage_store = store or UsageStore()
    usage_store.append(
        {
            "event": "delegate",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "workflow_id": workflow_id,
            "task_id": task_id,
            "role": role,
            "route": route_alias,
            "provider": route.provider,
            "model": result["model"],
            "profile": profile,
            "status": status,
            "overflow_classification": (
                "PROVIDER_OVERFLOW" if status == "context_overflow" else None
            ),
            "duration_ms": duration_ms,
            "usage": parsed["usage"],
            "cost_usd": parsed["cost_usd"],
            "prompt_bytes": preflight["prompt_bytes"],
            "estimated_input_tokens": preflight["estimated_input_tokens"],
            "effective_input_limit": preflight["capacity"]["usable_input_tokens"],
            "capacity_source": preflight["capacity"]["source"],
            "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        }
    )
    if record_verdict_from_output:
        verdict_output = parse_model_json_object(result["output"])
        verdict = str((verdict_output or {}).get("verdict", "")).lower()
        if verdict in {"pass", "fail", "blocked"}:
            evidence = json.dumps(verdict_output, ensure_ascii=False, sort_keys=True)
            record_verdict(
                {
                    "workflow_id": workflow_id,
                    "task_id": task_id,
                    "verdict": verdict,
                    "route": route_alias,
                    "evidence": evidence,
                },
                usage_store,
            )
            result["verdict_recorded"] = True
    return result


def health(routes: list[str], plugin_root: Path, *, fresh: bool = False) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    check = plugin_root / "bin" / "router-check"
    for alias in routes:
        if alias not in ROUTES:
            results.append({"route": alias, "available": False, "detail": "unknown route"})
            continue
        route = ROUTES[alias]
        if route.native:
            available = shutil.which("claude") is not None
            results.append(
                {
                    "route": alias,
                    "available": available,
                    "cached": False,
                    "model": route.model,
                    "effort": route.effort,
                    "capacity": model_capacity(alias),
                    "entitlement_check": "on_generation",
                    "detail": "claude command" if available else "claude command missing",
                }
            )
            continue
        command = [str(check)]
        if fresh:
            command.append("--fresh")
        command.append(alias)
        completed = subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=30)
        detail = (completed.stdout or completed.stderr).strip()
        results.append(
            {
                "route": alias,
                "available": completed.returncode == 0,
                "cached": "cached=true" in detail,
                "model": resolved_model(alias),
                "effort": route.effort,
                "capacity": model_capacity(alias),
                "entitlement_check": "on_generation" if route.engine == "codex" else "not_applicable",
                "detail": detail,
            }
        )
    return {"routes": results, "all_available": all(item["available"] for item in results)}


def record_verdict(arguments: dict[str, Any], store: UsageStore | None = None) -> dict[str, Any]:
    workflow_id = arguments.get("workflow_id")
    task_id = arguments.get("task_id")
    verdict = arguments.get("verdict")
    if not isinstance(workflow_id, str) or not ID_RE.fullmatch(workflow_id):
        raise ValueError("workflow_id is invalid")
    if not isinstance(task_id, str) or not ID_RE.fullmatch(task_id):
        raise ValueError("task_id is invalid")
    if verdict not in {"pass", "fail", "blocked"}:
        raise ValueError("verdict must be pass, fail, or blocked")
    record = {
        "event": "verdict",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "workflow_id": workflow_id,
        "task_id": task_id,
        "verdict": verdict,
        "route": arguments.get("route"),
        "evidence_sha256": hashlib.sha256(str(arguments.get("evidence", "")).encode("utf-8")).hexdigest(),
    }
    (store or UsageStore()).append(record)
    return {"recorded": True, "workflow_id": workflow_id, "task_id": task_id, "verdict": verdict}
