#!/usr/bin/env python3
"""Cross-platform unit tests and upgrade-safety rehearsal for scripts/upgrade_diff.py.

Stdlib only (Python 3.11+). Uses isolated synthetic and actual-historical-tag
git repositories in temp directories with fictional data only; never reads or
modifies any real `your-life/` corpus.

Run directly:
    python scripts/test_upgrade_diff.py
Or via unittest:
    python -m unittest scripts/test_upgrade_diff.py
"""
from __future__ import annotations

import hashlib
import io
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
KIT_ROOT = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))

import upgrade_diff  # noqa: E402

UPGRADE_SCRIPT = SCRIPTS_DIR / "upgrade_diff.py"
VALIDATE_SCRIPT = SCRIPTS_DIR / "validate.py"
SET_PRIVACY_SCRIPT = SCRIPTS_DIR / "set_privacy_mode.py"

HISTORICAL_V040_TAG = "v0.4.0"
HISTORICAL_V040_SHA = "1a702cf58d1bf64d85c02c6bf4a847fa24d88aad"

FIXTURE_ENV_UNSET = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
    "GIT_CONFIG",
    "GIT_CONFIG_COUNT",
    "SPECSELF_ALLOW_CORPUS",
)

CORPUS_PATH_LEAK_RE = re.compile(r"your-life/[^\s)]")


def _remove_readonly(func, path, _exc_info) -> None:
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except OSError:
        pass


def _clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    for key in FIXTURE_ENV_UNSET:
        env.pop(key, None)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_AUTHOR_NAME"] = "Fixture"
    env["GIT_COMMITTER_NAME"] = "Fixture"
    env["GIT_AUTHOR_EMAIL"] = "fixture@example.invalid"
    env["GIT_COMMITTER_EMAIL"] = "fixture@example.invalid"
    if extra:
        env.update(extra)
    return env


def _git(
    repo: Path,
    *args: str,
    no_hooks_dir: Path,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "git",
            "-c",
            f"core.hooksPath={no_hooks_dir}",
            "-c",
            "commit.gpgSign=false",
            "-c",
            "core.autocrlf=false",
            *args,
        ],
        cwd=str(repo),
        env=_clean_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=check,
    )


def _run_py(
    script: Path,
    args: list[str],
    *,
    cwd: Path,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd),
        env=_clean_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _snapshot_tree(root: Path) -> dict[str, tuple[bytes, str]]:
    """Return {posix_rel_path: (raw_bytes, sha256_hex)} for every file under root."""
    snap: dict[str, tuple[bytes, str]] = {}
    if not root.exists():
        return snap
    for path in sorted(root.rglob("*")):
        if path.is_file():
            rel = path.relative_to(root).as_posix()
            raw = path.read_bytes()
            snap[rel] = (raw, hashlib.sha256(raw).hexdigest())
    return snap


def _parse_section_paths(stdout: str, header: str) -> list[str]:
    """Extract the 2-space indented file paths printed immediately after *header*."""
    lines = stdout.splitlines()
    try:
        idx = lines.index(header) + 1
    except ValueError:
        return []
    reported: list[str] = []
    for line in lines[idx:]:
        if not line.strip():
            break
        if line.startswith("  "):
            reported.append(line[2:])
    return reported


def _parse_reported_files(stdout: str) -> list[str]:
    return _parse_section_paths(stdout, upgrade_diff.CHANGED_HEADER)


def _parse_removed_files(stdout: str) -> list[str]:
    return _parse_section_paths(stdout, upgrade_diff.REMOVED_HEADER)


def _copy_kit_structure(src_kit: Path, dst_repo: Path) -> None:
    """Copy committed structure paths from KIT_ROOT into a synthetic repo.

    Never copies anything under `your-life/` or `.git/`.
    """
    for rel in upgrade_diff.STRUCTURE:
        src = src_kit / rel
        dst = dst_repo / rel
        if not src.exists():
            continue
        if src.is_dir():
            if dst.exists():
                shutil.rmtree(dst, onerror=_remove_readonly)
            shutil.copytree(
                src,
                dst,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
            )
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)


def _write_fictional_corpus(repo: Path) -> None:
    """Populate repo/your-life/ with schema-valid fictional corpus files."""
    _write_lf(
        repo / "your-life" / "vision.md",
        (
            "---\n"
            "status: active\n"
            "horizon: 5y\n"
            "created: 2026-03-01\n"
            "last_reviewed: 2026-03-14\n"
            "ended_on:\n"
            "supersedes:\n"
            "---\n\n"
            "# Vision — Fictional Woodshop & Craft\n\n"
            "Build quiet, durable tools and finish one honest piece per season.\n"
        ),
    )
    _write_lf(
        repo / "your-life" / "principles" / "core" / "clarity-over-speed.md",
        (
            "---\n"
            'title: "Clarity over speed"\n'
            "status: active\n"
            "kind: revealed\n"
            "domain: core\n"
            "confidence: high\n"
            "serves: [vision]\n"
            "created: 2026-03-01\n"
            "last_reviewed: 2026-03-14\n"
            "ended_on:\n"
            "supersedes:\n"
            "---\n\n"
            "## Why\n"
            "Rushing a cut costs twice the wood and twice the afternoon.\n\n"
            "## Evidence\n"
            "- 2026-03-10 Slowed down to measure the fictional bench mortises twice; zero rework.\n\n"
            "## Falsification\n"
            "If careful prep causes missed seasonal deadlines three times in a row, revise.\n\n"
            "## Tensions\n"
            "Can drift into perfectionism when a rough prototype would teach faster.\n"
        ),
    )
    _write_lf(
        repo / "your-life" / "goals" / "finish-fictional-bench.md",
        (
            "---\n"
            'title: "Finish the fictional joinery bench"\n'
            "status: active\n"
            "horizon: 1y\n"
            "serves: [principle:clarity-over-speed]\n"
            "created: 2026-03-02\n"
            "target_date: 2026-10-01\n"
            "last_reviewed: 2026-03-14\n"
            "ended_on:\n"
            "---\n\n"
            "## Success criteria (falsifiable)\n"
            "- [ ] Bench top laminated flat within 1mm across full fictional span.\n"
            "- [ ] Leg vise mounted and tested on a practice tenon.\n"
        ),
    )
    _write_lf(
        repo / "your-life" / "journal" / "2026-03-14.md",
        (
            "---\n"
            "date: 2026-03-14\n"
            "tier: daily\n"
            "---\n\n"
            "Fictional log entry: planed the maple slab — clean shavings, steady pace.\n"
        ),
    )
    # Sensitive draft with explicit CRLF bytes + UTF-8 punctuation to verify
    # exact raw-byte preservation across platforms.
    sensitive = repo / "your-life" / ".sensitive" / "private-draft.md"
    sensitive.parent.mkdir(parents=True, exist_ok=True)
    sensitive.write_bytes(
        "Fictional sensitive note — keep byte-for-byte untouched!\r\nSecond line.\r\n".encode(
            "utf-8"
        )
    )


class TestStructurePathGuard(unittest.TestCase):
    def test_default_structure_excludes_corpus_and_includes_executable_contract(self) -> None:
        self.assertIsNone(upgrade_diff.validate_structure_paths(upgrade_diff.STRUCTURE))
        for required in (
            "templates",
            "steering",
            "personas",
            ".claude",
            "scripts",
            "schemas",
            ".github",
            ".gitignore",
            ".pre-commit-config.yaml",
            "FIRST-WEEKLY-REVIEW.md",
            "UPGRADING.md",
            "examples",
        ):
            self.assertIn(required, upgrade_diff.STRUCTURE)

    def test_hard_guard_rejects_your_life_variants(self) -> None:
        forbidden = [
            "your-life",
            "your-life/",
            "your-life/vision.md",
            r"your-life\vision.md",
            "./your-life/principles/core/x.md",
            "Your-Life/README.md",
            "your-life/.sensitive/raw.md",
        ]
        for bad_path in forbidden:
            with self.subTest(bad_path=bad_path):
                self.assertEqual(
                    upgrade_diff.validate_structure_paths(["templates", bad_path]),
                    upgrade_diff.REFUSE_CORPUS_MSG,
                )
                out, err = io.StringIO(), io.StringIO()
                rc = upgrade_diff.run_upgrade_diff(
                    "upstream/main",
                    structure=("templates", bad_path),
                    stdout=out,
                    stderr=err,
                )
                self.assertEqual(rc, 2)
                self.assertIn("refusing: your-life is your corpus", err.getvalue())
                self.assertEqual(out.getvalue(), "")

    def test_parse_name_status_z_handles_add_modify_delete_rename_copy(self) -> None:
        raw = "\0".join(
            [
                "A",
                "FIRST-WEEKLY-REVIEW.md",
                "M",
                "scripts/validate.py",
                "D",
                "scripts/deprecated.py",
                "R100",
                "personas/_template.md",
                "templates/persona-template.md",
                "C100",
                "templates/goal.md",
                "templates/goal-copy.md",
                "",
            ]
        )
        updated, removed = upgrade_diff.parse_name_status_z(raw)
        self.assertEqual(
            updated,
            [
                "FIRST-WEEKLY-REVIEW.md",
                "scripts/validate.py",
                "templates/goal-copy.md",
                "templates/persona-template.md",
            ],
        )
        self.assertEqual(
            removed,
            [
                "personas/_template.md",
                "scripts/deprecated.py",
            ],
        )


class TestUpgradeDiffCore(unittest.TestCase):
    def setUp(self) -> None:
        self.tmproot = Path(tempfile.mkdtemp(prefix="specself-upgrade-test-"))
        self.no_hooks = self.tmproot / "no-hooks"
        self.no_hooks.mkdir()
        self.upstream = self.tmproot / "upstream"
        self.fork = self.tmproot / "fork"
        self._build_base_fixture()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmproot, onerror=_remove_readonly)

    def _build_base_fixture(self) -> None:
        self.upstream.mkdir()
        _git(
            self.upstream,
            "init",
            "-q",
            "--initial-branch=main",
            f"--template={self.no_hooks}",
            no_hooks_dir=self.no_hooks,
        )
        for d in (
            "templates",
            "steering",
            "personas",
            ".claude",
            "scripts",
            "schemas",
            ".github",
            "examples",
        ):
            _write_lf(self.upstream / d / ".gitkeep", "synthetic fixture\n")
        for doc in (
            "AGENTS.md",
            "CLAUDE.md",
            "GETTING-STARTED.md",
            "README.md",
            "CHANGELOG.md",
            "UPGRADING.md",
            "EXTRACTION.md",
        ):
            _write_lf(self.upstream / doc, "# Synthetic fixture\n")

        shutil.copy2(UPGRADE_SCRIPT, self.upstream / "scripts" / "upgrade_diff.py")
        _write_lf(
            self.upstream / "templates" / "principle.md",
            "# Principle\n\n## Tensions\n",
        )
        _write_lf(
            self.upstream / "personas" / "_template.md",
            "# Historical persona template\n",
        )
        _write_lf(
            self.upstream / "scripts" / "validate.py",
            "# synthetic validator fixture\n",
        )
        _write_lf(
            self.upstream / "scripts" / "legacy_helper.py",
            "# to be removed upstream\n",
        )
        _write_lf(self.upstream / ".pre-commit-config.yaml", "repos: []\n")
        _write_lf(self.upstream / ".gitignore", "# synthetic ignore configuration\n")
        _write_lf(
            self.upstream / "your-life" / "principles" / "honesty.md",
            "# Synthetic honesty: initial\n",
        )

        _git(
            self.upstream,
            "add",
            "--",
            "templates",
            "steering",
            "personas",
            ".claude",
            "scripts",
            "schemas",
            ".github",
            "examples",
            ".gitignore",
            ".pre-commit-config.yaml",
            "AGENTS.md",
            "CLAUDE.md",
            "GETTING-STARTED.md",
            "README.md",
            "CHANGELOG.md",
            "UPGRADING.md",
            "EXTRACTION.md",
            "your-life/principles/honesty.md",
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.upstream,
            "commit",
            "-qm",
            "Synthetic starter kit",
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.tmproot,
            "clone",
            "-q",
            f"--template={self.no_hooks}",
            str(self.upstream),
            str(self.fork),
            no_hooks_dir=self.no_hooks,
        )
        _git(self.fork, "branch", "fixture-base", no_hooks_dir=self.no_hooks)
        _git(
            self.fork,
            "remote",
            "add",
            "upstream",
            str(self.upstream),
            no_hooks_dir=self.no_hooks,
        )
        _git(self.fork, "fetch", "-q", "upstream", no_hooks_dir=self.no_hooks)

    def _assert_no_corpus_paths(self, text: str) -> None:
        self.assertIsNone(
            CORPUS_PATH_LEAK_RE.search(text),
            f"Unexpected your-life/<path> leaked in output:\n{text}",
        )

    def test_unchanged_upstream_reports_up_to_date(self) -> None:
        res = _run_py(self.fork / "scripts" / "upgrade_diff.py", [], cwd=self.fork)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Up to date:", res.stdout)
        self._assert_no_corpus_paths(res.stdout + res.stderr)

    def test_diverged_fork_merge_base_diff_and_ref_selection(self) -> None:
        # Fork-only template edit + fork corpus edit
        _write_lf(self.fork / "templates" / "principle.md", "# Principle\n")
        _write_lf(
            self.fork / "your-life" / "principles" / "honesty.md",
            "# Synthetic honesty: fork\n",
        )
        _git(
            self.fork,
            "add",
            "--",
            "templates/principle.md",
            "your-life/principles/honesty.md",
            no_hooks_dir=self.no_hooks,
        )
        _git(self.fork, "commit", "-qm", "Synthetic fork edits", no_hooks_dir=self.no_hooks)

        # Upstream structure edits + upstream corpus edit
        _write_lf(
            self.upstream / "scripts" / "validate.py",
            "# synthetic validator fixture\n# upstream validator improvement\n",
        )
        _write_lf(
            self.upstream / ".pre-commit-config.yaml",
            "repos: []\n# upstream privacy improvement\n",
        )
        _write_lf(
            self.upstream / "your-life" / "principles" / "honesty.md",
            "# Synthetic honesty: upstream\n",
        )
        _git(
            self.upstream,
            "add",
            "--",
            "scripts/validate.py",
            ".pre-commit-config.yaml",
            "your-life/principles/honesty.md",
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.upstream,
            "commit",
            "-qm",
            "Synthetic upstream executable contract edits",
            no_hooks_dir=self.no_hooks,
        )
        _git(self.fork, "fetch", "-q", "upstream", no_hooks_dir=self.no_hooks)

        default_res = _run_py(self.fork / "scripts" / "upgrade_diff.py", [], cwd=self.fork)
        self.assertEqual(default_res.returncode, 0, default_res.stderr)
        reported = _parse_reported_files(default_res.stdout)
        self.assertEqual(reported, [".pre-commit-config.yaml", "scripts/validate.py"])
        self.assertEqual(_parse_removed_files(default_res.stdout), [])
        self.assertNotIn("templates/principle.md", default_res.stdout)
        self.assertNotIn("WARNING (private mode)", default_res.stdout)
        self.assertNotIn("WARNING (local edits on retired paths)", default_res.stdout)
        self._assert_no_corpus_paths(default_res.stdout + default_res.stderr)

        # Explicit upstream/main output matches default byte-for-byte
        explicit_res = _run_py(
            self.fork / "scripts" / "upgrade_diff.py",
            ["upstream/main"],
            cwd=self.fork,
        )
        self.assertEqual(explicit_res.returncode, 0, explicit_res.stderr)
        self.assertEqual(explicit_res.stdout, default_res.stdout)

        # Explicit shared ancestor overrides upstream/main
        base_res = _run_py(
            self.fork / "scripts" / "upgrade_diff.py",
            ["fixture-base"],
            cwd=self.fork,
        )
        self.assertEqual(base_res.returncode, 0, base_res.stderr)
        self.assertIn("Up to date:", base_res.stdout)

    def test_rename_delete_local_edit_warning_and_private_gitignore_warning(self) -> None:
        # Upstream renames personas/_template.md -> templates/persona-template.md,
        # deletes scripts/legacy_helper.py, adds FIRST-WEEKLY-REVIEW.md, and edits .gitignore.
        _git(
            self.upstream,
            "mv",
            "personas/_template.md",
            "templates/persona-template.md",
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.upstream,
            "rm",
            "-q",
            "scripts/legacy_helper.py",
            no_hooks_dir=self.no_hooks,
        )
        _write_lf(
            self.upstream / "FIRST-WEEKLY-REVIEW.md",
            "# First Weekly Review\n",
        )
        _write_lf(
            self.upstream / ".gitignore",
            "# synthetic ignore configuration\nsynthetic-cache/\n",
        )
        _git(
            self.upstream,
            "add",
            "--",
            "FIRST-WEEKLY-REVIEW.md",
            ".gitignore",
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.upstream,
            "commit",
            "-qm",
            "Synthetic upstream rename, delete, guide add, and gitignore update",
            no_hooks_dir=self.no_hooks,
        )
        _git(self.fork, "fetch", "-q", "upstream", no_hooks_dir=self.no_hooks)

        # Public mode, untouched retired files: no local-edit or private warnings
        pub_res = _run_py(
            self.fork / "scripts" / "upgrade_diff.py",
            ["upstream/main"],
            cwd=self.fork,
        )
        self.assertEqual(pub_res.returncode, 0, pub_res.stderr)
        self.assertEqual(
            _parse_reported_files(pub_res.stdout),
            [".gitignore", "FIRST-WEEKLY-REVIEW.md", "templates/persona-template.md"],
        )
        self.assertEqual(
            _parse_removed_files(pub_res.stdout),
            ["personas/_template.md", "scripts/legacy_helper.py"],
        )
        self.assertIn("git rm -- <path>", pub_res.stdout)
        self.assertNotIn("WARNING (local edits on retired paths)", pub_res.stdout)
        self.assertNotIn("WARNING (private mode)", pub_res.stdout)

        # Now locally modify a retired path AND enable private mode marker
        _write_lf(
            self.fork / "personas" / "_template.md",
            "# Historical persona template\nLocal custom fork edit!\n",
        )
        _write_lf(self.fork / ".specself-allow-corpus", "")

        warn_res = _run_py(
            self.fork / "scripts" / "upgrade_diff.py",
            ["upstream/main"],
            cwd=self.fork,
        )
        self.assertEqual(warn_res.returncode, 0, warn_res.stderr)
        self.assertIn("WARNING (local edits on retired paths)", warn_res.stdout)
        self.assertIn("  personas/_template.md", warn_res.stdout)
        self.assertIn(
            "Review and migrate your local edits before running `git rm -- <path>`.",
            warn_res.stdout,
        )
        self.assertIn("WARNING (private mode)", warn_res.stdout)
        self.assertIn("python scripts/set_privacy_mode.py --private", warn_res.stdout)
        self._assert_no_corpus_paths(warn_res.stdout + warn_res.stderr)

    def test_detects_ci_schema_gitignore_and_works_from_subdirectory(self) -> None:
        _write_lf(
            self.upstream / ".github" / "workflows" / "validate.yml",
            "name: synthetic fixture\n",
        )
        _write_lf(
            self.upstream / "schemas" / "fixture.schema.yaml",
            "type: object\n",
        )
        _write_lf(
            self.upstream / ".gitignore",
            "# synthetic ignore configuration\nsynthetic-cache/\n",
        )
        _git(
            self.upstream,
            "add",
            "--",
            ".github/workflows/validate.yml",
            "schemas/fixture.schema.yaml",
            ".gitignore",
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.upstream,
            "commit",
            "-qm",
            "Synthetic upstream CI and schema edits",
            no_hooks_dir=self.no_hooks,
        )
        _git(self.fork, "fetch", "-q", "upstream", no_hooks_dir=self.no_hooks)

        # Run from nested scripts/ directory to verify repo-root resolution
        res = _run_py(
            self.fork / "scripts" / "upgrade_diff.py",
            ["upstream/main"],
            cwd=self.fork / "scripts",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        reported = _parse_reported_files(res.stdout)
        self.assertEqual(
            reported,
            [
                ".github/workflows/validate.yml",
                ".gitignore",
                "schemas/fixture.schema.yaml",
            ],
        )
        self._assert_no_corpus_paths(res.stdout + res.stderr)

    def test_unrelated_histories_exit_2_and_missing_ref_exits_1(self) -> None:
        unrelated = self.tmproot / "unrelated"
        unrelated.mkdir()
        _git(
            unrelated,
            "init",
            "-q",
            "--initial-branch=main",
            f"--template={self.no_hooks}",
            no_hooks_dir=self.no_hooks,
        )
        _git(
            unrelated,
            "commit",
            "-qm",
            "Synthetic unrelated history",
            "--allow-empty",
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.fork,
            "fetch",
            "-q",
            str(unrelated),
            "main:fixture-unrelated",
            no_hooks_dir=self.no_hooks,
        )

        unrel_res = _run_py(
            self.fork / "scripts" / "upgrade_diff.py",
            ["fixture-unrelated"],
            cwd=self.fork,
        )
        self.assertEqual(unrel_res.returncode, 2)
        self.assertIn("merge base", unrel_res.stderr)
        self.assertIn("common ancestor", unrel_res.stderr)

        missing_res = _run_py(
            self.fork / "scripts" / "upgrade_diff.py",
            ["fixture-missing-ref"],
            cwd=self.fork,
        )
        self.assertEqual(missing_res.returncode, 1)
        self.assertIn("Can't find 'fixture-missing-ref'", missing_res.stderr)


class TestOlderKitUpgradeSafetyRehearsal(unittest.TestCase):
    """End-to-end upgrade rehearsal from a synthetic v0.4.0-style fork to HEAD."""

    def setUp(self) -> None:
        self.tmproot = Path(tempfile.mkdtemp(prefix="specself-upgrade-rehearsal-"))
        self.no_hooks = self.tmproot / "no-hooks"
        self.no_hooks.mkdir()
        self.upstream = self.tmproot / "upstream"
        self.fork = self.tmproot / "fork"

    def tearDown(self) -> None:
        shutil.rmtree(self.tmproot, onerror=_remove_readonly)

    def _seed_v040_upstream_and_fork(self) -> None:
        self.upstream.mkdir()
        _git(
            self.upstream,
            "init",
            "-q",
            "--initial-branch=main",
            f"--template={self.no_hooks}",
            no_hooks_dir=self.no_hooks,
        )
        for d in (
            "templates",
            "steering",
            "personas",
            ".claude/hooks",
            ".claude/skills/upgrade",
            "scripts",
            "schemas",
            ".github/workflows",
            "examples",
        ):
            (self.upstream / d).mkdir(parents=True, exist_ok=True)
        for d in (
            "your-life/principles/core",
            "your-life/goals",
            "your-life/journal",
            "your-life/reviews",
        ):
            (self.upstream / d).mkdir(parents=True, exist_ok=True)
            _write_lf(self.upstream / d / ".gitkeep", "")

        shutil.copy2(
            KIT_ROOT / "templates" / "principle.md",
            self.upstream / "templates" / "principle.md",
        )
        shutil.copy2(KIT_ROOT / ".gitignore", self.upstream / ".gitignore")
        _write_lf(
            self.upstream / ".claude" / "settings.json",
            '{"hooks": {"PreToolUse": [{"hooks": [{"type": "command", "command": "bash .claude/hooks/guard-corpus-commit-hook.sh"}]}]}}\n',
        )
        _write_lf(
            self.upstream / ".pre-commit-config.yaml",
            "repos:\n  - repo: local\n    hooks:\n      - id: specself-guard\n        entry: bash .claude/hooks/guard-corpus-commit.sh\n",
        )
        _write_lf(
            self.upstream / ".github" / "workflows" / "validate.yml",
            "name: validate\non: [push, pull_request]\njobs:\n  validate:\n    runs-on: ubuntu-latest\n",
        )
        _write_lf(
            self.upstream / "scripts" / "validate.py",
            "#!/usr/bin/env python3\n# Synthetic v0.4.0 validator placeholder\n",
        )
        _write_lf(
            self.upstream / "UPGRADING.md",
            "# Upgrading (synthetic v0.4.0)\n",
        )
        for doc in (
            "AGENTS.md",
            "CLAUDE.md",
            "GETTING-STARTED.md",
            "README.md",
            "CHANGELOG.md",
            "EXTRACTION.md",
        ):
            _write_lf(self.upstream / doc, f"# {doc} (synthetic v0.4.0)\n")
        _write_lf(
            self.upstream / "your-life" / "README.md",
            "# your-life (synthetic v0.4.0)\n",
        )
        _write_lf(
            self.upstream / "your-life" / "principles" / "README.md",
            "# principles (synthetic v0.4.0)\n",
        )

        _git(self.upstream, "add", "-A", no_hooks_dir=self.no_hooks)
        _git(
            self.upstream,
            "commit",
            "-qm",
            "Synthetic v0.4.0 starter baseline",
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.tmproot,
            "clone",
            "-q",
            f"--template={self.no_hooks}",
            str(self.upstream),
            str(self.fork),
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.fork,
            "remote",
            "add",
            "upstream",
            str(self.upstream),
            no_hooks_dir=self.no_hooks,
        )

    def _apply_reported_and_removed(
        self,
        repo: Path,
        upstream_ref: str,
        reported: list[str],
        removed: list[str],
    ) -> None:
        for path in (*reported, *removed):
            self.assertFalse(
                upgrade_diff.is_corpus_path(path),
                f"Refusing to apply or remove corpus path: {path}",
            )
        if reported:
            _git(
                repo,
                "checkout",
                upstream_ref,
                "--",
                *reported,
                no_hooks_dir=self.no_hooks,
            )
        if removed:
            _git(
                repo,
                "rm",
                "-f",
                "--ignore-unmatch",
                "--",
                *removed,
                no_hooks_dir=self.no_hooks,
            )

    def _advance_upstream_to_head(self, *, mutate_upstream_corpus: bool = True) -> None:
        _copy_kit_structure(KIT_ROOT, self.upstream)
        if mutate_upstream_corpus:
            _write_lf(
                self.upstream / "your-life" / "README.md",
                "# your-life (upstream HEAD update — must NOT touch fork)\n",
            )
        _git(self.upstream, "add", "-A", no_hooks_dir=self.no_hooks)
        _git(
            self.upstream,
            "commit",
            "-qm",
            "Synthetic upstream upgrade to current HEAD",
            no_hooks_dir=self.no_hooks,
        )
        _git(self.fork, "fetch", "-q", "upstream", no_hooks_dir=self.no_hooks)

    def test_v040_style_public_fork_upgrade_to_head_preserves_corpus_byte_for_byte(
        self,
    ) -> None:
        self._seed_v040_upstream_and_fork()

        custom_template = (
            (self.fork / "templates" / "principle.md").read_text(encoding="utf-8")
            + "\n## Local Fork Notes\nKeep this fork-specific section intact.\n"
        )
        _write_lf(self.fork / "templates" / "principle.md", custom_template)
        _write_lf(
            self.fork / "your-life" / "principles" / "README.md",
            "# principles — committed local fork note\n",
        )
        _git(
            self.fork,
            "add",
            "templates/principle.md",
            "your-life/principles/README.md",
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.fork,
            "commit",
            "-qm",
            "Fork customization and committed local note",
            no_hooks_dir=self.no_hooks,
        )

        _write_lf(
            self.fork / "your-life" / "README.md",
            "# your-life — local uncommitted fork edits must survive upgrade\n",
        )
        _write_fictional_corpus(self.fork)

        self._advance_upstream_to_head(mutate_upstream_corpus=True)
        before_corpus = _snapshot_tree(self.fork / "your-life")

        diff_res = _run_py(UPGRADE_SCRIPT, ["upstream/main"], cwd=self.fork)
        self.assertEqual(diff_res.returncode, 0, diff_res.stderr)
        self.assertIsNone(
            CORPUS_PATH_LEAK_RE.search(diff_res.stdout + diff_res.stderr),
            f"Corpus path leaked into upgrade diff:\n{diff_res.stdout}",
        )

        reported = _parse_reported_files(diff_res.stdout)
        removed = _parse_removed_files(diff_res.stdout)
        self.assertGreater(len(reported), 5, diff_res.stdout)
        for expected_path in (
            "FIRST-WEEKLY-REVIEW.md",
            "scripts/upgrade_diff.py",
            "scripts/validate.py",
            "scripts/guard_corpus_commit.py",
            "scripts/mcp-config.py",
            ".claude/settings.json",
            ".github/workflows/validate.yml",
        ):
            self.assertIn(expected_path, reported)
        self.assertNotIn("templates/principle.md", reported)

        self._apply_reported_and_removed(self.fork, "upstream/main", reported, removed)

        after_corpus = _snapshot_tree(self.fork / "your-life")
        self.assertEqual(set(after_corpus.keys()), set(before_corpus.keys()))
        for rel_path, before_entry in before_corpus.items():
            self.assertEqual(
                after_corpus[rel_path],
                before_entry,
                f"your-life/{rel_path} changed during upgrade!",
            )

        self.assertEqual(
            (self.fork / "templates" / "principle.md").read_text(encoding="utf-8"),
            custom_template,
        )

        val_res = _run_py(
            self.fork / "scripts" / "validate.py",
            ["--corpus", "your-life"],
            cwd=self.fork,
        )
        self.assertEqual(val_res.returncode, 0, val_res.stdout + val_res.stderr)
        self.assertIn("OK: 4 file(s) validated in your-life, 0 error(s)", val_res.stdout)

        personas_res = _run_py(
            self.fork / "scripts" / "check_personas.py",
            [],
            cwd=self.fork,
        )
        self.assertEqual(personas_res.returncode, 0, personas_res.stdout + personas_res.stderr)

    def test_private_mode_fork_upgrade_preserves_committed_and_dirty_corpus_edits(
        self,
    ) -> None:
        self._seed_v040_upstream_and_fork()

        priv_res = _run_py(
            SET_PRIVACY_SCRIPT,
            ["--private", "--root", str(self.fork)],
            cwd=self.fork,
        )
        self.assertEqual(priv_res.returncode, 0, priv_res.stderr)
        _write_fictional_corpus(self.fork)
        _git(
            self.fork,
            "add",
            ".gitignore",
            ".specself-allow-corpus",
            "your-life/vision.md",
            "your-life/principles/core/clarity-over-speed.md",
            "your-life/goals/finish-fictional-bench.md",
            "your-life/journal/2026-03-14.md",
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.fork,
            "commit",
            "-qm",
            "Private fork commits fictional corpus",
            no_hooks_dir=self.no_hooks,
        )

        with (self.fork / "your-life" / "vision.md").open(
            "a", encoding="utf-8", newline="\n"
        ) as fh:
            fh.write("\nLocal uncommitted addendum — must survive upgrade.\n")
        _write_lf(
            self.fork / "your-life" / "journal" / "2026-03-15.md",
            "---\ndate: 2026-03-15\ntier: daily\n---\n\nUncommitted fictional reflection.\n",
        )

        _write_lf(
            self.upstream / "your-life" / "principles" / "upstream-conflict.md",
            "# Should never be proposed or copied into fork\n",
        )
        self._advance_upstream_to_head(mutate_upstream_corpus=True)

        before_corpus = _snapshot_tree(self.fork / "your-life")

        diff_res = _run_py(UPGRADE_SCRIPT, ["upstream/main"], cwd=self.fork)
        self.assertEqual(diff_res.returncode, 0, diff_res.stderr)
        reported = _parse_reported_files(diff_res.stdout)
        removed = _parse_removed_files(diff_res.stdout)
        self.assertTrue(reported, "Expected upstream structure changes to be reported")

        self._apply_reported_and_removed(self.fork, "upstream/main", reported, removed)

        after_corpus = _snapshot_tree(self.fork / "your-life")
        self.assertEqual(set(after_corpus.keys()), set(before_corpus.keys()))
        self.assertNotIn("principles/upstream-conflict.md", after_corpus)
        for rel_path, before_entry in before_corpus.items():
            self.assertEqual(
                after_corpus[rel_path],
                before_entry,
                f"Private-mode fork your-life/{rel_path} changed during upgrade!",
            )

        val_res = _run_py(
            self.fork / "scripts" / "validate.py",
            ["--corpus", "your-life"],
            cwd=self.fork,
        )
        self.assertEqual(val_res.returncode, 0, val_res.stdout + val_res.stderr)
        self.assertIn("OK: 5 file(s) validated in your-life, 0 error(s)", val_res.stdout)


class TestHistoricalV040TagUpgradeRehearsal(unittest.TestCase):
    """Actual historical `v0.4.0` tag (`1a702cf5...`) -> current HEAD rehearsal.

    Exercises real Git rename history (`personas/_template.md` ->
    `templates/persona-template.md`, `.claude/agents/_template.md` ->
    `templates/agent-template.md`), `FIRST-WEEKLY-REVIEW.md` delivery and README
    link resolution, private-mode `.gitignore` warning + re-assertion, git
    status visibility of an untracked fictional journal entry in both modes,
    byte-for-byte corpus preservation, and post-upgrade `validate.py` +
    `check_personas.py` exit 0.
    """

    def setUp(self) -> None:
        self.tmproot = Path(tempfile.mkdtemp(prefix="specself-v040-rehearsal-"))
        self.no_hooks = self.tmproot / "no-hooks"
        self.no_hooks.mkdir()
        self.upstream = self.tmproot / "upstream"
        self.fork = self.tmproot / "fork"
        self._prepare_real_v040_upstream_and_fork()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmproot, onerror=_remove_readonly)

    def _prepare_real_v040_upstream_and_fork(self) -> None:
        # Confirm real tag v0.4.0 resolves to the expected historical commit in KIT_ROOT.
        tag_res = _git(
            KIT_ROOT,
            "rev-parse",
            "--verify",
            f"{HISTORICAL_V040_TAG}^{{commit}}",
            no_hooks_dir=self.no_hooks,
            check=False,
        )
        self.assertEqual(
            tag_res.returncode,
            0,
            (
                f"Historical tag '{HISTORICAL_V040_TAG}' not found in {KIT_ROOT}. "
                "Ensure full history is fetched (e.g. fetch-depth: 0 in CI)."
            ),
        )
        self.assertEqual(tag_res.stdout.strip(), HISTORICAL_V040_SHA)

        # Build an isolated upstream repo whose `main` points at current KIT_ROOT
        # working tree state committed on top of HEAD (or exact HEAD when clean),
        # preserving real commit ancestry back through v0.4.0.
        self.upstream.mkdir()
        _git(
            self.upstream,
            "init",
            "-q",
            "--initial-branch=main",
            f"--template={self.no_hooks}",
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.upstream,
            "fetch",
            "-q",
            str(KIT_ROOT),
            "HEAD",
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.upstream,
            "checkout",
            "-q",
            "-B",
            "main",
            "FETCH_HEAD",
            no_hooks_dir=self.no_hooks,
        )

        # Overlay current working-tree structure changes (so uncommitted local
        # edits during development are tested identically to committed CI runs).
        status_kit = _git(
            KIT_ROOT, "status", "--porcelain", no_hooks_dir=self.no_hooks
        ).stdout.strip()
        if status_kit:
            _copy_kit_structure(KIT_ROOT, self.upstream)
            _git(self.upstream, "add", "-A", no_hooks_dir=self.no_hooks)
            diff_cached = _git(
                self.upstream,
                "diff",
                "--cached",
                "--quiet",
                no_hooks_dir=self.no_hooks,
                check=False,
            )
            if diff_cached.returncode != 0:
                _git(
                    self.upstream,
                    "commit",
                    "-qm",
                    "Working-tree structure overlay for rehearsal",
                    no_hooks_dir=self.no_hooks,
                )

        # Clone into fork and check out the actual historical v0.4.0 commit.
        _git(
            self.tmproot,
            "clone",
            "-q",
            f"--template={self.no_hooks}",
            str(self.upstream),
            str(self.fork),
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.fork,
            "checkout",
            "-q",
            "-B",
            "main",
            HISTORICAL_V040_SHA,
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.fork,
            "remote",
            "add",
            "upstream",
            str(self.upstream),
            no_hooks_dir=self.no_hooks,
        )
        _git(self.fork, "fetch", "-q", "upstream", no_hooks_dir=self.no_hooks)

        merge_base = _git(
            self.fork,
            "merge-base",
            "HEAD",
            "upstream/main",
            no_hooks_dir=self.no_hooks,
        ).stdout.strip()
        self.assertEqual(merge_base, HISTORICAL_V040_SHA)

        # Pre-upgrade v0.4.0 state: legacy templates present, guide absent.
        self.assertTrue((self.fork / "personas" / "_template.md").is_file())
        self.assertTrue((self.fork / ".claude" / "agents" / "_template.md").is_file())
        self.assertFalse((self.fork / "FIRST-WEEKLY-REVIEW.md").exists())

    def _assert_readme_links_installed_guide(self) -> None:
        guide = self.fork / "FIRST-WEEKLY-REVIEW.md"
        self.assertTrue(guide.is_file(), "FIRST-WEEKLY-REVIEW.md was not installed")
        self.assertGreater(guide.stat().st_size, 0)
        readme = (self.fork / "README.md").read_text(encoding="utf-8")
        self.assertIn("FIRST-WEEKLY-REVIEW.md", readme)

    def test_real_v040_public_fork_upgrade_removes_renamed_templates_and_passes(
        self,
    ) -> None:
        # Populate fictional corpus + .sensitive/ + uncommitted local edit in your-life/
        _write_fictional_corpus(self.fork)
        _write_lf(
            self.fork / "your-life" / "README.md",
            "# your-life — local uncommitted public-fork edit\n",
        )

        # Verify untracked journal entry is ignored/hidden in public mode before upgrade
        before_status = _git(
            self.fork, "status", "--porcelain", no_hooks_dir=self.no_hooks
        ).stdout
        self.assertNotIn("your-life/journal/2026-03-14.md", before_status)

        before_corpus = _snapshot_tree(self.fork / "your-life")

        # Run upgrade_diff.py against upstream/main
        diff_res = _run_py(UPGRADE_SCRIPT, ["upstream/main"], cwd=self.fork)
        self.assertEqual(diff_res.returncode, 0, diff_res.stderr)
        self.assertIsNone(
            CORPUS_PATH_LEAK_RE.search(diff_res.stdout + diff_res.stderr),
            f"Corpus path leaked into upgrade diff:\n{diff_res.stdout}",
        )
        self.assertNotIn("WARNING (private mode)", diff_res.stdout)
        self.assertNotIn("WARNING (local edits on retired paths)", diff_res.stdout)

        updated = _parse_reported_files(diff_res.stdout)
        removed = _parse_removed_files(diff_res.stdout)
        self.assertIn("FIRST-WEEKLY-REVIEW.md", updated)
        self.assertIn("templates/persona-template.md", updated)
        self.assertIn("templates/agent-template.md", updated)
        self.assertIn("scripts/check_personas.py", updated)
        self.assertIn("scripts/upgrade_diff.py", updated)
        self.assertIn("personas/_template.md", removed)
        self.assertIn(".claude/agents/_template.md", removed)
        self.assertIn("git rm -- <path>", diff_res.stdout)
        for path in (*updated, *removed):
            self.assertFalse(upgrade_diff.is_corpus_path(path))

        # Apply documented checkout + removal commands
        _git(
            self.fork,
            "checkout",
            "upstream/main",
            "--",
            *updated,
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.fork,
            "rm",
            "--",
            *removed,
            no_hooks_dir=self.no_hooks,
        )

        # Retired templates gone; guide installed and linked from README
        self.assertFalse((self.fork / "personas" / "_template.md").exists())
        self.assertFalse((self.fork / ".claude" / "agents" / "_template.md").exists())
        self.assertTrue((self.fork / "templates" / "persona-template.md").is_file())
        self.assertTrue((self.fork / "templates" / "agent-template.md").is_file())
        self._assert_readme_links_installed_guide()

        # Byte-for-byte corpus preservation (every file & SHA-256 identical)
        after_corpus = _snapshot_tree(self.fork / "your-life")
        self.assertEqual(set(after_corpus.keys()), set(before_corpus.keys()))
        for rel_path, before_entry in before_corpus.items():
            self.assertEqual(
                after_corpus[rel_path],
                before_entry,
                f"Public v0.4.0 upgrade altered your-life/{rel_path}!",
            )

        # Fictional untracked journal remains ignored/hidden in public mode after upgrade
        after_status = _git(
            self.fork, "status", "--porcelain", no_hooks_dir=self.no_hooks
        ).stdout
        self.assertNotIn("your-life/journal/2026-03-14.md", after_status)
        ignore_check = _git(
            self.fork,
            "check-ignore",
            "-q",
            "your-life/journal/2026-03-14.md",
            no_hooks_dir=self.no_hooks,
            check=False,
        )
        self.assertEqual(ignore_check.returncode, 0)

        # Post-upgrade validate.py and check_personas.py MUST both pass (exit 0)
        val_res = _run_py(
            self.fork / "scripts" / "validate.py",
            ["--corpus", "your-life"],
            cwd=self.fork,
        )
        self.assertEqual(val_res.returncode, 0, val_res.stdout + val_res.stderr)
        self.assertIn("OK: 4 file(s) validated in your-life, 0 error(s)", val_res.stdout)

        personas_res = _run_py(
            self.fork / "scripts" / "check_personas.py",
            [],
            cwd=self.fork,
        )
        self.assertEqual(personas_res.returncode, 0, personas_res.stdout + personas_res.stderr)

    def test_real_v040_private_fork_upgrade_warns_gitignore_and_passes(
        self,
    ) -> None:
        # Switch v0.4.0 fork to private mode and commit fictional corpus files
        priv_init = _run_py(
            SET_PRIVACY_SCRIPT,
            ["--private", "--root", str(self.fork)],
            cwd=self.fork,
        )
        self.assertEqual(priv_init.returncode, 0, priv_init.stderr)
        _write_fictional_corpus(self.fork)
        _git(
            self.fork,
            "add",
            ".gitignore",
            ".specself-allow-corpus",
            "your-life/vision.md",
            "your-life/principles/core/clarity-over-speed.md",
            "your-life/goals/finish-fictional-bench.md",
            "your-life/journal/2026-03-14.md",
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.fork,
            "commit",
            "-qm",
            "Private v0.4.0 fork commits fictional corpus",
            no_hooks_dir=self.no_hooks,
        )

        # Add uncommitted local edits to committed corpus + README + new untracked journal entry
        with (self.fork / "your-life" / "vision.md").open(
            "a", encoding="utf-8", newline="\n"
        ) as fh:
            fh.write("\nLocal uncommitted private-fork edit — must survive upgrade.\n")
        _write_lf(
            self.fork / "your-life" / "README.md",
            "# your-life — local uncommitted private-fork README edit\n",
        )
        _write_lf(
            self.fork / "your-life" / "journal" / "2026-03-15.md",
            "---\ndate: 2026-03-15\ntier: daily\n---\n\nUncommitted fictional journal entry.\n",
        )

        before_status = _git(
            self.fork, "status", "--porcelain", no_hooks_dir=self.no_hooks
        ).stdout
        self.assertIn("?? your-life/journal/2026-03-15.md", before_status)

        before_corpus = _snapshot_tree(self.fork / "your-life")

        # Run upgrade_diff.py against upstream/main
        diff_res = _run_py(UPGRADE_SCRIPT, ["upstream/main"], cwd=self.fork)
        self.assertEqual(diff_res.returncode, 0, diff_res.stderr)
        self.assertIsNone(
            CORPUS_PATH_LEAK_RE.search(diff_res.stdout + diff_res.stderr),
            f"Corpus path leaked into upgrade diff:\n{diff_res.stdout}",
        )
        self.assertIn("WARNING (private mode):", diff_res.stdout)
        self.assertIn("python scripts/set_privacy_mode.py --private", diff_res.stdout)

        updated = _parse_reported_files(diff_res.stdout)
        removed = _parse_removed_files(diff_res.stdout)
        self.assertIn("FIRST-WEEKLY-REVIEW.md", updated)
        self.assertIn(".gitignore", updated)
        self.assertIn("personas/_template.md", removed)
        self.assertIn(".claude/agents/_template.md", removed)
        for path in (*updated, *removed):
            self.assertFalse(upgrade_diff.is_corpus_path(path))

        # Apply documented checkout + removal commands
        _git(
            self.fork,
            "checkout",
            "upstream/main",
            "--",
            *updated,
            no_hooks_dir=self.no_hooks,
        )
        _git(
            self.fork,
            "rm",
            "--",
            *removed,
            no_hooks_dir=self.no_hooks,
        )

        # Re-run private mode as instructed by the upgrade warning
        reassert_res = _run_py(
            self.fork / "scripts" / "set_privacy_mode.py",
            ["--private", "--root", str(self.fork)],
            cwd=self.fork,
        )
        self.assertEqual(reassert_res.returncode, 0, reassert_res.stderr)

        # Retired templates gone; guide installed and linked from README
        self.assertFalse((self.fork / "personas" / "_template.md").exists())
        self.assertFalse((self.fork / ".claude" / "agents" / "_template.md").exists())
        self._assert_readme_links_installed_guide()

        # Byte-for-byte corpus preservation across all files
        after_corpus = _snapshot_tree(self.fork / "your-life")
        self.assertEqual(set(after_corpus.keys()), set(before_corpus.keys()))
        for rel_path, before_entry in before_corpus.items():
            self.assertEqual(
                after_corpus[rel_path],
                before_entry,
                f"Private v0.4.0 upgrade altered your-life/{rel_path}!",
            )

        # Untracked fictional journal entry is visible in git status again after reasserting private mode
        after_status = _git(
            self.fork, "status", "--porcelain", no_hooks_dir=self.no_hooks
        ).stdout
        self.assertIn("?? your-life/journal/2026-03-15.md", after_status)
        ignore_check = _git(
            self.fork,
            "check-ignore",
            "-q",
            "your-life/journal/2026-03-15.md",
            no_hooks_dir=self.no_hooks,
            check=False,
        )
        self.assertEqual(ignore_check.returncode, 1)

        # Post-upgrade validate.py and check_personas.py MUST both pass (exit 0)
        val_res = _run_py(
            self.fork / "scripts" / "validate.py",
            ["--corpus", "your-life"],
            cwd=self.fork,
        )
        self.assertEqual(val_res.returncode, 0, val_res.stdout + val_res.stderr)
        self.assertIn("OK: 5 file(s) validated in your-life, 0 error(s)", val_res.stdout)

        personas_res = _run_py(
            self.fork / "scripts" / "check_personas.py",
            [],
            cwd=self.fork,
        )
        self.assertEqual(personas_res.returncode, 0, personas_res.stdout + personas_res.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
