from fastapi import APIRouter, Depends
from sqlmodel import Session

from database import get_session
from dependencies import get_current_user_id
from schemas.badge import (
    BadgeCheckUnlockRequestData,
    BadgeCheckUnlockResponseData,
    BadgeCollectionItem,
    BadgeDisplayRequestData,
    BadgeDisplayResponseData,
    BadgeListResponseData,
    NewlyUnlockedBadgeItem,
)
from schemas.base import BaseRequest, BaseResponse, EmptyData
from services import badge_service

router = APIRouter(
    prefix="/api/badge",
    tags=["Badge & Achievement (UC17, UC28, UC29)"],
)


# UC17: Kiểm tra mở khóa huy hiệu sau khi học xong
@router.post(
    "/check-unlock",
    response_model=BaseResponse[BadgeCheckUnlockResponseData],
)
async def check_unlock_badges(
    req: BaseRequest[BadgeCheckUnlockRequestData],
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    result = badge_service.check_and_unlock(
        session=session,
        user_id=user_id,
        session_id=req.data.sessionId,
    )
    return BaseResponse(
        action="BADGE_CHECK_UNLOCK",
        requestId=req.requestId,
        success=True,
        errorCode=None,
        message="Kiểm tra thành công.",
        data=BadgeCheckUnlockResponseData(
            newlyUnlockedBadges=[
                NewlyUnlockedBadgeItem(**item)
                for item in result["newlyUnlockedBadges"]
            ]
        ),
    )


# UC28: Xem bộ sưu tập huy hiệu
@router.post("/list", response_model=BaseResponse[BadgeListResponseData])
async def list_badges(
    req: BaseRequest[EmptyData],
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    result = badge_service.list_badges(session=session, user_id=user_id)
    return BaseResponse(
        action="BADGE_GET_LIST",
        requestId=req.requestId,
        success=True,
        errorCode=None,
        message="Thành công.",
        data=BadgeListResponseData(
            badges=[BadgeCollectionItem(**item) for item in result["badges"]]
        ),
    )


# UC29: Trưng bày huy hiệu nổi bật
@router.post("/display", response_model=BaseResponse[BadgeDisplayResponseData])
async def set_display_badges(
    req: BaseRequest[BadgeDisplayRequestData],
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    ok, saved_ids, msg = badge_service.set_displayed_badges(
        session=session,
        user_id=user_id,
        badge_ids=req.data.badgeIds,
    )
    if not ok or saved_ids is None:
        return BaseResponse(
            action="BADGE_SET_DISPLAY",
            requestId=req.requestId,
            success=False,
            errorCode="BADGE_LIMIT_EXCEEDED",
            message=msg,
            data=None,
        )

    return BaseResponse(
        action="BADGE_SET_DISPLAY",
        requestId=req.requestId,
        success=True,
        errorCode=None,
        message=msg,
        data=BadgeDisplayResponseData(badgeIds=saved_ids),
    )
