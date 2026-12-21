import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from CRUD import badge as badge_crud
from Models import StudyPlan, badges, notes, pomo_session, study_plan_gr, user_badges
from sqlmodel import Session, col, func, select

MAX_FEATURED_BADGES = 3
BADGE_ICON_BASE_PATH = os.getenv("BADGE_ICON_BASE_PATH", "assets/badges").rstrip("/")
VN_TZ = timezone(timedelta(hours=7))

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


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _to_vn_time(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(VN_TZ)


def _build_icon_url(code: str) -> str:
    clean_code = code.strip()
    if clean_code.startswith(
        ("http://", "https://", "/", ":/")
    ) or clean_code.lower().endswith((".png", ".jpg", ".jpeg", ".svg", ".webp")):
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


def _calc_max_streak(study_dates: Set[Any]) -> int:
    if not study_dates:
        return 0
    sorted_dates = sorted(study_dates)
    best = 1
    current = 1
    for idx in range(1, len(sorted_dates)):
        if (sorted_dates[idx] - sorted_dates[idx - 1]).days == 1:
            current += 1
            if current > best:
                best = current
        else:
            current = 1
    return best


def _collect_user_metrics(session: Session, user_id: int) -> Dict[str, Any]:
    # 1. Thống kê phiên Pomodoro
    pomo_rows = list(
        session.exec(
            select(pomo_session).where(col(pomo_session.user_id) == user_id)
        ).all()
    )
    total_studied_min = 0
    completed_sessions_count = 0
    daily_minutes: Dict[Any, int] = {}
    study_dates: Set[Any] = set()
    has_early_bird = False
    has_night_owl = False
    studied_by_plan: Dict[int, int] = {}

    for ps in pomo_rows:
        dur = int(ps.duration_min or 0)
        total_studied_min += max(0, dur)
        if ps.plan_id is not None and dur > 0:
            pid = int(ps.plan_id)
            studied_by_plan[pid] = studied_by_plan.get(pid, 0) + dur

        if dur > 0:
            completed_sessions_count += 1
            end_vn = _to_vn_time(ps.completed_at)
            start_vn = end_vn - timedelta(minutes=dur)
            day_key = end_vn.date()
            study_dates.add(day_key)
            daily_minutes[day_key] = daily_minutes.get(day_key, 0) + dur

            if start_vn.hour < 6 or end_vn.hour < 6:
                has_early_bird = True
            if start_vn.hour >= 22 or end_vn.hour >= 22:
                has_night_owl = True

    # 2. Tổng số ghi chú của user (bảng notes)
    total_notes = int(
        session.exec(
            select(func.count(col(notes.id))).where(col(notes.user_id) == user_id)
        ).one()
    )

    # 3. Số kế hoạch học tập đã đạt mục tiêu (sở hữu hoặc đã tham gia)
    owned_plans = list(
        session.exec(
            select(StudyPlan).where(col(StudyPlan.user_id) == user_id)
        ).all()
    )
    plan_map: Dict[int, StudyPlan] = {
        int(p.id): p for p in owned_plans if p.id is not None
    }

    joined_plan_ids = list(
        session.exec(
            select(col(study_plan_gr.plan_id)).where(
                col(study_plan_gr.user_id) == user_id
            )
        ).all()
    )
    missing_joined_ids = [
        int(pid)
        for pid in joined_plan_ids
        if pid is not None and int(pid) not in plan_map
    ]
    if missing_joined_ids:
        joined_plans = list(
            session.exec(
                select(StudyPlan).where(col(StudyPlan.id).in_(missing_joined_ids))
            ).all()
        )
        for p in joined_plans:
            if p.id is not None:
                plan_map[int(p.id)] = p

    completed_plans_count = sum(
        1
        for pid, plan in plan_map.items()
        if plan.target_min > 0 and studied_by_plan.get(pid, 0) >= plan.target_min
    )

    return {
        "total_studied_min": total_studied_min,
        "completed_sessions_count": completed_sessions_count,
        "total_notes": total_notes,
        "completed_plans_count": completed_plans_count,
        "max_streak_days": _calc_max_streak(study_dates),
        "max_daily_minutes": max(daily_minutes.values(), default=0),
        "has_early_bird": has_early_bird,
        "has_night_owl": has_night_owl,
    }


def _is_badge_eligible(badge: badges, metrics: Dict[str, Any]) -> bool:
    code = (badge.code or "").strip().lower()
    name = (badge.name or "").strip().lower()
    desc = (badge.desc or "").strip().lower()
    hint = f"{code} {name} {desc}"
    target = int(badge.target or 0)

    # 1. Huy hiệu ghi chú (ví dụ: Mọt Sách Chăm Chỉ - Tạo 20 ghi chú)
    if code == "book" or any(k in hint for k in ("ghi chú", "note", "mọt sách")):
        required = target if target > 0 else 20
        return metrics["total_notes"] >= required

    # 2. Huy hiệu hoàn thành kế hoạch học tập
    if code == "target" or any(
        k in hint for k in ("kế hoạch", "xạ thủ", "mục tiêu", "plan")
    ):
        required = target if target > 0 else 3
        return metrics["completed_plans_count"] >= required

    # 3. Huy hiệu chim sớm (trước 6h sáng)
    if code == "sun" or any(
        k in hint for k in ("chim sớm", "trước 6h", "6h sáng", "early")
    ):
        return bool(metrics["has_early_bird"])

    # 4. Huy hiệu cú đêm (sau 22h đêm)
    if code == "owl" or any(k in hint for k in ("cú đêm", "sau 22h", "22h", "night")):
        return bool(metrics["has_night_owl"])

    # 5. Huy hiệu học nhiều giờ trong 1 ngày (ví dụ: 4 giờ trong một ngày)
    if code == "rocket" or any(
        k in hint for k in ("trong một ngày", "trong 1 ngày", "tên lửa", "tăng tốc")
    ):
        if target <= 0:
            required_min = 240
        elif target <= 24 and "giờ" in hint and "phút" not in hint:
            required_min = target * 60
        else:
            required_min = target
        return metrics["max_daily_minutes"] >= required_min

    # 6. Huy hiệu chuỗi ngày học liên tục
    if code == "flame" or any(
        k in hint for k in ("chuỗi", "streak", "liên tục", "7 ngày")
    ):
        required = target if target > 0 else 7
        return metrics["max_streak_days"] >= required

    # 7. Huy hiệu theo số phiên Pomodoro hoàn thành (phiên đầu tiên, 25 phiên...)
    if code in ("sprout", "shield") or any(
        k in hint for k in ("phiên", "khởi đầu", "khiên", "kiên trì")
    ):
        required = target if target > 0 else 1
        return metrics["completed_sessions_count"] >= required

    # 8. Mặc định: tổng thời gian học (tính bằng phút theo bảng badges.target)
    required_min = max(1, target)
    return metrics["total_studied_min"] >= required_min


def sync_user_badges(session: Session, user_id: int) -> List[badges]:
    """Đánh giá đầy đủ các điều kiện huy hiệu và ghi bản ghi mở khóa mới vào user_badges."""
    all_badges = list(
        session.exec(
            select(badges).order_by(col(badges.target).asc(), col(badges.id).asc())
        ).all()
    )
    if not all_badges:
        return []

    unlocked_ids: Set[int] = {
        int(bid)
        for bid in session.exec(
            select(col(user_badges.badge_id)).where(col(user_badges.user_id) == user_id)
        ).all()
        if bid is not None
    }

    locked_badges = [
        b for b in all_badges if b.id is not None and int(b.id) not in unlocked_ids
    ]
    if not locked_badges:
        return []

    metrics = _collect_user_metrics(session, user_id)
    newly_unlocked: List[badges] = []
    now = _utc_now()

    for badge in locked_badges:
        if badge.id is None:
            continue
        if _is_badge_eligible(badge, metrics):
            session.add(
                user_badges(
                    user_id=user_id,
                    badge_id=int(badge.id),
                    unlocked_at=now,
                    is_featured=False,
                )
            )
            newly_unlocked.append(badge)

    if newly_unlocked:
        session.commit()

    return newly_unlocked


def check_and_unlock(
    session: Session,
    user_id: int,
    session_id: Optional[int] = None,
    cache_for_followup: bool = False,
) -> dict:
    newly_unlocked = sync_user_badges(session, user_id)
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
    # Đồng bộ trước các huy hiệu đã đạt điều kiện để /api/badge/list luôn trả đúng trạng thái mới nhất
    sync_user_badges(session, user_id)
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

