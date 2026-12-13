import calendar
from datetime import UTC, datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from Models import User, pomo_session
from sqlalchemy import func
from sqlmodel import Session, col, select


def _get_vn_tz() -> tzinfo:
    try:
        return ZoneInfo("Asia/Ho_Chi_Minh")
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        return timezone(timedelta(hours=7))


def _get_utc_bounds(period: str) -> tuple[datetime, datetime]:
    if period == "ALL_TIME":
        return None, None
    now_local = datetime.now(UTC).astimezone(_get_vn_tz())
    today = now_local.date()
    if period == "WEEKLY":
        start_date = today - timedelta(days=today.weekday())
        end_date = start_date + timedelta(days=6)
    else:
        days_in_month = calendar.monthrange(today.year, today.month)[1]
        start_date = today.replace(day=1)
        end_date = today.replace(day=days_in_month)

    start_local = datetime.combine(start_date, datetime.min.time(), tzinfo=_get_vn_tz())
    end_local = datetime.combine(end_date, datetime.max.time(), tzinfo=_get_vn_tz())
    return start_local.astimezone(UTC), end_local.astimezone(UTC)


def get_leaderboard(
    session: Session,
    current_user_id: int,
    period: str = "ALL_TIME",
    limit: int = 50,
) -> dict:
    start_utc, end_utc = _get_utc_bounds(period)
    total_min_expr = func.coalesce(func.sum(pomo_session.duration_min), 0).label(
        "total_minutes"
    )
    stmt = (
        select(
            User.id,
            User.username,
            total_min_expr,
        )
        .join(pomo_session, col(pomo_session.user_id) == col(User.id))
        .where(col(pomo_session.duration_min) > 0)
    )
    if start_utc is not None and end_utc is not None:
        stmt = stmt.where(
            col(pomo_session.completed_at) >= start_utc,
            col(pomo_session.completed_at) <= end_utc,
        )
    stmt = stmt.group_by(User.id, User.username).order_by(
        total_min_expr.desc(), col(User.id).asc()
    )
    rows = session.exec(stmt).all()
    if not rows:
        return {
            "currentUserRank": None,
            "leaderboard": [],
        }
    current_user_rank: int | None = None
    leaderboard = []

    for idx, (uid, name, total_mins) in enumerate(rows, start=1):
        uid_int = int(uid)
        if uid_int == int(current_user_id):
            current_user_rank = idx

        if idx <= limit:
            leaderboard.append(
                {
                    "rank": idx,
                    "displayName": name or f"User #{uid_int}",
                    "totalStudyMinutes": max(0, int(total_mins or 0)),
                }
            )

    return {
        "currentUserRank": current_user_rank,
        "leaderboard": leaderboard,
    }
