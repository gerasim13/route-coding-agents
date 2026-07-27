from __future__ import annotations

import importlib.util
import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock


PLUGIN_ROOT = Path(__file__).resolve().parents[1]
CORE_PATH = PLUGIN_ROOT / "mcp-server" / "router_core.py"
SPEC = importlib.util.spec_from_file_location("router_core", CORE_PATH)
assert SPEC and SPEC.loader
router_core = importlib.util.module_from_spec(SPEC)
sys.modules["router_core"] = router_core
SPEC.loader.exec_module(router_core)
ADAPTIVE_PATH = PLUGIN_ROOT / "mcp-server" / "adaptive_core.py"
ADAPTIVE_SPEC = importlib.util.spec_from_file_location(
    "adaptive_core_for_router_tests",
    ADAPTIVE_PATH,
)
assert ADAPTIVE_SPEC and ADAPTIVE_SPEC.loader
adaptive_context = importlib.util.module_from_spec(ADAPTIVE_SPEC)
ADAPTIVE_SPEC.loader.exec_module(adaptive_context)


def valid_plan(working_directory: str) -> dict:
    return {
        "schema_version": 4,
        "workflow_id": "test-workflow",
        "objective": "Implement and verify a bounded change",
        "working_directory": working_directory,
        "planning": {
            "mode": "adaptive",
            "session_id": "0123456789abcdef0123456789abcdef",
            "discovery_performed": True,
            "planner_route": "codex-sol",
            "critic_route": "claude-opus",
            "critic_verdict": "PASS",
            "assumptions": [],
            "grill": {
                "level": "routine",
                "required": False,
                "signals": [],
                "routes": [],
                "roles": [],
                "rounds": 0,
                "open_blockers": [],
                "verdict": "SKIPPED",
            },
        },
        "approval": {
            "premium_routes": [],
            "max_api_budget_usd": None,
            "allow_openrouter_primary": False,
        },
        "tasks": [
            {
                "id": "implementation",
                "objective": "Change one bounded component",
                "expected_artifact": "A passing implementation",
                "dependencies": [],
                "non_goals": ["No publication"],
                "allowed_paths": ["src", "tests"],
                "permission": "build",
                "complexity": "routine",
                "acceptance_checks": ["python3 -m unittest"],
                "routes": ["minimax", "corporate-pro", "codex-sol"],
                "verifier_routes": ["codex-luna", "claude-sonnet", "claude-best"],
                "diagnosis_routes": ["corporate-pro", "codex-sol"],
                "test_intent_verifier_routes": ["codex-terra", "claude-opus"],
                "test_plan": {
                    "targeted": [{"command": "python3 -m unittest tests.test_unit"}],
                    "affected": [{"command": "python3 -m unittest", "rerun_command": "python3 -m unittest"}],
                },
            }
        ],
        "final_gate": {
            "routes": ["corporate-pro", "codex-sol", "claude-best"],
            "verifier_routes": ["codex-terra", "claude-opus", "codex-sol"],
            "diagnosis_routes": ["corporate-pro", "codex-sol"],
            "acceptance_checks": ["python3 -m unittest"],
            "test_plan": {
                "regression": [{"command": "python3 -m unittest", "rerun_command": "python3 -m unittest"}],
            },
        },
    }


def campaignize_plan(plan: dict, *, complete: bool) -> dict:
    envelope = {
        "boundaries": ["bounded component"],
        "state_owners": ["existing component owner"],
        "dependency_directions": ["caller depends on component"],
        "lifecycles": ["existing lifecycle remains authoritative"],
        "data_flows": ["input to verified output"],
        "invariants": ["the bounded behavior remains testable"],
        "falsification_oracles": ["the mandatory checks falsify regressions"],
        "non_goals": ["no unrelated architecture changes"],
        "milestones": [] if complete else ["recalibrate before later work"],
    }
    contract = {
        "schema_version": 1,
        "status": "LOCKED",
        "version": 1,
        "original_objective": plan["objective"],
        "risk_level": "routine",
        "architecture_envelope": envelope,
        "assumptions": [],
        "planner_route": "codex-sol",
        "repository_context_digest": "0" * 64,
        "grill": {
            "verdict": "SKIPPED",
            "routes": [],
            "roles": [],
            "rounds": 0,
            "evidence": [],
        },
    }
    plan["planning"].update(
        {
            "campaign_mode": "architecture",
            "workflow_protocol_version": router_core.WORKFLOW_PROTOCOL_VERSION,
            "architecture_contract": contract,
            "architecture_envelope": envelope,
            "campaign_complete_after_wave": complete,
            "wave_index": 1,
            "original_objective": plan["objective"],
            "future_milestones": [] if complete else ["recalibrate before later work"],
        }
    )
    return plan


class PlanValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.directory = self.temp.name

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_accepts_valid_plan(self) -> None:
        plan = valid_plan(self.directory)
        self.assertIs(router_core.validate_plan(plan), plan)

    def test_rejects_planning_pair_weaker_than_task_or_same_provider(self) -> None:
        plan = valid_plan(self.directory)
        plan["tasks"][0]["complexity"] = "strong"
        plan["tasks"][0]["routes"] = ["corporate-pro", "codex-sol"]
        plan["tasks"][0]["verifier_routes"] = ["codex-terra", "claude-opus"]
        plan["tasks"][0]["test_intent_verifier_routes"] = ["codex-terra", "claude-opus"]
        plan["planning"]["planner_route"] = "codex-luna"
        with self.assertRaisesRegex(router_core.PlanValidationError, "weaker"):
            router_core.validate_plan(plan)

        plan = valid_plan(self.directory)
        plan["planning"]["critic_route"] = "codex-high"
        with self.assertRaisesRegex(router_core.PlanValidationError, "independent"):
            router_core.validate_plan(plan)

    def test_rejects_unapproved_or_unpassed_plan_critique(self) -> None:
        plan = valid_plan(self.directory)
        plan["planning"]["critic_verdict"] = "FAIL"
        with self.assertRaisesRegex(router_core.PlanValidationError, "critic_verdict"):
            router_core.validate_plan(plan)

    def test_strong_plan_requires_completed_adversarial_grill(self) -> None:
        plan = valid_plan(self.directory)
        task = plan["tasks"][0]
        task["complexity"] = "strong"
        task["routes"] = ["corporate-pro", "codex-sol"]
        task["verifier_routes"] = ["codex-terra", "claude-opus"]
        task["test_intent_verifier_routes"] = ["codex-terra", "claude-opus"]
        with self.assertRaisesRegex(router_core.PlanValidationError, "grill"):
            router_core.validate_plan(plan)

        plan["planning"]["grill"] = {
            "level": "strong",
            "required": True,
            "signals": ["multi-file semantic change"],
            "routes": ["codex-terra"],
            "roles": ["assumption-breaker"],
            "rounds": 1,
            "open_blockers": [],
            "verdict": "PASS",
        }
        with self.assertRaisesRegex(router_core.PlanValidationError, "independent from the planner"):
            router_core.validate_plan(plan)

        plan["planning"]["grill"]["routes"] = ["claude-sonnet"]
        self.assertIs(router_core.validate_plan(plan), plan)

    def test_frontier_grill_requires_two_independent_frontier_providers(self) -> None:
        plan = valid_plan(self.directory)
        task = plan["tasks"][0]
        task["complexity"] = "frontier"
        task["routes"] = ["codex-sol"]
        task["verifier_routes"] = ["claude-opus"]
        task["test_intent_verifier_routes"] = ["claude-opus"]
        plan["planning"]["grill"] = {
            "level": "frontier",
            "required": True,
            "signals": ["public contract and concurrency"],
            "routes": ["codex-sol", "codex-high"],
            "roles": ["architecture-breaker", "failure-mode-breaker"],
            "rounds": 1,
            "open_blockers": [],
            "verdict": "PASS",
        }
        with self.assertRaisesRegex(router_core.PlanValidationError, "independent providers"):
            router_core.validate_plan(plan)

        plan["planning"]["grill"]["routes"] = ["codex-sol", "claude-opus"]
        self.assertIs(router_core.validate_plan(plan), plan)

    def test_grill_cannot_pass_with_open_blockers(self) -> None:
        plan = valid_plan(self.directory)
        plan["planning"]["grill"] = {
            "level": "strong",
            "required": True,
            "signals": ["architecture risk"],
            "routes": ["claude-sonnet"],
            "roles": ["architecture-breaker"],
            "rounds": 1,
            "open_blockers": ["persistence rollback is undefined"],
            "verdict": "PASS",
        }
        with self.assertRaisesRegex(router_core.PlanValidationError, "open_blockers"):
            router_core.validate_plan(plan)

    def test_rejects_missing_test_pyramid_or_weak_diagnostician(self) -> None:
        plan = valid_plan(self.directory)
        plan["tasks"][0]["test_plan"]["affected"] = []
        plan["tasks"][0]["diagnosis_routes"] = ["minimax", "codex-sol"]
        with self.assertRaises(router_core.PlanValidationError) as raised:
            router_core.validate_plan(plan)
        self.assertIn("affected", str(raised.exception))
        self.assertIn("capability 2", str(raised.exception))

    def test_rejects_ignore_preexisting_failure_semantics(self) -> None:
        plan = valid_plan(self.directory)
        plan["final_gate"]["acceptance_checks"] = ["Ignore pre-existing test failures"]
        with self.assertRaisesRegex(router_core.PlanValidationError, "zero-tolerance"):
            router_core.validate_plan(plan)

    def test_rejects_dependency_cycle(self) -> None:
        plan = valid_plan(self.directory)
        second = dict(plan["tasks"][0])
        second.update({"id": "second", "dependencies": ["implementation"]})
        plan["tasks"][0]["dependencies"] = ["second"]
        plan["tasks"].append(second)
        with self.assertRaisesRegex(router_core.PlanValidationError, "cycle"):
            router_core.validate_plan(plan)

    def test_rejects_worker_without_independent_verifier(self) -> None:
        plan = valid_plan(self.directory)
        plan["tasks"][0]["verifier_routes"] = ["minimax", "codex-terra", "claude-opus"]
        with self.assertRaisesRegex(router_core.PlanValidationError, "independent"):
            router_core.validate_plan(plan)

    def test_rejects_weaker_verifier_after_escalation(self) -> None:
        plan = valid_plan(self.directory)
        plan["tasks"][0]["verifier_routes"] = ["codex-luna"]
        with self.assertRaisesRegex(router_core.PlanValidationError, "weaker"):
            router_core.validate_plan(plan)

    def test_rejects_unapproved_premium_route(self) -> None:
        plan = valid_plan(self.directory)
        plan["tasks"][0]["routes"].append("kimi-k3")
        with self.assertRaisesRegex(router_core.PlanValidationError, "premium"):
            router_core.validate_plan(plan)

    def test_accepts_approved_premium_route(self) -> None:
        plan = valid_plan(self.directory)
        plan["tasks"][0]["routes"].append("kimi-k3")
        plan["tasks"][0]["verifier_routes"].append("claude-opus")
        plan["approval"]["premium_routes"] = ["kimi-k3"]
        plan["approval"]["max_api_budget_usd"] = 1.0
        router_core.validate_plan(plan)

    def test_premium_grill_route_requires_explicit_budget_approval(self) -> None:
        plan = valid_plan(self.directory)
        task = plan["tasks"][0]
        task["complexity"] = "frontier"
        task["routes"] = ["codex-sol"]
        task["verifier_routes"] = ["claude-opus"]
        task["test_intent_verifier_routes"] = ["claude-opus"]
        plan["planning"]["grill"] = {
            "level": "frontier",
            "required": True,
            "signals": ["cross-system public contract"],
            "routes": ["codex-sol", "kimi-k3"],
            "roles": ["contract-breaker", "failure-mode-breaker"],
            "rounds": 1,
            "open_blockers": [],
            "verdict": "PASS",
        }
        with self.assertRaisesRegex(router_core.PlanValidationError, "premium"):
            router_core.validate_plan(plan)

        plan["approval"]["premium_routes"] = ["kimi-k3"]
        plan["approval"]["max_api_budget_usd"] = 1.0
        self.assertIs(router_core.validate_plan(plan), plan)

    def test_rejects_openrouter_as_silent_primary(self) -> None:
        plan = valid_plan(self.directory)
        plan["tasks"][0]["routes"] = ["openrouter-cheap", "corporate-pro", "codex-sol"]
        with self.assertRaisesRegex(router_core.PlanValidationError, "OpenRouter"):
            router_core.validate_plan(plan)

    def test_rejects_secret_path(self) -> None:
        plan = valid_plan(self.directory)
        plan["tasks"][0]["allowed_paths"] = [".env.production"]
        with self.assertRaisesRegex(router_core.PlanValidationError, "protected"):
            router_core.validate_plan(plan)

    def test_rejects_global_clean_worktree_final_gate(self) -> None:
        plan = valid_plan(self.directory)
        plan["final_gate"]["acceptance_checks"] = ["git status must show a clean worktree"]
        with self.assertRaisesRegex(router_core.PlanValidationError, "globally clean worktree"):
            router_core.validate_plan(plan)

    def test_rejects_starting_routine_task_on_frontier(self) -> None:
        plan = valid_plan(self.directory)
        plan["tasks"][0]["routes"] = ["codex-sol"]
        plan["tasks"][0]["verifier_routes"] = ["claude-opus"]
        with self.assertRaisesRegex(router_core.PlanValidationError, "for routine complexity"):
            router_core.validate_plan(plan)

    def test_rejects_ladder_without_frontier_fallback(self) -> None:
        plan = valid_plan(self.directory)
        plan["tasks"][0]["routes"] = ["minimax", "corporate-pro"]
        plan["tasks"][0]["verifier_routes"] = ["codex-luna", "claude-sonnet"]
        with self.assertRaisesRegex(router_core.PlanValidationError, "frontier-capability fallback"):
            router_core.validate_plan(plan)

    def test_rejects_final_gate_without_frontier_fallback(self) -> None:
        plan = valid_plan(self.directory)
        plan["final_gate"]["routes"] = ["corporate-pro"]
        plan["final_gate"]["verifier_routes"] = ["codex-terra"]
        with self.assertRaisesRegex(router_core.PlanValidationError, "final_gate.routes must end"):
            router_core.validate_plan(plan)

    def test_route_catalog_has_explicit_codex_model_and_effort_tiers(self) -> None:
        self.assertEqual(router_core.resolved_model("codex-luna"), "gpt-5.6-luna")
        self.assertEqual(router_core.ROUTES["codex-luna"].effort, "low")
        self.assertEqual(router_core.resolved_model("codex-terra"), "gpt-5.6-terra")
        self.assertEqual(router_core.ROUTES["codex-terra"].effort, "medium")
        self.assertEqual(router_core.resolved_model("codex-sol"), "gpt-5.6-sol")
        self.assertEqual(router_core.ROUTES["codex-sol"].effort, "high")
        self.assertEqual(router_core.resolved_model("codex"), "gpt-5.6-terra")
        self.assertEqual(router_core.resolved_model("codex-high"), "gpt-5.6-sol")
        self.assertEqual(router_core.ROUTES["claude-sonnet"].effort, "medium")
        self.assertEqual(router_core.ROUTES["claude-opus"].effort, "high")
        self.assertEqual(router_core.resolved_model("claude-best"), "best")
        self.assertEqual(router_core.ROUTES["claude-best"].effort, "high")
        self.assertIsNone(router_core.ROUTES["claude-haiku"].effort)
        self.assertEqual(
            router_core.resolved_model("corporate-qwen"),
            "cloudru/Qwen3-Coder-Next",
        )
        self.assertEqual(
            router_core.resolved_model("corporate-minimax"),
            "cloudru/MiniMax-M3",
        )
        self.assertEqual(router_core.resolved_model("minimax-m3"), "MiniMax-M3")
        self.assertEqual(
            router_core.resolved_model("openrouter-cheap"),
            "deepseek/deepseek-v4-flash",
        )
        self.assertEqual(
            router_core.resolved_model("openrouter-deepseek"),
            "deepseek/deepseek-v4-pro",
        )

    def test_plan_summary_exposes_model_and_effort_ladders(self) -> None:
        summary = router_core.plan_summary(valid_plan(self.directory), "plan-id")
        first_worker = summary["tasks"][0]["worker_ladder"][0]
        self.assertEqual(first_worker["alias"], "minimax")
        self.assertGreater(
            first_worker["capacity"]["usable_input_tokens"],
            0,
        )
        first_verifier = summary["tasks"][0]["verifier_ladder"][0]
        self.assertEqual(first_verifier["model"], "gpt-5.6-luna")
        self.assertEqual(first_verifier["effort"], "low")
        self.assertEqual(summary["planning"]["grill"]["verdict"], "SKIPPED")
        self.assertEqual(summary["minimum_planning_model_agents"], 2)
        self.assertEqual(summary["deterministic_command_count"], 3)
        self.assertEqual(summary["deterministic_check_suite_nodes"], 3)
        self.assertEqual(summary["dependency_wave_count"], 1)
        self.assertEqual(summary["minimum_execution_visible_agents"], 7)

        plan = valid_plan(self.directory)
        plan["tasks"][0]["test_plan"]["affected"] = json.loads(
            json.dumps(plan["tasks"][0]["test_plan"]["targeted"])
        )
        reused_summary = router_core.plan_summary(plan, "reused-plan-id")
        self.assertEqual(reused_summary["deterministic_command_count"], 3)
        self.assertEqual(reused_summary["deterministic_check_suite_nodes"], 2)

    def test_delegate_roles_include_plan_griller(self) -> None:
        self.assertIn("plan-griller", router_core.ROLES)


class DocumentationTests(unittest.TestCase):
    def test_activation_command_is_identical_in_readme_and_skills(self) -> None:
        exact_command = "/ai-router:start-workflow <rough software goal>"
        start_skill = (PLUGIN_ROOT / "claude-skills" / "start-workflow" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f'argument-hint: "<rough software goal>"', start_skill)
        repository_root = PLUGIN_ROOT.parents[1]
        for path in (
            repository_root / "README.md",
            repository_root / "SKILL.md",
        ):
            if path.is_file():
                self.assertIn(
                    exact_command,
                    path.read_text(encoding="utf-8"),
                )

    def test_configure_and_doctor_cover_check_suite_and_runtime_restrictions(self) -> None:
        configure = (PLUGIN_ROOT / "bin" / "router-configure").read_text(
            encoding="utf-8"
        )
        doctor = (PLUGIN_ROOT / "bin" / "router-doctor").read_text(
            encoding="utf-8"
        )
        check = (PLUGIN_ROOT / "bin" / "router-check").read_text(
            encoding="utf-8"
        )
        tool = "mcp__plugin_ai-router_ai-router__run_check_suite"
        self.assertIn(tool, configure)
        self.assertIn(tool, doctor)
        self.assertIn("Claude Workflow resume-deterministic templates", doctor)
        self.assertIn(
            '.matcher == "Workflow|mcp__plugin_ai-router_ai-router__delegate"',
            doctor,
        )
        self.assertIn("AI Router local model-capacity catalog", doctor)
        self.assertIn('if [[ "$provider" == extra_litellm ]]', check)
        self.assertIn('export NO_PROXY="$bypass"', check)

    def test_controller_hook_cannot_lock_ordinary_claude_tools(self) -> None:
        hooks = json.loads(
            (PLUGIN_ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8")
        )
        matcher = hooks["hooks"]["PreToolUse"][0]["matcher"]
        self.assertEqual(
            matcher,
            "Workflow|mcp__plugin_ai-router_ai-router__delegate",
        )
        for ordinary_tool in (
            "Agent",
            "Bash",
            "Edit",
            "NotebookEdit",
            "Task",
            "WorktreeCreate",
            "Write",
            "mcp__codex__",
        ):
            self.assertNotIn(ordinary_tool, matcher)


class CompilePlanningWorkflowTests(unittest.TestCase):
    def test_compiles_one_parallel_visible_planning_graph(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            worktree.mkdir()
            request = {
                "session_id": "a" * 32,
                "objective": "Implement a bounded feature",
                "working_directory": str(worktree),
                "inspection": {
                    "worktree": str(worktree.resolve()),
                    "tracked_file_count": 10,
                    "candidate_checks": [],
                },
                "discovery_tasks": [
                    {
                        "id": "architecture",
                        "objective": "Map relevant ownership and contracts",
                    },
                    {
                        "id": "tests",
                        "objective": "Map test oracles and mandatory regression",
                    },
                ],
                "context": {},
            }
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                compiled = router_core.compile_planning_workflow(
                    request,
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )
            script = Path(compiled["script_path"])
            self.assertTrue(script.is_file())
            self.assertEqual(stat.S_IMODE(script.stat().st_mode), 0o600)
            self.assertEqual(compiled["discovery_agents"], 2)
            self.assertEqual(compiled["initial_planning_tier"], "strong")
            self.assertEqual(
                compiled["protocol_version"],
                router_core.WORKFLOW_PROTOCOL_VERSION,
            )
            self.assertEqual(
                compiled["planning_routes"]["planners"]["strong"],
                "corporate-minimax",
            )
            self.assertEqual(
                compiled["planning_routes"]["tactical_planners"]["strong"],
                "openrouter-deepseek",
            )
            self.assertEqual(
                compiled["script_sha256"],
                hashlib.sha256(script.read_bytes()).hexdigest(),
            )
            source = script.read_text(encoding="utf-8")
            self.assertIn("'ai-router:planning-readonly'", source)
            self.assertIn("agentType: 'ai-router:external-worker'", source)
            self.assertIn("const ARCHITECTURE_SCHEMA", source)
            self.assertIn("const TACTICAL_SCHEMA", source)
            self.assertNotIn("const ROUTE_PLAN_SCHEMA", source)
            self.assertIn("function buildRoutePlan", source)
            self.assertIn("const ROUTING_LADDERS", source)
            self.assertIn("'openrouter-cheap'", source)
            self.assertIn("'corporate-minimax'", source)
            self.assertIn("'claude-best'", source)
            self.assertIn("regression: checkSpecs(draft.regression_commands)", source)
            self.assertNotIn("while (true)", source)
            self.assertNotIn("Date.now(", source)
            self.assertNotIn("new Date(", source)
            self.assertNotIn("Math.random(", source)
            self.assertNotIn("setTimeout(", source)
            self.assertIn(
                "const NATIVE_MAX_TURNS = SPEC.planning_limits?.native_max_turns ?? 8",
                source,
            )
            self.assertIn('"native_max_turns":8', source)
            self.assertIn('"model_call_budget":12', source)
            self.assertIn('"provider_failovers_per_node":1', source)
            self.assertIn("reserve the remaining turns for the structured result", source)
            self.assertIn("external_node_timeout_seconds", source)
            checked = subprocess.run(
                ["node", "--check", str(script)],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            self.assertEqual(checked.returncode, 0, checked.stderr)
            completed = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    str(script),
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "PLAN_READY")
            self.assertGreaterEqual(result["max_active"], 2)
            self.assertEqual(result["architecture_calls"], 1)
            self.assertEqual(result["tactical_calls"], 1)
            self.assertTrue(
                any(
                    label.startswith("discover:architecture:corporate-flash:")
                    for label in result["labels"]
                )
            )
            self.assertTrue(
                any(
                    label.startswith("discover:tests:minimax-fast:")
                    for label in result["labels"]
                )
            )
            self.assertEqual(
                len([label for label in result["labels"] if label.startswith("macro-grill:")]),
                1,
            )
            self.assertTrue(
                any(label.startswith("tactical-critic:") for label in result["labels"])
            )
            macro_prompt = next(
                item["prompt"]
                for item in result["prompts"]
                if item["label"].startswith("macro-grill:")
            )
            self.assertNotIn("targeted_commands", macro_prompt)
            self.assertNotIn("allowed_paths", macro_prompt)
            route_plan = result["result"]["route_plan"]
            router_core.validate_plan(route_plan)
            self.assertLessEqual(len(route_plan["tasks"]), 2)
            malformed_contract = json.loads(json.dumps(route_plan))
            del malformed_contract["planning"]["architecture_contract"][
                "architecture_envelope"
            ]["invariants"]
            with self.assertRaisesRegex(
                router_core.PlanValidationError,
                "architecture_envelope.invariants",
            ):
                router_core.validate_plan(malformed_contract)
            oversized_wave = json.loads(json.dumps(route_plan))
            oversized_wave["tasks"].extend(
                [
                    {
                        **oversized_wave["tasks"][0],
                        "id": f"extra-{index}",
                        "dependencies": [],
                    }
                    for index in range(2)
                ]
            )
            with self.assertRaisesRegex(
                router_core.PlanValidationError,
                "at most two tasks",
            ):
                router_core.validate_plan(oversized_wave)
            self.assertIn("corporate-minimax", route_plan["tasks"][0]["routes"])
            self.assertIn("minimax-m3", route_plan["tasks"][0]["routes"])
            self.assertIn("openrouter-deepseek", route_plan["tasks"][0]["verifier_routes"])
            self.assertEqual(
                route_plan["tasks"][0]["test_plan"]["targeted"][0]["timeout_seconds"],
                600,
            )
            self.assertNotIn("routes", result["result"]["architecture_envelope"])

    def test_strong_planning_automatically_routes_discovery_to_low_cost_agents(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            worktree.mkdir()
            request = {
                "session_id": "8" * 32,
                "objective": "Implement a bounded multi-file feature",
                "working_directory": str(worktree),
                "inspection": {
                    "worktree": str(worktree.resolve()),
                    "tracked_file_count": 100,
                    "changed_file_count": 2,
                    "candidate_checks": [],
                },
                "discovery_tasks": [],
                "context": {},
            }
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                normalized = router_core.validate_planning_request(request)
                for task in normalized["discovery_tasks"]:
                    self.assertEqual(len(task["routes"]), 2)
                    primary, escalation = task["routes"]
                    self.assertEqual(router_core.ROUTES[primary].capability, 1)
                    self.assertGreaterEqual(
                        router_core.ROUTES[escalation].capability,
                        2,
                    )
                    self.assertNotEqual(
                        router_core.ROUTES[primary].provider,
                        router_core.ROUTES[escalation].provider,
                    )
                compiled = router_core.compile_planning_workflow(
                    request,
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )
            completed = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    compiled["script_path"],
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            discovery_labels = [
                label
                for label in result["labels"]
                if label.startswith("discover:")
            ]
            self.assertEqual(len(discovery_labels), 2)
            self.assertTrue(
                all(
                    any(
                        route in label
                        for route in (
                            "corporate-flash",
                            "minimax-fast",
                            "openrouter-cheap",
                            "cheap",
                            "codex-luna",
                        )
                    )
                    for label in discovery_labels
                )
            )
            self.assertFalse(
                any(
                    "claude-best" in label or "codex-sol" in label
                    for label in discovery_labels
                )
            )

    def test_planning_prompts_scope_rules_and_insert_each_rule_once(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            worktree.mkdir()
            request = {
                "session_id": "7" * 32,
                "objective": "Implement a bounded multi-file feature",
                "working_directory": str(worktree),
                "inspection": {
                    "worktree": str(worktree.resolve()),
                    "tracked_file_count": 100,
                    "changed_file_count": 2,
                    "candidate_checks": [],
                    "repository_context": {
                        "schema_version": 1,
                        "manifest_digest": "context-digest",
                        "sources": [
                            {
                                "path": "AGENTS.md",
                                "scope": ".",
                                "precedence": 0,
                                "sha256": "root-digest",
                                "content": "ROOT_RULE_EXACT",
                            },
                            {
                                "path": "crate/AGENTS.md",
                                "scope": "crate",
                                "precedence": 1,
                                "sha256": "crate-digest",
                                "content": "CRATE_RULE_EXACT",
                            },
                        ],
                        "rules_absent": False,
                    },
                },
                "discovery_tasks": [
                    {
                        "id": "crate-scope",
                        "role": "dependency-mapper",
                        "objective": "Inspect the crate boundary",
                        "allowed_paths": ["crate/src"],
                    }
                ],
                "context": {},
            }
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                compiled = router_core.compile_planning_workflow(
                    request,
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )
            completed = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    compiled["script_path"],
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            discovery_prompt = next(
                item["prompt"]
                for item in result["prompts"]
                if item["label"].startswith("discover:crate-scope:")
            )
            architecture_prompt = next(
                item["prompt"]
                for item in result["prompts"]
                if item["label"].startswith("architecture:")
            )
            self.assertEqual(discovery_prompt.count("ROOT_RULE_EXACT"), 1)
            self.assertEqual(discovery_prompt.count("CRATE_RULE_EXACT"), 1)
            self.assertEqual(architecture_prompt.count("ROOT_RULE_EXACT"), 1)
            self.assertNotIn("CRATE_RULE_EXACT", architecture_prompt)

    def test_planning_model_call_budget_stops_retry_expansion(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            worktree.mkdir()
            request = {
                "session_id": "6" * 32,
                "objective": "Implement a bounded multi-file feature",
                "working_directory": str(worktree),
                "inspection": {
                    "worktree": str(worktree.resolve()),
                    "tracked_file_count": 100,
                    "changed_file_count": 2,
                    "candidate_checks": [],
                },
                "discovery_tasks": [],
                "context": {},
                "planning_model_call_budget": 4,
            }
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                compiled = router_core.compile_planning_workflow(
                    request,
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )
            completed = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    compiled["script_path"],
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "BLOCKED")
            self.assertIn(
                "BUDGET_EXHAUSTED",
                result["result"]["blocker"],
            )
            self.assertEqual(len(result["labels"]), 4)

    def test_planning_agent_exception_becomes_visible_failover_not_graph_crash(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            worktree.mkdir()
            request = {
                "session_id": "3" * 32,
                "objective": "Implement a bounded multi-file feature",
                "working_directory": str(worktree),
                "inspection": {
                    "worktree": str(worktree.resolve()),
                    "tracked_file_count": 100,
                    "changed_file_count": 2,
                    "candidate_checks": [],
                },
                "discovery_tasks": [],
                "context": {},
            }
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                compiled = router_core.compile_planning_workflow(
                    request,
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )
            completed = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    compiled["script_path"],
                    "provider-agent-throws",
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "PLAN_READY")
            root_discovery = [
                label
                for label in result["labels"]
                if label.startswith("discover:root-contracts:")
            ]
            self.assertEqual(len(root_discovery), 2)
            self.assertIn(":corporate-flash:f1", root_discovery[0])
            self.assertIn(":minimax-m3:f2", root_discovery[1])

    def test_planning_skips_a_healthy_route_when_scoped_prompt_cannot_fit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            worktree.mkdir()
            config = root / "providers.json"
            config.write_text(
                json.dumps(
                    {
                        "model_capacities": {
                            "corporate-minimax": {
                                "context_window_tokens": 10_000,
                                "max_input_tokens": 5_000,
                                "max_output_tokens": 1_000,
                                "max_request_bytes": 2_500,
                                "safety_margin": 0.5,
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            request = {
                "session_id": "5" * 32,
                "objective": "Implement a bounded multi-file feature",
                "working_directory": str(worktree),
                "inspection": {
                    "worktree": str(worktree.resolve()),
                    "tracked_file_count": 100,
                    "changed_file_count": 2,
                    "candidate_checks": [],
                },
                "discovery_tasks": [],
                "context": {},
            }
            with mock.patch.dict(
                os.environ,
                {
                    "AI_ROUTER_STATE_DIR": str(state),
                    "AI_ROUTER_PRIVATE_CONFIG": str(config),
                },
            ):
                compiled = router_core.compile_planning_workflow(
                    request,
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )
            completed = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    compiled["script_path"],
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            architecture_labels = [
                label
                for label in result["labels"]
                if label.startswith("architecture:")
            ]
            self.assertEqual(len(architecture_labels), 1)
            self.assertIn(":minimax-m3:", architecture_labels[0])
            self.assertNotIn(":corporate-minimax:", architecture_labels[0])

    def test_large_rule_manifest_compiles_into_bounded_scoped_discovery(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            worktree.mkdir()
            for index in range(27):
                scope = worktree / f"crate-{index:02d}"
                scope.mkdir()
                (scope / "AGENTS.md").write_text(
                    f"SCOPED_RULE_{index:02d}\n" + ("x" * 10_000),
                    encoding="utf-8",
                )
            inspection = adaptive_context.inspect_workspace(
                str(worktree),
                state,
            )
            self.assertNotIn("repository_context", inspection)
            self.assertLess(
                len(json.dumps(inspection, ensure_ascii=False).encode("utf-8")),
                64_000,
            )
            hydrated = adaptive_context.hydrate_inspection_repository_context(
                inspection,
                state,
            )
            request = {
                "session_id": "4" * 32,
                "objective": "Analyze the repository architecture and migration protocol",
                "working_directory": str(worktree),
                "inspection": hydrated,
                "discovery_tasks": [],
                "context": {},
            }
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                compiled = router_core.compile_planning_workflow(
                    request,
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )
            completed = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    compiled["script_path"],
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "PLAN_READY")
            discovery_prompts = [
                item["prompt"]
                for item in result["prompts"]
                if item["label"].startswith("discover:")
            ]
            self.assertEqual(len(discovery_prompts), 5)
            self.assertLess(
                max(len(prompt.encode("utf-8")) for prompt in discovery_prompts),
                150_000,
            )
            for index in range(27):
                marker = f"SCOPED_RULE_{index:02d}"
                self.assertEqual(
                    sum(prompt.count(marker) for prompt in discovery_prompts),
                    1,
                )

    def test_locked_architecture_is_reused_without_another_macro_draft_or_grill(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            worktree.mkdir()
            base_request = {
                "session_id": "1" * 32,
                "objective": "Implement a bounded feature across two waves",
                "working_directory": str(worktree),
                "inspection": {
                    "worktree": str(worktree.resolve()),
                    "tracked_file_count": 10,
                    "candidate_checks": [],
                },
                "discovery_tasks": [],
                "context": {},
            }
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                initial = router_core.compile_planning_workflow(
                    base_request,
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )
            initial_run = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    initial["script_path"],
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(initial_run.returncode, 0, initial_run.stderr)
            initial_result = json.loads(initial_run.stdout)
            contract = initial_result["result"]["route_plan"]["planning"][
                "architecture_contract"
            ]
            self.assertEqual(initial_result["architecture_calls"], 1)
            self.assertEqual(contract["status"], "LOCKED")

            wave_request = {
                **base_request,
                "planning_mode": "wave",
                "wave_index": 1,
                "architecture_contract": contract,
            }
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                wave = router_core.compile_planning_workflow(
                    wave_request,
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )
            wave_run = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    wave["script_path"],
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(wave_run.returncode, 0, wave_run.stderr)
            wave_result = json.loads(wave_run.stdout)
            self.assertEqual(wave["planning_mode"], "wave")
            self.assertEqual(wave_result["architecture_calls"], 0)
            self.assertEqual(wave_result["macro_grill_calls"], 0)
            self.assertNotIn("Architecture", wave_result["phases"])
            self.assertNotIn("Architecture grill", wave_result["phases"])
            self.assertEqual(
                wave_result["result"]["route_plan"]["planning"][
                    "architecture_contract"
                ],
                contract,
            )
            self.assertFalse(
                wave_result["result"]["route_plan"]["planning"][
                    "campaign_complete_after_wave"
                ]
            )

    def test_amendment_changes_only_named_architecture_fields(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            worktree.mkdir()
            base_request = {
                "session_id": "2" * 32,
                "objective": "Implement a bounded feature across two waves",
                "working_directory": str(worktree),
                "inspection": {
                    "worktree": str(worktree.resolve()),
                    "tracked_file_count": 10,
                    "candidate_checks": [],
                },
                "discovery_tasks": [],
                "context": {},
            }
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                initial = router_core.compile_planning_workflow(
                    base_request,
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )
            initial_run = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    initial["script_path"],
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(initial_run.returncode, 0, initial_run.stderr)
            initial_result = json.loads(initial_run.stdout)
            original = initial_result["result"]["route_plan"]["planning"][
                "architecture_contract"
            ]
            amendment_contract = json.loads(json.dumps(original))
            amendment_contract["status"] = "AMENDMENT_REQUIRED"
            amendment_contract["contradiction"] = {
                "invariant": "mock invariant",
                "evidence": ["runtime evidence falsified the invariant"],
            }
            request = {
                **base_request,
                "planning_mode": "amendment",
                "wave_index": 1,
                "architecture_contract": amendment_contract,
                "calibration_evidence": amendment_contract["contradiction"],
            }
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                compiled = router_core.compile_planning_workflow(
                    request,
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )
            completed = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    compiled["script_path"],
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            amended = result["result"]["route_plan"]["planning"][
                "architecture_contract"
            ]
            self.assertEqual(compiled["planning_mode"], "amendment")
            self.assertEqual(result["architecture_calls"], 1)
            self.assertGreaterEqual(result["macro_grill_calls"], 1)
            self.assertEqual(amended["version"], original["version"] + 1)
            self.assertEqual(
                amended["architecture_envelope"]["boundaries"],
                original["architecture_envelope"]["boundaries"],
            )
            self.assertEqual(
                amended["architecture_envelope"]["invariants"],
                ["amended mock invariant"],
            )

    def test_frontier_planning_uses_fable_codex_and_openrouter_roles(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            worktree.mkdir()
            request = {
                "session_id": "f" * 32,
                "objective": "Redesign a public concurrent persistence architecture and migration protocol",
                "working_directory": str(worktree),
                "inspection": {
                    "worktree": str(worktree.resolve()),
                    "tracked_file_count": 2000,
                    "changed_file_count": 20,
                    "candidate_checks": [],
                },
                "discovery_tasks": [],
                "context": {},
            }
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                compiled = router_core.compile_planning_workflow(
                    request,
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )
            self.assertEqual(compiled["initial_planning_tier"], "frontier")
            completed = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    compiled["script_path"],
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "PLAN_READY")
            self.assertTrue(
                any(
                    label.startswith("architecture:r1:claude-best:")
                    for label in result["labels"]
                )
            )
            grill_labels = [
                label for label in result["labels"] if label.startswith("macro-grill:")
            ]
            self.assertEqual(len(grill_labels), 2)
            self.assertTrue(any(":codex-sol:" in label for label in grill_labels))
            self.assertTrue(
                any(":openrouter-deepseek-frontier:" in label for label in grill_labels)
            )

    def test_critic_plan_correction_returns_to_planner_not_user(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            worktree.mkdir()
            request = {
                "session_id": "b" * 32,
                "objective": "Implement a bounded feature",
                "working_directory": str(worktree),
                "inspection": {
                    "worktree": str(worktree.resolve()),
                    "tracked_file_count": 10,
                    "candidate_checks": [],
                },
                "discovery_tasks": [],
                "context": {},
            }
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                compiled = router_core.compile_planning_workflow(
                    request,
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )
            completed = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    compiled["script_path"],
                    "critic-correction",
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "PLAN_READY")
            self.assertEqual(result["critic_calls"], 2)
            self.assertEqual(result["tactical_calls"], 2)
            self.assertEqual(result["architecture_calls"], 1)

    def test_first_pass_consolidates_once_and_final_pass_assumes_technical_choice(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            worktree.mkdir()
            base_request = {
                "session_id": "9" * 32,
                "objective": "Implement a bounded feature",
                "working_directory": str(worktree),
                "inspection": {
                    "worktree": str(worktree.resolve()),
                    "tracked_file_count": 10,
                    "candidate_checks": [],
                },
                "discovery_tasks": [],
                "context": {},
            }
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                first = router_core.compile_planning_workflow(
                    base_request,
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )
                final = router_core.compile_planning_workflow(
                    {
                        **base_request,
                        "planning_pass": 2,
                        "decision_policy": "finalize_with_assumptions",
                        "context": {"user_answer": "Use the safest reversible option"},
                    },
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )

            first_run = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    first["script_path"],
                    "architecture-user-question",
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(first_run.returncode, 0, first_run.stderr)
            first_result = json.loads(first_run.stdout)["result"]
            self.assertEqual(first_result["status"], "AWAITING_USER_DECISION")
            self.assertEqual(len(first_result["material_questions"]), 1)
            self.assertIn("next planning pass is final", first_result["material_questions"][0])

            final_run = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    final["script_path"],
                    "finalizing-technical-question",
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(final_run.returncode, 0, final_run.stderr)
            final_result = json.loads(final_run.stdout)["result"]
            self.assertEqual(final_result["status"], "PLAN_READY")
            self.assertEqual(final_result["material_questions"], [])
            self.assertTrue(
                any(
                    "conservatively resolved during final planning pass" in assumption
                    for assumption in final_result["route_plan"]["planning"]["assumptions"]
                )
            )

    def test_routine_correction_uses_external_routine_pool(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            worktree.mkdir()
            request = {
                "session_id": "c" * 32,
                "objective": "Create one text file containing exactly hello",
                "working_directory": str(worktree),
                "inspection": {
                    "worktree": str(worktree.resolve()),
                    "tracked_file_count": 1,
                    "changed_file_count": 0,
                    "candidate_checks": [],
                },
                "discovery_tasks": [],
                "context": {},
            }
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                compiled = router_core.compile_planning_workflow(
                    request,
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )
            completed = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    compiled["script_path"],
                    "routine-critic-correction",
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "PLAN_READY")
            architecture_labels = [
                label for label in result["labels"] if label.startswith("architecture:")
            ]
            tactical_labels = [
                label for label in result["labels"] if label.startswith("tactical-plan:")
            ]
            self.assertEqual(len(architecture_labels), 1)
            self.assertTrue(all(":minimax-fast:" in label for label in architecture_labels))
            self.assertEqual(len(tactical_labels), 2)
            self.assertTrue(all(":openrouter-cheap:" in label for label in tactical_labels))

    def test_macro_architecture_has_one_correction_and_fatal_stops(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            worktree.mkdir()
            request = {
                "session_id": "d" * 32,
                "objective": "Implement a bounded feature",
                "working_directory": str(worktree),
                "inspection": {
                    "worktree": str(worktree.resolve()),
                    "tracked_file_count": 10,
                    "candidate_checks": [],
                },
                "discovery_tasks": [],
                "context": {},
            }
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                compiled = router_core.compile_planning_workflow(
                    request,
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )
            corrected = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    compiled["script_path"],
                    "macro-correction",
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(corrected.returncode, 0, corrected.stderr)
            corrected_result = json.loads(corrected.stdout)
            self.assertEqual(corrected_result["result"]["status"], "PLAN_READY")
            self.assertEqual(corrected_result["architecture_calls"], 2)

            fatal = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    compiled["script_path"],
                    "macro-fatal",
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(fatal.returncode, 0, fatal.stderr)
            fatal_result = json.loads(fatal.stdout)
            self.assertEqual(fatal_result["result"]["status"], "BLOCKED")
            self.assertIn("ARCHITECTURE_FATAL", fatal_result["result"]["blocker"])
            self.assertEqual(fatal_result["tactical_calls"], 0)

    def test_compiler_finding_fails_without_replanning(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            worktree.mkdir()
            request = {
                "session_id": "e" * 32,
                "objective": "Implement a bounded feature",
                "working_directory": str(worktree),
                "inspection": {
                    "worktree": str(worktree.resolve()),
                    "tracked_file_count": 10,
                    "candidate_checks": [],
                },
                "discovery_tasks": [],
                "context": {},
            }
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                compiled = router_core.compile_planning_workflow(
                    request,
                    PLUGIN_ROOT / "workflow" / "planning.template.js",
                )
            completed = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_planning_runtime.mjs"),
                    compiled["script_path"],
                    "compiler-block",
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "BLOCKED")
            self.assertIn("BLOCKED_COMPILER", result["result"]["blocker"])
            self.assertEqual(result["tactical_calls"], 1)

    def test_zero_token_classifier_keeps_single_artifact_work_on_haiku(self) -> None:
        tier, signals = router_core.classify_planning_tier(
            "Create one text file containing exactly hello",
            {"tracked_file_count": 0, "changed_file_count": 0},
        )
        self.assertEqual(tier, "routine")
        self.assertTrue(signals)

    def test_zero_token_classifier_routes_architecture_to_frontier(self) -> None:
        tier, signals = router_core.classify_planning_tier(
            "Design a concurrent schema migration with rollback",
            {"tracked_file_count": 100, "changed_file_count": 0},
        )
        self.assertEqual(tier, "frontier")
        self.assertTrue(signals)


class CompileWorkflowTests(unittest.TestCase):
    def test_compiled_workers_receive_exact_repository_rules_and_receipt_gate(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            worktree.mkdir()
            (worktree / "src").mkdir()
            (worktree / "tests").mkdir()
            (worktree / "AGENTS.md").write_text(
                "Mandatory rule: never use unwrap.\n",
                encoding="utf-8",
            )
            plan = campaignize_plan(valid_plan(str(worktree)), complete=True)
            plan = adaptive_context.attach_repository_context(plan)
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                prepared = router_core.prepare_plan(plan)
                compiled = router_core.compile_workflow(
                    prepared["plan_id"],
                    PLUGIN_ROOT / "workflow" / "execute.template.js",
                )
            source = Path(compiled["script_path"]).read_text(encoding="utf-8")
            self.assertIn("Mandatory rule: never use unwrap.", source)
            self.assertIn("EXPECTED CONTEXT RECEIPT", source)
            self.assertIn("hasValidContextReceipt", source)

    def test_compile_rejects_repository_rules_changed_after_planning(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            worktree.mkdir()
            (worktree / "src").mkdir()
            (worktree / "tests").mkdir()
            rule = worktree / "AGENTS.md"
            rule.write_text("Original mandatory rule.\n", encoding="utf-8")
            plan = campaignize_plan(valid_plan(str(worktree)), complete=True)
            plan = adaptive_context.attach_repository_context(plan)
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                prepared = router_core.prepare_plan(plan)
                rule.write_text("Changed mandatory rule.\n", encoding="utf-8")
                with self.assertRaisesRegex(
                    router_core.PlanValidationError,
                    "changed after planning",
                ):
                    router_core.compile_workflow(
                        prepared["plan_id"],
                        PLUGIN_ROOT / "workflow" / "execute.template.js",
                    )

    def test_prepares_and_compiles_private_script(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state"
            worktree = Path(directory) / "repo"
            worktree.mkdir()
            plan = valid_plan(str(worktree))
            with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
                prepared = router_core.prepare_plan(plan)
                compiled = router_core.compile_workflow(prepared["plan_id"], PLUGIN_ROOT / "workflow" / "execute.template.js")
            script = Path(compiled["script_path"])
            self.assertTrue(script.is_file())
            source = script.read_text(encoding="utf-8")
            self.assertNotIn("/*__AI_ROUTER_PLAN__*/ null", source)
            self.assertNotIn("/*__AI_ROUTER_META__*/ null", source)
            self.assertIn('"workflow_id":"test-workflow"', source)
            self.assertTrue(source.startswith("export const meta = {"))
            self.assertIn("agentType: 'ai-router:coding-worker'", source)
            self.assertIn("agentType: 'ai-router:reviewer-readonly'", source)
            self.assertIn("agentType: 'ai-router:external-worker'", source)
            self.assertNotIn("Date.now(", source)
            self.assertNotIn("new Date(", source)
            self.assertNotIn("Math.random(", source)
            self.assertNotIn("setTimeout(", source)
            self.assertNotIn("while (true)", source)
            self.assertIn("MAX_FRONTIER_REPLAN_CYCLES", source)
            self.assertIn("MAX_FINAL_GATE_REPAIR_CYCLES", source)
            self.assertNotIn("first_non_green: { anyOf:", source)
            self.assertIn("failure_signature: 'check-suite-wrapper-error'", source)
            calibration_start = source.index("async function runNativeCalibration")
            calibration_end = source.index("async function runCalibrationRoute")
            self.assertIn("maxTurns: 4", source[calibration_start:calibration_end])
            calibrate_wave_start = source.index("async function calibrateWave")
            self.assertIn(
                "const strongRoute = chooseCalibrationRoute(taskResults)",
                source[calibrate_wave_start:],
            )
            self.assertNotIn("terminalRoutineWave", source)
            self.assertEqual(stat.S_IMODE(script.stat().st_mode), 0o600)
            checked = subprocess.run(["node", "--check", str(script)], text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertEqual(checked.returncode, 0, checked.stderr)

    def _compile(self, state: Path, plan: dict) -> Path:
        with mock.patch.dict(os.environ, {"AI_ROUTER_STATE_DIR": str(state)}):
            prepared = router_core.prepare_plan(plan)
            compiled = router_core.compile_workflow(prepared["plan_id"], PLUGIN_ROOT / "workflow" / "execute.template.js")
        return Path(compiled["script_path"])

    def test_mock_runtime_escalates_failed_worker_to_stronger_route(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worktree = root / "repo"
            worktree.mkdir()
            plan = valid_plan(str(worktree))
            script = self._compile(root / "state", plan)
            completed = subprocess.run(
                ["node", str(PLUGIN_ROOT / "tests" / "mock_workflow_runtime.mjs"), str(script), "escalate-once"],
                text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "VERIFIED")
            labels = result["labels"]
            self.assertTrue(any("worker:implementation:minimax:a1" in label for label in labels))
            self.assertTrue(any("repair:implementation:corporate-pro:a2" in label for label in labels))
            self.assertTrue(any(label.startswith("calibrate:wave-") for label in labels))

    def test_execution_skips_worker_route_that_cannot_fit_task_context(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worktree = root / "repo"
            worktree.mkdir()
            plan = valid_plan(str(worktree))
            plan["route_capacities"] = {
                alias: router_core.model_capacity(alias)
                for alias in router_core.ROUTES
            }
            plan["route_capacities"]["minimax"] = {
                **plan["route_capacities"]["minimax"],
                "usable_input_tokens": 100,
                "max_request_bytes": 500,
            }
            plan["execution_limits"] = {
                "evidence_failovers": 1,
                "frontier_replan_cycles": 3,
                "final_gate_repair_cycles": 3,
            }
            script = self._compile(root / "state", plan)
            completed = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_workflow_runtime.mjs"),
                    str(script),
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "VERIFIED")
            labels = result["labels"]
            self.assertFalse(
                any("worker:implementation:minimax:" in label for label in labels)
            )
            self.assertTrue(
                any(
                    "repair:implementation:corporate-pro:a2" in label
                    for label in labels
                )
            )

    def test_execution_agent_exception_escalates_without_crashing_graph(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worktree = root / "repo"
            worktree.mkdir()
            plan = valid_plan(str(worktree))
            script = self._compile(root / "state", plan)
            completed = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_workflow_runtime.mjs"),
                    str(script),
                    "worker-agent-throws",
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "VERIFIED")
            labels = result["labels"]
            self.assertTrue(
                any(
                    label.startswith("log-summarizer:implementation:")
                    for label in labels
                )
            )
            self.assertTrue(
                any(
                    "repair:implementation:corporate-pro:a2" in label
                    for label in labels
                )
            )

    def test_intermediate_wave_calibrates_without_claiming_campaign_verified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worktree = root / "repo"
            worktree.mkdir()
            plan = campaignize_plan(valid_plan(str(worktree)), complete=False)
            plan["planning"]["future_milestones"] = [
                "Select the next dependency boundary after calibration"
            ]
            plan = adaptive_context.attach_repository_context(plan)
            script = self._compile(root / "state", plan)
            completed = subprocess.run(
                [
                    "node",
                    str(PLUGIN_ROOT / "tests" / "mock_workflow_runtime.mjs"),
                    str(script),
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "WAVE_COMPLETE")
            self.assertEqual(
                result["result"]["next_milestones"],
                plan["planning"]["future_milestones"],
            )
            self.assertTrue(
                any(label.startswith("calibrate:wave-") for label in result["labels"])
            )
            self.assertFalse(
                any(label.startswith("final-gate:") for label in result["labels"])
            )

    def test_failed_deterministic_check_gets_strong_diagnosis_then_repair(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worktree = root / "repo"
            worktree.mkdir()
            script = self._compile(root / "state", valid_plan(str(worktree)))
            completed = subprocess.run(
                ["node", str(PLUGIN_ROOT / "tests" / "mock_workflow_runtime.mjs"), str(script), "check-fail-once"],
                text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "VERIFIED")
            labels = result["labels"]
            self.assertTrue(any(label.startswith("check-suite:implementation:targeted:") for label in labels))
            summarizer_index = next(
                index
                for index, label in enumerate(labels)
                if label.startswith("log-summarizer:implementation:")
            )
            diagnosis_index = next(
                index
                for index, label in enumerate(labels)
                if label.startswith("diagnose:implementation:")
            )
            self.assertLess(summarizer_index, diagnosis_index)
            self.assertTrue(any(label.startswith("diagnose:implementation:corporate-pro:") for label in labels))
            self.assertTrue(any(label.startswith("repair:implementation:corporate-pro:") for label in labels))

    def test_identical_affected_check_reuses_green_targeted_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worktree = root / "repo"
            worktree.mkdir()
            plan = valid_plan(str(worktree))
            plan["tasks"][0]["test_plan"]["affected"] = json.loads(
                json.dumps(plan["tasks"][0]["test_plan"]["targeted"])
            )
            script = self._compile(root / "state", plan)
            completed = subprocess.run(
                ["node", str(PLUGIN_ROOT / "tests" / "mock_workflow_runtime.mjs"), str(script), "success"],
                text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "VERIFIED")
            task_checks = [
                label
                for label in result["labels"]
                if label.startswith("check-suite:implementation:")
            ]
            self.assertEqual(
                len([label for label in task_checks if ":targeted:" in label]),
                1,
            )
            self.assertFalse(any(":affected:" in label for label in task_checks))

    def test_suspected_flaky_is_diagnosed_and_never_treated_as_green(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worktree = root / "repo"
            worktree.mkdir()
            script = self._compile(root / "state", valid_plan(str(worktree)))
            completed = subprocess.run(
                ["node", str(PLUGIN_ROOT / "tests" / "mock_workflow_runtime.mjs"), str(script), "flaky-then-repair"],
                text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "VERIFIED")
            self.assertTrue(
                any(
                    label.startswith("log-summarizer:implementation:")
                    for label in result["labels"]
                )
            )
            self.assertTrue(any(label.startswith("diagnose:implementation:") for label in result["labels"]))
            self.assertTrue(any(label.startswith("repair:implementation:") for label in result["labels"]))

    def test_existing_test_edit_triggers_independent_test_intent_agent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worktree = root / "repo"
            worktree.mkdir()
            script = self._compile(root / "state", valid_plan(str(worktree)))
            completed = subprocess.run(
                ["node", str(PLUGIN_ROOT / "tests" / "mock_workflow_runtime.mjs"), str(script), "test-intent"],
                text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "VERIFIED")
            self.assertTrue(any(label.startswith("test-intent-verifier:implementation:") for label in result["labels"]))

    def test_out_of_scope_diagnosis_requests_plan_amendment(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worktree = root / "repo"
            worktree.mkdir()
            script = self._compile(root / "state", valid_plan(str(worktree)))
            completed = subprocess.run(
                ["node", str(PLUGIN_ROOT / "tests" / "mock_workflow_runtime.mjs"), str(script), "out-of-scope"],
                text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "AWAITING_SCOPE_APPROVAL")
            self.assertIn("outside/contract", json.dumps(result["result"]))

    def test_failing_mandatory_regression_can_never_return_verified(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worktree = root / "repo"
            worktree.mkdir()
            script = self._compile(root / "state", valid_plan(str(worktree)))
            completed = subprocess.run(
                ["node", str(PLUGIN_ROOT / "tests" / "mock_workflow_runtime.mjs"), str(script), "regression-never-green"],
                text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "BLOCKED")
            self.assertTrue(any(label.startswith("check-suite:") and ":regression:" in label for label in result["labels"]))

    def test_mock_runtime_runs_ten_independent_workers_concurrently(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worktree = root / "repo"
            worktree.mkdir()
            plan = valid_plan(str(worktree))
            prototype = plan["tasks"][0]
            plan["tasks"] = []
            for index in range(10):
                task = json.loads(json.dumps(prototype))
                task["id"] = f"task-{index}"
                plan["tasks"].append(task)
            script = self._compile(root / "state", plan)
            completed = subprocess.run(
                ["node", str(PLUGIN_ROOT / "tests" / "mock_workflow_runtime.mjs"), str(script), "success"],
                text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "VERIFIED")
            self.assertGreaterEqual(result["max_active"], 10)

    def test_final_gate_escalates_verifier_before_repair(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worktree = root / "repo"
            worktree.mkdir()
            plan = valid_plan(str(worktree))
            script = self._compile(root / "state", plan)
            completed = subprocess.run(
                ["node", str(PLUGIN_ROOT / "tests" / "mock_workflow_runtime.mjs"), str(script), "final-gate-escalate"],
                text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "VERIFIED")
            labels = result["labels"]
            self.assertTrue(any("final-gate:final-gate:codex-terra:" in label for label in labels))
            self.assertTrue(any("final-gate:final-gate:claude-opus:" in label for label in labels))
            self.assertFalse(any("final-repair" in label for label in labels))

    def test_read_only_final_gate_never_repairs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worktree = root / "repo"
            worktree.mkdir()
            plan = valid_plan(str(worktree))
            plan["tasks"][0]["permission"] = "review"
            script = self._compile(root / "state", plan)
            completed = subprocess.run(
                ["node", str(PLUGIN_ROOT / "tests" / "mock_workflow_runtime.mjs"), str(script), "final-gate-fail-all"],
                text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            result = json.loads(completed.stdout)
            self.assertEqual(result["result"]["status"], "BLOCKED")
            self.assertIn("read-only workflow", result["result"]["final_gate"]["blocker"])
            self.assertFalse(any("final-repair" in label for label in result["labels"]))


class ContextCapacityTests(unittest.TestCase):
    def test_explicit_capacity_override_controls_local_preflight(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "providers.json"
            config.write_text(
                json.dumps(
                    {
                        "model_capacities": {
                            "cheap": {
                                "context_window_tokens": 10_000,
                                "max_input_tokens": 5_000,
                                "max_output_tokens": 1_000,
                                "max_request_bytes": 2_500,
                                "safety_margin": 0.5,
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            with mock.patch.dict(
                os.environ,
                {"AI_ROUTER_PRIVATE_CONFIG": str(config)},
            ):
                capacity = router_core.model_capacity("cheap")
                small = router_core.request_preflight("cheap", "small")
                large = router_core.request_preflight("cheap", "x" * 2_000)

            self.assertEqual(capacity["source"], "verified-explicit-override")
            self.assertTrue(small["fits"])
            self.assertFalse(large["fits"])
            self.assertFalse(large["byte_fit"])

    def test_delegate_preflight_overflow_does_not_call_provider(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "providers.json"
            config.write_text(
                json.dumps(
                    {
                        "model_capacities": {
                            "cheap": {
                                "context_window_tokens": 10_000,
                                "max_input_tokens": 5_000,
                                "max_output_tokens": 1_000,
                                "max_request_bytes": 2_500,
                                "safety_margin": 0.5,
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            worktree = root / "repo"
            worktree.mkdir()
            store = router_core.UsageStore(root / "state")
            arguments = {
                "workflow_id": "workflow-1",
                "task_id": "task-1",
                "role": "discovery",
                "route": "cheap",
                "profile": "review",
                "working_directory": str(worktree),
                "prompt": "x" * 2_000,
                "timeout_seconds": 30,
            }
            with (
                mock.patch.dict(
                    os.environ,
                    {"AI_ROUTER_PRIVATE_CONFIG": str(config)},
                ),
                mock.patch.object(router_core, "health") as health_check,
            ):
                result = router_core.run_delegate(arguments, PLUGIN_ROOT, store)

            self.assertEqual(result["status"], "context_overflow")
            self.assertEqual(
                result["overflow_classification"],
                "PREFLIGHT_OVERFLOW",
            )
            health_check.assert_not_called()
            self.assertNotIn(
                arguments["prompt"],
                store.path.read_text(encoding="utf-8"),
            )


class ParserTests(unittest.TestCase):
    def test_parses_codex_jsonl(self) -> None:
        stdout = "\n".join(
            [
                json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "done"}}),
                json.dumps({"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 4, "cached_input_tokens": 3}}),
            ]
        )
        parsed = router_core.parse_agent_jsonl(stdout, "codex")
        self.assertEqual(parsed["output"], "done")
        self.assertEqual(parsed["usage"]["input_tokens"], 10)
        self.assertEqual(parsed["usage"]["cache_read_tokens"], 3)

    def test_parses_opencode_jsonl(self) -> None:
        text_event = {"type": "text", "part": {"id": "text-1", "type": "text", "text": "done"}}
        finish_event = {
            "type": "step_finish",
            "part": {"id": "step-1", "tokens": {"input": 20, "output": 5, "reasoning": 2, "cache": {"read": 8}}, "cost": 0.012},
        }
        stdout = "\n".join(json.dumps(event) for event in [text_event, text_event, finish_event, finish_event])
        parsed = router_core.parse_agent_jsonl(stdout, "opencode")
        self.assertEqual(parsed["output"], "done")
        self.assertEqual(parsed["usage"]["input_tokens"], 20)
        self.assertEqual(parsed["usage"]["reasoning_tokens"], 2)
        self.assertAlmostEqual(parsed["cost_usd"], 0.012)

    def test_parses_fenced_model_json_object(self) -> None:
        parsed = router_core.parse_model_json_object('```json\n{"verdict":"PASS","checks":[]}\n```')
        self.assertEqual(parsed, {"verdict": "PASS", "checks": []})


class RouterRunTests(unittest.TestCase):
    def test_codex_luna_dry_run_pins_model_and_low_effort(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            completed = subprocess.run(
                [
                    str(PLUGIN_ROOT / "bin" / "router-run"),
                    "--profile",
                    "review",
                    "--model",
                    "codex-luna",
                    "--dir",
                    directory,
                    "--prompt",
                    "bounded check",
                    "--dry-run",
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("model=gpt-5.6-luna", completed.stdout)
        self.assertIn("effort=low", completed.stdout)


class UsageAndDelegateTests(unittest.TestCase):
    def test_usage_aggregates_without_storing_prompt(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runner = root / "fake-runner"
            runner.write_text(
                "#!/usr/bin/env python3\n"
                "import json\n"
                "print(json.dumps({'type':'text','part':{'id':'t','type':'text','text':'worker complete'}}))\n"
                "print(json.dumps({'type':'step_finish','part':{'id':'s','tokens':{'input':12,'output':3},'cost':0.02}}))\n",
                encoding="utf-8",
            )
            runner.chmod(0o700)
            worktree = root / "repo"
            worktree.mkdir()
            store = router_core.UsageStore(root / "state")
            arguments = {
                "workflow_id": "workflow-1",
                "task_id": "task-1",
                "role": "worker",
                "route": "cheap",
                "profile": "build",
                "working_directory": str(worktree),
                "prompt": "private task prompt",
                "timeout_seconds": 30,
            }
            with (
                mock.patch.dict(os.environ, {"AI_ROUTER_RUNNER": str(runner)}),
                mock.patch.object(
                    router_core,
                    "health",
                    return_value={
                        "all_available": True,
                        "routes": [{"available": True, "detail": "mock ready"}],
                    },
                ),
            ):
                result = router_core.run_delegate(arguments, PLUGIN_ROOT, store)
            self.assertEqual(result["status"], "completed")
            self.assertEqual(result["output"], "worker complete")
            raw_log = store.path.read_text(encoding="utf-8")
            self.assertNotIn("private task prompt", raw_log)
            aggregate = store.aggregate("day", "workflow-1")
            self.assertEqual(aggregate["external_calls"], 1)
            self.assertEqual(aggregate["usage"]["input_tokens"], 12)
            self.assertGreater(aggregate["context"]["prompt_bytes"], 0)
            self.assertGreater(
                aggregate["context"]["estimated_input_tokens"],
                0,
            )
            self.assertAlmostEqual(aggregate["known_external_cost_usd"], 0.02)
            self.assertEqual(aggregate["by_role"]["worker"]["calls"], 1)
            self.assertEqual(aggregate["by_provider"]["deepseek"]["calls"], 1)

            router_core.record_verdict(
                {
                    "workflow_id": "workflow-1",
                    "task_id": "task-1",
                    "verdict": "pass",
                    "route": "codex",
                    "evidence": "tests passed",
                },
                store,
            )
            aggregate = store.aggregate("day", "workflow-1")
            self.assertEqual(aggregate["verdicts"], {"pass": 1, "fail": 0, "blocked": 0})
            self.assertNotIn("tests passed", store.path.read_text(encoding="utf-8"))

    def test_usage_skips_corrupt_lines(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = router_core.UsageStore(Path(directory))
            store.path.write_text("not-json\n", encoding="utf-8")
            store.append(
                {
                    "event": "delegate",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "workflow_id": "w",
                    "route": "codex",
                    "status": "completed",
                    "usage": {},
                    "cost_usd": None,
                }
            )
            self.assertEqual(store.aggregate("all")["external_calls"], 1)

    def test_delegate_records_valid_verifier_output_in_same_call(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runner = root / "fake-runner"
            verdict = {
                "verdict": "PASS",
                "summary": "verified",
                "findings": [],
                "checks": ["mock-check"],
                "failure_packet": "",
            }
            runner.write_text(
                "#!/usr/bin/env python3\n"
                "import json\n"
                f"verdict = {verdict!r}\n"
                "print(json.dumps({'type':'text','part':{'id':'t','type':'text','text':json.dumps(verdict)}}))\n"
                "print(json.dumps({'type':'step_finish','part':{'id':'s','tokens':{'input':4,'output':2},'cost':0.0}}))\n",
                encoding="utf-8",
            )
            runner.chmod(0o700)
            worktree = root / "repo"
            worktree.mkdir()
            store = router_core.UsageStore(root / "state")
            arguments = {
                "workflow_id": "workflow-1",
                "task_id": "task-1",
                "role": "verifier",
                "route": "cheap",
                "profile": "verify",
                "working_directory": str(worktree),
                "prompt": "verify",
                "timeout_seconds": 30,
                "record_verdict_from_output": True,
            }
            with (
                mock.patch.dict(os.environ, {"AI_ROUTER_RUNNER": str(runner)}),
                mock.patch.object(
                    router_core,
                    "health",
                    return_value={
                        "all_available": True,
                        "routes": [{"available": True, "detail": "mock ready"}],
                    },
                ),
            ):
                result = router_core.run_delegate(arguments, PLUGIN_ROOT, store)
            self.assertTrue(result["verdict_recorded"])
            self.assertEqual(store.aggregate("all", "workflow-1")["verdicts"]["pass"], 1)


class McpProtocolTests(unittest.TestCase):
    def test_server_lists_required_tools(self) -> None:
        process = subprocess.Popen(
            [sys.executable, str(PLUGIN_ROOT / "mcp-server" / "server.py")],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        assert process.stdin and process.stdout
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        ]
        for request in requests:
            process.stdin.write(json.dumps(request) + "\n")
            process.stdin.flush()
        initialized = json.loads(process.stdout.readline())
        listed = json.loads(process.stdout.readline())
        process.stdin.close()
        process.terminate()
        process.wait(timeout=5)
        assert process.stdout and process.stderr
        process.stdout.close()
        process.stderr.close()
        self.assertEqual(initialized["result"]["serverInfo"]["name"], "ai-router")
        names = {tool["name"] for tool in listed["result"]["tools"]}
        self.assertTrue(
            {
                "start_session",
                "session_status",
                "checkpoint_session",
                "inspect_workspace",
                "run_check",
                "run_check_suite",
                "compile_planning_workflow",
                "prepare_plan",
                "compile_workflow",
                "delegate",
                "usage",
                "health",
            }.issubset(names)
        )
        tools = {tool["name"]: tool for tool in listed["result"]["tools"]}
        self.assertIn("session_id", tools["prepare_plan"]["inputSchema"]["properties"])
        delegate_role_enum = tools["delegate"]["inputSchema"]["properties"]["role"]["enum"]
        checkpoint_state_enum = tools["checkpoint_session"]["inputSchema"]["properties"]["next_state"]["enum"]
        self.assertIn("plan-griller", delegate_role_enum)
        self.assertIn("calibrator", delegate_role_enum)
        self.assertIn("GRILLING", checkpoint_state_enum)

    def test_server_keeps_exact_rules_private_until_scoped_compilation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            worktree = root / "repo"
            nested = worktree / "crates" / "audio"
            nested.mkdir(parents=True)
            (worktree / "AGENTS.md").write_text(
                "ROOT_RULE: all checks must stay green\n",
                encoding="utf-8",
            )
            (nested / "AGENTS.md").write_text(
                "AUDIO_RULE: preserve realtime safety\n",
                encoding="utf-8",
            )
            (nested / "lib.rs").write_text("pub fn render() {}\n", encoding="utf-8")
            env = os.environ.copy()
            env["AI_ROUTER_STATE_DIR"] = str(state)
            process = subprocess.Popen(
                [sys.executable, str(PLUGIN_ROOT / "mcp-server" / "server.py")],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
            )
            assert process.stdin and process.stdout

            def call(request_id: int, method: str, params: dict) -> dict:
                process.stdin.write(
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": request_id,
                            "method": method,
                            "params": params,
                        }
                    )
                    + "\n"
                )
                process.stdin.flush()
                return json.loads(process.stdout.readline())

            try:
                initialized = call(
                    1,
                    "initialize",
                    {"protocolVersion": "2024-11-05"},
                )
                self.assertEqual(
                    initialized["result"]["serverInfo"]["version"],
                    "0.10.0",
                )
                started = call(
                    2,
                    "tools/call",
                    {
                        "name": "start_session",
                        "arguments": {
                            "objective": "Refactor the audio boundary safely",
                            "working_directory": str(worktree),
                        },
                    },
                )
                session_id = started["result"]["structuredContent"]["session_id"]
                inspected = call(
                    3,
                    "tools/call",
                    {
                        "name": "inspect_workspace",
                        "arguments": {"working_directory": str(worktree)},
                    },
                )
                inspection = inspected["result"]["structuredContent"]
                self.assertNotIn("repository_context", inspection)
                self.assertEqual(
                    inspection["repository_rule_manifest"]["source_count"],
                    2,
                )
                self.assertNotIn(
                    "ROOT_RULE",
                    json.dumps(inspection, ensure_ascii=False),
                )
                compiled = call(
                    4,
                    "tools/call",
                    {
                        "name": "compile_planning_workflow",
                        "arguments": {
                            "request": {
                                "session_id": session_id,
                                "objective": "Refactor the audio boundary safely",
                                "working_directory": str(worktree),
                                "inspection": inspection,
                                "discovery_tasks": [],
                                "context": {},
                            }
                        },
                    },
                )
                self.assertNotIn("error", compiled)
                result = compiled["result"]["structuredContent"]
                self.assertEqual(
                    result["protocol_version"],
                    router_core.WORKFLOW_PROTOCOL_VERSION,
                )
                script = Path(result["script_path"]).read_text(encoding="utf-8")
                self.assertIn("ROOT_RULE: all checks must stay green", script)
                self.assertIn("AUDIO_RULE: preserve realtime safety", script)
            finally:
                process.stdin.close()
                process.terminate()
                process.wait(timeout=5)
                assert process.stdout and process.stderr
                process.stdout.close()
                process.stderr.close()


class AgentManifestTests(unittest.TestCase):
    def test_external_worker_has_only_exact_router_action_tools(self) -> None:
        manifest = (PLUGIN_ROOT / "agents" / "external-worker.md").read_text(encoding="utf-8")
        self.assertIn(
            "tools: mcp__plugin_ai-router_ai-router__delegate, "
            "mcp__plugin_ai-router_ai-router__run_check, "
            "mcp__plugin_ai-router_ai-router__run_check_suite",
            manifest,
        )
        self.assertNotIn("tools: ToolSearch", manifest)
        self.assertNotIn("tools: Bash", manifest)

    def test_native_reviewer_can_record_without_deferred_tool_search(self) -> None:
        manifest = (PLUGIN_ROOT / "agents" / "reviewer-readonly.md").read_text(encoding="utf-8")
        self.assertIn("mcp__plugin_ai-router_ai-router__record_verdict", manifest)
        self.assertNotIn("ToolSearch", manifest)
        self.assertNotIn(", Edit", manifest)
        self.assertNotIn(", Write", manifest)


if __name__ == "__main__":
    unittest.main()
