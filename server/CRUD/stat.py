from __future__ import annotations

from datetime import UTC, datetime, timedelta

from Models import User, pomo_session
from sqlmodel import Session, func, select


def utc_now() -> datetime:
    return datetime.now(UTC)


def get_study_chart_data(
    db: Session,
    user_id: int,
    *,
    period: str = "day",
    ref_time: datetime | None = None,
) -> list[dict]:
    if period not in ("day", "week"):
        raise ValueError("Chế độ thống kê phải là 'day' hoặc 'week'.")

    now = ref_time or utc_now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    if period == "day":
        start_range = today_start - timedelta(days=6)
        sessions = db.exec(
            select(pomo_session).where(
                pomo_session.user_id == user_id,
                pomo_session.completed_at >= start_range,
            )
        ).all()

        buckets = {
            (start_range + timedelta(days=i)).strftime("%Y-%m-%d"): 0 for i in range(7)
        }
        for s in sessions:
            key = s.completed_at.astimezone(UTC).strftime("%Y-%m-%d")
            if key in buckets:
                buckets[key] += s.duration_min

        return [{"label": k, "minutes": v} for k, v in buckets.items()]

    current_week_start = today_start - timedelta(days=today_start.weekday())
    start_range = current_week_start - timedelta(weeks=3)

    sessions = db.exec(
        select(pomo_session).where(
            pomo_session.user_id == user_id,
            pomo_session.completed_at >= start_range,
        )
    ).all()

    buckets = {
        (start_range + timedelta(weeks=i)).strftime("%Y-%m-%d"): 0 for i in range(4)
    }
    for s in sessions:
        dt = s.completed_at.astimezone(UTC).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        week_key = (dt - timedelta(days=dt.weekday())).strftime("%Y-%m-%d")
        if week_key in buckets:
            buckets[week_key] += s.duration_min

    return [{"label": f"Tuần {k}", "minutes": v} for k, v in buckets.items()]


def get_leaderboard(db: Session, *, limit: int = 10) -> list[dict]:
    if limit <= 0:
        raise ValueError("Số lượng hiển thị phải lớn hơn 0.")

    total_expr = func.coalesce(func.sum(pomo_session.duration_min), 0)
    stmt = (
        select(
            User.id,
            User.display_name,
            total_expr.label("total_min"),
        )
        .outerjoin(pomo_session, pomo_session.user_id == User.id)
        .group_by(User.id, User.display_name)
        .order_by(total_expr.desc(), User.id.asc())
        .limit(limit)
    )

    rows = db.exec(stmt).all()
    leaderboard: list[dict] = []
    for rank, row in enumerate(rows, start=1):
        total_min = int(row.total_min)
        leaderboard.append(
            {
                "rank": rank,
                "user_id": row.id,
                "display_name": row.display_name,
                "total_min": total_min,
                "total_hours": round(total_min / 60, 2),
            }
        )
    return leaderboard
