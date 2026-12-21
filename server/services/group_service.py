import secrets
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set, Tuple, TypedDict

from Models import StudyPlan, User, pomo_session, study_plan_gr
from sqlmodel import Session, col, select


class InviteMeta(TypedDict):
    expires_at: Optional[datetime]
    max_uses: Optional[int]
    used_count: int


# Lưu tạm cấu hình hạn dùng / số lượt dùng nếu Client truyền expiresAt hoặc maxUses ở UC19
# (vì bảng study_plans trên Supabase chỉ lưu cột invite_code).
_invite_meta: Dict[str, InviteMeta] = {}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _to_iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_iso_datetime(value: Optional[str]) -> Tuple[bool, Optional[datetime]]:
    if value is None:
        return True, None
    clean = value.strip()
    if not clean:
        return True, None
    try:
        normalized = clean[:-1] + "+00:00" if clean.endswith(("Z", "z")) else clean
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return True, dt.astimezone(timezone.utc)
    except ValueError:
        return False, None


def _calc_progress(studied_minutes: int, target_minutes: int) -> float:
    if target_minutes <= 0:
        return 0.0
    percent = (studied_minutes / target_minutes) * 100.0
    return round(min(100.0, max(0.0, percent)), 2)


def _generate_invite_code(session: Session) -> str:
    while True:
        code = secrets.token_hex(4).upper()
        exists = session.exec(
            select(StudyPlan).where(col(StudyPlan.invite_code) == code)
        ).first()
        if exists is None:
            return code


def get_user_groups(
    session: Session,
    user_id: int,
) -> Tuple[bool, Optional[dict], Optional[str], str]:
    # 1. Các nhóm user có mặt trong study_plan_gr (đã bấm tạo mã mời hoặc đã tham gia)
    joined_plan_ids = list(
        session.exec(
            select(col(study_plan_gr.plan_id)).where(
                col(study_plan_gr.user_id) == user_id
            )
        ).all()
    )

    # 2. Các kế hoạch do user sở hữu và đã có ít nhất 1 thành viên trong study_plan_gr
    owned_plan_ids = list(
        session.exec(
            select(col(StudyPlan.id)).where(col(StudyPlan.user_id) == user_id)
        ).all()
    )
    owned_with_members_ids: List[int] = []
    if owned_plan_ids:
        owned_with_members_ids = list(
            session.exec(
                select(col(study_plan_gr.plan_id))
                .where(col(study_plan_gr.plan_id).in_(owned_plan_ids))
                .distinct()
            ).all()
        )

    target_plan_ids = sorted(
        {
            int(pid)
            for pid in (joined_plan_ids + owned_with_members_ids)
            if pid is not None
        }
    )

    if not target_plan_ids:
        return True, {"groups": []}, None, "Thành công."

    plans = list(
        session.exec(
            select(StudyPlan)
            .where(col(StudyPlan.id).in_(target_plan_ids))
            .order_by(col(StudyPlan.created_at).desc())
        ).all()
    )

    all_gr_rows = list(
        session.exec(
            select(study_plan_gr).where(
                col(study_plan_gr.plan_id).in_(target_plan_ids)
            )
        ).all()
    )
    members_by_plan: Dict[int, Set[int]] = {}
    for row in all_gr_rows:
        pid = int(row.plan_id)
        members_by_plan.setdefault(pid, set()).add(int(row.user_id))

    groups = []
    for plan in plans:
        if plan.id is None:
            continue
        pid = int(plan.id)
        member_set = set(members_by_plan.get(pid, set()))
        member_set.add(int(plan.user_id))
        groups.append(
            {
                "groupId": pid,
                "planId": pid,
                "planName": plan.name,
                "inviteCode": (plan.invite_code or "").strip().upper(),
                "isOwner": int(plan.user_id) == user_id,
                "memberCount": len(member_set),
            }
        )

    return True, {"groups": groups}, None, "Thành công."


def get_group_detail(
    session: Session,
    user_id: int,
    group_id: int,
) -> Tuple[bool, Optional[dict], Optional[str], str]:
    plan = session.get(StudyPlan, group_id)
    if plan is None or plan.id is None:
        return False, None, "GROUP_NOT_FOUND", "Không tìm thấy nhóm học tập."

    joined_rows = list(
        session.exec(
            select(study_plan_gr)
            .where(col(study_plan_gr.plan_id) == group_id)
            .order_by(col(study_plan_gr.joined_at).asc())
        ).all()
    )

    member_ids: List[int] = [int(plan.user_id)]
    for row in joined_rows:
        uid = int(row.user_id)
        if uid not in member_ids:
            member_ids.append(uid)

    if user_id not in member_ids:
        return (
            False,
            None,
            "GROUP_NOT_FOUND",
            "Không tìm thấy nhóm học tập hoặc bạn không phải thành viên.",
        )

    users = list(
        session.exec(select(User).where(col(User.id).in_(member_ids))).all()
    )
    user_name_map: Dict[int, str] = {
        int(u.id): (u.display_name or u.username)
        for u in users
        if u.id is not None
    }

    pomo_rows = list(
        session.exec(
            select(pomo_session).where(
                col(pomo_session.plan_id) == group_id,
                col(pomo_session.user_id).in_(member_ids),
            )
        ).all()
    )
    studied_map: Dict[int, int] = {}
    for ps in pomo_rows:
        uid = int(ps.user_id)
        studied_map[uid] = studied_map.get(uid, 0) + int(ps.duration_min)

    members = [
        {
            "userId": uid,
            "displayName": user_name_map.get(uid, f"User #{uid}"),
            "progressPercent": _calc_progress(
                studied_map.get(uid, 0),
                plan.target_min,
            ),
        }
        for uid in member_ids
    ]

    return (
        True,
        {
            "groupId": int(plan.id),
            "planName": plan.name,
            "members": members,
        },
        None,
        "Thành công.",
    )


def create_invite_code(
    session: Session,
    user_id: int,
    plan_id: int,
    expires_at: Optional[str] = None,
    max_uses: Optional[int] = None,
) -> Tuple[bool, Optional[dict], Optional[str], str]:
    valid_dt, expires_dt = _parse_iso_datetime(expires_at)
    if not valid_dt:
        return (
            False,
            None,
            "PLAN_NOT_FOUND",
            "Định dạng thời gian hết hạn (expiresAt) không hợp lệ.",
        )

    plan = session.get(StudyPlan, plan_id)
    if plan is None or plan.id is None:
        return (
            False,
            None,
            "PLAN_NOT_FOUND",
            "Không tìm thấy kế hoạch hoặc không có quyền tạo mã.",
        )

    if int(plan.user_id) != user_id:
        is_member = session.exec(
            select(study_plan_gr).where(
                col(study_plan_gr.plan_id) == plan_id,
                col(study_plan_gr.user_id) == user_id,
            )
        ).first()
        if is_member is None:
            return (
                False,
                None,
                "PLAN_NOT_FOUND",
                "Không tìm thấy kế hoạch hoặc không có quyền tạo mã.",
            )

    invite_code = (plan.invite_code or "").strip().upper()
    changed = False
    if not invite_code:
        invite_code = _generate_invite_code(session)
        plan.invite_code = invite_code
        session.add(plan)
        changed = True

    # Ghi nhận người tạo vào study_plan_gr để giữ nhóm trong "Nhóm của tôi" sau khi tắt mở lại app
    existing_member = session.exec(
        select(study_plan_gr).where(
            col(study_plan_gr.plan_id) == int(plan.id),
            col(study_plan_gr.user_id) == user_id,
        )
    ).first()
    if existing_member is None:
        session.add(
            study_plan_gr(
                user_id=user_id,
                plan_id=int(plan.id),
                joined_at=_utc_now(),
            )
        )
        changed = True

    if changed:
        session.commit()
        session.refresh(plan)

    clean_max_uses = max_uses if (max_uses is not None and max_uses > 0) else None
    if expires_dt is not None or clean_max_uses is not None:
        _invite_meta[invite_code] = {
            "expires_at": expires_dt,
            "max_uses": clean_max_uses,
            "used_count": 0,
        }
    else:
        _invite_meta.pop(invite_code, None)

    return (
        True,
        {
            "groupId": int(plan.id),
            "planId": int(plan.id),
            "planName": plan.name,
            "inviteCode": invite_code,
            "expiresAt": _to_iso(expires_dt) if expires_dt else None,
            "maxUses": clean_max_uses,
        },
        None,
        "Tạo mã mời thành công.",
    )


def join_group(
    session: Session,
    user_id: int,
    invite_code: str,
) -> Tuple[bool, Optional[dict], Optional[str], str]:
    code = invite_code.strip().upper()
    if not code:
        return (
            False,
            None,
            "GROUP_INVITE_EXPIRED",
            "Mã code không được để trống.",
        )

    meta = _invite_meta.get(code)
    if meta is not None:
        expires_dt = meta["expires_at"]
        max_uses = meta["max_uses"]
        used_count = meta["used_count"]
        if isinstance(expires_dt, datetime) and _utc_now() > expires_dt:
            return (
                False,
                None,
                "GROUP_INVITE_EXPIRED",
                "Mã code đã hết hạn hoặc bạn đã tham gia.",
            )
        if isinstance(max_uses, int) and used_count >= max_uses:
            return (
                False,
                None,
                "GROUP_INVITE_EXPIRED",
                "Mã code đã đạt giới hạn lượt tham gia.",
            )

    plan = session.exec(
        select(StudyPlan).where(col(StudyPlan.invite_code) == code)
    ).first()
    if plan is None or plan.id is None:
        return (
            False,
            None,
            "GROUP_INVITE_EXPIRED",
            "Mã code không tồn tại.",
        )

    if int(plan.user_id) == user_id:
        return (
            False,
            None,
            "GROUP_INVITE_EXPIRED",
            "Bạn là người tạo kế hoạch này rồi.",
        )

    already_joined = session.exec(
        select(study_plan_gr).where(
            col(study_plan_gr.plan_id) == plan.id,
            col(study_plan_gr.user_id) == user_id,
        )
    ).first()
    if already_joined is not None:
        return (
            False,
            None,
            "GROUP_INVITE_EXPIRED",
            "Bạn đã tham gia nhóm học tập này rồi.",
        )

    joined_at = _utc_now()
    session.add(
        study_plan_gr(
            user_id=user_id,
            plan_id=int(plan.id),
            joined_at=joined_at,
        )
    )
    session.commit()

    if meta is not None:
        meta["used_count"] += 1

    return (
        True,
        {
            "groupId": int(plan.id),
            "planName": plan.name,
            "joinedAt": _to_iso(joined_at),
        },
        None,
        "Thành công.",
    )
