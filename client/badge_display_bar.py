from api_client import ClientPayloadBuilder
from api_worker import APIWorker
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
)

MAX_DISPLAY_BADGES = 3


class BadgeDisplayBar(QFrame):
    """
    Thanh điều khiển trưng bày huy hiệu"""

    # Phát danh sách badgeId vừa lưu thành công để Profile đồng bộ
    display_saved = Signal(list)
    # Phát danh sách badgeId cũ nếu lưu thất bại thì hoàn tác checkbox
    selection_reverted = Signal(list)

    def __init__(self, token: str, max_display: int = MAX_DISPLAY_BADGES, parent=None):
        super().__init__(parent)
        self.token = token
        self.max_display = max_display
        self.workers: list[APIWorker] = []

        self.unlocked_ids: set[int] = set()
        self.selected_ids: list[int] = []
        self.last_saved_ids: list[int] = []

        self.setObjectName("card")
        self._build_ui()
        self._apply_styles()

    def _build_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 12, 18, 12)
        layout.setSpacing(12)

        self.counter_label = QLabel(
            f"Đã chọn trưng bày: 0 / {self.max_display}",
            objectName="summaryValue",
        )
        layout.addWidget(self.counter_label)
        layout.addStretch()

        self.save_btn = QPushButton(
            "Lưu trưng bày",
            objectName="primaryButton",
            clicked=self._on_save_clicked,
        )
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.setEnabled(False)
        layout.addWidget(self.save_btn)

    def sync_from_badges(self, badges: list[dict]):
        """Gọi hàm này sau khi tải xong danh sách từ /api/badge/list."""
        self.unlocked_ids.clear()
        self.selected_ids.clear()

        for b in badges or []:
            if not isinstance(b, dict):
                continue
            bid = b.get("badgeId")
            if bid is None:
                continue
            if b.get("isUnlocked"):
                self.unlocked_ids.add(bid)
                if b.get("isDisplayed"):
                    self.selected_ids.append(bid)

        self.last_saved_ids = list(self.selected_ids)
        self.save_btn.setEnabled(len(self.unlocked_ids) > 0)
        self._update_counter()

    def handle_card_toggle(self, badge_id: int, checked: bool) -> bool:
        """
        Gọi hàm này khi người dùng tick/bỏ tick 1 thẻ huy hiệu.
        Trả về True nếu hợp lệ; trả về False nếu vi phạm (chưa mở khóa hoặc quá giới hạn)"""
        if badge_id not in self.unlocked_ids:
            QMessageBox.warning(
                self,
                "Chưa sở hữu",
                "Bạn chưa mở khóa huy hiệu này nên không thể chọn trưng bày.",
            )
            return False

        if checked:
            if len(self.selected_ids) >= self.max_display:
                QMessageBox.warning(
                    self,
                    "Vượt quá giới hạn",
                    f"Bạn chỉ được chọn tối đa {self.max_display} huy hiệu nổi bật.",
                )
                return False
            if badge_id not in self.selected_ids:
                self.selected_ids.append(badge_id)
        else:
            if badge_id in self.selected_ids:
                self.selected_ids.remove(badge_id)

        self._update_counter()
        return True

    def _update_counter(self):
        self.counter_label.setText(
            f"Đã chọn trưng bày: {len(self.selected_ids)} / {self.max_display}"
        )

    def _on_save_clicked(self):
        if len(self.selected_ids) > self.max_display:
            QMessageBox.warning(
                self,
                "Vượt quá giới hạn",
                f"Chỉ được trưng bày tối đa {self.max_display} huy hiệu.",
            )
            return

        payload = {
            "action": "BADGE_SET_DISPLAY",
            "requestId": ClientPayloadBuilder.next_request_id(),
            "data": {"badgeIds": list(self.selected_ids)},
        }
        url = f"{ClientPayloadBuilder.BASE_URL}/api/badge/display"
        headers = ClientPayloadBuilder.build_auth_header(self.token)

        self.save_btn.setEnabled(False)
        self.save_btn.setText("Đang lưu...")

        worker = APIWorker(url, payload, headers)
        self.workers.append(worker)

        def cleanup():
            if worker in self.workers:
                self.workers.remove(worker)

        def on_response(response: dict):
            cleanup()
            self.save_btn.setEnabled(True)
            self.save_btn.setText("Lưu trưng bày")

            if response.get("success") is True:
                self.last_saved_ids = list(self.selected_ids)
                self.display_saved.emit(list(self.last_saved_ids))
                QMessageBox.information(
                    self,
                    "Thành công",
                    response.get("message")
                    or "Đã cập nhật huy hiệu trưng bày trên hồ sơ.",
                )
            else:
                error_code = response.get("errorCode")
                message = (
                    response.get("message") or "Không thể cập nhật huy hiệu trưng bày."
                )
                if error_code == "BADGE_LIMIT_EXCEEDED":
                    QMessageBox.warning(self, "Vượt giới hạn trưng bày", message)
                else:
                    QMessageBox.warning(self, "Yêu cầu không thành công", message)
                self._rollback()

        def on_error(error_message: str):
            cleanup()
            self.save_btn.setEnabled(True)
            self.save_btn.setText("Lưu trưng bày")
            QMessageBox.warning(self, "Lỗi kết nối", error_message)
            self._rollback()

        worker.response_signal.connect(on_response)
        worker.error_signal.connect(on_error)
        worker.finished.connect(cleanup)
        worker.start()

    def _rollback(self):
        self.selected_ids = list(self.last_saved_ids)
        self._update_counter()
        self.selection_reverted.emit(list(self.last_saved_ids))

    def _apply_styles(self):
        self.setStyleSheet("""
            QFrame#card {
                background-color: #171D2E;
                border: 1px solid #28334B;
                border-radius: 13px;
            }
            QLabel#summaryValue {
                color: #C4B5FD;
                font-size: 14px;
                font-weight: bold;
                background: transparent;
            }
            QPushButton#primaryButton {
                background-color: #6D3CCB;
                border: 1px solid #8055D9;
                color: #FFFFFF;
                border-radius: 8px;
                padding: 8px 16px;
                font-weight: bold;
            }
            QPushButton#primaryButton:hover { background-color: #8055D9; }
            QPushButton#primaryButton:disabled {
                color: #64748B;
                background-color: #1E293B;
                border-color: #28334B;
            }
        """)
