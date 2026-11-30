import re
import unittest
from pathlib import Path

import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
RULES_DIR = REPO_ROOT / ".agents" / "rules"
SKILLS_DIR = REPO_ROOT / ".agents" / "skills"

EXPECTED_QUANT_RULES = (
    "quant-no-lookahead-and-leakage.md",
    "quant-realistic-execution-and-costs.md",
    "quant-statistical-rigor.md",
    "quant-numerical-and-financial-integrity.md",
    "quant-data-time-integrity.md",
    "quant-strategy-separation.md",
    "quant-live-safety-and-parity.md",
)

EXPECTED_QUANT_SKILLS = (
    "market-data-audit",
    "market-regime-analysis",
    "signal-and-forecast-engineering",
    "alpha-hypothesis-design",
    "backtest-forensic-audit",
    "robustness-and-validation",
    "position-sizing-and-risk-engine",
    "portfolio-construction-and-correlation",
    "tearsheet-diagnostic-review",
    "pre-live-readiness-gate",
    "live-drift-and-postmortem",
)

EXPECTED_SUPPORT_FILES = (
    "alpha-hypothesis-design/resources/research_spec_template.md",
    "backtest-forensic-audit/references/red_flags_checklist.md",
    "robustness-and-validation/references/validation_thresholds.md",
    "position-sizing-and-risk-engine/references/sizing_models.md",
    "tearsheet-diagnostic-review/references/metric_benchmarks.md",
    "pre-live-readiness-gate/resources/go_no_go_checklist.md",
    "live-drift-and-postmortem/resources/postmortem_template.md",
)

MAX_RULE_LINES = 100
MAX_RULE_BYTES = 6 * 1024  # 6 KB strict target (also satisfies <= 8 KB plan criterion)
MAX_SINGLE_RULE_CAP_BYTES = 24 * 1024  # 24 KB platform cap per rule
MAX_SKILL_LINES = 160
MAX_SKILL_BYTES = 16 * 1024  # 16 KB per SKILL.md
MAX_AGGREGATE_RULES_TOKENS = 20_000

LOWERCASE_HYPHEN_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n(.*)\Z", re.DOTALL)
FENCED_CODE_RE = re.compile(r"```.*?```", re.DOTALL)
MARKDOWN_LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")

FORBIDDEN_REPO_PATTERNS = (
    ("quantsystem", re.compile(r"quantsystem", re.IGNORECASE)),
    ("ThreeLayerRiskEngine", re.compile(r"ThreeLayerRiskEngine", re.IGNORECASE)),
    ("RunValidationProtocolUseCase", re.compile(r"RunValidationProtocolUseCase", re.IGNORECASE)),
    ("RunBacktestUseCase", re.compile(r"RunBacktestUseCase", re.IGNORECASE)),
    ("RunPortfolioBacktestUseCase", re.compile(r"RunPortfolioBacktestUseCase", re.IGNORECASE)),
    ("backtest_cli.py", re.compile(r"backtest_cli\.py", re.IGNORECASE)),
    ("--validation-protocol", re.compile(r"--validation-protocol", re.IGNORECASE)),
    (
        "run_portfolio_trendfollowing_research.yaml",
        re.compile(r"run_portfolio_trendfollowing_research\.yaml", re.IGNORECASE),
    ),
    ("storage/candles/", re.compile(r"storage[/\\]candles[/\\]?", re.IGNORECASE)),
    ("run.yaml", re.compile(r"\brun\.yaml\b", re.IGNORECASE)),
    ("main.py", re.compile(r"\bmain\.py\b", re.IGNORECASE)),
    ("--data-audit", re.compile(r"--data-audit", re.IGNORECASE)),
    ("yfinance_fetcher", re.compile(r"yfinance_fetcher", re.IGNORECASE)),
    ("parquet_feed", re.compile(r"parquet_feed", re.IGNORECASE)),
    ("StrategyRegistry", re.compile(r"StrategyRegistry", re.IGNORECASE)),
    ("ReportRegistry", re.compile(r"ReportRegistry", re.IGNORECASE)),
)


def parse_frontmatter(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    match = FRONTMATTER_RE.match(text)
    if not match:
        raise AssertionError(f"{path.relative_to(REPO_ROOT)}: missing or malformed YAML frontmatter")
    metadata = yaml.safe_load(match.group(1))
    if not isinstance(metadata, dict):
        raise AssertionError(f"{path.relative_to(REPO_ROOT)}: YAML frontmatter must be a mapping")
    return metadata, match.group(2)


def iter_quant_customization_files() -> list[Path]:
    files = [RULES_DIR / name for name in EXPECTED_QUANT_RULES]
    for skill_name in EXPECTED_QUANT_SKILLS:
        skill_dir = SKILLS_DIR / skill_name
        if skill_dir.exists():
            files.extend(sorted(skill_dir.rglob("*.md")))
    return files


class QuantAgentCustomizationsTests(unittest.TestCase):
    def test_quant_rules_presence_frontmatter_size_and_structure(self) -> None:
        discovered = sorted(p.name for p in RULES_DIR.glob("quant-*.md"))
        self.assertEqual(
            discovered,
            sorted(EXPECTED_QUANT_RULES),
            "Discovered quant-*.md rules must match the 7 planned Quant Rules",
        )

        for rule_name in EXPECTED_QUANT_RULES:
            rule_path = RULES_DIR / rule_name
            with self.subTest(rule=rule_name):
                self.assertTrue(rule_path.is_file(), f"Missing rule file: {rule_path}")
                raw_text = rule_path.read_text(encoding="utf-8")
                size_bytes = rule_path.stat().st_size
                line_count = len(raw_text.splitlines())

                self.assertGreater(size_bytes, 0, f"Rule file is empty: {rule_name}")
                self.assertLessEqual(
                    line_count,
                    MAX_RULE_LINES,
                    f"{rule_name}: {line_count} lines exceeds limit {MAX_RULE_LINES}",
                )
                self.assertLessEqual(
                    size_bytes,
                    MAX_RULE_BYTES,
                    f"{rule_name}: {size_bytes} bytes exceeds strict limit {MAX_RULE_BYTES}",
                )

                metadata, body = parse_frontmatter(rule_path)
                self.assertEqual(
                    metadata.get("trigger"),
                    "model_decision",
                    f"{rule_name}: trigger must be 'model_decision' (never 'always_on')",
                )
                description = metadata.get("description")
                self.assertIsInstance(description, str, f"{rule_name}: description must be a string")
                self.assertGreaterEqual(
                    len(description.strip()),
                    20,
                    f"{rule_name}: description must be non-empty and descriptive",
                )

                self.assertTrue(body.strip(), f"{rule_name}: markdown body must not be empty")
                h1_headings = [line for line in body.splitlines() if line.startswith("# ")]
                h2_headings = [line for line in body.splitlines() if line.startswith("## ")]
                self.assertGreaterEqual(len(h1_headings), 1, f"{rule_name}: missing top-level '# ' heading")
                self.assertGreaterEqual(len(h2_headings), 2, f"{rule_name}: expected structured '## ' sections")
                self.assertRegex(
                    body,
                    r"\b(MUST|NEVER)\b",
                    f"{rule_name}: expected explicit MUST/NEVER normative rules",
                )

    def test_quant_skills_presence_frontmatter_size_and_structure(self) -> None:
        for skill_name in EXPECTED_QUANT_SKILLS:
            skill_dir = SKILLS_DIR / skill_name
            skill_md = skill_dir / "SKILL.md"
            with self.subTest(skill=skill_name):
                self.assertTrue(skill_dir.is_dir(), f"Missing skill directory: {skill_dir}")
                self.assertTrue(skill_md.is_file(), f"Missing SKILL.md: {skill_md}")

                raw_text = skill_md.read_text(encoding="utf-8")
                size_bytes = skill_md.stat().st_size
                line_count = len(raw_text.splitlines())

                self.assertGreater(size_bytes, 0, f"SKILL.md is empty: {skill_name}")
                self.assertLessEqual(
                    line_count,
                    MAX_SKILL_LINES,
                    f"{skill_name}/SKILL.md: {line_count} lines exceeds limit {MAX_SKILL_LINES}",
                )
                self.assertLessEqual(
                    size_bytes,
                    MAX_SKILL_BYTES,
                    f"{skill_name}/SKILL.md: {size_bytes} bytes exceeds limit {MAX_SKILL_BYTES}",
                )

                metadata, body = parse_frontmatter(skill_md)
                declared_name = metadata.get("name")
                self.assertEqual(
                    declared_name,
                    skill_name,
                    f"{skill_name}/SKILL.md: frontmatter name '{declared_name}' != folder '{skill_name}'",
                )
                self.assertRegex(
                    declared_name,
                    LOWERCASE_HYPHEN_RE,
                    f"{skill_name}/SKILL.md: name must be lowercase-hyphenated",
                )

                description = metadata.get("description")
                self.assertIsInstance(description, str, f"{skill_name}/SKILL.md: description must be a string")
                self.assertGreaterEqual(
                    len(description.strip()),
                    20,
                    f"{skill_name}/SKILL.md: description must be non-empty and descriptive",
                )

                self.assertTrue(body.strip(), f"{skill_name}/SKILL.md: markdown body must not be empty")
                h1_headings = [line for line in body.splitlines() if line.startswith("# ")]
                h2_headings = [line for line in body.splitlines() if line.startswith("## ")]
                self.assertGreaterEqual(len(h1_headings), 1, f"{skill_name}/SKILL.md: missing '# ' heading")
                self.assertGreaterEqual(len(h2_headings), 2, f"{skill_name}/SKILL.md: missing '## ' sections")

        for rel_support in EXPECTED_SUPPORT_FILES:
            support_path = SKILLS_DIR / rel_support
            with self.subTest(support_file=rel_support):
                self.assertTrue(support_path.is_file(), f"Missing support file: {rel_support}")
                self.assertGreater(
                    len(support_path.read_text(encoding="utf-8").strip()),
                    100,
                    f"Support file appears empty or incomplete: {rel_support}",
                )

    def test_quant_skills_include_self_discovery_and_gap_check(self) -> None:
        self_discovery_re = re.compile(
            r"(self[- ]?discovery|tự phát hiện|khảo sát codebase|khảo sát nhanh)",
            re.IGNORECASE,
        )
        gap_re = re.compile(r"(gap|khoảng trống|thiếu hụt|đối chiếu)", re.IGNORECASE)

        for skill_name in EXPECTED_QUANT_SKILLS:
            skill_md = SKILLS_DIR / skill_name / "SKILL.md"
            with self.subTest(skill=skill_name):
                _, body = parse_frontmatter(skill_md)
                self.assertRegex(
                    body,
                    self_discovery_re,
                    f"{skill_name}/SKILL.md: must include a Self-Discovery step",
                )
                self.assertRegex(
                    body,
                    gap_re,
                    f"{skill_name}/SKILL.md: Self-Discovery step must reference Gap analysis",
                )

    def test_relative_markdown_links_resolve_and_support_files_referenced(self) -> None:
        broken_links: list[str] = []
        referenced_support_paths: set[Path] = set()

        for skill_name in EXPECTED_QUANT_SKILLS:
            skill_dir = SKILLS_DIR / skill_name
            for md_file in sorted(skill_dir.rglob("*.md")):
                text_no_code = FENCED_CODE_RE.sub("", md_file.read_text(encoding="utf-8"))
                for match in MARKDOWN_LINK_RE.finditer(text_no_code):
                    target = match.group(1).strip()
                    if target.startswith(("http://", "https://", "mailto:", "#")):
                        continue
                    rel_target = target.split("#", 1)[0]
                    if not rel_target:
                        continue
                    resolved = (md_file.parent / rel_target).resolve()
                    if not resolved.exists():
                        broken_links.append(
                            f"{md_file.relative_to(REPO_ROOT)} -> {target} (resolved: {resolved})"
                        )
                    else:
                        if md_file.name == "SKILL.md":
                            referenced_support_paths.add(resolved)

        self.assertEqual(
            broken_links,
            [],
            "Found broken relative Markdown links:\n" + "\n".join(broken_links),
        )

        for rel_support in EXPECTED_SUPPORT_FILES:
            support_resolved = (SKILLS_DIR / rel_support).resolve()
            self.assertIn(
                support_resolved,
                referenced_support_paths,
                f"Support file {rel_support} is not linked from its parent SKILL.md",
            )

    def test_portability_zero_repo_coupling(self) -> None:
        files_to_scan = iter_quant_customization_files()
        self.assertEqual(
            len(files_to_scan),
            len(EXPECTED_QUANT_RULES) + len(EXPECTED_QUANT_SKILLS) + len(EXPECTED_SUPPORT_FILES),
            "Expected exactly 25 Quant customization files (7 rules + 11 SKILL.md + 7 support files)",
        )

        violations: list[str] = []
        for file_path in files_to_scan:
            content = file_path.read_text(encoding="utf-8")
            rel_path = file_path.relative_to(REPO_ROOT)
            for label, pattern in FORBIDDEN_REPO_PATTERNS:
                for match in pattern.finditer(content):
                    line_no = content.count("\n", 0, match.start()) + 1
                    violations.append(f"{rel_path}:{line_no} matched forbidden '{label}' ('{match.group(0)}')")

        self.assertEqual(
            violations,
            [],
            "Portability Gate FAILED — repo-specific references found:\n" + "\n".join(violations),
        )

    def test_context_budget_within_platform_limits(self) -> None:
        all_rule_files = sorted(RULES_DIR.glob("*.md"))
        self.assertGreaterEqual(len(all_rule_files), len(EXPECTED_QUANT_RULES))

        total_all_rules_bytes = 0
        total_all_rules_chars = 0
        for rule_path in all_rule_files:
            size_bytes = rule_path.stat().st_size
            self.assertLessEqual(
                size_bytes,
                MAX_SINGLE_RULE_CAP_BYTES,
                f"{rule_path.name}: {size_bytes} bytes exceeds 24 KB platform cap",
            )
            total_all_rules_bytes += size_bytes
            total_all_rules_chars += len(rule_path.read_text(encoding="utf-8"))

        total_skill_meta_bytes = 0
        total_skill_meta_chars = 0
        for skill_md in sorted(SKILLS_DIR.glob("*/SKILL.md")):
            metadata, _ = parse_frontmatter(skill_md)
            meta_line = f"{metadata.get('name', '')}: {metadata.get('description', '')}"
            total_skill_meta_bytes += len(meta_line.encode("utf-8"))
            total_skill_meta_chars += len(meta_line)

        combined_bytes = total_all_rules_bytes + total_skill_meta_bytes
        combined_chars = total_all_rules_chars + total_skill_meta_chars

        est_tokens_chars_div_4 = combined_chars / 4.0
        est_tokens_bytes_div_3 = combined_bytes / 3.0

        self.assertLess(
            est_tokens_chars_div_4,
            MAX_AGGREGATE_RULES_TOKENS,
            f"Estimated tokens (chars/4={est_tokens_chars_div_4:.0f}) exceed {MAX_AGGREGATE_RULES_TOKENS}",
        )
        self.assertLess(
            est_tokens_bytes_div_3,
            MAX_AGGREGATE_RULES_TOKENS,
            f"Conservative estimated tokens (bytes/3={est_tokens_bytes_div_3:.0f}) exceed {MAX_AGGREGATE_RULES_TOKENS}",
        )


if __name__ == "__main__":
    unittest.main()
