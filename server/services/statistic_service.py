import calendar
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Dict, List, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from Models import StudyPlan, pomo_session
from sqlmodel import Session, col, select

WEEKDAY_LABELS = [
    "Thứ 2",
    "Thứ 3",
    "Thứ 4",
    "Thứ 5",
    "Thứ 6",
    "Thứ 7",
    "Chủ nhật",
]


def _resolve_tz(tz_name: Optional[str]) -> tzinfo:
    name = (tz_name or "Asia/Ho_Chi_Minh").strip()
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        lower = name.lower()
        if any(k in lower for k in ("ho_chi_minh", "saigon", "bangkok", "vietnam", "+07")):
            return timezone(timedelta(hours=7))
        return timezone.utc


def _to_local(dt: datetime, tz: tzinfo) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(tz)


def get_study_chart(
    session: Session,
    user_id: int,
    filter_type: str,
    timezone_str: str = "Asia/Ho_Chi_Minh",
    subject_tag: Optional[str] = None,
) -> dict:
    tz = _resolve_tz(timezone_str)
    now_local = datetime.now(timezone.utc).astimezone(tz)
    today = now_local.date()

    if filter_type == "DAY":
        start_date = today - timedelta(days=6)
        end_date = today
        buckets: List[str] = [
            (start_date + timedelta(days=i)).isoformat() for i in range(7)
        ]
    elif filter_type == "WEEK":
        start_date = today - timedelta(days=today.weekday())
        end_date = start_date + timedelta(days=6)
        buckets = list(WEEKDAY_LABELS)
    else:  # "MONTH"
        days_in_month = calendar.monthrange(today.year, today.month)[1]
        start_date = today.replace(day=1)
        end_date = today.replace(day=days_in_month)
        num_weeks = (days_in_month - 1) // 7 + 1
        buckets = [f"Tuần {w}" for w in range(1, num_weeks + 1)]

    sessions = list(
        session.exec(
            select(pomo_session).where(col(pomo_session.user_id) == user_id)
        ).all()
    )
    if not sessions:
        return {"totalStudyMinutes": 0, "chartData": []}

    plan_ids = list({ps.plan_id for ps in sessions if ps.plan_id is not None})
    plan_name_map: Dict[int, str] = {}
    if plan_ids:
        plans = session.exec(
            select(StudyPlan).where(col(StudyPlan.id).in_(plan_ids))
        ).all()
        plan_name_map = {int(p.id): p.name for p in plans if p.id is not None}

    raw_tag = (subject_tag or "").strip()
    is_all_subjects = (not raw_tag) or (raw_tag.lower() in ("tất cả", "all"))
    filter_tag_lower = raw_tag.lower()

    bucket_by_tag: Dict[str, Dict[str, int]] = {label: {} for label in buckets}
    total_minutes = 0

    for ps in sessions:
        local_dt = _to_local(ps.completed_at, tz)
        local_date = local_dt.date()
        if local_date < start_date or local_date > end_date:
            continue

        session_tag = (
            plan_name_map.get(ps.plan_id, "Tự do")
            if ps.plan_id is not None
            else "Tự do"
        )
        if not is_all_subjects and session_tag.strip().lower() != filter_tag_lower:
            continue

        mins = max(0, int(ps.duration_min))
        if filter_type == "DAY":
            label = local_date.isoformat()
        elif filter_type == "WEEK":
            label = WEEKDAY_LABELS[local_date.weekday()]
        else:
            week_idx = (local_date.day - 1) // 7 + 1
            label = f"Tuần {week_idx}"

        if label in bucket_by_tag and mins > 0:
            bucket_by_tag[label][session_tag] = (
                bucket_by_tag[label].get(session_tag, 0) + mins
            )
            total_minutes += mins

    if total_minutes == 0:
        return {"totalStudyMinutes": 0, "chartData": []}

    chart_data: List[dict] = []
    for label in buckets:
        tag_map = bucket_by_tag[label]
        if is_all_subjects:
            if not tag_map:
                # Giữ đủ cột trục X nhưng để subjectTag rỗng để không hiện mục rác trong dropdown
                chart_data.append(
                    {"label": label, "subjectTag": "", "studyMinutes": 0}
                )
            else:
                for tag_name, mins in sorted(tag_map.items()):
                    chart_data.append(
                        {"label": label, "subjectTag": tag_name, "studyMinutes": mins}
                    )
        else:
            chart_data.append(
                {
                    "label": label,
                    "subjectTag": raw_tag,
                    "studyMinutes": sum(tag_map.values()),
                }
            )

    return {
        "totalStudyMinutes": total_minutes,
        "chartData": chart_data,
    }
