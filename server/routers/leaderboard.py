from database import get_session
from dependencies import get_current_user_id
from fastapi import APIRouter, Depends
from schemas.base import BaseRequest, BaseResponse
from schemas.leaderboard import (
    LeaderboardItem,
    LeaderboardRequest,
    LeaderboardResponse,
)
from services import leaderboard_service
from sqlmodel import Session

router = APIRouter(prefix="/api/leaderboard", tags=["Leaderboard (UC21)"])


@router.post("/view", response_model=BaseResponse[LeaderboardResponse])
async def view_leaderboard(
    req: BaseRequest[LeaderboardRequest],
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    result = leaderboard_service.get_leaderboard(
        session=session,
        current_user_id=user_id,
        period=req.data.period,
        limit=req.data.limit,
    )
    return BaseResponse(
        action="LEADERBOARD_GET",
        requestId=req.requestId,
        success=True,
        errorCode=None,
        message="Thành công.",
        data=LeaderboardResponse(items=[LeaderboardItem(**item) for item in result]),
    )
