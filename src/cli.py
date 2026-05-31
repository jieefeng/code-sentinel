"""CLI entry point for Code Sentinel."""

import os
import sys
import webbrowser
from pathlib import Path

import click
from dotenv import load_dotenv

# Load .env file from project root
load_dotenv(Path(__file__).parent.parent / ".env")

from .github_client import GitHubClient
from .context_slicer import ContextSlicer
from .llm_analyzer import LLMAnalyzer
from .report_generator import ReportGenerator


@click.group()
def cli():
    """Code Sentinel - AI-powered PR Review Assistant for Java code analysis."""
    pass


@cli.command()
@click.argument("pr_url")
@click.option("--token", envvar="GITHUB_TOKEN", help="GitHub personal access token")
@click.option("--api-key", envvar="LLM_API_KEY", help="LLM API key")
@click.option("--api-url", envvar="LLM_API_URL", help="LLM API endpoint URL")
@click.option("--model", envvar="LLM_MODEL", default="qwen3.6-35b-a3b", help="LLM model name")
@click.option("--output", default="report.html", help="Output HTML file path")
@click.option("--open-browser/--no-open-browser", default=True, help="Open report in browser")
def review(pr_url: str, token: str, api_key: str, api_url: str, model: str, output: str, open_browser: bool):
    """Review a GitHub Pull Request.

    PR_URL: GitHub PR URL (e.g., https://github.com/owner/repo/pull/123)
    """
    # Validate required parameters
    if not api_key:
        click.echo("Error: LLM_API_KEY is required. Set it via environment variable or --api-key option.")
        sys.exit(1)

    if not api_url:
        click.echo("Error: LLM_API_URL is required. Set it via environment variable or --api-url option.")
        sys.exit(1)

    try:
        # Parse PR URL
        click.echo(f"Analyzing PR: {pr_url}")
        github_client = GitHubClient(token=token)
        owner, repo, pr_number = github_client.parse_pr_url(pr_url)
        click.echo(f"Repository: {owner}/{repo}, PR #{pr_number}")

        # Get PR info
        click.echo("Fetching PR information...")
        pr_info = github_client.get_pr_info(owner, repo, pr_number)
        click.echo(f"PR Title: {pr_info.title}")

        # Get file changes
        click.echo("Fetching file changes...")
        changes = github_client.get_pr_files(owner, repo, pr_number)
        click.echo(f"Found {len(changes)} Java files to analyze")

        if not changes:
            click.echo("No Java files found in this PR.")
            return

        # Get file contents and slice context
        context_slicer = ContextSlicer()
        all_slices = []

        head_sha = github_client.get_pr_head_sha(owner, repo, pr_number)

        for change in changes:
            click.echo(f"Processing {change.filename}...")

            # Get full file content
            try:
                content = github_client.get_file_content(owner, repo, change.filename, head_sha)
                change.content = content
            except Exception as e:
                click.echo(f"  Warning: Could not fetch file content: {e}")
                continue

            # Slice context
            slices = context_slicer.slice_file(change)
            all_slices.extend(slices)
            click.echo(f"  Extracted {len(slices)} context slices")

        click.echo(f"Total context slices: {len(all_slices)}")

        # Analyze with LLM
        click.echo("Analyzing code with LLM...")
        llm_analyzer = LLMAnalyzer(api_key=api_key, api_url=api_url, model=model)
        result = llm_analyzer.analyze(all_slices, pr_info.title, pr_info.description)

        click.echo(f"Found {len(result.issues)} issues")

        # Generate report
        click.echo("Generating HTML report...")
        report_generator = ReportGenerator()
        report_path = report_generator.save_report(result, output)
        click.echo(f"Report saved to: {report_path}")

        # Open in browser
        if open_browser:
            webbrowser.open(f"file://{report_path.absolute()}")

        click.echo("Review completed!")

    except ValueError as e:
        click.echo(f"Error: {e}")
        sys.exit(1)
    except Exception as e:
        click.echo(f"Error: {e}")
        sys.exit(1)


def main():
    """Main entry point."""
    cli()


if __name__ == "__main__":
    main()
