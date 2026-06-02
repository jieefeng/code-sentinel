"""CLI entry point for Code Sentinel."""

import sys
import threading
import webbrowser
from pathlib import Path

import click
from dotenv import load_dotenv

from .context_slicer import ContextSlicer
from .github_client import GitHubClient
from .llm_analyzer import LLMAnalyzer, MiniMaxLLMAnalyzer
from .models import ConfidenceThreshold
from .report_generator import ReportGenerator

# Load .env file from project root
load_dotenv(Path(__file__).parent.parent / ".env")


@click.group()
def cli():
    """Code Sentinel - AI-powered PR Review Assistant for Java code analysis."""
    pass


@cli.command()
@click.argument("pr_url")
@click.option("--token", envvar="GITHUB_TOKEN", help="GitHub personal access token")
@click.option("--provider", envvar="LLM_PROVIDER", default="minimax", type=click.Choice(["openai", "minimax"]), help="LLM provider")
@click.option("--api-key", envvar="LLM_API_KEY", help="LLM API key")
@click.option("--api-url", envvar="LLM_API_URL", help="LLM API endpoint URL")
@click.option("--model", envvar="LLM_MODEL", help="LLM model name")
@click.option("--output", default="report.html", help="Output HTML file path")
@click.option("--open-browser/--no-open-browser", default=True, help="Open report in browser")
@click.option("--confidence-high", default=0.8, help="Confidence threshold for HIGH severity issues")
@click.option("--confidence-medium", default=0.6, help="Confidence threshold for MEDIUM severity issues")
@click.option("--confidence-low", default=0.4, help="Confidence threshold for LOW severity issues")
@click.option("--confidence-info", default=0.2, help="Confidence threshold for INFO severity issues")
@click.option("--depth", default="basic", type=click.Choice(["basic", "full"]),
              help="Analysis depth: basic=slices only, full=call chain + PR intent")
def review(pr_url: str, token: str, provider: str, api_key: str, api_url: str, model: str, output: str, open_browser: bool, confidence_high: float, confidence_medium: float, confidence_low: float, confidence_info: float, depth: str):
    """Review a GitHub Pull Request.

    PR_URL: GitHub PR URL (e.g., https://github.com/owner/repo/pull/123)
    """
    # Validate required parameters
    import os
    if provider == "minimax":
        minimax_key = api_key or os.environ.get("MINIMAX_API_KEY")
        if not minimax_key:
            click.echo("Error: MINIMAX_API_KEY is required. Set it in .env or via --api-key.")
            sys.exit(1)
    else:
        if not api_key:
            click.echo("Error: LLM_API_KEY is required. Set it in .env or via --api-key.")
            sys.exit(1)
        if not api_url:
            click.echo("Error: LLM_API_URL is required. Set it in .env or via --api-url.")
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
        click.echo(f"Found {len(changes)} files to analyze")

        if not changes:
            click.echo("No supported files found in this PR.")
            return

        # Fetch file contents for all changes
        head_sha = github_client.get_pr_head_sha(owner, repo, pr_number)

        for change in changes:
            click.echo(f"Processing {change.filename}...")
            if not change.patch:
                click.echo(f"  Warning: No patch data for {change.filename}, skipping")
                continue
            try:
                content = github_client.get_file_content(owner, repo, change.filename, head_sha)
                change.content = content
            except Exception as e:
                click.echo(f"  Warning: Could not fetch file content: {e}")
                continue

        if depth == "full":
            click.echo("Building enriched context (full depth)...")
            from .context.builder import ContextBuilder
            from .context.providers.slice_provider import SliceProvider
            from .context.providers.call_chain import CallChainProvider
            from .context.providers.pr_intent import PRIntentProvider
            from .context.resolvers.github import GitHubAPIResolver

            resolver = GitHubAPIResolver(github_client, owner, repo, head_sha)
            context_builder = ContextBuilder(
                providers=[PRIntentProvider(), SliceProvider(), CallChainProvider()],
            )
            context = context_builder.build(changes, repo_path=f"{owner}/{repo}", resolver=resolver, pr_info=pr_info)
            click.echo(f"Context built ({len(context)} chars)")
            all_slices = None
        else:
            click.echo("Building basic context (slices only)...")
            context_slicer = ContextSlicer()
            all_slices = context_slicer.slice_files(changes)
            click.echo(f"Total context slices: {len(all_slices)}")
            context = None

        # Analyze with LLM
        click.echo("Analyzing code with LLM...")
        if provider == "minimax":
            minimax_key = api_key or os.environ.get("MINIMAX_API_KEY")
            minimax_model = model or os.environ.get("MINIMAX_MODEL", "MiniMax-Text-01")
            llm_analyzer = MiniMaxLLMAnalyzer(api_key=minimax_key, model=minimax_model, api_url=api_url)
            click.echo(f"Using MiniMax model: {llm_analyzer.model}")
        else:
            llm_analyzer = LLMAnalyzer(api_key=api_key, api_url=api_url, model=model)
            click.echo(f"Using OpenAI-compatible model: {llm_analyzer.model}")

        confidence_threshold = ConfidenceThreshold(
            high=confidence_high, medium=confidence_medium,
            low=confidence_low, info=confidence_info,
        )

        if context is not None:
            result = llm_analyzer.analyze_with_context(context, confidence_threshold)
        else:
            result = llm_analyzer.analyze(all_slices, pr_info.title, pr_info.description, confidence_threshold)

        click.echo(f"Found {len(result.issues)} issues")

        # Generate report
        click.echo("Generating HTML report...")
        report_generator = ReportGenerator()
        report_path = report_generator.save_report(result, output)
        click.echo(f"Report saved to: {report_path}")

        # Open in browser (non-blocking)
        if open_browser:
            url = f"file://{report_path.absolute()}"
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()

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
