#!/usr/bin/env python3
"""Fixture tests for arch-check.py (strictly topology-agnostic)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "arch-check.py"


def run_cli(config: Path, mode: str, as_json: bool = True) -> tuple[int, dict | str, str]:
    cmd = [sys.executable, str(SCRIPT), "--config", str(config), mode]
    if as_json:
        cmd.append("--json")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if as_json and proc.stdout.strip():
        try:
            return proc.returncode, json.loads(proc.stdout), proc.stderr
        except json.JSONDecodeError:
            pass
    return proc.returncode, proc.stdout, proc.stderr


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class ArchCheckFixtureTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.code = self.root / "code"
        self.docs = self.root / "docs_repo"
        self.code.mkdir()
        self.docs.mkdir()
        self.config_path = self.docs / "docs" / "architecture" / "arch-check.json"
        self._build_clean_fixture()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _base_config(self) -> dict:
        return {
            "config_version": 1,
            "repos": {
                "code": "../../../code",
                "docs": "../..",
            },
            "languages": {
                "kotlin": {
                    "extensions": [".kt"],
                    "exclude_globs": ["**/build/**"],
                    "resolver": "package",
                    "package_regex": r"^package\s+([\w.]+)",
                    "root_package": "com.example",
                    "import_regexes": [r"^import\s+([\w.*]+)"],
                    "virtual_packages": {
                        "com.example.ui.resources": {
                            "block": "ui/resources",
                            "kind": "ui_foundation",
                            "is_api": True,
                        }
                    },
                },
                "cpp": {
                    "extensions": [".h", ".cpp"],
                    "exclude_globs": ["**/build/**"],
                    "resolver": "include",
                    "import_regexes": [r'^\s*#include\s+([<"][^>"]+[>"])'],
                    "include_roots": ["native"],
                },
            },
            "kinds": [
                {
                    "name": "domain",
                    "repo": "code",
                    "language": "kotlin",
                    "globs": ["core/src/**/kotlin/com/example/domain/**"],
                    "block_regex": r"com/example/(?P<block>domain/[^/]+)/",
                    "has_api_dir": False,
                    "may_import_kinds": ["domain"],
                    "forbidden_imports": [r"^kotlinx\.coroutines\.", r"^android\."],
                },
                {
                    "name": "service_api",
                    "repo": "code",
                    "language": "kotlin",
                    "globs": ["core/src/**/kotlin/com/example/services/*/api/**"],
                    "block_regex": r"com/example/(?P<block>services/[^/]+)/api/",
                    "has_api_dir": True,
                    "is_api": True,
                    "may_import_kinds": ["domain", "service_api"],
                },
                {
                    "name": "service_impl",
                    "repo": "code",
                    "language": "kotlin",
                    "globs": ["core/src/**/kotlin/com/example/services/*/impl/**"],
                    "block_regex": r"com/example/(?P<block>services/[^/]+)/impl/",
                    "has_api_dir": True,
                    "is_api": False,
                    "may_import_kinds": ["domain", "service_api"],
                },
                {
                    "name": "ui_foundation",
                    "repo": "code",
                    "language": "kotlin",
                    "globs": ["ui/src/**/kotlin/com/example/ui/{theme,markers}/**"],
                    "block_regex": r"com/example/(?P<block>ui/[^/]+)/",
                    "has_api_dir": False,
                    "may_import_kinds": ["domain"],
                },
                {
                    "name": "ui_screen",
                    "repo": "code",
                    "language": "kotlin",
                    "globs": ["ui/src/**/kotlin/com/example/ui/*/**"],
                    "block_regex": r"com/example/(?P<block>ui/[^/]+)/",
                    "has_api_dir": False,
                    "may_import_kinds": ["domain", "ui_foundation", "service_api"],
                    "may_import_same_kind_other_block": False,
                },
                {
                    "name": "shell",
                    "repo": "code",
                    "language": "kotlin",
                    "globs": ["app/src/**/kotlin/com/example/**"],
                    "block_regex": r"^(?P<block>app)/",
                    "has_api_dir": False,
                    "may_import_kinds": ["*"],
                    "can_wire_impl": True,
                },
                {
                    "name": "native_api",
                    "repo": "code",
                    "language": "cpp",
                    "globs": ["native/api/**"],
                    "block_regex": r"^(?P<block>native)/",
                    "has_api_dir": True,
                    "is_api": True,
                    "may_import_kinds": [],
                    "forbidden_imports": [r"^<jni\.h>$"],
                },
                {
                    "name": "native_dsp",
                    "repo": "code",
                    "language": "cpp",
                    "globs": ["native/dsp/**"],
                    "block_regex": r"^(?P<block>native)/",
                    "has_api_dir": True,
                    "is_api": False,
                    "may_import_kinds": [],
                    "forbidden_imports": [r"^<jni\.h>$", r"^<oboe/", r"^<android/", r"^<thread>$", r"^<mutex>$"],
                },
                {
                    "name": "native_jni",
                    "repo": "code",
                    "language": "cpp",
                    "globs": ["native/jni/**"],
                    "block_regex": r"^(?P<block>native)/",
                    "has_api_dir": True,
                    "is_api": False,
                    "may_import_kinds": ["native_api"],
                },
                {
                    "name": "native_impl",
                    "repo": "code",
                    "language": "cpp",
                    "globs": ["native/{core,io}/**"],
                    "block_regex": r"^(?P<block>native)/",
                    "has_api_dir": True,
                    "is_api": False,
                    "may_import_kinds": ["native_api", "native_dsp"],
                    "forbidden_imports": [r"^<jni\.h>$"],
                },
            ],
            "exemptions": [
                {
                    "glob": "**/AllocRigTests.kt",
                    "can_wire_impl": True,
                    "may_import_kinds": ["service_impl"],
                }
            ],
            "cards": {
                "repo": "docs",
                "code_repo": "code",
                "card_globs": ["docs/architecture/cards/*.md"],
                "disjoint_ignore_cards": ["kotlin.md"],
                "rules_dir": ".claude/rules",
                "size_caps": {
                    "docs/architecture/digest.md": 128,
                    "docs/architecture/cards/*.md": 512,
                },
                "watched_globs": ["docs/architecture/system.md"],
            },
            "baseline_file": None,
        }

    def _build_clean_fixture(self) -> None:
        write(self.config_path, json.dumps(self._base_config(), indent=2))
        # Kotlin files
        write(
            self.code / "core/src/commonMain/kotlin/com/example/domain/math/Mode.kt",
            "package com.example.domain.math\nenum class Mode { Fast, Slow }\n",
        )
        write(
            self.code / "core/src/commonMain/kotlin/com/example/services/alpha/api/AlphaApi.kt",
            "package com.example.services.alpha.api\nimport com.example.domain.math.Mode.Fast\ninterface AlphaApi\n",
        )
        write(
            self.code / "core/src/commonMain/kotlin/com/example/services/alpha/impl/AlphaImpl.kt",
            "package com.example.services.alpha.impl\nimport com.example.services.alpha.api.AlphaApi\nclass AlphaImpl : AlphaApi\n",
        )
        write(
            self.code / "core/src/commonMain/kotlin/com/example/services/beta/api/BetaApi.kt",
            "package com.example.services.beta.api\nimport com.example.services.alpha.api.AlphaApi\ninterface BetaApi\n",
        )
        write(
            self.code / "ui/src/commonMain/kotlin/com/example/ui/theme/Theme.kt",
            "package com.example.ui.theme\nobject Theme\n",
        )
        write(
            self.code / "ui/src/commonMain/kotlin/com/example/ui/home/HomeScreen.kt",
            "package com.example.ui.home\nimport com.example.ui.theme.Theme\nimport com.example.ui.resources.Res\nimport com.example.services.alpha.api.AlphaApi\nclass HomeScreen\n",
        )
        # Named allocation rig importing service_impl
        write(
            self.code / "ui/src/commonTest/kotlin/com/example/ui/home/AllocRigTests.kt",
            "package com.example.ui.home\nimport com.example.services.alpha.impl.AlphaImpl\nclass AllocRigTests\n",
        )
        # Root-package shell file wiring impl
        write(
            self.code / "app/src/main/kotlin/com/example/AppShell.kt",
            "package com.example\nimport com.example.services.alpha.impl.AlphaImpl\nimport com.example.ui.home.HomeScreen\nclass AppShell\n",
        )
        # Build output excluded
        write(
            self.code / "app/build/generated/Ignored.kt",
            "package com.example.ignored\nclass Ignored\n",
        )
        # C++ files
        write(self.code / "native/api/native.h", "#pragma once\n#include <stdint.h>\n")
        write(self.code / "native/dsp/kernel.h", "#pragma once\n#include <cmath>\n")
        write(self.code / "native/core/engine.cpp", '#include "api/native.h"\n#include "dsp/kernel.h"\n')
        write(self.code / "native/jni/bridge.cpp", '#include <jni.h>\n#include "api/native.h"\n')

        # Docs / cards
        write(self.docs / "docs/architecture/digest.md", "# Digest\nShort.\n")
        write(
            self.docs / "docs/architecture/cards/domain.md",
            "---\npaths:\n  - \"**/domain/**\"\n---\n# Domain rules\n",
        )
        write(
            self.docs / "docs/architecture/cards/ui.md",
            "---\npaths:\n  - \"ui/**\"\n---\n# UI rules\n",
        )
        write(
            self.docs / "docs/architecture/cards/kotlin.md",
            "---\npaths:\n  - \"**/*.kt\"\n---\n# Kotlin rules\n",
        )

    def test_clean_fixture_passes_all(self) -> None:
        rc, data, err = run_cli(self.config_path, "all")
        self.assertEqual(rc, 0, msg=f"stderr={err}, data={data}")
        self.assertEqual(data["violations"], [])

    def test_cross_block_import_past_api_dir_fails(self) -> None:
        write(
            self.code / "core/src/commonMain/kotlin/com/example/services/beta/api/BetaApi.kt",
            "package com.example.services.beta.api\nimport com.example.services.alpha.impl.AlphaImpl\ninterface BetaApi\n",
        )
        rc, data, _ = run_cli(self.config_path, "deps")
        self.assertEqual(rc, 1)
        rules = [v["rule"] for v in data["violations"]]
        self.assertIn("api-boundary", rules)

    def test_direction_break_and_peer_screen_fail(self) -> None:
        write(
            self.code / "core/src/commonMain/kotlin/com/example/domain/math/Mode.kt",
            "package com.example.domain.math\nimport com.example.services.alpha.api.AlphaApi\nenum class Mode { Fast }\n",
        )
        write(
            self.code / "ui/src/commonMain/kotlin/com/example/ui/settings/SettingsScreen.kt",
            "package com.example.ui.settings\nimport com.example.ui.home.HomeScreen\nclass SettingsScreen\n",
        )
        rc, data, _ = run_cli(self.config_path, "deps")
        self.assertEqual(rc, 1)
        dir_files = {v["file"] for v in data["violations"] if v["rule"] == "direction"}
        self.assertIn("core/src/commonMain/kotlin/com/example/domain/math/Mode.kt", dir_files)
        self.assertIn("ui/src/commonMain/kotlin/com/example/ui/settings/SettingsScreen.kt", dir_files)

    def test_cycle_fails(self) -> None:
        write(
            self.code / "core/src/commonMain/kotlin/com/example/services/alpha/api/AlphaApi.kt",
            "package com.example.services.alpha.api\nimport com.example.services.beta.api.BetaApi\ninterface AlphaApi\n",
        )
        rc, data, _ = run_cli(self.config_path, "deps")
        self.assertEqual(rc, 1)
        self.assertTrue(any(v["rule"] == "cycle" for v in data["violations"]))

    def test_forbidden_headers_and_imports_fail(self) -> None:
        # <jni.h> outside native/jni/
        write(self.code / "native/core/engine.cpp", '#include <jni.h>\n#include "api/native.h"\n')
        # Oboe & thread header in native/dsp/
        write(self.code / "native/dsp/kernel.h", "#pragma once\n#include <oboe/Oboe.h>\n#include <thread>\n")
        # Coroutines in domain
        write(
            self.code / "core/src/commonMain/kotlin/com/example/domain/math/Mode.kt",
            "package com.example.domain.math\nimport kotlinx.coroutines.Job\nenum class Mode { Fast }\n",
        )
        rc, data, _ = run_cli(self.config_path, "deps")
        self.assertEqual(rc, 1)
        forb = [(v["file"], v["detail"]) for v in data["violations"] if v["rule"] == "forbidden-import"]
        files = {f for f, _ in forb}
        self.assertIn("native/core/engine.cpp", files)
        self.assertIn("native/dsp/kernel.h", files)
        self.assertIn("core/src/commonMain/kotlin/com/example/domain/math/Mode.kt", files)

    def test_uncovered_file_fails_cover(self) -> None:
        write(self.code / "core/src/commonMain/kotlin/com/example/orphan/Orphan.kt", "package com.example.orphan\nclass Orphan\n")
        # Importing an uncovered package must not falsely resolve to root_package shell.
        write(
            self.code / "ui/src/commonMain/kotlin/com/example/ui/home/HomeScreen.kt",
            "package com.example.ui.home\nimport com.example.orphan.Orphan\nclass HomeScreen\n",
        )
        rc, data, _ = run_cli(self.config_path, "cover")
        self.assertEqual(rc, 1)
        self.assertEqual(data["violations"][0]["rule"], "uncovered-file")
        self.assertIn("Orphan.kt", data["violations"][0]["file"])
        rc_deps, data_deps, _ = run_cli(self.config_path, "deps")
        self.assertEqual(rc_deps, 0, msg=f"unexpected deps failure on uncovered package: {data_deps}")

    def test_cards_overlap_empty_size_cap_and_dangling_symlink(self) -> None:
        # Overlapping card with ui.md
        write(
            self.docs / "docs/architecture/cards/ui-extra.md",
            "---\npaths:\n  - \"ui/src/**/home/**\"\n---\n# Overlap\n",
        )
        # Empty card
        write(
            self.docs / "docs/architecture/cards/ghost.md",
            "---\npaths:\n  - \"does/not/exist/**\"\n---\n# Ghost\n",
        )
        # Oversized digest
        write(self.docs / "docs/architecture/digest.md", "x" * 200)
        # Dangling symlink in .claude/rules
        rules_dir = self.docs / ".claude/rules"
        rules_dir.mkdir(parents=True)
        os.symlink("../../docs/architecture/cards/missing.md", rules_dir / "broken.md")

        rc, data, _ = run_cli(self.config_path, "cards")
        self.assertEqual(rc, 1)
        rules = {v["rule"] for v in data["violations"]}
        self.assertEqual(rules, {"overlapping-cards", "empty-card", "size-cap", "dangling-symlink"})

    def test_stale_watch_diff_reports_and_exits_zero(self) -> None:
        env = {**os.environ, "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "t@e", "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "t@e"}
        subprocess.run(["git", "-C", str(self.code), "init", "-q"], check=True, env=env)
        subprocess.run(["git", "-C", str(self.code), "add", "."], check=True, env=env)
        subprocess.run(["git", "-C", str(self.code), "commit", "-q", "-m", "base"], check=True, env=env)
        base_sha = subprocess.check_output(["git", "-C", str(self.code), "rev-parse", "--short", "HEAD"], text=True).strip()

        write(
            self.docs / "docs/architecture/system.md",
            f"---\nchecked: {base_sha}\nwatch:\n  - \"native/api/**\"\n---\n# System\n",
        )
        rc, data, _ = run_cli(self.config_path, "stale")
        self.assertEqual(rc, 0)
        self.assertEqual(data["stale"], [])

        # Modify watched file and commit
        write(self.code / "native/api/native.h", "#pragma once\n#include <stdint.h>\nint version(void);\n")
        subprocess.run(["git", "-C", str(self.code), "add", "native/api/native.h"], check=True, env=env)
        subprocess.run(["git", "-C", str(self.code), "commit", "-q", "-m", "bump api"], check=True, env=env)

        rc, data, _ = run_cli(self.config_path, "stale")
        self.assertEqual(rc, 0)
        self.assertEqual(len(data["stale"]), 1)
        self.assertEqual(data["stale"][0]["status"], "stale")
        self.assertEqual(data["stale"][0]["changed"], ["native/api/native.h"])

    def test_unsupported_config_version_exits_two(self) -> None:
        cfg = self._base_config()
        cfg["config_version"] = 99
        write(self.config_path, json.dumps(cfg))
        rc, _, err = run_cli(self.config_path, "deps", as_json=False)
        self.assertEqual(rc, 2)
        self.assertIn("config_version", err)

    def test_baseline_file_slot_suppresses_known_violation(self) -> None:
        write(self.code / "core/src/commonMain/kotlin/com/example/orphan/Orphan.kt", "package com.example.orphan\nclass Orphan\n")
        rc, data, _ = run_cli(self.config_path, "cover")
        self.assertEqual(rc, 1)
        key = data["violations"][0]["key"]

        baseline = self.docs / "docs/architecture/baseline.json"
        write(baseline, json.dumps([key]))
        cfg = self._base_config()
        cfg["baseline_file"] = "baseline.json"
        write(self.config_path, json.dumps(cfg))

        rc2, data2, _ = run_cli(self.config_path, "cover")
        self.assertEqual(rc2, 0)
        self.assertEqual(data2["violations"], [])
        self.assertEqual(data2["suppressed"], 1)

    def _add_map_extras(self) -> None:
        # The exemption rig's import is the only edge from ui/home to domain/math.
        write(
            self.code / "ui/src/commonTest/kotlin/com/example/ui/home/AllocRigTests.kt",
            "package com.example.ui.home\nimport com.example.domain.math.Mode\nclass AllocRigTests\n",
        )
        write(self.code / "core/src/commonMain/kotlin/com/example/orphan/Orphan.kt", "package com.example.orphan\nclass Orphan\n")

    def test_map_json_lists_blocks_kinds_api_and_edges(self) -> None:
        self._add_map_extras()
        rc, data, err = run_cli(self.config_path, "map")
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual(data["uncovered"], 1)
        # ui/resources is a virtual package: an edge target, not a block of the tree
        self.assertEqual(data["blocks"], [
            {"block": "app", "kinds": ["shell"], "files": 1, "has_api": False, "imports": ["services/alpha", "ui/home"]},
            {"block": "domain/math", "kinds": ["domain"], "files": 1, "has_api": False, "imports": []},
            {"block": "native", "kinds": ["native_api", "native_dsp", "native_impl", "native_jni"], "files": 4, "has_api": True, "imports": []},
            {"block": "services/alpha", "kinds": ["service_api", "service_impl"], "files": 2, "has_api": True, "imports": ["domain/math"]},
            {"block": "services/beta", "kinds": ["service_api"], "files": 1, "has_api": True, "imports": ["services/alpha"]},
            {"block": "ui/home", "kinds": ["ui_screen"], "files": 2, "has_api": False, "imports": ["domain/math", "services/alpha", "ui/resources", "ui/theme"]},
            {"block": "ui/theme", "kinds": ["ui_foundation"], "files": 1, "has_api": False, "imports": []},
        ])

    def test_map_text_prints_one_line_per_block(self) -> None:
        self._add_map_extras()
        rc, out, err = run_cli(self.config_path, "map", as_json=False)
        self.assertEqual(rc, 0, msg=err)
        self.assertEqual(out.splitlines(), [
            "app  kinds=shell  files=1  api=no  -> services/alpha, ui/home",
            "domain/math  kinds=domain  files=1  api=no  -> -",
            "native  kinds=native_api,native_dsp,native_impl,native_jni  files=4  api=yes  -> -",
            "services/alpha  kinds=service_api,service_impl  files=2  api=yes  -> domain/math",
            "services/beta  kinds=service_api  files=1  api=yes  -> services/alpha",
            "ui/home  kinds=ui_screen  files=2  api=no  -> domain/math, services/alpha, ui/resources, ui/theme",
            "ui/theme  kinds=ui_foundation  files=1  api=no  -> -",
            "uncovered: 1",
        ])


if __name__ == "__main__":
    unittest.main()
