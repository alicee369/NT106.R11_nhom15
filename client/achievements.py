import math,sys
from datetime import datetime
from pathlib import Path 
from typing import Any # Khai báo kdl linh hoạt
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication, QGridLayout, QHBoxLayout, QLabel, 
    QMainWindow, QScrollArea, QVBoxLayout, QWidget, QPushButton, QCheckBox, QMessageBox 
)
from api_client import ClientPayloadBuilder
from api_worker import APIRequestManager

# DÙNG ĐỂ TEST TĨNH, KHI KHÔNG CÓ DATABASE
STATIC_BADGES: list[dict[str, Any]] = [
    {
        "badgeId": 1, "badgeName": "Khởi Đầu Êm Ái", "iconUrl": "",
        "description": "Hoàn thành phiên Pomodoro đầu tiên",
        "isUnlocked": True, "isDisplayed": True, 
        "unlockedAt": "2026-01-02T08:30:00Z", "theme": "sprout",
    },
    {
        "badgeId": 2, "badgeName": "Chuỗi Lửa 7 Ngày", "iconUrl": "",
        "description": "Học đều đặn liên tục 7 ngày",
        "isUnlocked": True, "isDisplayed": True, 
        "unlockedAt": "2026-01-04T21:15:00Z", "theme": "flame",
    },
    {
        "badgeId": 3, "badgeName": "Tia Chớp Tập Trung", "iconUrl": "",
        "description": "Tích lũy 600 phút học tập trung",
        "isUnlocked": True, "isDisplayed": False, 
        "unlockedAt": "2026-01-05T16:40:00Z", "theme": "bolt",
    },
    {
        "badgeId": 4, "badgeName": "Mọt Sách Chăm Chỉ", "iconUrl": "",
        "description": "Tạo 20 ghi chú tài liệu học tập",
        "isUnlocked": True, "isDisplayed": False, 
        "unlockedAt": "2026-01-06T10:00:00Z", "theme": "book",
    },
    {
        "badgeId": 5, "badgeName": "Xạ Thủ Mục Tiêu", "iconUrl": "",
        "description": "Hoàn thành 3 kế hoạch học tập đúng hạn",
        "isUnlocked": False, "isDisplayed": False, 
        "unlockedAt": None, "theme": "target",
    },
    {
        "badgeId": 6, "badgeName": "Tên Lửa Tăng Tốc", "iconUrl": "",
        "description": "Học 4 giờ liên tục trong một ngày",
        "isUnlocked": True, "isDisplayed": False, 
        "unlockedAt": "2026-01-07T22:00:00Z", "theme": "rocket",
    },
    {
        "badgeId": 7, "badgeName": "Chim Sớm", "iconUrl": "",
        "description": "Bắt đầu phiên học trước 6h sáng",
        "isUnlocked": False, "isDisplayed": False, 
        "unlockedAt": None, "theme": "sun",
    },
    {
        "badgeId": 8, "badgeName": "Khiên Kiên Trì", "iconUrl": "",
        "description": "Hoàn thành 25 phiên học không bỏ dở",
        "isUnlocked": False, "isDisplayed": False, 
        "unlockedAt": None, "theme": "shield",
    },
    {
        "badgeId": 9, "badgeName": "Vương Miện 100 Giờ", "iconUrl": "",
        "description": "Đạt mốc 6.000 phút học trên hệ thống",
        "isUnlocked": False, "isDisplayed": False, 
        "unlockedAt": None, "theme": "crown",
    },
    {
        "badgeId": 10, "badgeName": "Cú Đêm Chăm Chỉ", "iconUrl": "",
        "description": "Học tập trung sau 22h đêm",
        "isUnlocked": False, "isDisplayed": False, 
        "unlockedAt": None, "theme": "owl",
    },
]

def format_date_dd_mm_yyyy(raw_date: Any) -> str:
    if not raw_date:
        return "Chưa đạt"
    
    text = str(raw_date).replace("Z", "+00:00").strip()
    try:
        return datetime.fromisoformat(text).strftime("%d/%m/%Y")
    except ValueError:
        return text.split("T")[0].split(" ")[0]

class BadgeItem(QWidget):
    def __init__(self, badge: dict[str, Any], parent: QWidget | None = None):
        super().__init__(parent)
        self.badge = badge
        self.is_unlocked = bool(badge.get("isUnlocked", False))

        self.setFixedWidth(250) 
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self.badge_art = self._build_badge_art()
        layout.addWidget(self.badge_art, alignment=Qt.AlignmentFlag.AlignHCenter)

        badge_name = QLabel(str(badge.get("badgeName", "")))
        badge_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge_name.setWordWrap(True)
        name_color = "#F8FAFC" if self.is_unlocked else "#64748B"
        badge_name.setStyleSheet(f"color: {name_color}; font-size: 18px; font-weight: 700; background: transparent;")
        layout.addWidget(badge_name)

        badge_desc = QLabel(str(badge.get("description", "")))
        badge_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge_desc.setWordWrap(True)
        desc_color = "#94A3B8" if self.is_unlocked else "#475569"
        badge_desc.setStyleSheet(f"color: {desc_color}; font-size: 14px; background: transparent;")
        layout.addWidget(badge_desc)

        if self.is_unlocked:
            badge_date = QLabel(f"✦ {format_date_dd_mm_yyyy(badge.get('unlockedAt'))}")
            badge_date.setStyleSheet("color: #22D3EE; font-size: 14px; font-weight: 600; background: transparent;")
        else:
            badge_date = QLabel("🔒 Chưa mở khóa")
            badge_date.setStyleSheet("color: #64748B; font-size: 14px; font-weight: 500; background: transparent;")
        
        badge_date.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(badge_date)

        self.checkbox = QCheckBox("Chọn trưng bày")
        self.checkbox.setStyleSheet("color: #C4B5FD; font-size: 13px; background: transparent;")
        
        if self.is_unlocked:
            self.checkbox.setChecked(bool(badge.get("isDisplayed", False)))
            self.checkbox.setProperty("badgeId", badge.get("badgeId")) # Lưu ID vào checkbox
            layout.addWidget(self.checkbox, alignment=Qt.AlignmentFlag.AlignCenter)
        else:
            self.checkbox.hide()

    def _build_badge_art(self):
        size = 110  
        icon_url = str(self.badge.get("iconUrl") or "").strip()
        path = Path(icon_url) if icon_url else None

        if path and path.exists():
            badge_img = QLabel()
            badge_img.setFixedSize(size, size)
            badge_img.setAlignment(Qt.AlignmentFlag.AlignCenter)
            img_pix = QPixmap(str(path)).scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            
            if not self.is_unlocked:
                lock_canvas = QPixmap(img_pix.size())
                lock_canvas.fill(Qt.GlobalColor.transparent)
                p = QPainter(lock_canvas)
                p.setOpacity(0.42)
                p.drawPixmap(0, 0, img_pix)
                p.end()
                img_pix = lock_canvas

            badge_img.setPixmap(img_pix)
            return badge_img

        # Nếu không có ảnh, tự vẽ bằng QPainter
        return MedallionCanvas(
            theme=str(self.badge.get("theme") or "star"),
            is_unlocked=self.is_unlocked,
            size=size,
        )


class MedallionCanvas(QWidget):
    THEMES: dict[str, tuple[str, str, str]] = {
        "sprout": ("#6D3CCB", "#22D3EE", "🌱"),
        "flame": ("#7C3AED", "#F59E0B", "🔥"),
        "bolt": ("#4F46E5", "#38BDF8", "⚡"),
        "shield": ("#6D3CCB", "#A78BFA", "🛡️"),
        "crown": ("#8B5CF6", "#FBBF24", "👑"),
        "owl": ("#4338CA", "#22D3EE", "🦉"),
        "star": ("#6D3CCB", "#22D3EE", "⭐"),
        "book": ("#0EA5E9", "#38BDF8", "📚"),
        "target": ("#EF4444", "#FCA5A5", "🎯"),
        "rocket": ("#8B5CF6", "#C4B5FD", "🚀"),
        "sun": ("#F59E0B", "#FCD34D", "☀️"),
    }

    def __init__(self, theme: str, is_unlocked: bool, size: int = 110, parent: QWidget | None = None):
        super().__init__(parent)
        self.theme = theme
        self.is_unlocked = is_unlocked
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        cx, cy = w / 2.0, h / 2.0
        radius = min(w, h) / 2.0 - 6.0

        main_hex, accent_hex, glyph = self.THEMES.get(self.theme, self.THEMES["star"])

        # Thiết lập màu sắc
        if self.is_unlocked:
            accent_color = QColor(accent_hex); accent_color.setAlpha(65)
            main_color = QColor(main_hex)
            inner_color = QColor("#1E293B")
            border_color = QColor(accent_hex)
            glyph_text, glyph_color = glyph, QColor("#FFFFFF")
        else:
            accent_color = QColor("#334155"); accent_color.setAlpha(45)
            main_color = QColor("#1E293B")
            inner_color = QColor("#131A2A")
            border_color = QColor("#334155")
            glyph_text, glyph_color = "🔒", QColor("#64748B")

        # Hào quang ngoài
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(accent_color)
        painter.drawEllipse(QPointF(cx, cy), radius + 3.0, radius + 3.0)

        # Thân huy chương
        painter.setBrush(main_color)
        painter.setPen(QPen(border_color, 2.0))
        painter.drawEllipse(QPointF(cx, cy), radius, radius)

        # Vòng tròn bên trong
        inner_r = radius * 0.76
        painter.setBrush(inner_color)
        painter.setPen(QPen(QColor(border_color.red(), border_color.green(), border_color.blue(), 110), 1.2))
        painter.drawEllipse(QPointF(cx, cy), inner_r, inner_r)

        # Chấm sao trang trí
        if self.is_unlocked:
            painter.setBrush(QColor(accent_hex))
            painter.setPen(Qt.PenStyle.NoPen)
            for deg in (-60, 0, 60, 120, 180, 240):
                rad = math.radians(deg)
                dx = cx + (radius - 4.0) * math.cos(rad)
                dy = cy + (radius - 4.0) * math.sin(rad)
                painter.drawEllipse(QPointF(dx, dy), 2.2, 2.2)

        # Icon ở giữa
        font = QFont()
        font.setPointSize(32 if self.is_unlocked else 24) 
        painter.setFont(font)
        painter.setPen(glyph_color)
        painter.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignCenter, glyph_text)
        painter.end()

class AchievementsWindow(QWidget):
    # SIGNAL TỚI PROFILE
    badges_loaded = Signal(list)

    def __init__ (self, token:str = "", parent=None):
        super().__init__(parent)
        self.token = token
        self.api = APIRequestManager(self)
        
        self.setStyleSheet("background-color: #0B1020;")
        self._build_ui()
        self.load_badges_from_api()

        #self.render_badges(STATIC_BADGES) # dùng để test tĩnh
        #self.badges_loaded.emit(STATIC_BADGES)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 30, 32, 26)
        root.setSpacing(20)

        header_row = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(6)

        title = QLabel("Bộ sưu tập Huy hiệu")
        title.setStyleSheet("color: #F8FAFC; font-size: 28px; font-weight: 700; background: transparent;")

        subtitle = QLabel("Các cột mốc ghi nhận quá trình học tập và duy trì sự tập trung của bạn.")
        subtitle.setStyleSheet("color: #94A3B8; font-size: 15px; background: transparent;")

        title_box.addWidget(title)
        title_box.addWidget(subtitle)

        self.counter = QLabel("Đang tải...")
        #unlocked_count = sum(1 for b in badges if b.get("isUnlocked"))
        #counter = QLabel(f"{unlocked_count} / {len(badges)} đã mở khóa")
        self.counter.setStyleSheet("""
            color: #22D3EE; background-color: #171D2E; border: 1px solid #28334B;
            border-radius: 16px; padding: 8px 16px; font-size: 14px; font-weight: 600;
        """)

        header_row.addLayout(title_box)
        header_row.addStretch()
        header_row.addWidget(self.counter, alignment=Qt.AlignmentFlag.AlignVCenter)

        self.btn_save = QPushButton("Lưu thay đổi")
        self.btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save.setStyleSheet("""
            QPushButton { 
                background-color: #6D3CCB; color: white; 
                border-radius: 8px; padding: 8px 16px; 
                font-weight: bold; border: 1px solid #8055D9;
            }
            QPushButton:hover { background-color: #7C4FE0; }
        """)
        self.btn_save.clicked.connect(self.save_displayed_badges)
        
        header_row.addSpacing(10)
        header_row.addWidget(self.btn_save, alignment=Qt.AlignmentFlag.AlignVCenter)
        
        root.addLayout(header_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        self.grid_host = QWidget()
        self.grid_host.setStyleSheet("background: transparent;")
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 10, 0, 20)
        self.grid.setHorizontalSpacing(32)
        self.grid.setVerticalSpacing(30)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)

        scroll.setWidget(self.grid_host)
        root.addWidget(scroll, stretch=1)

    def load_badges_from_api(self):
        payload = ClientPayloadBuilder.build_badge_list_payload(
            req_id=ClientPayloadBuilder.next_request_id()
        )
        self.api.send(
            payload=payload,
            token=self.token,
            on_response=self._on_api_response,
            on_error=lambda e: print(f"Lỗi tải huy hiệu: {e}")
        )

    def _on_api_response(self, resp: dict):
        if not resp.get("success"):
            self.counter.setText("Lỗi tải dữ liệu")
            return
            
        badges = resp.get("data", {}).get("badges", [])
        self.render_badges(badges)
        self.badges_loaded.emit(badges) # PHAT SIGNAL TOI PROFILE
        
    def render_badges(self, badges: list):
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not badges:
            self.counter.setText("0 / 0 đã mở khóa")
            return
        unlocked_count = sum(1 for b in badges if b.get("isUnlocked"))
        self.counter.setText(f"{unlocked_count} / {len(badges)} đã mở khóa")

        cols = 3
        for idx, badge in enumerate(badges):
            item = BadgeItem(badge)
            self.grid.addWidget(item, idx // cols, idx % cols)
    def save_displayed_badges(self):
        """Thu thập các ID đã tick và gửi API lưu trưng bày"""
        selected_ids = []
        
        # Quét qua lưới để tìm các checkbox đang được tick
        for i in range(self.grid.count()):
            widget = self.grid.itemAt(i).widget()
            if isinstance(widget, BadgeItem) and hasattr(widget, "checkbox"):
                # Chỉ lấy những checkbox hiển thị (đã mở khóa) và đang được check
                if widget.checkbox.isVisible() and widget.checkbox.isChecked():
                    badge_id = widget.checkbox.property("badgeId")
                    if badge_id is not None:
                        selected_ids.append(badge_id)

        # Chặn ở UI trước khi gửi API (tối đa 3)
        if len(selected_ids) > 3:
            QMessageBox.warning(self, "Lỗi", "Chỉ được chọn tối đa 3 huy hiệu trưng bày!")
            return

        # Gọi API (Dùng payload builder của Lam)
        payload = ClientPayloadBuilder.build_badge_set_display_payload(
            req_id=ClientPayloadBuilder.next_request_id(),
            badge_ids=selected_ids
        )
        
        self.btn_save.setEnabled(False)
        self.btn_save.setText("Đang lưu...")
        
        self.api.send(
            payload=payload,
            token=self.token,
            on_response=self._on_save_response,
            on_error=self._on_save_error
        )

    def _on_save_response(self, resp: dict):
        self.btn_save.setEnabled(True)
        self.btn_save.setText("Lưu thay đổi")
        
        if resp.get("success"):
            QMessageBox.information(self, "Thành công", "Đã cập nhật huy hiệu trưng bày.")
            # Load lại API để cập nhật UI (Tick lại đúng các ô) và tự động phát Signal sang Profile
            self.load_badges_from_api() 
        else:
            # Bắt lỗi BADGE_LIMIT_EXCEEDED từ Backend của Mẫn
            msg = resp.get("message", "Có lỗi xảy ra khi lưu.")
            QMessageBox.warning(self, "Lỗi", msg)

    def _on_save_error(self, error_msg: str):
        self.btn_save.setEnabled(True)
        self.btn_save.setText("Lưu thay đổi")
        QMessageBox.warning(self, "Lỗi kết nối", error_msg)