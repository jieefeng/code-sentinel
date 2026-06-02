"""Tests for review configuration loading."""

import os
import tempfile

import pytest
import yaml

from src.review_config import ReviewConfig, PathRule


class TestReviewConfigLoad:
    """Test ReviewConfig.load() method."""

    def test_load_valid_yaml(self, tmp_path):
        """Loads valid YAML configuration."""
        config_data = {
            "review": {
                "global_exclusions": ["代码格式化", "import 排序"],
                "confidence_threshold": 85,
                "path_rules": [
                    {
                        "path": "src/api/",
                        "focus": "输入校验、权限检查",
                        "ignore": "日志格式",
                    },
                ],
            }
        }
        config_file = tmp_path / ".code-sentinel.yaml"
        config_file.write_text(yaml.dump(config_data, allow_unicode=True), encoding="utf-8")

        config = ReviewConfig.load(str(config_file))
        assert config.global_exclusions == ["代码格式化", "import 排序"]
        assert config.confidence_threshold == 85
        assert len(config.path_rules) == 1
        assert config.path_rules[0].path == "src/api/"
        assert config.path_rules[0].focus == ["输入校验、权限检查"]
        assert config.path_rules[0].ignore == ["日志格式"]

    def test_load_missing_file(self):
        """Returns defaults when file doesn't exist."""
        config = ReviewConfig.load("/nonexistent/path/.code-sentinel.yaml")
        assert config.global_exclusions == []
        assert config.path_rules == []
        assert config.confidence_threshold == 80

    def test_load_empty_yaml(self, tmp_path):
        """Returns defaults for empty YAML."""
        config_file = tmp_path / ".code-sentinel.yaml"
        config_file.write_text("")

        config = ReviewConfig.load(str(config_file))
        assert config.global_exclusions == []
        assert config.path_rules == []
        assert config.confidence_threshold == 80

    def test_load_missing_review_section(self, tmp_path):
        """Returns defaults when review section is missing."""
        config_data = {"other_section": {"key": "value"}}
        config_file = tmp_path / ".code-sentinel.yaml"
        config_file.write_text(yaml.dump(config_data))

        config = ReviewConfig.load(str(config_file))
        assert config.global_exclusions == []
        assert config.confidence_threshold == 80

    def test_load_string_focus(self, tmp_path):
        """Handles focus as a string instead of list."""
        config_data = {
            "review": {
                "path_rules": [
                    {"path": "src/api/", "focus": "安全检查"},
                ],
            }
        }
        config_file = tmp_path / ".code-sentinel.yaml"
        config_file.write_text(yaml.dump(config_data, allow_unicode=True), encoding="utf-8")

        config = ReviewConfig.load(str(config_file))
        assert config.path_rules[0].focus == ["安全检查"]

    def test_load_with_rule_field(self, tmp_path):
        """Handles the rule field for complex rules."""
        config_data = {
            "review": {
                "path_rules": [
                    {"path": "src/legacy/", "rule": "只报安全漏洞和崩溃风险"},
                ],
            }
        }
        config_file = tmp_path / ".code-sentinel.yaml"
        config_file.write_text(yaml.dump(config_data, allow_unicode=True), encoding="utf-8")

        config = ReviewConfig.load(str(config_file))
        assert config.path_rules[0].rule == "只报安全漏洞和崩溃风险"


class TestReviewConfigMatchPath:
    """Test ReviewConfig.match_path() method."""

    def test_match_exact_path(self):
        """Matches exact path pattern."""
        config = ReviewConfig(path_rules=[
            PathRule(path="src/api/handler.py"),
        ])
        rule = config.match_path("src/api/handler.py")
        assert rule is not None
        assert rule.path == "src/api/handler.py"

    def test_match_glob_pattern(self):
        """Matches glob patterns."""
        config = ReviewConfig(path_rules=[
            PathRule(path="src/api/*.py"),
        ])
        assert config.match_path("src/api/handler.py") is not None
        assert config.match_path("src/api/models.py") is not None
        assert config.match_path("src/models/user.py") is None

    def test_match_directory_pattern(self):
        """Matches directory patterns with **."""
        config = ReviewConfig(path_rules=[
            PathRule(path="src/api/"),
        ])
        rule = config.match_path("src/api/handler.py")
        assert rule is not None

    def test_no_match(self):
        """Returns None when no rule matches."""
        config = ReviewConfig(path_rules=[
            PathRule(path="src/api/*.py"),
        ])
        assert config.match_path("tests/test_api.py") is None

    def test_multiple_rules_first_match(self):
        """Returns the first matching rule."""
        config = ReviewConfig(path_rules=[
            PathRule(path="src/api/*.py", focus=["安全"]),
            PathRule(path="src/*.py", focus=["通用"]),
        ])
        rule = config.match_path("src/api/handler.py")
        assert rule is not None
        assert rule.focus == ["安全"]


class TestReviewConfigShouldIgnore:
    """Test ReviewConfig.should_ignore() method."""

    def test_global_exclusion_match(self):
        """Ignores issues matching global exclusions."""
        config = ReviewConfig(
            global_exclusions=["代码格式化", "import 排序"],
        )
        assert config.should_ignore("test.py", "代码格式化不符合规范") is True
        assert config.should_ignore("test.py", "import 排序错误") is True

    def test_global_exclusion_no_match(self):
        """Doesn't ignore issues not matching global exclusions."""
        config = ReviewConfig(
            global_exclusions=["代码格式化"],
        )
        assert config.should_ignore("test.py", "可能存在空指针异常") is False

    def test_path_rule_ignore(self):
        """Ignores issues matching path-specific ignore rules."""
        config = ReviewConfig(
            path_rules=[
                PathRule(path="src/api/", ignore=["日志格式", "import 顺序"]),
            ],
        )
        # The should_ignore method checks if ignore patterns are in the description
        assert config.should_ignore("src/api/handler.py", "日志格式不统一") is True
        assert config.should_ignore("src/api/handler.py", "import 顺序错误") is True

    def test_path_rule_no_match(self):
        """Doesn't ignore issues not matching path rules."""
        config = ReviewConfig(
            path_rules=[
                PathRule(path="src/api/", ignore=["日志格式"]),
            ],
        )
        assert config.should_ignore("src/models/user.py", "日志格式不统一") is False

    def test_case_insensitive(self):
        """Matching is case-insensitive."""
        config = ReviewConfig(
            global_exclusions=["Linter"],
        )
        assert config.should_ignore("test.py", "Linter error") is True
        assert config.should_ignore("test.py", "linter warning") is True
        assert config.should_ignore("test.py", "LINTER issue") is True

    def test_no_config(self):
        """With empty config, nothing is ignored."""
        config = ReviewConfig()
        assert config.should_ignore("test.py", "任何问题") is False
