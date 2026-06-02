"""GitHub Webhook handler for Code Sentinel."""

import hashlib
import hmac
import logging
import os
import time
from typing import Optional

from fastapi import APIRouter, Request, BackgroundTasks, HTTPException

from src.github_client import GitHubClient
from src.context_slicer import ContextSlicer
from src.llm_analyzer import LLMAnalyzer
from src.confidence import score_issue, filter_by_threshold, ScoreResult
from src.review_config import ReviewConfig
from src.github_commenter import GitHubCommenter
from src.cost_tracker import calculate_cost, extract_token_usage
from src.models import ReviewResult

logger = logging.getLogger(__name__)

router = APIRouter()


def verify_signature(payload: bytes, signature: Optional[str], secret: str) -> bool:
    """Verify GitHub webhook signature.

    Args:
        payload: Raw request body.
        signature: X-Hub-Signature-256 header value.
        secret: Webhook secret.

    Returns:
        True if signature is valid.
    """
    if not signature:
        return False

    expected = "sha256=" + hmac.new(
        secret.encode("utf-8"),
        payload,
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(expected, signature)


async def process_pr_event(payload: dict):
    """Process a PR event in the background.

    Args:
        payload: GitHub webhook payload.
    """
    start_time = time.time()

    try:
        # Extract PR info
        pr = payload["pull_request"]
        owner = payload["repository"]["owner"]["login"]
        repo = payload["repository"]["name"]
        pr_number = pr["number"]
        pr_url = pr["html_url"]

        logger.info(f"Processing PR {owner}/{repo}#{pr_number}")

        # Get configuration
        github_token = os.environ.get("GITHUB_TOKEN", "")
        llm_api_key = os.environ.get("LLM_API_KEY", "")
        llm_provider = os.environ.get("LLM_PROVIDER", "minimax")
        llm_api_url = os.environ.get("LLM_API_URL", "")
        llm_model = os.environ.get("LLM_MODEL", "")

        # Initialize clients
        github_client = GitHubClient(token=github_token)
        slicer = ContextSlicer()
        analyzer = LLMAnalyzer(
            api_key=llm_api_key,
            provider=llm_provider,
            api_url=llm_api_url or None,
            model=llm_model or None,
        )
        commenter = GitHubCommenter(token=github_token)
        config = ReviewConfig.load()

        # Fetch PR data
        pr_info = github_client.get_pr_info(owner, repo, pr_number)
        file_changes = github_client.get_pr_files(owner, repo, pr_number)

        if not file_changes:
            logger.info(f"No file changes in PR {owner}/{repo}#{pr_number}")
            return

        # Slice code
        slices = slicer.slice_files(file_changes)

        if not slices:
            logger.info(f"No analyzable slices in PR {owner}/{repo}#{pr_number}")
            return

        # Analyze with LLM
        review_result = analyzer.analyze(slices, pr_info.title, pr_info.description)

        if not review_result.issues:
            logger.info(f"No issues found in PR {owner}/{repo}#{pr_number}")
            return

        # Filter by path rules
        filtered_issues = []
        for issue in review_result.issues:
            if not config.should_ignore(issue.location.file, issue.description):
                filtered_issues.append(issue)

        # Score and filter by confidence
        file_changes_dict = {fc.filename: fc for fc in file_changes}
        scored_issues = filter_by_threshold(
            filtered_issues,
            file_changes_dict,
            threshold=config.confidence_threshold,
        )

        if not scored_issues:
            logger.info(f"No issues passed confidence threshold in PR {owner}/{repo}#{pr_number}")
            return

        # Build scores dict and filtered review result
        scores = {}
        published_issues = []
        for issue, score_result in scored_issues:
            scores[issue.id] = score_result
            published_issues.append(issue)

        published_result = ReviewResult(
            summary=review_result.summary,
            issues=published_issues,
        )

        # Post comments to GitHub
        commit_id = pr.get("head", {}).get("sha")
        result = commenter.submit_review(
            owner, repo, pr_number, published_result, scores, commit_id
        )

        # Calculate cost
        input_tokens, output_tokens = extract_token_usage(analyzer.last_response or {})
        model = llm_model or "qwen3.6-35b-a3b"
        cost = calculate_cost(model, input_tokens, output_tokens)

        duration_ms = int((time.time() - start_time) * 1000)

        logger.info(
            f"Completed PR {owner}/{repo}#{pr_number}: "
            f"{len(published_issues)} issues published, "
            f"cost={cost.cost_cents:.2f} cents, "
            f"duration={duration_ms}ms"
        )

    except Exception as e:
        logger.error(f"Error processing PR event: {e}", exc_info=True)


@router.post("/api/webhook/github")
async def github_webhook(request: Request, background_tasks: BackgroundTasks):
    """Handle GitHub webhook events.

    Args:
        request: FastAPI request object.
        background_tasks: FastAPI background tasks.

    Returns:
        Status response.
    """
    # Get webhook secret
    secret = os.environ.get("GITHUB_WEBHOOK_SECRET", "")
    if not secret:
        raise HTTPException(status_code=500, detail="Webhook secret not configured")

    # Read raw body for signature verification
    body = await request.body()

    # Verify signature
    signature = request.headers.get("X-Hub-Signature-256")
    if not verify_signature(body, signature, secret):
        raise HTTPException(status_code=401, detail="Invalid signature")

    # Parse payload
    payload = await request.json()

    # Get event type
    event = request.headers.get("X-GitHub-Event", "")

    # Only process pull_request events
    if event != "pull_request":
        return {"status": "ignored", "reason": f"Unsupported event: {event}"}

    # Only process opened and synchronize actions
    action = payload.get("action", "")
    if action not in ("opened", "synchronize"):
        return {"status": "ignored", "reason": f"Unsupported action: {action}"}

    # Process in background (return 200 immediately)
    background_tasks.add_task(process_pr_event, payload)

    return {"status": "accepted", "action": action}


@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok", "version": "0.1.0"}
