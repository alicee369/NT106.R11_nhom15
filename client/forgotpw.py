from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from api_worker import APIRequestManager


class ForgotPasswordDialog(QDialog):
    """UC30: Quên mật khẩu - đặt lại mật khẩu bằng Tên đăng nhập + Tên hiển thị."""

    def __init__(self, parent=None, username: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Quên mật khẩu")
        self.setModal(True)
        self.setFixedWidth(440)

        self.api_manager = APIRequestManager(self)
        self._busy = False

        self._build_ui()
        self._apply_styles()

        if username:
            self.username_input.setText(username)

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(6)

        title = QLabel("Quên mật khẩu?", objectName="dlgTitle")
        subtitle = QLabel(
            "Nhập tên đăng nhập và tên hiển thị để đặt lại mật khẩu mới.",
            objectName="dlgSubtitle",
        )
        subtitle.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addSpacing(14)

        self.username_input = self._add_field(layout, "Tên đăng nhập")
        self.display_name_input = self._add_field(layout, "Tên hiển thị")
        self.new_password_input = self._add_field(
            layout, "Mật khẩu mới", password=True
        )
        self.confirm_password_input = self._add_field(
            layout, "Xác nhận mật khẩu mới", password=True
        )

        self.status_label = QLabel("", objectName="statusLabel")
        self.status_label.setWordWrap(True)
        self.status_label.hide()
        layout.addWidget(self.status_label)

        layout.addSpacing(10)
        self.submit_btn = QPushButton("Xác nhận", objectName="primaryBtn")
        self.submit_btn.setCursor(Qt.PointingHandCursor)
        self.submit_btn.clicked.connect(self._on_submit)
        layout.addWidget(self.submit_btn)

        self.cancel_btn = QPushButton("Quay lại đăng nhập", objectName="linkBtn")
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.clicked.connect(self.reject)
        layout.addWidget(self.cancel_btn, alignment=Qt.AlignHCenter)

        self.confirm_password_input.returnPressed.connect(self._on_submit)

    def _add_field(self, layout, label_text: str, password: bool = False) -> QLineEdit:
        lbl = QLabel(label_text, objectName="fieldLabel")
        edit = QLineEdit()
        edit.setMinimumHeight(44)
        if password:
            edit.setEchoMode(QLineEdit.Password)
        layout.addWidget(lbl)
        layout.addWidget(edit)
        layout.addSpacing(6)
        return edit

    def _apply_styles(self):
        # Bảng màu lấy theo màn hình đăng nhập: nền #171D2E, ô nhập #0B1020, nút tím #7C3AED
        self.setStyleSheet(
            """
            QDialog { background-color: #171D2E; }
            QLabel { color: #F8FAFC; background: transparent; }
            QLabel#dlgTitle { font-size: 24px; font-weight: bold; }
            QLabel#dlgSubtitle { color: #94A3B8; font-size: 13px; }
            QLabel#fieldLabel { font-size: 14px; color: #E2E8F0; }
            QLabel#statusLabel { font-size: 13px; padding-top: 2px; }
            QLineEdit {
                background-color: #0B1020;
                border: 1px solid #28334B;
                border-radius: 8px;
                padding: 0 14px;
                color: #F8FAFC;
                font-size: 14px;
                selection-background-color: #2A7F8F;
            }
            QLineEdit:focus { border: 1px solid #8055D9; }
            QPushButton#primaryBtn {
                background-color: #7C3AED;
                color: #FFFFFF;
                border: none;
                border-radius: 8px;
                min-height: 46px;
                font-size: 15px;
                font-weight: bold;
            }
            QPushButton#primaryBtn:hover { background-color: #8B5CF6; }
            QPushButton#primaryBtn:disabled { background-color: #3B2A66; color: #94A3B8; }
            QPushButton#linkBtn {
                background: transparent;
                border: none;
                color: #67E8F9;
                font-size: 13px;
                text-decoration: underline;
                padding: 8px;
            }
            QPushButton#linkBtn:hover { color: #A5F3FC; }
            QPushButton#linkBtn:disabled { color: #475569; }
            """
        )

    # ------------------------------------------------------------- helpers
    def _show_status(self, text: str, ok: bool = False):
        color = "#4ADE80" if ok else "#F87171"
        self.status_label.setStyleSheet(f"color: {color};")
        self.status_label.setText(text)
        self.status_label.show()

    def _set_busy(self, busy: bool):
        self._busy = busy
        for w in (
            self.username_input,
            self.display_name_input,
            self.new_password_input,
            self.confirm_password_input,
            self.cancel_btn,
        ):
            w.setEnabled(not busy)
        self.submit_btn.setEnabled(not busy)
        self.submit_btn.setText("Đang xử lý..." if busy else "Xác nhận")

    # ------------------------------------------------------------- actions
    def _on_submit(self):
        if self._busy:
            return

        username = self.username_input.text().strip()
        display_name = self.display_name_input.text().strip()
        new_pw = self.new_password_input.text()
        confirm_pw = self.confirm_password_input.text()

        if not username or not display_name or not new_pw or not confirm_pw:
            self._show_status("Vui lòng nhập đầy đủ tất cả các trường.")
            return
        if new_pw != confirm_pw:
            self._show_status("Mật khẩu xác nhận không khớp.")
            return

        self.status_label.hide()
        self._set_busy(True)
        self.api_manager.forgot_password(
            username=username,
            display_name=display_name,
            new_password=new_pw,
            on_response=self._on_response,
            on_error=self._on_error,
        )

    def _on_response(self, res: dict):
        self._set_busy(False)
        if res.get("success"):
            self._show_status(
                res.get("message") or "Đặt lại mật khẩu thành công.", ok=True
            )
            self.submit_btn.setEnabled(False)
            self.accept()
        else:
            self._show_status(res.get("message") or "Không thể đặt lại mật khẩu.")

    def _on_error(self, msg: str):
        self._set_busy(False)
        self._show_status(msg)

    # Không cho đóng dialog khi request đang chạy (tránh hủy QThread đang chạy)
    def reject(self):
        if self._busy:
            return
        super().reject()

    def closeEvent(self, event):
        if self._busy:
            event.ignore()
            return
        super().closeEvent(event)

