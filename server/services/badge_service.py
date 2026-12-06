import os
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from CRUD import badge as badge_crud
from sqlmodel import Session

MAX_FEATURED_BADGES = 3
BADGE_ICON_BASE_PATH = os.getenv("BADGE_ICON_BASE_PATH", "assets/badges").rstrip("/")


def _build_icon_url(code: str) -> str:
    clean_code = code.strip()
    if clean_code.startswith(("http://", "https://", "/", ":/")) or clean_code.lower().endswith(
        (".png", ".jpg", ".jpeg", ".svg", ".webp")
    ):
        return clean_code
    return f"{BADGE_ICON_BASE_PATH}/{clean_code}.png"


def _to_iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def check_and_unlock(
    session: Session,
    user_id: int,
    session_id: Optional[int] = None,
) -> dict:
    # Điều kiện mở khóa tính từ tổng phút học thật trong bảng pomo_session trên Supabase
    _ = session_id
    newly_unlocked = badge_crud.check_and_unlock_badges(session, user_id)
    return {
        "newlyUnlockedBadges": [
            {
                "badgeId": int(item.id),
                "badgeName": item.name,
                "iconUrl": _build_icon_url(item.code),
                "description": item.desc,
            }
            for item in newly_unlocked
            if item.id is not None
        ]
    }


def list_badges(session: Session, user_id: int) -> dict:
    rows = badge_crud.get_user_badges(session, user_id)
    return {
        "badges": [
            {
                "badgeId": int(row["id"]),
                "badgeName": str(row["name"]),
                "iconUrl": _build_icon_url(str(row["code"])),
                "description": str(row["desc"]),
                "isUnlocked": bool(row["is_unlocked"]),
                "isDisplayed": bool(row["is_featured"]),
                "unlockedAt": _to_iso(row["unlocked_at"]),
            }
            for row in rows
            if row.get("id") is not None
        ]
    }


def set_displayed_badges(
    session: Session,
    user_id: int,
    badge_ids: List[int],
) -> Tuple[bool, Optional[List[int]], str]:
    unique_ids: List[int] = []
    seen = set()
    for bid in badge_ids:
        if bid not in seen:
            seen.add(bid)
            unique_ids.append(bid)

    if len(unique_ids) > MAX_FEATURED_BADGES:
        return False, None, "Vượt quá số lượng huy hiệu hoặc chưa sở hữu."

    user_badges_list = badge_crud.get_user_badges(session, user_id)
    unlocked_ids = {
        int(item["id"])
        for item in user_badges_list
        if item.get("id") is not None and item.get("is_unlocked")
    }
    currently_featured_ids = {
        int(item["id"])
        for item in user_badges_list
        if item.get("id") is not None and item.get("is_featured")
    }

    target_set = set(unique_ids)
    if not target_set.issubset(unlocked_ids):
        return False, None, "Vượt quá số lượng huy hiệu hoặc chưa sở hữu."

    try:
        # Gỡ các huy hiệu cũ trước để việc đổi huy hiệu không bị vướng giới hạn tối đa 3
        for old_id in currently_featured_ids - target_set:
            badge_crud.set_featured_badge(
                session,
                user_id,
                old_id,
                is_featured=False,
                max_featured=MAX_FEATURED_BADGES,
            )

        for new_id in unique_ids:
            if new_id not in currently_featured_ids:
                badge_crud.set_featured_badge(
                    session,
                    user_id,
                    new_id,
                    is_featured=True,
                    max_featured=MAX_FEATURED_BADGES,
                )
    except ValueError:
        return False, None, "Vượt quá số lượng huy hiệu hoặc chưa sở hữu."

    return True, unique_ids, "Cập nhật huy hiệu trưng bày thành công."

