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
from badge_display_bar import BadgeDisplayBar

def format_date_dd_mm_yyyy(raw_date: Any) -> str:
    if not raw_date:
        return "Chưa đạt"
    
    text = str(raw_date).replace("Z", "+00:00").strip()
    try:
        return datetime.fromisoformat(text).strftime("%d/%m/%Y")
    except ValueError:
        return text.split("T")[0].split(" ")[0]

class BadgeItem(QWidget):
    checkbox_toggled = Signal (int, bool)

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
            # Nối sk click vào signal
            self.checkbox.toggled.connect(self._on_checkbox_clicked)
            layout.addWidget(self.checkbox, alignment=Qt.AlignmentFlag.AlignCenter)
        else:
            self.checkbox.hide()
    
    def _on_checkbox_clicked(self, checked):
        badge_id = self.checkbox.property("badgeId")
        if badge_id is not None:
            self.checkbox_toggled.emit(badge_id, checked)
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

    def __init__(
        self, theme: str, is_unlocked: bool, size: int = 110, parent: QWidget | None = None
    ):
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
        outer_r = min(w, h) / 2.0 - 2.0

        main_hex, accent_hex, glyph = self.THEMES.get(self.theme, self.THEMES["star"])

        if self.is_unlocked:
            ring_color = QColor(main_hex)
            rim_color = QColor(accent_hex)
            inner_color = QColor("#162033")
            dot_color = QColor(accent_hex)
            glyph_text, glyph_color = glyph, QColor("#FFFFFF")
        else:
            ring_color = QColor("#334155")
            rim_color = QColor("#475569")
            inner_color = QColor("#131A2A")
            dot_color = QColor("#64748B")
            glyph_text, glyph_color = "🔒", QColor("#64748B")

        # Viền ngoài mảnh
        painter.setPen(QPen(rim_color, max(1.5, outer_r * 0.06)))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), outer_r, outer_r)

        # Vành huy hiệu dày (giống ảnh mẫu)
        ring_thickness = max(4.0, outer_r * 0.24)
        ring_r = outer_r - ring_thickness / 2.0 - 1.0
        painter.setPen(QPen(ring_color, ring_thickness))
        painter.drawEllipse(QPointF(cx, cy), ring_r, ring_r)

        # Lõi tròn bên trong
        inner_r = outer_r - ring_thickness - 1.5
        painter.setPen(QPen(rim_color.darker(130), 1.0))
        painter.setBrush(inner_color)
        painter.drawEllipse(QPointF(cx, cy), inner_r, inner_r)

        # Chấm tròn nằm trên vành
        if self.is_unlocked and outer_r >= 20:
            dot_r = max(1.4, ring_thickness * 0.22)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(dot_color)
            for deg in (-60, 0, 60, 120, 180, 240):
                rad = math.radians(deg)
                dx = cx + ring_r * math.cos(rad)
                dy = cy + ring_r * math.sin(rad)
                painter.drawEllipse(QPointF(dx, dy), dot_r, dot_r)

        # Icon nằm gọn trong lõi (không đè lên vành)
        box_size = inner_r * 1.45
        icon_rect = QRectF(cx - box_size / 2.0, cy - box_size / 2.0, box_size, box_size)
        font = QFont()
        font.setPixelSize(max(10, int(inner_r * (1.05 if self.is_unlocked else 0.85))))
        painter.setFont(font)
        painter.setPen(glyph_color)
        painter.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter, glyph_text)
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
    
        root.addLayout(header_row)

        # THAY THẾ NÚT LƯU TỰ CHẾ BẰNG THANH CỦA MẪN
        self.display_bar = BadgeDisplayBar(self.token)
        self.display_bar.display_saved.connect(lambda _: self.load_badges_from_api())
        self.display_bar.selection_reverted.connect(self._on_selection_reverted)
        root.addWidget(self.display_bar)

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

    def _on_selection_reverted(self, saved_ids: list):
        # Nếu lưu thất bại, hoàn tác lại các checkbox trên UI
        for i in range(self.grid.count()):
            widget = self.grid.itemAt(i).widget()
            if isinstance(widget, BadgeItem):
                b_id = widget.checkbox.property("badgeId")
                widget.checkbox.blockSignals(True)
                widget.checkbox.setChecked(b_id in saved_ids)
                widget.checkbox.blockSignals(False)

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

        # CẬP NHẬT THANH CỦA MẪN
        self.display_bar.sync_from_badges(badges)

        cols = 3
        for idx, badge in enumerate(badges):
            item = BadgeItem(badge)
            item.checkbox_toggled.connect(self._handle_toggle) # Nối tín hiệu tick checkbox với logic kiểm tra của Mẫn
            self.grid.addWidget(item, idx // cols, idx % cols)

    def _handle_toggle(self, badge_id: int, checked: bool):
        # Gọi hàm kiểm tra giới hạn của Mẫn
        success = self.display_bar.handle_card_toggle(badge_id, checked)
        if not success:
            # Nếu bên Mẫn báo False (quá 3 cái hoặc chưa mở khóa), gỡ tick trên UI
            for i in range(self.grid.count()):
                widget = self.grid.itemAt(i).widget()
                if isinstance(widget, BadgeItem) and widget.checkbox.property("badgeId") == badge_id:
                    widget.checkbox.blockSignals(True)
                    widget.checkbox.setChecked(not checked) # Đảo ngược lại
                    widget.checkbox.blockSignals(False)
                    break

    def shutdown(self): # Tránh lỗi QThread: Destroyed while thread '' is still running.
        self.display_bar.shutdown()
        self.api.shutdown()