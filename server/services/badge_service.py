import os
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from CRUD import badge as badge_crud
from sqlmodel import Session

MAX_FEATURED_BADGES = 3
BADGE_ICON_BASE_PATH = os.getenv("BADGE_ICON_BASE_PATH", "assets/badges").rstrip("/")

VALID_THEMES = {
    "sprout",
    "flame",
    "bolt",
    "book",
    "target",
    "rocket",
    "sun",
    "shield",
    "crown",
    "owl",
    "star",
}

THEME_ORDER = [
    "sprout",
    "flame",
    "bolt",
    "book",
    "target",
    "rocket",
    "sun",
    "shield",
    "crown",
    "owl",
]

# Lưu tạm huy hiệu vừa mở khóa từ /api/pomodoro/stop để nếu Client gọi tiếp
# /api/badge/check-unlock với cùng sessionId vẫn nhận đủ 1 lần duy nhất.
_last_session_unlocks: Dict[int, Tuple[int, List[dict]]] = {}


def _build_icon_url(code: str) -> str:
    clean_code = code.strip()
    if clean_code.startswith(("http://", "https://", "/", ":/")) or clean_code.lower().endswith(
        (".png", ".jpg", ".jpeg", ".svg", ".webp")
    ):
        return clean_code
    return f"{BADGE_ICON_BASE_PATH}/{clean_code}.png"


def _resolve_theme(code: str, name: str, badge_id: int) -> str:
    clean_code = code.strip().lower()
    if clean_code in VALID_THEMES:
        return clean_code

    hint = f"{clean_code} {name}".lower()
    keyword_map = [
        (("1h", "khởi động"), "star"),
        (("5h", "chăm chỉ"), "flame"),
        (("sprout", "khởi đầu"), "sprout"),
        (("flame", "lửa", "chuỗi"), "flame"),
        (("10h", "bolt", "chớp", "tập trung"), "bolt"),
        (("book", "sách", "ghi chú"), "book"),
        (("target", "mục tiêu", "xạ thủ"), "target"),
        (("rocket", "tên lửa", "tăng tốc"), "rocket"),
        (("sun", "sớm", "sáng"), "sun"),
        (("shield", "khiên", "kiên trì"), "shield"),
        (("100", "crown", "vương miện"), "crown"),
        (("owl", "đêm", "cú"), "owl"),
    ]
    for keywords, theme in keyword_map:
        if any(k in hint for k in keywords):
            return theme
    return THEME_ORDER[(max(1, badge_id) - 1) % len(THEME_ORDER)]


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
    cache_for_followup: bool = False,
) -> dict:
    # Điều kiện mở khóa tính từ tổng phút học thật trong bảng pomo_session trên Supabase
    newly_unlocked = badge_crud.check_and_unlock_badges(session, user_id)
    fresh_items = [
        {
            "badgeId": int(item.id),
            "badgeName": item.name,
            "iconUrl": _build_icon_url(item.code),
            "description": item.desc,
            "theme": _resolve_theme(item.code, item.name, int(item.id)),
        }
        for item in newly_unlocked
        if item.id is not None
    ]

    if cache_for_followup:
        if session_id is not None and fresh_items:
            _last_session_unlocks[user_id] = (session_id, fresh_items)
        return {"newlyUnlockedBadges": fresh_items}

    # Khi gọi /api/badge/check-unlock độc lập: gộp phần vừa mở khóa ở stop_session (nếu trùng sessionId)
    merged: List[dict] = []
    seen_ids = set()
    cached = _last_session_unlocks.get(user_id)
    if cached is not None:
        cached_sid, cached_items = cached
        if session_id is None or session_id == cached_sid:
            _last_session_unlocks.pop(user_id, None)
            for item in cached_items:
                bid = item["badgeId"]
                if bid not in seen_ids:
                    seen_ids.add(bid)
                    merged.append(item)

    for item in fresh_items:
        bid = item["badgeId"]
        if bid not in seen_ids:
            seen_ids.add(bid)
            merged.append(item)

    return {"newlyUnlockedBadges": merged}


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
                "theme": _resolve_theme(
                    str(row["code"]), str(row["name"]), int(row["id"])
                ),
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

