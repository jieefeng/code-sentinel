"""Tests for report generator."""

from src.report_generator import ReportGenerator
from src.models import (
    ReviewResult,
    Issue,
    Severity,
    Category,
    CodeLocation,
)


def test_generate_html():
    """Test HTML report generation."""
    generator = ReportGenerator()

    result = ReviewResult(
        summary="测试总结",
        issues=[
            Issue(
                id="ISS-001",
                severity=Severity.HIGH,
                category=Category.TRANSACTION,
                title="测试问题",
                description="测试描述",
                suggestion="测试建议",
                location=CodeLocation(file="Test.java", start_line=10, end_line=20),
                confidence=0.95,
            )
        ],
    )

    html = generator.generate_html(result)
    assert "Code Sentinel" in html
    assert "测试总结" in html
    assert "测试问题" in html
    assert "HIGH" in html


def test_generate_html_empty():
    """Test HTML report generation with no issues."""
    generator = ReportGenerator()

    result = ReviewResult(summary="无问题", issues=[])

    html = generator.generate_html(result)
    assert "无问题" in html
    assert "0" in html
