"""HTML report generator for code review results."""

from pathlib import Path

from jinja2 import Template

from .models import ReviewResult, Severity


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Code Sentinel - PR Review Report</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://cdnjs.cloudflare.com/ajax/libs/prismjs/1.29.0/themes/prism-tomorrow.min.css" rel="stylesheet" />
    <script src="https://cdnjs.cloudflare.com/ajax/libs/prismjs/1.29.0/prism.min.js"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/prismjs/1.29.0/components/prism-java.min.js"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/prismjs/1.29.0/components/prism-diff.min.js"></script>
    <style>
        .severity-high { background-color: #fee2e2; color: #991b1b; }
        .severity-medium { background-color: #fef3c7; color: #92400e; }
        .severity-low { background-color: #dbeafe; color: #1e40af; }
        .severity-info { background-color: #f3f4f6; color: #374151; }
    </style>
</head>
<body class="bg-gray-50 min-h-screen">
    <div class="max-w-4xl mx-auto py-8 px-4">
        <h1 class="text-3xl font-bold text-gray-900 mb-8">Code Sentinel - PR Review Report</h1>

        <div class="bg-white rounded-lg shadow-md p-6 mb-8">
            <h2 class="text-xl font-semibold text-gray-800 mb-4">变更总结</h2>
            <p class="text-gray-700">{{ summary }}</p>
        </div>

        <div class="bg-white rounded-lg shadow-md p-6 mb-8">
            <h2 class="text-xl font-semibold text-gray-800 mb-4">问题统计</h2>
            <div class="grid grid-cols-4 gap-4">
                <div class="text-center p-4 rounded-lg severity-high">
                    <div class="text-2xl font-bold">{{ high_count }}</div>
                    <div class="text-sm">高风险</div>
                </div>
                <div class="text-center p-4 rounded-lg severity-medium">
                    <div class="text-2xl font-bold">{{ medium_count }}</div>
                    <div class="text-sm">中风险</div>
                </div>
                <div class="text-center p-4 rounded-lg severity-low">
                    <div class="text-2xl font-bold">{{ low_count }}</div>
                    <div class="text-sm">低风险</div>
                </div>
                <div class="text-center p-4 rounded-lg severity-info">
                    <div class="text-2xl font-bold">{{ info_count }}</div>
                    <div class="text-sm">信息</div>
                </div>
            </div>
        </div>

        <div class="space-y-6">
            {% for issue in issues %}
            <div class="bg-white rounded-lg shadow-md p-6" id="issue-{{ issue.id }}">
                <div class="flex items-center justify-between mb-4">
                    <h3 class="text-lg font-semibold text-gray-800">{{ issue.title }}</h3>
                    <div class="flex space-x-2">
                        <span class="px-3 py-1 rounded-full text-sm font-medium severity-{{ issue.severity|lower }}">
                            {{ issue.severity }}
                        </span>
                        <span class="px-3 py-1 rounded-full text-sm font-medium bg-gray-100 text-gray-700">
                            {{ issue.category }}
                        </span>
                    </div>
                </div>

                <p class="text-gray-700 mb-4">{{ issue.description }}</p>

                {% if issue.code_snippet %}
                <div class="traceability-section mb-4 border border-gray-200 rounded-lg overflow-hidden">
                    <div class="bg-gray-50 px-4 py-2 border-b border-gray-200 flex items-center gap-2">
                        <span class="text-gray-500 text-xs font-medium">📍 上下文</span>
                        {% if issue.function_name %}
                        <code class="bg-indigo-100 text-indigo-800 px-2 py-0.5 rounded text-xs font-medium">{{ issue.function_name }}</code>
                        {% endif %}
                        <span class="text-gray-400 text-xs ml-auto">{{ issue.location.file }}:{{ issue.location.start_line }}-{{ issue.location.end_line }}</span>
                    </div>
                    <div class="bg-gray-900 px-4 py-3 overflow-x-auto">
                        <pre class="text-sm leading-relaxed text-gray-300" style="margin:0;font-family:'Fira Code','Consolas',monospace;"><code>{{ issue.code_snippet }}</code></pre>
                    </div>
                    {% if issue.diff_hunk %}
                    <details class="border-t border-gray-200">
                        <summary class="bg-gray-50 px-4 py-2 cursor-pointer text-xs text-gray-500 font-medium select-none">
                            🔀 Diff 变更 <span class="text-gray-400">(点击展开)</span>
                        </summary>
                        <div class="bg-gray-900 px-4 py-3 overflow-x-auto">
                            <pre class="text-xs leading-relaxed text-gray-300" style="margin:0;font-family:'Fira Code','Consolas',monospace;"><code>{{ issue.diff_hunk }}</code></pre>
                        </div>
                    </details>
                    {% endif %}
                </div>
                {% endif %}

                <div class="bg-gray-50 rounded-lg p-4 mb-4">
                    <h4 class="text-sm font-semibold text-gray-600 mb-2">修复建议</h4>
                    <p class="text-gray-700">{{ issue.suggestion }}</p>
                </div>

                <div class="flex items-center justify-between text-sm text-gray-500">
                    <span>{{ issue.location.file }}:{{ issue.location.start_line }}-{{ issue.location.end_line }}</span>
                    <span>置信度: {{ "%.0f"|format(issue.confidence * 100) }}%</span>
                </div>
            </div>
            {% endfor %}
        </div>

        <div class="mt-8 text-center text-gray-500 text-sm">
            Generated by Code Sentinel
        </div>
    </div>
</body>
</html>
"""


class ReportGenerator:
    """Generate HTML reports from review results."""

    def __init__(self):
        """Initialize report generator."""
        self.template = Template(HTML_TEMPLATE)

    def generate_html(self, result: ReviewResult) -> str:
        """Generate HTML report from review result.

        Args:
            result: ReviewResult object.

        Returns:
            HTML string.
        """
        # Count issues by severity
        high_count = sum(1 for i in result.issues if i.severity == Severity.HIGH)
        medium_count = sum(1 for i in result.issues if i.severity == Severity.MEDIUM)
        low_count = sum(1 for i in result.issues if i.severity == Severity.LOW)
        info_count = sum(1 for i in result.issues if i.severity == Severity.INFO)

        return self.template.render(
            summary=result.summary,
            issues=result.issues,
            high_count=high_count,
            medium_count=medium_count,
            low_count=low_count,
            info_count=info_count,
        )

    def save_report(self, result: ReviewResult, output_path: str) -> Path:
        """Save HTML report to file.

        Args:
            result: ReviewResult object.
            output_path: Path to save the HTML file.

        Returns:
            Path to the saved file.
        """
        html = self.generate_html(result)
        path = Path(output_path)
        path.write_text(html, encoding="utf-8")
        return path
