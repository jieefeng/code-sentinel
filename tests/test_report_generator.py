"""Tests for report generator."""

from src.report_generator import ReportGenerator
from src.models import (
    ReviewResult,
    Issue,
    Severity,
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
                category="TRANSACTION",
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


def test_generate_html_with_traceability():
    """Test HTML report includes traceability section when code_snippet is present."""
    generator = ReportGenerator()

    result = ReviewResult(
        summary="测试总结",
        issues=[
            Issue(
                id="ISS-001",
                severity=Severity.HIGH,
                category="SECURITY",
                title="事务方法缺少回滚配置",
                description="updateOrderStatus 方法缺少 rollbackFor",
                suggestion="添加 rollbackFor = Exception.class",
                location=CodeLocation(file="OrderService.java", start_line=45, end_line=50),
                confidence=0.95,
                code_snippet="45  @Transactional\n46  public void updateOrderStatus(Long orderId, String status) {",
                function_name="OrderService.updateOrderStatus",
                diff_hunk="@@ -42,8 +42,10 @@\n+    @Transactional\n     public void updateOrderStatus(",
            )
        ],
    )

    html = generator.generate_html(result)
    # 溯源区域存在
    assert "OrderService.updateOrderStatus" in html
    assert "@Transactional" in html
    assert "Diff" in html
    # 代码片段存在
    assert "45  @Transactional" in html


def test_generate_html_without_traceability():
    """Test HTML report hides traceability section when code_snippet is empty."""
    generator = ReportGenerator()

    result = ReviewResult(
        summary="测试总结",
        issues=[
            Issue(
                id="ISS-001",
                severity=Severity.HIGH,
                category="SECURITY",
                title="测试问题",
                description="测试描述",
                suggestion="测试建议",
                location=CodeLocation(file="Test.java", start_line=10, end_line=20),
                confidence=0.95,
            )
        ],
    )

    html = generator.generate_html(result)
    # 溯源区域不应出现
    assert "traceability-section" not in html
