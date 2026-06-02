"""Feedback API endpoints for Code Sentinel."""

from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .database import record_feedback, get_review, get_stats

router = APIRouter()


class FeedbackRequest(BaseModel):
    issue_id: int
    feedback_type: str  # false_positive, missed, useful
    comment: Optional[str] = ""


class FeedbackResponse(BaseModel):
    feedback_id: int
    message: str


VALID_FEEDBACK_TYPES = {"false_positive", "missed", "useful"}


@router.post("/api/feedback", response_model=FeedbackResponse)
async def submit_feedback(req: FeedbackRequest):
    """Submit feedback for an issue."""
    if req.feedback_type not in VALID_FEEDBACK_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid feedback type. Must be one of: {VALID_FEEDBACK_TYPES}",
        )

    feedback_id = record_feedback(
        issue_id=req.issue_id,
        feedback_type=req.feedback_type,
        user_comment=req.comment or "",
    )

    return FeedbackResponse(feedback_id=feedback_id, message="Feedback recorded")


@router.get("/api/reviews/{review_id}")
async def get_review_detail(review_id: int):
    """Get review details with issues."""
    review = get_review(review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    return review


@router.get("/api/stats")
async def get_statistics():
    """Get cost and usage statistics."""
    return get_stats()
