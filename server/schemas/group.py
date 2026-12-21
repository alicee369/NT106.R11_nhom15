from typing import List, Optional

from pydantic import BaseModel


# API bổ sung: Lấy danh sách nhóm của người dùng (đã tạo mã mời hoặc đã tham gia)
class GroupListRequestData(BaseModel):
    pass


class GroupSummaryItem(BaseModel):
    groupId: int
    planId: int
    planName: str
    inviteCode: str
    isOwner: bool
    memberCount: int


class GroupListResponseData(BaseModel):
    groups: List[GroupSummaryItem]


# API bổ sung: Xem chi tiết nhóm và tiến độ thành viên
class GroupDetailRequestData(BaseModel):
    groupId: int


class GroupMemberProgressItem(BaseModel):
    userId: int
    displayName: str
    progressPercent: float


class GroupDetailResponseData(BaseModel):
    groupId: int
    planName: str
    members: List[GroupMemberProgressItem]


# UC19: Tạo / lấy mã mời tham gia nhóm
class GroupCreateInviteRequestData(BaseModel):
    planId: int
    expiresAt: Optional[str] = None
    maxUses: Optional[int] = None


class GroupCreateInviteResponseData(BaseModel):
    groupId: int
    planId: int
    planName: str
    inviteCode: str
    expiresAt: Optional[str] = None
    maxUses: Optional[int] = None


# UC20: Tham gia nhóm học tập bằng mã mời
class GroupJoinRequestData(BaseModel):
    inviteCode: str


class GroupJoinResponseData(BaseModel):
    groupId: int
    planName: str
    joinedAt: str

