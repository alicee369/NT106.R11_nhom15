from fastapi import APIRouter, Depends
from sqlmodel import Session

from database import get_session
from dependencies import get_current_user_id
from schemas.base import BaseRequest, BaseResponse
from schemas.group import (
    GroupCreateInviteRequestData,
    GroupCreateInviteResponseData,
    GroupDetailRequestData,
    GroupDetailResponseData,
    GroupJoinRequestData,
    GroupJoinResponseData,
    GroupListRequestData,
    GroupListResponseData,
    GroupMemberProgressItem,
    GroupSummaryItem,
)
from services import group_service

router = APIRouter(
    prefix="/api/group",
    tags=["Study Group (UC19, UC20)"],
)


# API bổ sung: Lấy danh sách nhóm của tôi (đã tạo mã hoặc đã tham gia)
@router.post("/list", response_model=BaseResponse[GroupListResponseData])
async def get_group_list(
    req: BaseRequest[GroupListRequestData],
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    ok, data, error_code, msg = group_service.get_user_groups(
        session=session,
        user_id=user_id,
    )
    if not ok or data is None:
        return BaseResponse(
            action="GROUP_GET_LIST",
            requestId=req.requestId,
            success=False,
            errorCode=error_code or "GROUP_NOT_FOUND",
            message=msg,
            data=None,
        )

    return BaseResponse(
        action="GROUP_GET_LIST",
        requestId=req.requestId,
        success=True,
        errorCode=None,
        message=msg,
        data=GroupListResponseData(
            groups=[GroupSummaryItem(**item) for item in data["groups"]]
        ),
    )


# API bổ sung: Xem chi tiết nhóm và tiến độ thành viên
@router.post("/detail", response_model=BaseResponse[GroupDetailResponseData])
async def get_group_detail(
    req: BaseRequest[GroupDetailRequestData],
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    ok, data, error_code, msg = group_service.get_group_detail(
        session=session,
        user_id=user_id,
        group_id=req.data.groupId,
    )
    if not ok or data is None:
        return BaseResponse(
            action="GROUP_GET_DETAIL",
            requestId=req.requestId,
            success=False,
            errorCode=error_code or "GROUP_NOT_FOUND",
            message=msg,
            data=None,
        )

    return BaseResponse(
        action="GROUP_GET_DETAIL",
        requestId=req.requestId,
        success=True,
        errorCode=None,
        message=msg,
        data=GroupDetailResponseData(
            groupId=data["groupId"],
            planName=data["planName"],
            members=[
                GroupMemberProgressItem(**item) for item in data["members"]
            ],
        ),
    )


# UC19: Tạo / lấy mã mời tham gia nhóm
@router.post(
    "/invite-code",
    response_model=BaseResponse[GroupCreateInviteResponseData],
)
async def create_group_invite(
    req: BaseRequest[GroupCreateInviteRequestData],
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    ok, data, error_code, msg = group_service.create_invite_code(
        session=session,
        user_id=user_id,
        plan_id=req.data.planId,
        expires_at=req.data.expiresAt,
        max_uses=req.data.maxUses,
    )
    if not ok or data is None:
        return BaseResponse(
            action="GROUP_CREATE_INVITE",
            requestId=req.requestId,
            success=False,
            errorCode=error_code or "PLAN_NOT_FOUND",
            message=msg,
            data=None,
        )

    return BaseResponse(
        action="GROUP_CREATE_INVITE",
        requestId=req.requestId,
        success=True,
        errorCode=None,
        message=msg,
        data=GroupCreateInviteResponseData(**data),
    )


# UC20: Tham gia nhóm học tập
@router.post("/join", response_model=BaseResponse[GroupJoinResponseData])
async def join_group(
    req: BaseRequest[GroupJoinRequestData],
    user_id: int = Depends(get_current_user_id),
    session: Session = Depends(get_session),
):
    ok, data, error_code, msg = group_service.join_group(
        session=session,
        user_id=user_id,
        invite_code=req.data.inviteCode,
    )
    if not ok or data is None:
        return BaseResponse(
            action="GROUP_JOIN",
            requestId=req.requestId,
            success=False,
            errorCode=error_code or "GROUP_INVITE_EXPIRED",
            message=msg,
            data=None,
        )

    return BaseResponse(
        action="GROUP_JOIN",
        requestId=req.requestId,
        success=True,
        errorCode=None,
        message=msg,
        data=GroupJoinResponseData(**data),
    )

