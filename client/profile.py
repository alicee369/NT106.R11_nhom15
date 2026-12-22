from pathlib import Path
from api_client import ClientPayloadBuilder
from api_worker import APIRequestManager
from update_profile import EditProfileWindow
from achievements import MedallionCanvas
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QGridLayout,
    QMessageBox,
    QInputDialog,
    QLineEdit,
)
from PySide6.QtCore import Qt, Signal


class ProfileWindow(QWidget):
    account_deleted = Signal()
    logged_out = Signal()

    def __init__(self, token: str):
        super().__init__()
        self.token = token
        self.api = APIRequestManager(self)
        self.setWindowTitle("Study Management - Hồ sơ cá nhân")
        self.resize(960, 640)
        self.setMinimumSize(800, 560)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(32, 26, 32, 26)
        main_layout.setSpacing(22)

        header_layout = QHBoxLayout()
        header_layout.addWidget(QLabel("◈ StudyManagement", objectName="brandTitle"))
        header_layout.addStretch()
        header_layout.addWidget(QLabel("●  Tài khoản cá nhân", objectName="accountStatus"))

        main_layout.addLayout(header_layout)
        main_layout.addWidget(QLabel("Hồ sơ cá nhân", objectName="pageTitle"))
        main_layout.addWidget(
            QLabel(
                "Xem thông tin tài khoản và hồ sơ cá nhân của bạn.",
                objectName="pageDescription",
            )
        )

        profile_card = QFrame(objectName="profileCard")
        profile_layout = QHBoxLayout(profile_card)
        profile_layout.setContentsMargins(24, 24, 24, 24)
        profile_layout.setSpacing(20)

        self.avatar = QLabel("??", objectName="avatar")
        self.avatar.setFixedSize(82, 82)
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)

        user_info_layout = QVBoxLayout()
        user_info_layout.setSpacing(7)
        self.full_name = QLabel("Đang tải thông tin...", objectName="fullName")
        user_info_layout.addWidget(self.full_name)
        user_info_layout.addWidget(
            QLabel("Thành viên StudyManagement", objectName="userRole")
        )

        self.badges_layout = QHBoxLayout()
        self.badges_layout.setSpacing(10)
        self.badges_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        user_info_layout.addLayout(self.badges_layout)

        user_info_layout.addWidget(QLabel("Hồ sơ người dùng", objectName="profileNote"))
        user_info_layout.addStretch()

        profile_layout.addWidget(self.avatar)
        profile_layout.addLayout(user_info_layout)
        profile_layout.addStretch()
        main_layout.addWidget(profile_card)

        details_card = QFrame(objectName="detailsCard")
        details_layout = QVBoxLayout(details_card)
        details_layout.setContentsMargins(24, 24, 24, 24)
        details_layout.setSpacing(18)

        details_layout.addWidget(QLabel("Thông tin cá nhân", objectName="detailsTitle"))
        details_layout.addWidget(
            QLabel(
                "Các thông tin hiện có trong hồ sơ của bạn.", objectName="detailsSubtitle"
            )
        )

        self.info_grid = QGridLayout()
        self.info_grid.setHorizontalSpacing(24)
        self.info_grid.setVerticalSpacing(20)
        details_layout.addLayout(self.info_grid)
        details_layout.addStretch()
        main_layout.addWidget(details_card, 1)

        footer_layout = QHBoxLayout()
        update_btn = QPushButton("Cập nhật hồ sơ", clicked=self.handle_update_prompt)
        logout_btn = QPushButton(
            "Đăng xuất",
            clicked=self.handle_logout,
            styleSheet="background-color: #374151; color: white;",
        )
        delete_btn = QPushButton(
            "Xóa tài khoản",
            clicked=self.handle_delete_account,
            styleSheet="background-color: #DC2626; color: white;",
        )

        footer_layout.addWidget(
            QLabel("Thông tin hồ sơ • Chế độ xem", objectName="footerNote")
        )
        footer_layout.addStretch()
        footer_layout.addWidget(update_btn)
        footer_layout.addWidget(logout_btn)
        footer_layout.addWidget(delete_btn)
        main_layout.addLayout(footer_layout)

        self.setStyleSheet("""
            QWidget { background-color: #0B1020; color: #F1F5F9; font-size: 14px; }
            QLabel { background-color: transparent; }
            QLabel#brandTitle { color: #C4B5FD; font-size: 20px; font-weight: bold; }
            QLabel#accountStatus { color: #A78BFA; font-size: 12px; }
            QLabel#pageTitle { color: #F8FAFC; font-size: 28px; font-weight: bold; }
            QLabel#pageDescription, QLabel#detailsSubtitle, QLabel#footerNote { color: #94A3B8; font-size: 12px; }
            QFrame#profileCard, QFrame#detailsCard { background-color: #171D2E; border: 1px solid #28334B; border-radius: 14px; }
            QLabel#avatar { background-color: #35245C; color: #DDD6FE; border: 1px solid #6245A5; border-radius: 41px; font-size: 23px; font-weight: bold; }
            QLabel#fullName { color: #F8FAFC; font-size: 22px; font-weight: bold; }
            QLabel#userRole { color: #C4B5FD; font-size: 13px; }
            QLabel#profileNote { color: #94A3B8; font-size: 12px; }
            QLabel#detailsTitle { color: #F8FAFC; font-size: 19px; font-weight: bold; }
            QPushButton { background-color: #263248; color: #E2E8F0; border: 1px solid #35415A; border-radius: 8px; font-weight: bold; padding: 8px 16px; }
            QPushButton:hover { background-color: #35435D; }
        """)

        self.fetch_profile_data()

    def fetch_profile_data(self):
        if not self.token:
            return
        payload = {
            "action": "PROFILE_GET",
            "requestId": ClientPayloadBuilder.next_request_id(),
            "data": {},
        }
        self.api.send(
            payload=payload,
            token=self.token,
            url=f"{ClientPayloadBuilder.BASE_URL}/api/profile",
            on_response=self.on_profile_response,
            on_error=self.on_profile_error,
        )

    def on_profile_response(self, response):
        if response.get("success") is not True:
            QMessageBox.warning(
                self,
                "Không thể tải hồ sơ",
                response.get("message") or "Máy chủ không trả về thông tin hồ sơ.",
            )
            return

        data = response.get("data")
        if not isinstance(data, dict):
            QMessageBox.warning(self, "Lỗi dữ liệu", "Dữ liệu hồ sơ trả về không hợp lệ.")
            return

        user_id = data.get("userId")
        username = data.get("username")
        display_name = data.get("displayName")
        join_date = data.get("joinDate")

        name = display_name or username or "Người dùng"
        self.full_name.setText(str(name))
        self.avatar.setText(str(name)[:2].upper())

        while self.info_grid.count():
            item = self.info_grid.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()

        fields = [
            ("Mã số người dùng (userId)", user_id),
            ("Tên đăng nhập", username),
            ("Họ và tên hiển thị", display_name),
            ("Ngày tham gia hệ thống", join_date),
        ]
        for idx, (label, val) in enumerate(fields):
            self.info_grid.addWidget(
                self.create_info_field(
                    label, str(val) if val is not None else "Chưa có dữ liệu"
                ),
                idx // 2,
                idx % 2,
            )

        displayed_badges = data.get("displayedBadges")
        if isinstance(displayed_badges, list):
            self._render_displayed_badges(displayed_badges[:3])

    def on_profile_error(self, error_msg):
        self.full_name.setText("Không thể tải hồ sơ")
        QMessageBox.warning(self, "Lỗi tải hồ sơ", error_msg)

    def create_info_field(self, label_text, value_text):
        field = QFrame(
            styleSheet="QFrame { background-color: #0F172A; border: 1px solid #303B53; border-radius: 9px; }"
        )
        field.setMinimumHeight(88)
        layout = QVBoxLayout(field)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        layout.addWidget(
            QLabel(
                label_text,
                styleSheet="color: #94A3B8; font-size: 12px; border: none; background: transparent;",
            )
        )
        layout.addWidget(
            QLabel(
                value_text,
                styleSheet="color: #F8FAFC; font-size: 14px; font-weight: bold; border: none; background: transparent;",
                wordWrap=True,
            )
        )
        layout.addStretch()
        return field

    def handle_update_prompt(self):
        self.edit_window = EditProfileWindow(self.token)
        self.edit_window.profile_updated.connect(self.fetch_profile_data)
        self.edit_window.show()

    def handle_delete_account(self):
        password, ok = QInputDialog.getText(
            self,
            "Xóa tài khoản vĩnh viễn",
            "Nhập mật khẩu để xác nhận xóa:",
            QLineEdit.EchoMode.Password,
        )
        if not ok or not password:
            return

        payload = {
            "action": "PROFILE_DELETE",
            "requestId": ClientPayloadBuilder.next_request_id(),
            "data": {"passwordToConfirm": password},
        }

        def on_res(res):
            if res.get("success"):
                QMessageBox.information(self, "Thông báo", res.get("message"))
                self.account_deleted.emit()
            else:
                QMessageBox.critical(self, "Lỗi", res.get("message"))

        self.api.send(
            payload=payload,
            token=self.token,
            url=f"{ClientPayloadBuilder.BASE_URL}/api/profile/delete",
            on_response=on_res,
            on_error=lambda err: QMessageBox.critical(self, "Lỗi mạng", err),
        )

    def handle_logout(self):
        confirm = QMessageBox.question(
            self,
            "Xác nhận đăng xuất",
            "Bạn có chắc chắn muốn kết thúc phiên làm việc?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return

        payload = {
            "action": "AUTH_LOGOUT",
            "requestId": ClientPayloadBuilder.next_request_id(),
            "data": {},
        }

        def on_logout_success(res):
            if res.get("success"):
                self.token = None
                self.logged_out.emit()
            else:
                QMessageBox.critical(self, "Lỗi", res.get("message"))

        self.api.send(
            payload=payload,
            token=self.token,
            url=f"{ClientPayloadBuilder.BASE_URL}/api/auth/logout",
            on_response=on_logout_success,
            on_error=lambda err: QMessageBox.critical(self, "Lỗi mạng", err),
        )

    def update_badges(self, all_badges: list[dict]):
        displayed = [
            b
            for b in (all_badges or [])
            if isinstance(b, dict) and b.get("isDisplayed") is True
        ][:3]
        self._render_displayed_badges(displayed)

    def _render_displayed_badges(self, displayed: list[dict]):
        while self.badges_layout.count():
            item = self.badges_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        size = 45
        for badge in displayed:
            tooltip = str(badge.get("badgeName") or "")
            icon_url = str(badge.get("iconUrl") or "").strip()
            path = Path(icon_url) if icon_url else None

            if path and path.exists():
                icon_widget = QLabel()
                icon_widget.setFixedSize(size, size)
                icon_widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
                pix = QPixmap(str(path)).scaled(
                    size,
                    size,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                icon_widget.setPixmap(pix)
            else:
                theme = str(badge.get("theme") or "star")
                icon_widget = MedallionCanvas(theme=theme, is_unlocked=True, size=size)

            icon_widget.setToolTip(tooltip)
            self.badges_layout.addWidget(icon_widget)

        self.badges_layout.addStretch()

    def cleanup_workers(self):
        self.api.shutdown()