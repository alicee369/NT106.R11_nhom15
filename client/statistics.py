from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPainter, QColor, QFont, QPen, QBrush, QLinearGradient
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFrame, QLabel,
    QPushButton, QComboBox, QLineEdit, QScrollArea, QMessageBox,
    QButtonGroup, QStackedWidget, QDoubleSpinBox, QSizePolicy,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView
)
from api_client import ClientPayloadBuilder
from api_worker import APIRequestManager

# ============================================================
# WIDGET BIỂU ĐỒ CỘT (UC16)
# ============================================================
class BarChartWidget(QWidget):
    """Vẽ biểu đồ cột bằng QPainter."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._data: list[tuple[str, int]] = []  # [(label, minutes)]
        self.setMinimumHeight(240)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_data(self, data: list[tuple[str, int]]):
        self._data = data
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        pad_left, pad_right, pad_top, pad_bottom = 48, 20, 24, 40
        chart_w = w - pad_left - pad_right
        chart_h = h - pad_top - pad_bottom

        # Nền lưới ngang
        painter.setPen(QPen(QColor("#28334B"), 1, Qt.PenStyle.DashLine))
        for i in range(5):
            y = pad_top + chart_h * i / 4
            painter.drawLine(pad_left, int(y), w - pad_right, int(y))

        if not self._data:
            painter.setPen(QColor("#64748B"))
            painter.setFont(QFont("Segoe UI", 11))
            painter.drawText(
                self.rect(), Qt.AlignmentFlag.AlignCenter,
                "Chưa có dữ liệu — hãy bắt đầu phiên Pomodoro đầu tiên!"
            )
            return

        max_val = max((m for _, m in self._data), default=1) or 1
        slot = chart_w / len(self._data)
        bar_w = min(slot * 0.55, 52)

        # Nhãn trục Y
        painter.setPen(QColor("#94A3B8"))
        painter.setFont(QFont("Segoe UI", 8))
        for i in range(5):
            y = pad_top + chart_h * i / 4
            val = int(max_val * (4 - i) / 4)
            painter.drawText(0, int(y) - 8, pad_left - 8, 16,
                             Qt.AlignmentFlag.AlignRight, f"{val}p")

        # Vẽ từng cột
        for idx, (label, minutes) in enumerate(self._data):
            x = pad_left + slot * idx + (slot - bar_w) / 2
            bar_h = chart_h * (minutes / max_val)
            y = pad_top + chart_h - bar_h

            grad = QLinearGradient(x, y, x, y + bar_h)
            grad.setColorAt(0.0, QColor("#A78BFA"))
            grad.setColorAt(1.0, QColor("#6D3CCB"))
            painter.setBrush(QBrush(grad))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(int(x), int(y), int(bar_w), int(bar_h), 6, 6)

            if minutes > 0:
                painter.setPen(QColor("#F8FAFC"))
                painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
                painter.drawText(
                    int(x), int(y) - 18, int(bar_w), 16,
                    Qt.AlignmentFlag.AlignCenter, f"{minutes}p"
                )

            painter.setPen(QColor("#94A3B8"))
            painter.setFont(QFont("Segoe UI", 9))
            painter.drawText(
                int(pad_left + slot * idx), pad_top + chart_h + 8,
                int(slot), 20, Qt.AlignmentFlag.AlignCenter, label
            )


# ============================================================
# THẺ TÓM TẮT CHỈ SỐ
# ============================================================
class SummaryCard(QFrame):
    def __init__(self, icon: str, title: str, value: str, accent: str = "#A78BFA"):
        super().__init__(objectName="summaryCard")
        self.setStyleSheet(
            "QFrame#summaryCard { background-color: #171D2E; border: 1px solid #28334B; border-radius: 12px; }"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(4)

        top = QHBoxLayout()
        ic = QLabel(icon)
        ic.setStyleSheet(f"font-size:18px; color:{accent}; border:none;")
        tt = QLabel(title)
        tt.setStyleSheet("color:#94A3B8; font-size:12px; font-weight:600; border:none;")
        top.addWidget(ic)
        top.addWidget(tt)
        top.addStretch()
        lay.addLayout(top)

        self.value_label = QLabel(value)
        self.value_label.setStyleSheet(f"color:{accent}; font-size:22px; font-weight:bold; border:none;")
        lay.addWidget(self.value_label)

    def set_value(self, value: str):
        self.value_label.setText(value)


# ============================================================
# TRANG THỐNG KÊ HỌC TẬP & TIẾN ĐỘ PLAN (UC16 + UC13)
# ============================================================
class StatisticPage(QWidget):
    def __init__(self, token: str, parent=None):
        super().__init__(parent)
        self.token = token
        self.api = APIRequestManager(self)
        self.filter_type = "WEEK"
        self.selected_plan_name: str | None = None

        self._build_ui()
        QTimer.singleShot(200, self.refresh_all)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        # Header
        title = QLabel("📊 Thống kê học tập")
        title.setStyleSheet("color:#F8FAFC; font-size:22px; font-weight:bold;")
        sub = QLabel("Theo dõi thời gian học từ Pomodoro và tiến độ hoàn thành từng kế hoạch")
        sub.setStyleSheet("color:#94A3B8; font-size:12px;")
        root.addWidget(title)
        root.addWidget(sub)

        # Thanh bộ lọc
        filter_bar = QFrame(objectName="filterBar")
        fl = QHBoxLayout(filter_bar)
        fl.setContentsMargins(14, 10, 14, 10)
        fl.setSpacing(10)

        fl.addWidget(QLabel("Chế độ xem:"))
        self.btn_group = QButtonGroup(self)
        self.btn_group.setExclusive(True)
        for key, label in [("DAY", "Ngày"), ("WEEK", "Tuần"), ("MONTH", "Tháng")]:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setProperty("viewBtn", True)
            btn.setChecked(key == self.filter_type)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, k=key: self._on_filter_change(k))
            self.btn_group.addButton(btn)
            fl.addWidget(btn)

        fl.addSpacing(16)
        fl.addWidget(QLabel("Kế hoạch:"))
        self.plan_combo = QComboBox()
        self.plan_combo.addItem("— Tất cả kế hoạch —", None)
        self.plan_combo.currentIndexChanged.connect(self._on_plan_change)
        fl.addWidget(self.plan_combo)

        fl.addStretch()
        self.btn_refresh = QPushButton("🔄 Tải lại")
        self.btn_refresh.setObjectName("primaryBtn")
        self.btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh.clicked.connect(self.refresh_all)
        fl.addWidget(self.btn_refresh)
        root.addWidget(filter_bar)

        # 3 thẻ tóm tắt
        cards = QHBoxLayout()
        cards.setSpacing(12)
        self.card_total = SummaryCard("⏱", "Tổng thời gian", "—", "#A78BFA")
        self.card_avg   = SummaryCard("📈", "Trung bình / mốc", "—", "#22D3EE")
        self.card_max   = SummaryCard("🔥", "Cao nhất", "—", "#F59E0B")
        for c in (self.card_total, self.card_avg, self.card_max):
            cards.addWidget(c, 1)
        root.addLayout(cards)

        # Biểu đồ cột
        chart_card = QFrame(objectName="card")
        chart_lay = QVBoxLayout(chart_card)
        chart_lay.setContentsMargins(18, 14, 18, 14)
        self.chart_title = QLabel("Biểu đồ thời gian học — tuần này")
        self.chart_title.setStyleSheet("color:#F8FAFC; font-size:14px; font-weight:bold; border:none;")
        chart_lay.addWidget(self.chart_title)

        self.chart = BarChartWidget()
        chart_lay.addWidget(self.chart, 1)
        root.addWidget(chart_card, 2)

        # Bảng tiến độ giờ học theo từng Plan (Kết nối trực tiếp dữ liệu từ Pomodoro)
        plan_card = QFrame(objectName="card")
        plan_lay = QVBoxLayout(plan_card)
        plan_lay.setContentsMargins(18, 14, 18, 14)
        plan_lay.setSpacing(8)

        plan_header = QLabel("📌 Tiến độ giờ học theo kế hoạch (Đồng bộ từ Pomodoro)")
        plan_header.setStyleSheet("color:#F8FAFC; font-size:14px; font-weight:bold; border:none;")
        plan_lay.addWidget(plan_header)

        self.plan_table = QTableWidget(0, 4)
        self.plan_table.setHorizontalHeaderLabels(["Tên kế hoạch", "Đã học", "Mục tiêu", "Tiến độ"])
        self.plan_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in (1, 2, 3):
            self.plan_table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self.plan_table.verticalHeader().setVisible(False)
        self.plan_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.plan_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.plan_table.setMaximumHeight(160)
        plan_lay.addWidget(self.plan_table)
        root.addWidget(plan_card, 1)

        self.setStyleSheet("""
            QFrame#filterBar { background-color:#11182C; border:1px solid #28334B; border-radius:10px; }
            QFrame#card { background-color:#171D2E; border:1px solid #28334B; border-radius:14px; }
            QPushButton[viewBtn="true"] {
                background-color:#1A243D; border:1px solid #2E3B57;
                border-radius:8px; padding:6px 14px; color:#CBD5E1; font-weight:600;
            }
            QPushButton[viewBtn="true"]:hover { background-color:#232F4D; }
            QPushButton[viewBtn="true"]:checked { background-color:#6D3CCB; border-color:#8055D9; color:white; }
            QPushButton#primaryBtn {
                background-color:#6D3CCB; border:1px solid #8055D9;
                border-radius:8px; padding:6px 16px; color:white; font-weight:600;
            }
            QPushButton#primaryBtn:hover { background-color:#7C4FE0; }
            QComboBox {
                background-color:#1A243D; border:1px solid #2E3B57;
                border-radius:6px; padding:5px 10px; color:#E2E8F0; min-width:160px;
            }
            QTableWidget {
                background-color:#0F172A; color:#E2E8F0;
                border:1px solid #28334B; border-radius:8px; gridline-color:#1E293B;
            }
            QHeaderView::section {
                background-color:#1E293B; color:#94A3B8; padding:6px 10px; border:none; font-weight:bold;
            }
        """)

    # ---------- Đồng bộ dữ liệu ----------
    def refresh_all(self):
        """Tải đồng thời danh sách Plan (để lọc & xem tiến độ) và biểu đồ."""
        self._load_plans()
        self.load_chart()

    def _load_plans(self):
        payload = ClientPayloadBuilder.build_plan_list_payload(
            req_id=ClientPayloadBuilder.next_request_id()
        )
        self.api.send(
            payload=payload,
            token=self.token,
            on_response=self._on_plans_loaded,
            on_error=lambda _: None
        )

    def _on_plans_loaded(self, resp: dict):
        if not resp.get("success"):
            return

        plans = (resp.get("data") or {}).get("plans") or []

        # 1. Cập nhật ComboBox lọc kế hoạch (giữ nguyên lựa chọn hiện tại nếu còn tồn tại)
        current_name = self.plan_combo.currentData()
        self.plan_combo.blockSignals(True)
        self.plan_combo.clear()
        self.plan_combo.addItem("— Tất cả kế hoạch —", None)
        for p in plans:
            name = p.get("planName")
            if name:
                self.plan_combo.addItem(name, name)
        idx = self.plan_combo.findData(current_name)
        self.plan_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.plan_combo.blockSignals(False)

        # 2. Cập nhật bảng tiến độ chi tiết từng kế hoạch
        self.plan_table.setRowCount(len(plans))
        for row, p in enumerate(plans):
            name = str(p.get("planName", ""))
            studied = int(p.get("studiedMinutes", 0))
            target = int(p.get("targetMinutes", 0))
            percent = float(p.get("progressPercent", 0.0))

            self.plan_table.setItem(row, 0, QTableWidgetItem(name))
            self.plan_table.setItem(row, 1, QTableWidgetItem(self._fmt_minutes(studied)))
            self.plan_table.setItem(row, 2, QTableWidgetItem(self._fmt_minutes(target)))

            pct_item = QTableWidgetItem(f"{percent:.1f}%")
            pct_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.plan_table.setItem(row, 3, pct_item)

    def _on_plan_change(self, idx: int):
        self.selected_plan_name = self.plan_combo.itemData(idx)
        self.load_chart()

    def _on_filter_change(self, key: str):
        self.filter_type = key
        self.load_chart()

    def load_chart(self):
        payload = ClientPayloadBuilder.build_statistic_view_payload(
            req_id=ClientPayloadBuilder.next_request_id(),
            filter_type=self.filter_type,
            timezone_str="Asia/Ho_Chi_Minh",
            subject_tag=self.selected_plan_name,
        )
        self.btn_refresh.setEnabled(False)
        self.api.send(
            payload=payload,
            token=self.token,
            on_response=self._on_chart_response,
            on_error=self._on_error,
        )

    def _on_chart_response(self, resp: dict):
        self.btn_refresh.setEnabled(True)
        if not resp.get("success"):
            self._clear_chart_data()
            QMessageBox.warning(self, "Lỗi", resp.get("message", "Không thể tải thống kê."))
            return

        data = resp.get("data") or {}
        total_minutes = int(data.get("totalStudyMinutes") or 0)
        raw = data.get("chartData") or []

        agg: dict[str, int] = {}
        for item in raw:
            lbl = str(item.get("label", ""))
            agg[lbl] = agg.get(lbl, 0) + int(item.get("studyMinutes", 0))

        self.card_total.set_value(self._fmt_minutes(total_minutes))
        if agg:
            self.card_avg.set_value(self._fmt_minutes(total_minutes // len(agg)))
            self.card_max.set_value(self._fmt_minutes(max(agg.values())))
        else:
            self.card_avg.set_value("—")
            self.card_max.set_value("—")

        self.chart.set_data(list(agg.items()))
        mode_text = {"DAY": "hôm nay", "WEEK": "tuần này", "MONTH": "tháng này"}[self.filter_type]
        plan_suffix = f" ({self.selected_plan_name})" if self.selected_plan_name else ""
        self.chart_title.setText(f"Biểu đồ thời gian học — {mode_text}{plan_suffix}")

    def _clear_chart_data(self):
        self.card_total.set_value("—")
        self.card_avg.set_value("—")
        self.card_max.set_value("—")
        self.chart.set_data([])

    def _on_error(self, msg: str):
        self.btn_refresh.setEnabled(True)
        self._clear_chart_data()
        QMessageBox.warning(self, "Lỗi kết nối", msg)

    @staticmethod
    def _fmt_minutes(m: int) -> str:
        h, mm = divmod(max(0, int(m)), 60)
        return f"{h}g {mm:02d}p" if h else f"{mm}p"


# ============================================================
# TRANG ƯỚC LƯỢNG GPA HỆ 10 (UC18)
# ============================================================
class GPACalculatorPage(QWidget):
    SCALE_10 = 10.0

    def __init__(self, token: str, parent=None):
        super().__init__(parent)
        self.token = token
        self.api = APIRequestManager(self)
        self._score_rows: list[dict] = []
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)

        title = QLabel("🎯 Ước lượng GPA (Hệ 10)")
        title.setStyleSheet("color:#F8FAFC; font-size:22px; font-weight:bold;")
        sub = QLabel("Nhập các đầu điểm hệ 10 hiện có và mục tiêu để tính điểm cần đạt cho phần còn lại.")
        sub.setStyleSheet("color:#94A3B8; font-size:12px;")
        root.addWidget(title)
        root.addWidget(sub)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border:none; background:transparent; }")
        body = QWidget()
        body_lay = QVBoxLayout(body)
        body_lay.setContentsMargins(0, 0, 0, 0)
        body_lay.setSpacing(14)

        # Card: Mục tiêu & Tỷ trọng còn lại
        top_card = self._make_card()
        tl = QGridLayout(top_card)
        tl.setContentsMargins(18, 16, 18, 16)
        tl.setHorizontalSpacing(14)
        tl.setVerticalSpacing(10)

        tl.addWidget(self._lbl("Mục tiêu GPA (0 - 10):"), 0, 0)
        self.target_gpa = QDoubleSpinBox()
        self.target_gpa.setRange(0.0, self.SCALE_10)
        self.target_gpa.setDecimals(2)
        self.target_gpa.setSingleStep(0.1)
        self.target_gpa.setValue(8.0)
        tl.addWidget(self.target_gpa, 0, 1)

        tl.addWidget(self._lbl("Tỷ trọng còn lại (%):"), 0, 2)
        self.remaining = QDoubleSpinBox()
        self.remaining.setRange(0.0, 100.0)
        self.remaining.setDecimals(1)
        self.remaining.setValue(40.0)
        tl.addWidget(self.remaining, 0, 3)

        tl.setColumnStretch(1, 1)
        tl.setColumnStretch(3, 1)
        body_lay.addWidget(top_card)

        # Card: Danh sách điểm thành phần
        score_card = self._make_card()
        sl = QVBoxLayout(score_card)
        sl.setContentsMargins(18, 16, 18, 16)
        sl.setSpacing(10)

        head = QHBoxLayout()
        head.addWidget(self._lbl("Điểm thành phần hiện có (Hệ 10)", bold=True, size=14))
        head.addStretch()
        btn_add = QPushButton("➕ Thêm đầu điểm")
        btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add.clicked.connect(self._add_score_row)
        head.addWidget(btn_add)
        sl.addLayout(head)

        self.rows_container = QVBoxLayout()
        self.rows_container.setSpacing(8)
        sl.addLayout(self.rows_container)
        body_lay.addWidget(score_card)

        # Card: Kết quả
        self.result_card = QFrame()
        self.result_card.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #1E1B4B, stop:1 #4C1D95);
                border: 1px solid #7C3AED; border-radius:14px;
            }
        """)
        rl = QVBoxLayout(self.result_card)
        rl.setContentsMargins(22, 18, 22, 18)
        rl.setSpacing(6)
        rl.addWidget(self._lbl("Kết quả ước lượng", color="#C4B5FD", bold=True))

        self.result_label = QLabel("Nhập điểm và bấm Tính toán")
        self.result_label.setStyleSheet("color:#F8FAFC; font-size:20px; font-weight:bold; border:none;")
        self.result_label.setWordWrap(True)
        rl.addWidget(self.result_label)

        self.result_hint = QLabel("")
        self.result_hint.setStyleSheet("color:#C4B5FD; font-size:12px; border:none;")
        rl.addWidget(self.result_hint)
        body_lay.addWidget(self.result_card)

        # Nút tính toán
        actions = QHBoxLayout()
        actions.addStretch()
        self.btn_calc = QPushButton("🧮 Tính điểm cần đạt")
        self.btn_calc.setObjectName("primaryBtn")
        self.btn_calc.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_calc.setMinimumHeight(42)
        self.btn_calc.setMinimumWidth(220)
        self.btn_calc.clicked.connect(self._calculate)
        actions.addWidget(self.btn_calc)
        body_lay.addLayout(actions)

        body_lay.addStretch()
        scroll.setWidget(body)
        root.addWidget(scroll, 1)

        self.setStyleSheet("""
            QPushButton#primaryBtn {
                background-color:#6D3CCB; border:1px solid #8055D9;
                border-radius:10px; padding:8px 20px; color:white; font-weight:bold; font-size:14px;
            }
            QPushButton#primaryBtn:hover { background-color:#7C4FE0; }
            QPushButton#primaryBtn:disabled { background-color:#3F3F66; }
            QDoubleSpinBox, QLineEdit {
                background-color:#0F172A; border:1px solid #2E3B57;
                border-radius:6px; padding:6px 10px; color:#E2E8F0;
            }
            QPushButton {
                background-color:#1A243D; border:1px solid #2E3B57;
                border-radius:8px; padding:5px 12px; color:#CBD5E1;
            }
            QPushButton:hover { background-color:#232F4D; }
        """)

        self._add_score_row()
        self._add_score_row()

    # ---------- Helpers ----------
    def _make_card(self) -> QFrame:
        f = QFrame()
        f.setStyleSheet("background-color:#171D2E; border:1px solid #28334B; border-radius:14px;")
        return f

    def _lbl(self, text: str, color: str = "#CBD5E1", bold: bool = False, size: int = 13) -> QLabel:
        lb = QLabel(text)
        weight = "bold" if bold else "normal"
        lb.setStyleSheet(f"color:{color}; font-weight:{weight}; font-size:{size}px; border:none;")
        return lb

    def _add_score_row(self):
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(10)

        score_input = QLineEdit()
        score_input.setPlaceholderText("Điểm (0 - 10)")
        score_input.setFixedWidth(130)

        weight_input = QLineEdit()
        weight_input.setPlaceholderText("Tỷ trọng % (VD: 30)")
        weight_input.setFixedWidth(150)

        btn_del = QPushButton("✕")
        btn_del.setFixedSize(32, 32)
        btn_del.setStyleSheet(
            "QPushButton{background:#3B1F2B;border:1px solid #7F1D1D;border-radius:6px;color:#FCA5A5;font-weight:bold;}"
            "QPushButton:hover{background:#7F1D1D;}"
        )
        btn_del.clicked.connect(lambda _, w=row: self._remove_score_row(w))

        rl.addWidget(self._lbl("Điểm:"))
        rl.addWidget(score_input)
        rl.addWidget(self._lbl("Tỷ trọng:"))
        rl.addWidget(weight_input)
        rl.addStretch()
        rl.addWidget(btn_del)

        self.rows_container.addWidget(row)
        self._score_rows.append({"widget": row, "score": score_input, "weight": weight_input})

    def _remove_score_row(self, widget: QWidget):
        self._score_rows = [r for r in self._score_rows if r["widget"] is not widget]
        widget.setParent(None)
        widget.deleteLater()

    # ---------- Tính toán hệ 10 ----------
    def _calculate(self):
        current_scores = []
        for r in self._score_rows:
            s_txt = r["score"].text().strip()
            w_txt = r["weight"].text().strip()
            if not s_txt and not w_txt:
                continue
            if not s_txt or not w_txt:
                QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập đủ cả điểm và tỷ trọng.")
                return
            try:
                score = float(s_txt)
                weight = float(w_txt)
            except ValueError:
                QMessageBox.warning(self, "Sai định dạng", "Điểm và tỷ trọng phải là số hợp lệ.")
                return

            if not (0.0 <= score <= self.SCALE_10):
                QMessageBox.warning(self, "Điểm không hợp lệ", "Điểm hệ 10 phải nằm trong khoảng từ 0 đến 10.")
                return
            if weight <= 0:
                QMessageBox.warning(self, "Tỷ trọng không hợp lệ", "Tỷ trọng phải lớn hơn 0%.")
                return

            current_scores.append({"score": score, "weightPercent": weight})

        sum_weight = sum(x["weightPercent"] for x in current_scores)
        remaining = float(self.remaining.value())

        if sum_weight + remaining > 100.01:
            QMessageBox.warning(
                self, "Tổng tỷ trọng vượt 100%",
                f"Tổng tỷ trọng hiện tại ({sum_weight + remaining:.1f}%) không được vượt quá 100%."
            )
            return

        if not current_scores and remaining <= 0:
            QMessageBox.warning(self, "Dữ liệu trống", "Cần ít nhất 1 đầu điểm hoặc tỷ trọng còn lại > 0%.")
            return

        payload = ClientPayloadBuilder.build_score_estimate_payload(
            req_id=ClientPayloadBuilder.next_request_id(),
            current_scores=current_scores,
            remaining_weight_percent=remaining,
            target_gpa=float(self.target_gpa.value()),
            scale=self.SCALE_10,
        )
        self.btn_calc.setEnabled(False)
        self.btn_calc.setText("⏳ Đang tính...")
        self.api.send(
            payload=payload,
            token=self.token,
            on_response=self._on_gpa_response,
            on_error=self._on_gpa_error,
        )

    def _on_gpa_response(self, resp: dict):
        self.btn_calc.setEnabled(True)
        self.btn_calc.setText("🧮 Tính điểm cần đạt")

        if not resp.get("success"):
            if resp.get("errorCode") == "SCORE_TARGET_UNACHIEVABLE":
                self.result_label.setText("⚠️ Mục tiêu không khả thi")
                self.result_label.setStyleSheet("color:#FCA5A5; font-size:18px; font-weight:bold; border:none;")
                self.result_hint.setText("Điểm cần đạt vượt quá 10.0. Hãy điều chỉnh lại mục tiêu GPA.")
            else:
                QMessageBox.warning(self, "Lỗi", resp.get("message", "Không thể tính toán."))
            return

        required = float((resp.get("data") or {}).get("requiredScoreForRemainingWeight", 0))
        if required > self.SCALE_10 or required < 0:
            self.result_label.setText("⚠️ Mục tiêu không khả thi")
            self.result_label.setStyleSheet("color:#FCA5A5; font-size:18px; font-weight:bold; border:none;")
            self.result_hint.setText(f"Điểm cần đạt ({required:.2f}) nằm ngoài thang điểm 10.")
            return

        self.result_label.setText(f"🎯 Cần đạt: {required:.2f} / 10")
        self.result_label.setStyleSheet("color:#F8FAFC; font-size:22px; font-weight:bold; border:none;")
        self.result_hint.setText(
            f"cho {self.remaining.value():.1f}% tỷ trọng còn lại để đạt GPA mục tiêu {self.target_gpa.value():.2f}"
        )

    def _on_gpa_error(self, msg: str):
        self.btn_calc.setEnabled(True)
        self.btn_calc.setText("🧮 Tính điểm cần đạt")
        QMessageBox.warning(self, "Lỗi kết nối", msg)


# ============================================================
# WINDOW CHÍNH GỘP 2 TAB
# ============================================================
class StatisticsWindow(QWidget):
    def __init__(self, token: str, parent=None):
        super().__init__(parent)
        self.token = token

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        tab_bar = QFrame()
        tab_bar.setFixedHeight(56)
        tab_bar.setStyleSheet("background-color:#11182C; border-bottom:1px solid #222E47;")
        tbl = QHBoxLayout(tab_bar)
        tbl.setContentsMargins(24, 0, 24, 0)
        tbl.setSpacing(6)

        self.btn_stat = QPushButton("📊  Thống kê trực quan")
        self.btn_gpa  = QPushButton("🎯  Ước lượng GPA")
        for idx, btn in enumerate((self.btn_stat, self.btn_gpa)):
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setMinimumHeight(40)
            btn.setStyleSheet("""
                QPushButton {
                    background: transparent; border: 1px solid transparent;
                    border-radius: 8px; padding: 6px 18px; color: #CBD5E1; font-weight: 600;
                }
                QPushButton:hover { background: #1A243D; }
                QPushButton:checked { background: #6D3CCB; border-color: #8055D9; color: white; }
            """)
            btn.clicked.connect(lambda _, i=idx: self._switch_tab(i))
            tbl.addWidget(btn)
        tbl.addStretch()
        self.btn_stat.setChecked(True)
        root.addWidget(tab_bar)

        self.stack = QStackedWidget()
        self.stat_page = StatisticPage(token)
        self.gpa_page = GPACalculatorPage(token)
        self.stack.addWidget(self.stat_page)
        self.stack.addWidget(self.gpa_page)
        root.addWidget(self.stack, 1)

    def _switch_tab(self, idx: int):
        self.stack.setCurrentIndex(idx)
        self.btn_stat.setChecked(idx == 0)
        self.btn_gpa.setChecked(idx == 1)
        if idx == 0:
            self.stat_page.refresh_all()

    def load_chart(self):
        self.stat_page.refresh_all()

    def on_pomodoro_session_completed(self, _session_data: dict | None = None):
        """Slot nhận tín hiệu session_stop từ PomodoroWindow để cập nhật ngay thống kê & tiến độ Plan."""
        self.stat_page.refresh_all()