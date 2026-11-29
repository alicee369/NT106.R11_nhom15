from typing import Any, Dict, Optional

from CRUD.user import (
    delete_user as crud_delete_user,
    get_profile as crud_get_profile,
    update_profile as crud_update_profile,
)
from database import get_session
from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel
from sqlmodel import Session

router = APIRouter(prefix="/api/profile", tags=["Profile"])


class RequestPayload(BaseModel):
    action: str
    requestId: int
    data: Dict[str, Any]


def build_response(
    action: str,
    req_id: int,
    success: bool,
    error_code: Optional[str],
    message: str,
    data: Optional[Dict] = None,
):
    return {
        "action": action,
        "requestId": req_id,
        "success": success,
        "errorCode": error_code,
        "message": message,
        "data": data,
    }


def get_current_user_id(authorization: Optional[str]) -> int:
    if authorization and authorization.startswith("Bearer "):
        try:
            token = authorization.split(" ")[1]
            return int(token.split("...")[-1])
        except Exception:
            pass
    return 0


# UC25: Xem hồ sơ người dùng
@router.post("")
async def get_profile(
    payload: RequestPayload,
    authorization: Optional[str] = Header(None),
    session: Session = Depends(get_session),
):
    user_id = get_current_user_id(authorization)
    try:
        user = crud_get_profile(session, user_id)
    except ValueError:
        return build_response(
            "PROFILE_GET",
            payload.requestId,
            False,
            "USER_NOT_FOUND",
            "Không tìm thấy người dùng",
            None,
        )

    return build_response(
        action="PROFILE_GET",
        req_id=payload.requestId,
        success=True,
        error_code=None,
        message="Lấy thông tin hồ sơ thành công.",
        data={
            "userId": user.id,
            "username": user.username,
            "displayName": user.display_name,
            "joinDate": user.created_at.isoformat() if user.created_at else None,
        },
    )


# UC26: Cập nhật thông tin cá nhân
@router.post("/update")
async def update_profile(
    payload: RequestPayload,
    authorization: Optional[str] = Header(None),
    session: Session = Depends(get_session),
):
    user_id = get_current_user_id(authorization)
    raw_display_name = payload.data.get("displayName")
    raw_old_password = payload.data.get("oldPassword")
    raw_new_password = payload.data.get("newPassword")

    display_name = str(raw_display_name).strip() if raw_display_name else None
    old_password = str(raw_old_password) if (raw_old_password and raw_new_password) else None
    new_password = str(raw_new_password) if (raw_old_password and raw_new_password) else None

    try:
        user = crud_update_profile(
            session,
            user_id,
            display_name=display_name,
            old_password=old_password,
            new_password=new_password,
        )
    except ValueError as e:
        err_msg = str(e)
        if "mật khẩu cũ" in err_msg.lower():
            return build_response(
                action="PROFILE_UPDATE",
                req_id=payload.requestId,
                success=False,
                error_code="PROFILE_WRONG_OLD_PASSWORD",
                message="Mật khẩu cũ không chính xác. Không thể đổi mật khẩu mới.",
                data=None,
            )
        return build_response(
            "PROFILE_UPDATE",
            payload.requestId,
            False,
            "USER_NOT_FOUND",
            "Không tìm thấy người dùng",
            None,
        )

    return build_response(
        action="PROFILE_UPDATE",
        req_id=payload.requestId,
        success=True,
        error_code=None,
        message="Cập nhật hồ sơ thành công.",
        data={"displayName": user.display_name},
    )


# UC27: Xóa tài khoản (gọi CRUD/user.delete_user)
@router.post("/delete")
async def delete_profile(
    payload: RequestPayload,
    authorization: Optional[str] = Header(None),
    session: Session = Depends(get_session),
):
    user_id = get_current_user_id(authorization)
    password_to_confirm = payload.data.get("passwordToConfirm")

    try:
        user = crud_get_profile(session, user_id)
    except ValueError:
        return build_response(
            "PROFILE_DELETE",
            payload.requestId,
            False,
            "USER_NOT_FOUND",
            "Không tìm thấy người dùng",
            None,
        )

    if user.password != password_to_confirm:
        return build_response(
            action="PROFILE_DELETE",
            req_id=payload.requestId,
            success=False,
            error_code="PROFILE_WRONG_PASSWORD",
            message="Mật khẩu xác nhận không chính xác.",
            data=None,
        )

    crud_delete_user(session, user_id)

    return build_response(
        action="PROFILE_DELETE",
        req_id=payload.requestId,
        success=True,
        error_code=None,
        message="Tài khoản và toàn bộ dữ liệu của bạn đã được xóa vĩnh viễn.",
        data=None,
    )