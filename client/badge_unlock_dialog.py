from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


class BadgeUnlockDialog(QDialog):
    """Popup chúc mừng khi đạt cột mốc mở khóa huy hiệu mới (UC17)."""

    def __init__(self, newly_unlocked_badges: list[dict], parent=None):
        super().__init__(parent)
        self.badges = [b for b in (newly_unlocked_badges or []) if isinstance(b, dict)]
        self.nam = QNetworkAccessManager(self)
        self._icon_labels: dict[QNetworkReply, QLabel] = {}

        self.setWindowTitle("Study Management - Mở khóa huy hiệu")
        self.setMinimumWidth(460)
        self.setMaximumHeight(560)
        self.setModal(True)
        self._build_ui()
        self._apply_styles()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 20)
        root.setSpacing(14)

        eyebrow = QLabel("THÀNH TỰU MỚI", objectName="eyebrow")
        title = QLabel("Chúc mừng! Bạn vừa mở khóa huy hiệu", objectName="dialogTitle")
        title.setWordWrap(True)
        subtitle = QLabel(
            f"Bạn vừa đạt thêm {len(self.badges)} huy hiệu mới.",
            objectName="mutedText",
        )

        root.addWidget(eyebrow)
        root.addWidget(title)
        root.addWidget(subtitle)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        list_layout = QVBoxLayout(container)
        list_layout.setContentsMargins(0, 4, 4, 4)
        list_layout.setSpacing(10)

        for badge in self.badges:
            list_layout.addWidget(self._create_badge_item(badge))

        list_layout.addStretch()
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        close_btn = QPushButton("Đóng", objectName="primaryButton", clicked=self.accept)
        btn_row.addWidget(close_btn)
        root.addLayout(btn_row)

    def _create_badge_item(self, badge: dict) -> QFrame:
        card = QFrame(objectName="badgeItem")
        row = QHBoxLayout(card)
        row.setContentsMargins(14, 12, 14, 12)
        row.setSpacing(14)

        icon_label = QLabel("🏆", objectName="badgeIcon")
        icon_label.setFixedSize(52, 52)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(icon_label)

        icon_url = badge.get("iconUrl")
        if icon_url:
            self._load_icon_async(str(icon_url), icon_label)

        info = QVBoxLayout()
        info.setSpacing(4)
        name_lbl = QLabel(
            str(badge.get("badgeName") or "Huy hiệu mới"), objectName="badgeName"
        )
        name_lbl.setWordWrap(True)
        desc_lbl = QLabel(str(badge.get("description") or ""), objectName="mutedText")
        desc_lbl.setWordWrap(True)

        info.addWidget(name_lbl)
        info.addWidget(desc_lbl)
        row.addLayout(info, 1)
        return card

    def _load_icon_async(self, url: str, target_label: QLabel):
        reply = self.nam.get(QNetworkRequest(QUrl(url)))
        self._icon_labels[reply] = target_label
        reply.finished.connect(lambda r=reply: self._on_icon_loaded(r))

    def _on_icon_loaded(self, reply: QNetworkReply):
        label = self._icon_labels.pop(reply, None)
        if label and reply.error() == QNetworkReply.NetworkError.NoError:
            pixmap = QPixmap()
            if pixmap.loadFromData(reply.readAll()):
                label.setPixmap(
                    pixmap.scaled(
                        40,
                        40,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
        reply.deleteLater()

    def _apply_styles(self):
        self.setStyleSheet("""
            QDialog { background-color: #0B1020; color: #F1F5F9; font-size: 14px; }
            QLabel { background: transparent; }
            QLabel#eyebrow { color: #A78BFA; font-size: 11px; font-weight: bold; }
            QLabel#dialogTitle { color: #F8FAFC; font-size: 19px; font-weight: bold; }
            QLabel#badgeName { color: #F8FAFC; font-size: 15px; font-weight: bold; }
            QLabel#mutedText { color: #94A3B8; font-size: 12px; }
            QFrame#badgeItem {
                background-color: #171D2E;
                border: 1px solid #28334B;
                border-radius: 12px;
            }
            QLabel#badgeIcon {
                background-color: #0F172A;
                border: 1px solid #35415A;
                border-radius: 10px;
                font-size: 22px;
            }
            QPushButton#primaryButton {
                background-color: #6D3CCB;
                border: 1px solid #8055D9;
                color: #FFFFFF;
                border-radius: 8px;
                padding: 8px 20px;
                font-weight: bold;
            }
            QPushButton#primaryButton:hover { background-color: #8055D9; }
        """)


def show_unlock_popup_if_needed(
    parent, newly_unlocked_badges: list[dict] | None
) -> bool:
    """
    Chỉ mở Popup khi danh sách newlyUnlockedBadges có ít nhất 1 huy hiệu.
    Nếu rỗng [] -> bỏ qua đúng theo ngoại lệ 2a của UC17.
    """
    valid_badges = [b for b in (newly_unlocked_badges or []) if isinstance(b, dict)]
    if not valid_badges:
        return False
    dlg = BadgeUnlockDialog(valid_badges, parent=parent)
    dlg.exec()
    return True
