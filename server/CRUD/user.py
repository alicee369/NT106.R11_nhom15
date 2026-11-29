from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from Models import (
    LoginSession,
    PomodoroSettings,
    StudyPlan,
    User,
    notes,
    pomo_session,
    reminder,
    schedule_events,
    study_plan_gr,
    user_badges,
)
from sqlmodel import Session, col, select


def utc_now() -> datetime:
    return datetime.now(UTC)


def _delete_matching(db: Session, statement: Any) -> None:
    for row in db.exec(statement).all():
        db.delete(row)


def register_user(
    db: Session, username: str, password: str, display_name: str | None = None
) -> User:
    username = username.strip()
    display_name = (display_name or username).strip()

    if not username:
        raise ValueError("Tên đăng nhập không được để trống.")
    if not password:
        raise ValueError("Mật khẩu không được để trống.")
    if not display_name:
        raise ValueError("Tên hiển thị không được để trống.")

    existing = db.exec(select(User).where(col(User.username) == username)).first()
    if existing:
        raise ValueError("Tên đăng nhập đã tồn tại.")

    user = User(username=username, display_name=display_name, password=password)
    db.add(user)
    db.commit()
    db.refresh(user)
    assert user.id is not None

    db.add(PomodoroSettings(user_id=user.id))
    db.add(reminder(user_id=user.id))
    db.commit()
    db.refresh(user)
    return user


def login_user(
    db: Session, username: str, password: str, lifetime_hours: int = 24
) -> str:
    if lifetime_hours <= 0:
        raise ValueError("Thời hạn đăng nhập phải lớn hơn 0.")
    user = db.exec(select(User).where(col(User.username) == username.strip())).first()

    if user is None or user.password != password:
        raise ValueError("Tên đăng nhập hoặc mật khẩu không chính xác.")
    assert user.id is not None

    _delete_matching(
        db, select(LoginSession).where(col(LoginSession.user_id) == user.id)
    )
    token = f"user-{user.id}-{utc_now().timestamp()}"
    login_session = LoginSession(
        user_id=user.id,
        token_hash=token,
        created_at=utc_now(),
        expires_at=utc_now() + timedelta(hours=lifetime_hours),
    )
    db.add(login_session)
    db.commit()
    return token


def logout_user(db: Session, token: str) -> bool:
    if not token:
        return False
    login_session = db.exec(
        select(LoginSession).where(
            col(LoginSession.token_hash) == token,
            col(LoginSession.revoked_at).is_(None),
        )
    ).first()

    if login_session is None:
        return False
    login_session.revoked_at = utc_now()
    db.add(login_session)
    db.commit()
    return True


def get_profile(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise ValueError("Không tìm thấy tài khoản.")
    return user


def update_profile(
    db: Session,
    user_id: int,
    *,
    display_name: str | None = None,
    old_password: str | None = None,
    new_password: str | None = None,
) -> User:
    if display_name is not None and not display_name.strip():
        raise ValueError("Tên hiển thị không được để trống.")
    if (old_password is None) != (new_password is None):
        raise ValueError("Khi đổi mật khẩu, cần nhập cả mật khẩu cũ và mật khẩu mới.")
    if new_password is not None and not new_password:
        raise ValueError("Mật khẩu mới không được để trống.")

    user = db.get(User, user_id)
    if user is None:
        raise ValueError("Không tìm thấy tài khoản.")

    if display_name is not None:
        user.display_name = display_name.strip()
    if old_password is not None and new_password is not None:
        if old_password != user.password:
            raise ValueError("Mật khẩu cũ không chính xác.")
        user.password = new_password

    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def delete_user(db: Session, user_id: int) -> bool:
    user = db.get(User, user_id)
    if user is None:
        raise ValueError("Không tìm thấy tài khoản.")

    owned_plan_ids = [
        pid
        for pid in db.exec(
            select(col(StudyPlan.id)).where(col(StudyPlan.user_id) == user_id)
        ).all()
        if pid is not None
    ]

    _delete_matching(
        db, select(study_plan_gr).where(col(study_plan_gr.user_id) == user_id)
    )
    if owned_plan_ids:
        _delete_matching(
            db,
            select(study_plan_gr).where(col(study_plan_gr.plan_id).in_(owned_plan_ids)),
        )
        linked_sessions = db.exec(
            select(pomo_session).where(col(pomo_session.plan_id).in_(owned_plan_ids))
        ).all()
        for sess in linked_sessions:
            sess.plan_id = None
            db.add(sess)

    _delete_matching(db, select(user_badges).where(col(user_badges.user_id) == user_id))
    _delete_matching(
        db, select(pomo_session).where(col(pomo_session.user_id) == user_id)
    )
    _delete_matching(
        db, select(schedule_events).where(col(schedule_events.user_id) == user_id)
    )
    _delete_matching(db, select(notes).where(col(notes.user_id) == user_id))
    _delete_matching(db, select(reminder).where(col(reminder.user_id) == user_id))
    _delete_matching(
        db, select(PomodoroSettings).where(col(PomodoroSettings.user_id) == user_id)
    )
    _delete_matching(db, select(StudyPlan).where(col(StudyPlan.user_id) == user_id))
    _delete_matching(
        db, select(LoginSession).where(col(LoginSession.user_id) == user_id)
    )

    db.delete(user)
    db.commit()
    return True
