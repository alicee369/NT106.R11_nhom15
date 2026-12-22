from typing import Callable, List, Optional

import requests
from api_client import ClientPayloadBuilder
from PySide6.QtCore import QObject, QThread, Signal


class APIWorker(QThread):
    # Signal trả về dict JSON từ Server (cả 200 OK và JSON lỗi nghiệp vụ 400/401/422)
    response_signal = Signal(dict)

    # Signal trả về chuỗi thông báo lỗi khi mất mạng, timeout hoặc server sập
    error_signal = Signal(str)

    # Signal riêng khi HTTP 401 (hết hạn / sai token) để UI điều hướng về đăng nhập
    unauthorized_signal = Signal(dict)

    def __init__(
        self,
        url: str,
        payload: dict,
        headers: Optional[dict] = None,
        timeout: int = 60,
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent)
        self.url = url
        self.payload = payload
        self.headers = headers if headers else {"Content-Type": "application/json"}
        self.timeout = timeout

    def run(self):
        try:
            response = requests.post(
                self.url,
                json=self.payload,
                headers=self.headers,
                timeout=self.timeout,
            )

            body = None
            try:
                body = response.json()
            except ValueError:
                body = None

            if response.status_code == 401:
                err_payload = (
                    body
                    if isinstance(body, dict)
                    else {
                        "action": self.payload.get("action", "UNKNOWN"),
                        "requestId": self.payload.get("requestId", 0),
                        "success": False,
                        "errorCode": "UNAUTHORIZED",
                        "message": "Phiên đăng nhập hết hạn. Vui lòng đăng nhập lại.",
                        "data": None,
                    }
                )
                self.unauthorized_signal.emit(err_payload)
                self.response_signal.emit(err_payload)
                return

            if response.status_code in (400, 422) and isinstance(body, dict):
                self.response_signal.emit(body)
                return

            response.raise_for_status()

            if not isinstance(body, dict):
                self.error_signal.emit(
                    "Dữ liệu phản hồi từ máy chủ không đúng định dạng JSON."
                )
                return

            self.response_signal.emit(body)

        except requests.exceptions.ConnectionError:
            self.error_signal.emit(
                "Mất kết nối mạng hoặc không thể kết nối đến máy chủ."
            )
        except requests.exceptions.Timeout:
            self.error_signal.emit(
                "Máy chủ không phản hồi (Timeout). Đã hủy thao tác hiện tại."
            )
        except requests.exceptions.RequestException as e:
            self.error_signal.emit(f"Lỗi gọi API: {str(e)}")


class APIRequestManager(QObject):
    """
    Quản lý nhiều QThread chạy song song an toàn cho giao diện PySide6.
    Tránh lỗi 'QThread: Destroyed while thread is still running' khi gọi liên tiếp nhiều API.
    """

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._active_workers: list[APIWorker] = []

    def send(
        self,
        payload: dict,
        token: Optional[str] = None,
        on_response: Optional[Callable[[dict], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
        on_unauthorized: Optional[Callable[[dict], None]] = None,
        url: Optional[str] = None,
        timeout: int = 60,
    ) -> APIWorker:
        action = payload.get("action", "")
        target_url = url if url else ClientPayloadBuilder.get_url(action)
        headers = (
            ClientPayloadBuilder.build_auth_header(token)
            if token
            else {"Content-Type": "application/json"}
        )

        worker = APIWorker(
            url=target_url,
            payload=payload,
            headers=headers,
            timeout=timeout,
            parent=self,
        )

        if on_response:
            worker.response_signal.connect(on_response)
        if on_error:
            worker.error_signal.connect(on_error)
        if on_unauthorized:
            worker.unauthorized_signal.connect(on_unauthorized)

        worker.finished.connect(lambda w=worker: self._cleanup(w))
        self._active_workers.append(worker)
        worker.start()
        return worker

    # --- Helper UC30: Quên mật khẩu ---
    def forgot_password(
        self,
        username: str,
        display_name: str,
        new_password: str,
        on_response: Optional[Callable[[dict], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
    ) -> APIWorker:
        req_id = ClientPayloadBuilder.next_request_id()
        payload = ClientPayloadBuilder.build_forgot_password_payload(
            req_id=req_id,
            username=username,
            display_name=display_name,
            new_password=new_password,
        )
        return self.send(
            payload=payload,
            token=None,
            on_response=on_response,
            on_error=on_error,
        )

    # --- Helper Cụm 3: Badge & Achievement (UC17, UC28, UC29) ---
    @staticmethod
    def extract_displayed_badges(badge_list_response: dict) -> List[dict]:
        """Lọc nhanh danh sách huy hiệu đang trưng bày (isDisplayed=True) cho màn hình Profile."""
        if not badge_list_response.get("success"):
            return []
        badges_data = (badge_list_response.get("data") or {}).get("badges") or []
        return [item for item in badges_data if item.get("isDisplayed")]

    def check_badge_unlock(
        self,
        token: str,
        session_id: Optional[int] = None,
        on_response: Optional[Callable[[dict], None]] = None,
        on_new_badges_unlocked: Optional[Callable[[List[dict]], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
        on_unauthorized: Optional[Callable[[dict], None]] = None,
    ) -> APIWorker:
        req_id = ClientPayloadBuilder.next_request_id()
        payload = ClientPayloadBuilder.build_badge_check_unlock_payload(
            req_id, session_id
        )

        def _handle_badge_response(res: dict):
            if on_response:
                on_response(res)
            if on_new_badges_unlocked and res.get("success"):
                badges_data = (res.get("data") or {}).get("newlyUnlockedBadges") or []
                if badges_data:
                    on_new_badges_unlocked(badges_data)

        return self.send(
            payload=payload,
            token=token,
            on_response=_handle_badge_response,
            on_error=on_error,
            on_unauthorized=on_unauthorized,
        )

    def get_badge_list(
        self,
        token: str,
        on_response: Optional[Callable[[dict], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
        on_unauthorized: Optional[Callable[[dict], None]] = None,
    ) -> APIWorker:
        req_id = ClientPayloadBuilder.next_request_id()
        payload = ClientPayloadBuilder.build_badge_list_payload(req_id)
        return self.send(
            payload=payload,
            token=token,
            on_response=on_response,
            on_error=on_error,
            on_unauthorized=on_unauthorized,
        )

    def set_displayed_badges(
        self,
        token: str,
        badge_ids: List[int],
        on_response: Optional[Callable[[dict], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
        on_unauthorized: Optional[Callable[[dict], None]] = None,
    ) -> APIWorker:
        req_id = ClientPayloadBuilder.next_request_id()
        payload = ClientPayloadBuilder.build_badge_display_payload(req_id, badge_ids)
        return self.send(
            payload=payload,
            token=token,
            on_response=on_response,
            on_error=on_error,
            on_unauthorized=on_unauthorized,
        )

    def stop_pomodoro_and_check_badges(
        self,
        token: str,
        session_id: int,
        on_stop_response: Optional[Callable[[dict], None]] = None,
        on_badge_response: Optional[Callable[[dict], None]] = None,
        on_new_badges_unlocked: Optional[Callable[[List[dict]], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
        on_unauthorized: Optional[Callable[[dict], None]] = None,
    ) -> APIWorker:
        """
        Kết thúc phiên Pomodoro (UC1) rồi tự động gọi BADGE_CHECK_UNLOCK (UC17).
        Chỉ gọi callback on_new_badges_unlocked khi có ít nhất 1 huy hiệu mới.
        """
        req_id = ClientPayloadBuilder.next_request_id()
        stop_payload = ClientPayloadBuilder.build_pomodoro_stop_payload(
            req_id, session_id
        )

        def _after_stop(res: dict):
            if on_stop_response:
                on_stop_response(res)
            if res.get("success"):
                self.check_badge_unlock(
                    token=token,
                    session_id=session_id,
                    on_response=on_badge_response,
                    on_new_badges_unlocked=on_new_badges_unlocked,
                    on_error=on_error,
                    on_unauthorized=on_unauthorized,
                )

        return self.send(
            payload=stop_payload,
            token=token,
            on_response=_after_stop,
            on_error=on_error,
            on_unauthorized=on_unauthorized,
        )

    # --- Helper Cụm 4: Study Group (UC19, UC20 & List/Detail) ---
    def get_group_list(
        self,
        token: str,
        on_response: Optional[Callable[[dict], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
        on_unauthorized: Optional[Callable[[dict], None]] = None,
    ) -> APIWorker:
        req_id = ClientPayloadBuilder.next_request_id()
        payload = ClientPayloadBuilder.build_group_list_payload(req_id)
        return self.send(
            payload=payload,
            token=token,
            on_response=on_response,
            on_error=on_error,
            on_unauthorized=on_unauthorized,
        )

    def get_group_detail(
        self,
        token: str,
        group_id: int,
        on_response: Optional[Callable[[dict], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
        on_unauthorized: Optional[Callable[[dict], None]] = None,
    ) -> APIWorker:
        req_id = ClientPayloadBuilder.next_request_id()
        payload = ClientPayloadBuilder.build_group_detail_payload(req_id, group_id)
        return self.send(
            payload=payload,
            token=token,
            on_response=on_response,
            on_error=on_error,
            on_unauthorized=on_unauthorized,
        )

    def create_group_invite(
        self,
        token: str,
        plan_id: int,
        expires_at: Optional[str] = None,
        max_uses: Optional[int] = None,
        on_response: Optional[Callable[[dict], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
        on_unauthorized: Optional[Callable[[dict], None]] = None,
    ) -> APIWorker:
        req_id = ClientPayloadBuilder.next_request_id()
        payload = ClientPayloadBuilder.build_group_create_invite_payload(
            req_id,
            plan_id=plan_id,
            expires_at=expires_at,
            max_uses=max_uses,
        )
        return self.send(
            payload=payload,
            token=token,
            on_response=on_response,
            on_error=on_error,
            on_unauthorized=on_unauthorized,
        )

    def join_group(
        self,
        token: str,
        invite_code: str,
        on_response: Optional[Callable[[dict], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
        on_unauthorized: Optional[Callable[[dict], None]] = None,
    ) -> APIWorker:
        req_id = ClientPayloadBuilder.next_request_id()
        payload = ClientPayloadBuilder.build_group_join_payload(req_id, invite_code)
        return self.send(
            payload=payload,
            token=token,
            on_response=on_response,
            on_error=on_error,
            on_unauthorized=on_unauthorized,
        )

    # --- Helper Cụm 4: Leaderboard (UC21) ---
    def get_leaderboard(
        self,
        token: str,
        period: str = "ALL_TIME",
        limit: int = 50,
        on_response: Callable[[dict], None] | None = None,
        on_error: Callable[[str], None] | None = None,
        on_unauthorized: Callable[[dict], None] | None = None,
    ) -> APIWorker:
        req_id = ClientPayloadBuilder.next_request_id()
        payload = ClientPayloadBuilder.build_leaderboard_payload(
            req_id=req_id,
            period=period,
            limit=limit,
        )
        return self.send(
            payload=payload,
            token=token,
            on_response=on_response,
            on_error=on_error,
            on_unauthorized=on_unauthorized,
        )

    def _cleanup(self, worker: APIWorker):
        if worker in self._active_workers:
            self._active_workers.remove(worker)
        worker.deleteLater()

    def shutdown(self, timeout_ms: int = 1500):
        for worker in list(self._active_workers):
            if worker.isRunning():
                worker.quit()
                worker.wait(timeout_ms)
