from datetime import datetime, timezone
from typing import Dict, List, Optional

from CRUD import pomo as pomo_crud
from Models import PomodoroSettings
from services import badge_service
from sqlmodel import Session

# Trạng thái phiên đang chạy (RUNNING/PAUSED) và cờ Mini-player tạm giữ trên RAM
# vì bảng pomo_session chỉ lưu lịch sử phiên đã kết thúc và pomodoro_settings chưa có cột mini-player.
_sessions: Dict[int, dict] = {}
_next_session_id = 1
_miniplayer: Dict[int, bool] = {}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _to_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ensure_pomo_setting(session: Session, user_id: int) -> PomodoroSettings:
    """Đảm bảo user cũ (chưa có dòng trong pomodoro_settings) vẫn có bản ghi mặc định."""
    settings = session.get(PomodoroSettings, user_id)
    if settings is None:
        settings = PomodoroSettings(user_id=user_id, focus_min=25, break_min=5)
        session.add(settings)
        session.commit()
        session.refresh(settings)
    return settings


def _get_elapsed_seconds(record: dict, now: datetime) -> int:
    total = int(record.get("accumulated_seconds", 0))
    if record.get("status") == "RUNNING" and record.get("last_resumed_at") is not None:
        elapsed = int((now - record["last_resumed_at"]).total_seconds())
        total += max(0, elapsed)
    return total


def _finalize_session(
    session: Session,
    record: dict,
    now: datetime,
    *,
    cap_to_planned: bool = False,
) -> dict:
    """Đóng phiên FOCUS, lưu đúng 1 lần xuống Supabase và cache kết quả cho STOP idempotent."""
    if record.get("status") == "STOPPED" and isinstance(record.get("stop_result"), dict):
        return record["stop_result"]

    planned_seconds = int(record["focus_minutes"]) * 60
    actual_seconds = _get_elapsed_seconds(record, now)
    if cap_to_planned:
        actual_seconds = min(actual_seconds, planned_seconds)

    record["accumulated_seconds"] = actual_seconds
    record["status"] = "STOPPED"
    record["last_resumed_at"] = None
    record["end_time"] = now

    # Lưu lịch sử phiên học (chỉ FOCUS) xuống bảng pomo_session trên Supabase
    duration_min = max(0, (actual_seconds + 5) // 60)
    try:
        pomo_crud.create_pomo_session(
            session=session,
            user_id=record["user_id"],
            duration_min=duration_min,
            plan_id=record["plan_id"],
        )
    except ValueError:
        # Nếu plan_id chưa tồn tại trong study_plans thì vẫn lưu lịch sử phiên học với plan_id=None
        pomo_crud.create_pomo_session(
            session=session,
            user_id=record["user_id"],
            duration_min=duration_min,
            plan_id=None,
        )

    # Kiểm tra & mở khóa huy hiệu ngay sau khi lưu phiên học lên Supabase
    unlock_res = badge_service.check_and_unlock(
        session=session,
        user_id=record["user_id"],
        session_id=record["session_id"],
        cache_for_followup=True,
    )
    newly_unlocked_badges: List[dict] = [
        {**item, "isUnlocked": True}
        for item in unlock_res["newlyUnlockedBadges"]
    ]

    result = {
        "plannedDurationSeconds": planned_seconds,
        "actualDurationSeconds": actual_seconds,
        "endTime": _to_iso(now),
        "newlyUnlockedBadges": newly_unlocked_badges,
    }
    record["stop_result"] = result
    return result


def get_active_session(session: Session, user_id: int) -> Optional[dict]:
    now = _utc_now()
    for item in list(_sessions.values()):
        if item["user_id"] != user_id or item["status"] not in ("RUNNING", "PAUSED"):
            continue

        # Tự đóng phiên cũ nếu đang RUNNING và đã hết giờ tập trung (dung sai 5 giây khớp làm tròn phút)
        if item["status"] == "RUNNING":
            planned_seconds = int(item["focus_minutes"]) * 60
            elapsed_seconds = _get_elapsed_seconds(item, now)
            if elapsed_seconds >= max(1, planned_seconds - 5):
                _finalize_session(session, item, now, cap_to_planned=True)
                continue

        return item
    return None


def create_session(
    session: Session,
    user_id: int,
    plan_id: Optional[int],
    focus_minutes: int,
    break_minutes: int,
) -> dict:
    _ = session
    global _next_session_id
    now = _utc_now()
    record = {
        "session_id": _next_session_id,
        "user_id": user_id,
        "plan_id": plan_id,
        "focus_minutes": focus_minutes,
        "break_minutes": break_minutes,
        "status": "RUNNING",
        "start_time": now,
        "last_resumed_at": now,
        "accumulated_seconds": 0,
        "end_time": None,
        "stop_result": None,
    }
    _sessions[_next_session_id] = record
    _next_session_id += 1
    return {
        "sessionId": record["session_id"],
        "startTime": _to_iso(now),
    }


def pause_session(session: Session, user_id: int, session_id: int) -> Optional[dict]:
    _ = session
    record = _sessions.get(session_id)
    if not record or record["user_id"] != user_id or record["status"] != "RUNNING":
        return None

    now = _utc_now()
    elapsed = int((now - record["last_resumed_at"]).total_seconds())
    record["accumulated_seconds"] += max(0, elapsed)
    record["status"] = "PAUSED"
    record["last_resumed_at"] = None
    return record


def resume_session(session: Session, user_id: int, session_id: int) -> Optional[dict]:
    _ = session
    record = _sessions.get(session_id)
    if not record or record["user_id"] != user_id or record["status"] != "PAUSED":
        return None

    record["status"] = "RUNNING"
    record["last_resumed_at"] = _utc_now()
    return {
        "status": record["status"],
        "accumulatedSeconds": record["accumulated_seconds"],
    }


def stop_session(session: Session, user_id: int, session_id: int) -> Optional[dict]:
    record = _sessions.get(session_id)
    if not record or record["user_id"] != user_id:
        return None

    # Idempotent: nếu phiên đã kết thúc trước đó thì trả lại kết quả cũ, không ghi trùng DB
    if record["status"] == "STOPPED":
        if isinstance(record.get("stop_result"), dict):
            return record["stop_result"]
        return None

    return _finalize_session(session, record, _utc_now(), cap_to_planned=False)


def get_settings(session: Session, user_id: int) -> dict:
    settings = _ensure_pomo_setting(session, user_id)
    return {
        "focusMinutes": settings.focus_min,
        "breakMinutes": settings.break_min,
    }


def update_settings(
    session: Session, user_id: int, focus_minutes: int, break_minutes: int
) -> dict:
    _ensure_pomo_setting(session, user_id)
    updated = pomo_crud.update_pomo_setting(
        session,
        user_id,
        focus_min=focus_minutes,
        break_min=break_minutes,
    )
    return {
        "focusMinutes": updated.focus_min,
        "breakMinutes": updated.break_min,
    }


def get_miniplayer_preference(session: Session, user_id: int) -> bool:
    _ = session
    return _miniplayer.get(user_id, False)


def sync_miniplayer_preference(
    session: Session, user_id: int, is_mini_player: bool
) -> None:
    _ = session
    _miniplayer[user_id] = is_mini_player

