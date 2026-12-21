import itertools
from time import time
from typing import List, Optional


class ClientPayloadBuilder:
    """Class hỗ trợ tạo cấu trúc JSON chuẩn và URL trước khi đưa vào QThread"""

    BASE_URL = "https://nt106-r11-nhom15.onrender.com"
    _req_counter = itertools.count(1000)

    ENDPOINTS = {
        # Auth & Profile (UC22 - UC27, UC30)
        "AUTH_REGISTER": "/api/auth/register",
        "AUTH_LOGIN": "/api/auth/login",
        "AUTH_LOGOUT": "/api/auth/logout",
        "AUTH_FORGOT_PASSWORD": "/api/auth/forgot-password",
        "PROFILE_GET": "/api/profile",
        "PROFILE_UPDATE": "/api/profile/update",
        "PROFILE_DELETE": "/api/profile/delete",
        # UC1 - UC3: Pomodoro
        "POMODORO_START": "/api/pomodoro/start",
        "POMODORO_PAUSE": "/api/pomodoro/pause",
        "POMODORO_RESUME": "/api/pomodoro/resume",
        "POMODORO_STOP": "/api/pomodoro/stop",
        "POMODORO_SETTINGS_GET": "/api/pomodoro/settings/get",
        "POMODORO_SETTINGS_UPDATE": "/api/pomodoro/settings/update",
        "POMODORO_GET_PREFERENCE": "/api/pomodoro/miniplayer/get",
        "POMODORO_SYNC_PREFERENCE": "/api/pomodoro/miniplayer/sync",
        # UC4 - UC7: Schedule
        "SCHEDULE_GET_LIST": "/api/schedule/list",
        "SCHEDULE_ADD": "/api/schedule/add",
        "SCHEDULE_UPDATE": "/api/schedule/update",
        "SCHEDULE_DELETE": "/api/schedule/delete",
        # UC8 - UC11: Note
        "NOTE_GET_LIST": "/api/note/list",
        "NOTE_ADD": "/api/note/add",
        "NOTE_UPDATE": "/api/note/update",
        "NOTE_DELETE": "/api/note/delete",
        # UC12: Reminder
        "REMINDER_CONFIG_GET": "/api/reminder/config/get",
        "REMINDER_CONFIG_UPDATE": "/api/reminder/config/update",
        "REMINDER_GET_UPCOMING": "/api/reminder/upcoming",
        # UC13 - UC15: Study Plan
        "PLAN_GET_LIST": "/api/plan/list",
        "PLAN_CREATE": "/api/plan/create",
        "PLAN_UPDATE": "/api/plan/update",
        "PLAN_DELETE": "/api/plan/delete",
        # UC16: Statistic
        "STATISTIC_GET_CHART": "/api/statistic/view",
        # UC18: Score & GPA
        "SCORE_ESTIMATE_GPA": "/api/score/estimate",
        # UC17, UC28, UC29: Badge & Achievement
        "BADGE_CHECK_UNLOCK": "/api/badge/check-unlock",
        "BADGE_GET_LIST": "/api/badge/list",
        "BADGE_SET_DISPLAY": "/api/badge/display",
        # UC19, UC20 & List/Detail: Study Group
        "GROUP_GET_LIST": "/api/group/list",
        "GROUP_GET_DETAIL": "/api/group/detail",
        "GROUP_CREATE_INVITE": "/api/group/invite-code",
        "GROUP_JOIN": "/api/group/join",
        # UC21: Leaderboard
        "LEADERBOARD_GET": "/api/leaderboard/view",
    }

    @classmethod
    def next_request_id(cls) -> int:
        return next(cls._req_counter)

    @classmethod
    def get_url(cls, action: str) -> str:
        return f"{cls.BASE_URL}{cls.ENDPOINTS[action]}"

    @staticmethod
    def build_auth_header(token: str) -> dict:
        """Dùng cho mọi API cần Header có Bearer Token"""
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        }

    # --- Auth & Profile (UC22 - UC27, UC30) ---
    @staticmethod
    def build_register_payload(
        req_id: int, username: str, password: str, display_name: str
    ) -> dict:
        return {
            "action": "AUTH_REGISTER",
            "requestId": req_id,
            "data": {
                "username": username,
                "password": password,
                "displayName": display_name,
            },
        }

    @staticmethod
    def build_login_payload(req_id: int, username: str, password: str) -> dict:
        return {
            "action": "AUTH_LOGIN",
            "requestId": req_id,
            "data": {
                "username": username,
                "password": password,
            },
        }

    @staticmethod
    def build_forgot_password_payload(
        req_id: int,
        username: str,
        display_name: str,
        new_password: str,
    ) -> dict:
        return {
            "action": "AUTH_FORGOT_PASSWORD",
            "requestId": req_id,
            "data": {
                "username": username,
                "displayName": display_name,
                "newPassword": new_password,
            },
        }

    @staticmethod
    def build_profile_update_payload(
        req_id: int, display_name: str, old_password: str, new_password: str
    ) -> dict:
        return {
            "action": "PROFILE_UPDATE",
            "requestId": req_id,
            "data": {
                "displayName": display_name,
                "oldPassword": old_password,
                "newPassword": new_password,
            },
        }

    # --- UC1: Pomodoro Start / Pause / Resume / Stop ---
    @staticmethod
    def build_pomodoro_start_payload(
        req_id: int,
        focus_minutes: int,
        break_minutes: int,
        plan_id: Optional[int] = None,
    ) -> dict:
        return {
            "action": "POMODORO_START",
            "requestId": req_id,
            "data": {
                "planId": plan_id,
                "focusMinutes": focus_minutes,
                "breakMinutes": break_minutes,
            },
        }

    @staticmethod
    def build_pomodoro_pause_payload(req_id: int, session_id: int) -> dict:
        return {
            "action": "POMODORO_PAUSE",
            "requestId": req_id,
            "data": {"sessionId": session_id},
        }

    @staticmethod
    def build_pomodoro_resume_payload(req_id: int, session_id: int) -> dict:
        return {
            "action": "POMODORO_RESUME",
            "requestId": req_id,
            "data": {"sessionId": session_id},
        }

    @staticmethod
    def build_pomodoro_stop_payload(req_id: int, session_id: int) -> dict:
        return {
            "action": "POMODORO_STOP",
            "requestId": req_id,
            "data": {"sessionId": session_id},
        }

    # --- UC2: Pomodoro Settings ---
    @staticmethod
    def build_pomodoro_settings_get_payload(req_id: int) -> dict:
        return {
            "action": "POMODORO_SETTINGS_GET",
            "requestId": req_id,
            "data": {},
        }

    @staticmethod
    def build_pomodoro_settings_update_payload(
        req_id: int, focus_minutes: int, break_minutes: int
    ) -> dict:
        return {
            "action": "POMODORO_SETTINGS_UPDATE",
            "requestId": req_id,
            "data": {
                "focusMinutes": focus_minutes,
                "breakMinutes": break_minutes,
            },
        }

    # --- UC3: Mini-player ---
    @staticmethod
    def build_miniplayer_get_payload(req_id: int) -> dict:
        return {
            "action": "POMODORO_GET_PREFERENCE",
            "requestId": req_id,
            "data": {},
        }

    @staticmethod
    def build_miniplayer_sync_payload(req_id: int, is_mini_player: bool) -> dict:
        return {
            "action": "POMODORO_SYNC_PREFERENCE",
            "requestId": req_id,
            "data": {"isMiniPlayer": is_mini_player},
        }

    # --- UC4 - UC7: Schedule ---
    @staticmethod
    def build_schedule_list_payload(
        req_id: int,
        view_mode: str,
        start_date: str,
        end_date: str,
        timezone_str: str = "Asia/Ho_Chi_Minh",
    ) -> dict:
        return {
            "action": "SCHEDULE_GET_LIST",
            "requestId": req_id,
            "data": {
                "viewMode": view_mode,
                "startDate": start_date,
                "endDate": end_date,
                "timezone": timezone_str,
            },
        }

    @staticmethod
    def build_schedule_add_payload(
        req_id: int,
        title: str,
        event_type: str,
        start_time_iso: str,
        end_time_iso: str,
    ) -> dict:
        return {
            "action": "SCHEDULE_ADD",
            "requestId": req_id,
            "data": {
                "title": title,
                "eventType": event_type,
                "startTime": start_time_iso,
                "endTime": end_time_iso,
            },
        }

    @staticmethod
    def build_schedule_update_payload(
        req_id: int,
        event_id: int,
        title: str,
        event_type: str,
        start_time_iso: str,
        end_time_iso: str,
    ) -> dict:
        return {
            "action": "SCHEDULE_UPDATE",
            "requestId": req_id,
            "data": {
                "eventId": event_id,
                "title": title,
                "eventType": event_type,
                "startTime": start_time_iso,
                "endTime": end_time_iso,
            },
        }

    @staticmethod
    def build_schedule_delete_payload(req_id: int, event_id: int) -> dict:
        return {
            "action": "SCHEDULE_DELETE",
            "requestId": req_id,
            "data": {"eventId": event_id},
        }

    # --- UC8 - UC11: Note ---
    @staticmethod
    def build_note_list_payload(req_id: int, page: int = 1, limit: int = 20) -> dict:
        return {
            "action": "NOTE_GET_LIST",
            "requestId": req_id,
            "data": {"page": page, "limit": limit},
        }

    @staticmethod
    def build_note_add_payload(
        req_id: int, title: str, content: str, is_todo_list: bool = False
    ) -> dict:
        return {
            "action": "NOTE_ADD",
            "requestId": req_id,
            "data": {
                "title": title,
                "content": content,
                "isTodoList": is_todo_list,
            },
        }

    @staticmethod
    def build_note_update_payload(
        req_id: int,
        note_id: int,
        title: str,
        content: str,
        is_todo_list: bool,
        is_done: bool,
    ) -> dict:
        return {
            "action": "NOTE_UPDATE",
            "requestId": req_id,
            "data": {
                "noteId": note_id,
                "title": title,
                "content": content,
                "isTodoList": is_todo_list,
                "isDone": is_done,
            },
        }

    @staticmethod
    def build_note_delete_payload(req_id: int, note_id: int) -> dict:
        return {
            "action": "NOTE_DELETE",
            "requestId": req_id,
            "data": {"noteId": note_id},
        }

    # --- UC12: Reminder ---
    @staticmethod
    def build_reminder_get_payload(req_id: int) -> dict:
        return {
            "action": "REMINDER_CONFIG_GET",
            "requestId": req_id,
            "data": {},
        }

    @staticmethod
    def build_reminder_update_payload(
        req_id: int,
        study_enabled: bool,
        study_minutes: int,
        break_enabled: bool,
        break_minutes: int,
        deadline_enabled: bool,
        deadline_minutes: int,
    ) -> dict:
        return {
            "action": "REMINDER_CONFIG_UPDATE",
            "requestId": req_id,
            "data": {
                "studyReminder": {
                    "enabled": study_enabled,
                    "notifyBeforeMinutes": study_minutes,
                },
                "breakReminder": {
                    "enabled": break_enabled,
                    "notifyBeforeMinutes": break_minutes,
                },
                "deadlineReminder": {
                    "enabled": deadline_enabled,
                    "notifyBeforeMinutes": deadline_minutes,
                },
            },
        }

    @staticmethod
    def build_reminder_upcoming_payload(
        req_id: int,
        window_minutes: Optional[int] = 1440,
        only_due_now: bool = False,
    ) -> dict:
        return {
            "action": "REMINDER_GET_UPCOMING",
            "requestId": req_id,
            "data": {
                "windowMinutes": window_minutes,
                "onlyDueNow": only_due_now,
            },
        }

    # --- UC13 - UC15: Study Plan ---
    @staticmethod
    def build_plan_list_payload(req_id: int) -> dict:
        return {
            "action": "PLAN_GET_LIST",
            "requestId": req_id,
            "data": {},
        }

    @staticmethod
    def build_plan_create_payload(
        req_id: int, plan_name: str, target_minutes: int
    ) -> dict:
        return {
            "action": "PLAN_CREATE",
            "requestId": req_id,
            "data": {
                "planName": plan_name,
                "targetMinutes": target_minutes,
            },
        }

    @staticmethod
    def build_plan_update_payload(
        req_id: int, plan_id: int, plan_name: str, target_minutes: int
    ) -> dict:
        return {
            "action": "PLAN_UPDATE",
            "requestId": req_id,
            "data": {
                "planId": plan_id,
                "planName": plan_name,
                "targetMinutes": target_minutes,
            },
        }

    @staticmethod
    def build_plan_delete_payload(req_id: int, plan_id: int) -> dict:
        return {
            "action": "PLAN_DELETE",
            "requestId": req_id,
            "data": {"planId": plan_id},
        }

    # --- UC16: Statistic ---
    @staticmethod
    def build_statistic_view_payload(
        req_id: int,
        filter_type: str = "WEEK",
        timezone_str: str = "Asia/Ho_Chi_Minh",
        subject_tag: Optional[str] = None,
    ) -> dict:
        return {
            "action": "STATISTIC_GET_CHART",
            "requestId": req_id,
            "data": {
                "filterType": filter_type,
                "timezone": timezone_str,
                "subjectTag": subject_tag,
            },
        }

    # --- UC18: Score & GPA ---
    @staticmethod
    def build_score_estimate_payload(
        req_id: int,
        current_scores: List[dict],
        remaining_weight_percent: float,
        target_gpa: float,
        scale: float = 10.0,
    ) -> dict:
        return {
            "action": "SCORE_ESTIMATE_GPA",
            "requestId": req_id,
            "data": {
                "currentScores": current_scores,
                "remainingWeightPercent": remaining_weight_percent,
                "targetGPA": target_gpa,
                "scale": scale,
            },
        }

    build_statistic_chart_payload = build_statistic_view_payload
    build_score_estimate_gpa_payload = build_score_estimate_payload

    # --- UC17, UC28, UC29: Badge & Achievement ---
    @staticmethod
    def build_badge_check_unlock_payload(
        req_id: int, session_id: Optional[int] = None
    ) -> dict:
        data: dict = {"sessionId": session_id} if session_id is not None else {}
        return {
            "action": "BADGE_CHECK_UNLOCK",
            "requestId": req_id,
            "data": data,
        }

    @staticmethod
    def build_badge_list_payload(req_id: int) -> dict:
        return {
            "action": "BADGE_GET_LIST",
            "requestId": req_id,
            "data": {},
        }

    @staticmethod
    def build_badge_display_payload(req_id: int, badge_ids: List[int]) -> dict:
        return {
            "action": "BADGE_SET_DISPLAY",
            "requestId": req_id,
            "data": {"badgeIds": badge_ids},
        }

    build_badge_set_display_payload = build_badge_display_payload

    # --- UC19, UC20 & List/Detail: Study Group ---
    @staticmethod
    def build_group_list_payload(req_id: int) -> dict:
        return {
            "action": "GROUP_GET_LIST",
            "requestId": req_id,
            "data": {},
        }

    @staticmethod
    def build_group_detail_payload(req_id: int, group_id: int) -> dict:
        return {
            "action": "GROUP_GET_DETAIL",
            "requestId": req_id,
            "data": {"groupId": group_id},
        }

    @staticmethod
    def build_group_create_invite_payload(
        req_id: int,
        plan_id: int,
        expires_at: Optional[str] = None,
        max_uses: Optional[int] = None,
    ) -> dict:
        data: dict = {"planId": plan_id}
        if expires_at is not None:
            data["expiresAt"] = expires_at
        if max_uses is not None:
            data["maxUses"] = max_uses
        return {
            "action": "GROUP_CREATE_INVITE",
            "requestId": req_id,
            "data": data,
        }

    @staticmethod
    def build_group_join_payload(req_id: int, invite_code: str) -> dict:
        return {
            "action": "GROUP_JOIN",
            "requestId": req_id,
            "data": {"inviteCode": invite_code},
        }

    # --- UC21: Leaderboard ---
    @staticmethod
    def build_leaderboard_payload(
        req_id: int, period: str = "ALL_TIME", limit: int = 50
    ) -> dict:
        return {
            "action": "LEADERBOARD_GET",
            "requestId": req_id,
            "data": {
                "period": period,
                "limit": limit,
            },
        }

