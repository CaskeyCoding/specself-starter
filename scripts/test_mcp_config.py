#!/usr/bin/env python3
"""Unit tests for scripts/mcp-config.py (stdlib only, Python 3.11+).

Run directly:
    python scripts/test_mcp_config.py
Or via unittest:
    python -m unittest scripts/test_mcp_config.py
"""
from __future__ import annotations

import importlib.util
import json
import shlex
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
KIT_ROOT = SCRIPTS_DIR.parent
MCP_CONFIG_SCRIPT = SCRIPTS_DIR / "mcp-config.py"


def _load_mcp_config():
    spec = importlib.util.spec_from_file_location("mcp_config", MCP_CONFIG_SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mcp_config = _load_mcp_config()


def _run_cli(args: list[str], cwd: Path = KIT_ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(MCP_CONFIG_SCRIPT), *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
    )


class TestMcpConfigGenerator(unittest.TestCase):
    def test_help_succeeds_and_documents_key_flags(self) -> None:
        res = _run_cli(["--help"])
        self.assertEqual(res.returncode, 0)
        for token in ("--policy-file", "--write-policy", "--allow", "--target", "--corpus"):
            self.assertIn(token, res.stdout)

    def test_policy_target_over_sam_rivers_without_journal(self) -> None:
        res = _run_cli([
            "--target", "policy",
            "--corpus", str(KIT_ROOT / "examples" / "sam-rivers"),
        ])
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(data["version"], 1)
        self.assertEqual(data["layout"], "auto")
        # Only specself-local's allowed policy keys may appear
        self.assertTrue(
            set(data).issubset({"version", "layout", "allow", "journal_since", "journal_days"})
        )
        self.assertNotIn("journal_days", data)
        self.assertNotIn("journal_since", data)
        self.assertEqual(
            data["allow"],
            [
                "vision.md",
                "aspirational.md",
                "principles/work/ship-before-its-ready.md",
                "goals/launch-paid-game-v1.md",
                "areas/health.md",
                "projects/build-demo-and-wishlist-page.md",
                "habits/playtest-fridays.md",
            ],
        )

    def test_policy_target_over_sam_rivers_with_include_journal(self) -> None:
        res = _run_cli([
            "--target", "policy",
            "--corpus", str(KIT_ROOT / "examples" / "sam-rivers"),
            "--include-journal",
        ])
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(data["journal_days"], 14)
        self.assertIn("journal/2026-02-24.md", data["allow"])
        self.assertIn("journal/2026-02-26.md", data["allow"])

    def test_generic_and_claude_desktop_explicit_allow_form(self) -> None:
        for target in ("generic", "claude-desktop"):
            res = _run_cli([
                "--target", target,
                "--corpus", str(KIT_ROOT / "your-life"),
                "--allow", "vision.md",
                "--allow", "your-life/principles/core/example.md",
                "--allow", "journal/2026-10-10.md",
                "--journal-since", "2026-10-01",
            ])
            self.assertEqual(res.returncode, 0, res.stderr)
            payload = json.loads(res.stdout)
            server = payload["mcpServers"]["specself"]
            self.assertEqual(server["command"], "specself")
            self.assertEqual(
                server["args"],
                [
                    "mcp",
                    (KIT_ROOT / "your-life").resolve().as_posix(),
                    "--allow", "vision.md",
                    "--allow", "principles/core/example.md",
                    "--allow", "journal/2026-10-10.md",
                    "--journal-since", "2026-10-01",
                ],
            )

    def test_claude_code_and_codex_with_write_policy(self) -> None:
        with tempfile.TemporaryDirectory(prefix="specself-mcp-cfg-") as tmp:
            policy_path = Path(tmp) / "specself-policy.json"
            res_cc = _run_cli([
                "--target", "claude-code",
                "--corpus", str(KIT_ROOT / "examples" / "sam-rivers"),
                "--write-policy", str(policy_path),
                "--journal-days", "30",
            ])
            self.assertEqual(res_cc.returncode, 0, res_cc.stderr)
            self.assertTrue(policy_path.is_file())
            manifest = json.loads(policy_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["version"], 1)
            self.assertEqual(manifest["journal_days"], 30)
            self.assertIn("journal/2026-02-26.md", manifest["allow"])

            tokens = shlex.split(res_cc.stdout.strip())
            self.assertEqual(
                tokens[:8],
                ["claude", "mcp", "add", "--transport", "stdio", "specself", "--", "specself"],
            )
            self.assertNotIn("uvx", tokens)
            self.assertIn("--policy-file", tokens)
            self.assertIn(policy_path.resolve().as_posix(), tokens)

            # Codex target produces valid TOML parseable by stdlib tomllib (default launcher is specself)
            res_codex = _run_cli([
                "--target", "codex",
                "--corpus", str(KIT_ROOT / "your-life"),
                "--policy-file", str(policy_path),
                "--server-name", "my_specself",
            ])
            self.assertEqual(res_codex.returncode, 0, res_codex.stderr)
            parsed = tomllib.loads(res_codex.stdout)
            entry = parsed["mcp_servers"]["my_specself"]
            self.assertEqual(entry["command"], "specself")
            self.assertEqual(
                entry["args"],
                [
                    "mcp",
                    (KIT_ROOT / "your-life").resolve().as_posix(),
                    "--policy-file",
                    policy_path.resolve().as_posix(),
                ],
            )

    def test_explicit_uvx_launcher_opt_in_still_works(self) -> None:
        res = _run_cli([
            "--target", "generic",
            "--corpus", str(KIT_ROOT / "your-life"),
            "--launcher", "uvx",
            "--allow", "vision.md",
        ])
        self.assertEqual(res.returncode, 0, res.stderr)
        server = json.loads(res.stdout)["mcpServers"]["specself"]
        self.assertEqual(server["command"], "uvx")
        self.assertEqual(
            server["args"][:4],
            ["--from", "specself-local", "specself", "mcp"],
        )

    def test_starter_root_auto_resolves_to_your_life(self) -> None:
        # Passing the kit root with default --layout auto targets <repo>/your-life
        res_auto = _run_cli([
            "--target", "generic",
            "--corpus", str(KIT_ROOT),
            "--allow", "vision.md",
        ])
        self.assertEqual(res_auto.returncode, 0, res_auto.stderr)
        args = json.loads(res_auto.stdout)["mcpServers"]["specself"]["args"]
        self.assertEqual(args[1], (KIT_ROOT / "your-life").resolve().as_posix())

        # Passing --layout starter targets the repo root and emits --layout starter
        res_starter = _run_cli([
            "--target", "generic",
            "--corpus", str(KIT_ROOT),
            "--layout", "starter",
            "--allow", "vision.md",
        ])
        self.assertEqual(res_starter.returncode, 0, res_starter.stderr)
        args_s = json.loads(res_starter.stdout)["mcpServers"]["specself"]["args"]
        self.assertEqual(args_s[1], KIT_ROOT.resolve().as_posix())
        self.assertIn("--layout", args_s)
        self.assertIn("starter", args_s)

    def test_custom_specself_bin_and_output_file(self) -> None:
        with tempfile.TemporaryDirectory(prefix="specself-mcp-out-") as tmp:
            out_path = Path(tmp) / "mcp.json"
            res = _run_cli([
                "--target", "generic",
                "--corpus", str(KIT_ROOT / "your-life"),
                "--specself-bin", r"C:\tools\.venv\Scripts\specself.exe",
                "--allow", "vision.md",
                "--output", str(out_path),
            ])
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stdout, "")
            data = json.loads(out_path.read_text(encoding="utf-8"))
            srv = data["mcpServers"]["specself"]
            self.assertEqual(srv["command"], "C:/tools/.venv/Scripts/specself.exe")
            self.assertEqual(srv["args"][0], "mcp")

    def test_empty_your_life_produces_zero_exposure_config(self) -> None:
        with tempfile.TemporaryDirectory(prefix="specself-empty-corpus-") as tmp:
            yl = Path(tmp) / "your-life"
            (yl / "principles" / "core").mkdir(parents=True)
            (yl / "README.md").write_text("# structure\n", encoding="utf-8")
            (yl / "principles" / "core" / ".gitkeep").write_text("", encoding="utf-8")
            (yl / ".sensitive").mkdir(parents=True)
            (yl / ".sensitive" / "secret.md").write_text("never expose\n", encoding="utf-8")

            res = _run_cli(["--target", "policy", "--corpus", str(yl)])
            self.assertEqual(res.returncode, 0)
            data = json.loads(res.stdout)
            self.assertEqual(data["allow"], [])
            self.assertIn("zero-exposure", res.stderr)

    def test_validation_rejects_bad_selectors_and_bounds(self) -> None:
        bad_cases = [
            (["--allow", "your-life/.sensitive/raw.md"], "forbidden"),
            (["--allow", "../outside.md"], "forbidden"),
            (["--allow", "principles/unknown/a.md"], "Unsupported selector"),
            (["--allow", "goals/UpperCase.md"], "lowercase ASCII"),
            (["--allow", "goals/con.md"], "reserved device"),
            (["--allow", "principles/core/dup.md", "--allow", "goals/dup.md"], "Duplicate basename"),
            (["--allow", "journal/2026-10-10.md"], "requires --journal-days N or --journal-since"),
            (["--allow", "vision.md", "--journal-days", "7", "--journal-since", "2026-10-01"], "Cannot specify both"),
            (["--allow", "vision.md", "--journal-days", "0"], "between 1 and 3650"),
            (["--allow", "vision.md", "--journal-since", "2026-02-30"], "calendar date"),
            (["--allow", "vision.md", "--server-name", "bad name!"], "Invalid --server-name"),
        ]
        for flags, expected_err in bad_cases:
            res = _run_cli(["--target", "policy", *flags])
            self.assertEqual(res.returncode, 2, f"Expected exit 2 for {flags}, got {res.returncode}")
            self.assertIn(expected_err, res.stderr)

    def test_refuses_writing_inside_sensitive_dir(self) -> None:
        with tempfile.TemporaryDirectory(prefix="specself-sens-out-") as tmp:
            sens_policy = Path(tmp) / "your-life" / ".sensitive" / "policy.json"
            res = _run_cli([
                "--target", "policy",
                "--allow", "vision.md",
                "--write-policy", str(sens_policy),
            ])
            self.assertEqual(res.returncode, 2)
            self.assertIn(".sensitive/", res.stderr)
            self.assertFalse(sens_policy.exists())

    def test_discovery_skips_sensitive_and_duplicate_basenames(self) -> None:
        with tempfile.TemporaryDirectory(prefix="specself-disc-") as tmp:
            root = Path(tmp) / "your-life"
            (root / "principles" / "core").mkdir(parents=True)
            (root / "goals").mkdir(parents=True)
            (root / ".sensitive").mkdir(parents=True)
            (root / "decisions").mkdir(parents=True)

            (root / "principles" / "core" / "focus.md").write_text("", encoding="utf-8")
            (root / "goals" / "focus.md").write_text("", encoding="utf-8")
            (root / "goals" / "BadName.md").write_text("", encoding="utf-8")
            (root / ".sensitive" / "private.md").write_text("", encoding="utf-8")
            (root / "decisions" / "ADR-001-test.md").write_text("", encoding="utf-8")

            selectors, warnings = mcp_config.discover_selectors(root)
            self.assertEqual(selectors, ["principles/core/focus.md"])
            self.assertTrue(any("duplicate basename" in w for w in warnings))
            self.assertTrue(any("unsupported filename" in w for w in warnings))


class TestStarterDocsContract(unittest.TestCase):
    """Focused content assertions for README.md and GETTING-STARTED.md."""

    def test_readme_and_getting_started_use_pypi_033_and_latest_registry(self) -> None:
        readme = (KIT_ROOT / "README.md").read_text(encoding="utf-8")
        getting_started = (KIT_ROOT / "GETTING-STARTED.md").read_text(encoding="utf-8")
        registry_latest = (
            "https://registry.modelcontextprotocol.io/v0.1/servers/"
            "ai.specself%2Fspecself-local/versions/latest"
        )

        for label, text in (("README.md", readme), ("GETTING-STARTED.md", getting_started)):
            with self.subTest(doc=label):
                self.assertIn("specself-local==0.3.3", text)
                self.assertIn("python -m pip install specself-local==0.3.3", text)
                self.assertIn("uvx --from specself-local==0.3.3", text)
                self.assertIn("https://pypi.org/project/specself-local/", text)
                self.assertIn(registry_latest, text)
                self.assertIn("specself setup", text)

                lower = text.lower()
                for forbidden in (
                    "0.3.2",
                    "releases/download/v0.3.0",
                    "specself_local-0.3.0",
                    "specself-local.git@v0.3.0",
                    "rather than pypi",
                    "/versions/0.3.1",
                    "once published",
                    "pending pypi",
                    "coming soon to pypi",
                    "mcprush.com/to/",
                    "app.specself.com",
                ):
                    self.assertNotIn(forbidden, lower, f"{label} contains forbidden text: {forbidden}")

    def test_readme_badges_top_30_and_four_host_disclosure(self) -> None:
        readme_lines = (KIT_ROOT / "README.md").read_text(encoding="utf-8").splitlines()
        readme = "\n".join(readme_lines)

        badge_lines = [
            (idx + 1, line)
            for idx, line in enumerate(readme_lines)
            if line.startswith("[![")
        ]
        self.assertEqual(len(badge_lines), 7, f"Expected 7 top badges, found {len(badge_lines)}")
        for lineno, line in badge_lines:
            self.assertLessEqual(lineno, 30, f"Badge past line 30 (line {lineno}): {line}")

        self.assertIn("![Listed in ToolIndex](https://toolindex.org/badges/specself-local.svg)", readme)
        self.assertIn(
            "[![SpecSelf Local MCP server](https://mcprush.com/badge/specself-local-mcp/card.svg)]"
            "(https://toolindex.org/tools/specself-local)",
            readme,
        )
        self.assertIn("https://specself.ai", readme)
        self.assertIn("https://specself.ai/start/", readme)

        # 4-host GitHub/Camo + PyPI platform image proxy disclosure
        for token in (
            "GitHub's Camo image",
            "PyPI platform image proxy",
            "github.com",
            "img.shields.io",
            "toolindex.org",
            "mcprush.com",
        ):
            self.assertIn(token, readme)


if __name__ == "__main__":
    unittest.main(verbosity=2)
