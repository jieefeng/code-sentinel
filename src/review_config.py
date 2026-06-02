"""Review configuration loading from .code-sentinel.yaml."""

from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path
from typing import Optional

import yaml


@dataclass
class PathRule:
    """A rule for a specific file path pattern."""
    path: str
    focus: list[str] = field(default_factory=list)
    ignore: list[str] = field(default_factory=list)
    rule: str = ""


@dataclass
class ReviewConfig:
    """Review configuration loaded from .code-sentinel.yaml."""
    global_exclusions: list[str] = field(default_factory=list)
    path_rules: list[PathRule] = field(default_factory=list)
    confidence_threshold: int = 80

    @classmethod
    def load(cls, config_path: Optional[str] = None) -> "ReviewConfig":
        """Load configuration from YAML file.

        Args:
            config_path: Path to config file. If None, looks for
                        .code-sentinel.yaml in current directory.

        Returns:
            ReviewConfig instance. Returns defaults if file not found.
        """
        if config_path is None:
            config_path = ".code-sentinel.yaml"

        path = Path(config_path)
        if not path.exists():
            return cls()

        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        review_data = data.get("review", {})

        config = cls()
        config.global_exclusions = review_data.get("global_exclusions", [])
        config.confidence_threshold = review_data.get("confidence_threshold", 80)

        for rule_data in review_data.get("path_rules", []):
            rule = PathRule(
                path=rule_data.get("path", "*"),
                focus=_to_list(rule_data.get("focus", "")),
                ignore=_to_list(rule_data.get("ignore", "")),
                rule=rule_data.get("rule", ""),
            )
            config.path_rules.append(rule)

        return config

    def match_path(self, file_path: str) -> Optional[PathRule]:
        """Find the matching path rule for a file.

        Args:
            file_path: The file path to match.

        Returns:
            Matching PathRule or None.
        """
        for rule in self.path_rules:
            # Direct glob match
            if fnmatch(file_path, rule.path):
                return rule
            # Directory prefix match (e.g., "src/api/" matches "src/api/handler.py")
            if rule.path.endswith("/"):
                if file_path.startswith(rule.path):
                    return rule
            # ** prefix match
            if fnmatch(file_path, f"**/{rule.path}"):
                return rule
            # ** prefix for directory
            if rule.path.endswith("/") and fnmatch(file_path, f"**/{rule.path}*"):
                return rule
        return None

    def should_ignore(self, file_path: str, issue_description: str) -> bool:
        """Check if an issue should be ignored based on config.

        Args:
            file_path: The file path of the issue.
            issue_description: The issue description to check.

        Returns:
            True if the issue should be ignored.
        """
        desc_lower = issue_description.lower()

        # Check global exclusions
        for exclusion in self.global_exclusions:
            if exclusion.lower() in desc_lower:
                return True

        # Check path-specific rules
        rule = self.match_path(file_path)
        if rule:
            # If there's a specific rule (e.g., "only security"), check it
            if rule.rule:
                # Complex rules are handled by the caller, not here
                pass

            # Check path-specific ignore patterns
            for ignore_pattern in rule.ignore:
                if ignore_pattern.lower() in desc_lower:
                    return True

        return False


def _to_list(value) -> list[str]:
    """Convert a value to a list of strings."""
    if isinstance(value, list):
        return [str(v) for v in value]
    if isinstance(value, str):
        return [value] if value else []
    return []
