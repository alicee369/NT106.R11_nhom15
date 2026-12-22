import sys
from datetime import datetime, timedelta, timezone
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QGuiApplication, QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFrame, QLabel, QPushButton,
    QLineEdit, QStackedWidget, QScrollArea, QButtonGroup, QProgressBar,
    QSizePolicy, QComboBox
)
from api_client import ClientPayloadBuilder
from api_worker import APIRequestManager

def make_avatar(name: str, size: int = 40):
    colors = ["#6D3CCB", "#0E7490", "#B45309", "#BE185D", "#15803D", "#4338CA"]
    parts = name.split()
    init = "?"
    if parts:
        init = parts[0][0].upper() if len(parts) == 1 else (parts[0][0] + parts[-1][0]).upper()
    
    color = colors[sum(ord(c) for c in name) % len(colors)]
    lbl = QLabel(init)
    lbl.setFixedSize(size, size)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setStyleSheet(
        f"background-color:{color}; color:white; border:none; "
        f"border-radius:{size // 2}px; font-weight:700; font-size:{int(size * 0.36)}px;"
    )
    return lbl

def fmt_time(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    return f"{h}h {m:02d}p" if h else f"{m}p"

def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        elif item.layout():
            clear_layout(item.layout())

class GroupPage(QWidget): # UC 19 - 20
    def __init__(self, token, parent=None):
        super().__init__(parent)
        self.token = token
        self.api = APIRequestManager(self)
        self._groups = []
        self._build_ui()
        self._load_plans() # Gọi API lấy danh sách Kế hoạch để đưa vào ComboBox
        self._load_groups()

    def _load_groups(self):
        # Luồng: Gọi GROUP_GET_LIST để tải lại các nhóm đã tham gia/tạo từ server
        self.api.get_group_list(
            token=self.token,
            on_response=self._on_groups_loaded,
            on_error=lambda _: self._render_groups(),
        )

    def _on_groups_loaded(self, resp: dict):
        if not resp.get("success"):
            self._render_groups()
            return

        data = resp.get("data") or {}
        groups = data.get("groups") or []
        if isinstance(groups, list):
            self._groups = [
                {
                    "groupId": g.get("groupId"),
                    "planName": g.get("planName") or g.get("groupName") or "Nhóm",
                }
                for g in groups
                if isinstance(g, dict)
            ]
        self._render_groups()

    def _render_groups(self):
        clear_layout(self.groups_lay)
        if not self._groups:
            icon = QLabel("👥")
            icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon.setStyleSheet("font-size: 34px;")

            empty = QLabel("Bạn chưa ở trong nhóm nào", objectName="emptyTitle")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)

            tip = QLabel("Tạo mã mời hoặc nhập mã của bạn bè để bắt đầu học cùng nhau.", objectName="cardHint")
            tip.setAlignment(Qt.AlignmentFlag.AlignCenter)
            tip.setWordWrap(True)

            for w in (icon, empty, tip):
                self.groups_lay.addWidget(w)
            return

        for g in self._groups:
            name = g.get("planName", "Nhóm")
            row = QFrame(objectName="groupRow")
            row.setStyleSheet(
                "QFrame#groupRow { background-color:#0B1120; border:1px solid #26314A; border-radius:10px; }"
            )
            rl = QHBoxLayout(row)
            rl.setContentsMargins(14, 10, 14, 10)
            rl.setSpacing(12)
            rl.addWidget(make_avatar(name, 36))
            nm = QLabel(name)
            nm.setStyleSheet("color:#F1F5F9; font-size:14px; font-weight:600;")
            rl.addWidget(nm, 1)
            self.groups_lay.addWidget(row)

    def _add_group_if_missing(self, plan_name: str, group_id=None):
        if not plan_name:
            return
        if not any(g.get("planName") == plan_name for g in self._groups):
            self._groups.append({"groupId": group_id, "planName": plan_name})
            self._render_groups()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20) 
        root.setSpacing(14)
        root.addWidget(QLabel("Nhóm học tập", styleSheet="color:#F8FAFC; font-size:22px; font-weight:bold;"))
        root.addWidget(QLabel("Học cùng bạn bè: tạo mã mời hoặc nhập mã để vào nhóm.", styleSheet="color:#94A3B8; font-size:12px;"))

        cards = QHBoxLayout()
        cards.setSpacing(16)
        cards.addWidget(self._build_invite_card(), 1)
        cards.addWidget(self._build_join_card(), 1)
        root.addLayout(cards)

        root.addWidget(self._build_my_groups_card())
        root.addStretch()

        self.setStyleSheet("""
            QFrame#card { background-color:#171D2E; border:1px solid #28334B; border-radius:14px; }
            QLabel { background: transparent; border: none; color: #F1F5F9; }
            QLabel#cardTitle { font-size:16px; font-weight:bold; }
            QLabel#cardHint { color:#94A3B8; font-size:13px; }
            QLabel#emptyTitle { font-size:15px; font-weight:600; }
            QLabel#code { 
                background-color:#0B1120; border:1px dashed #26314A; border-radius:12px;
                color:#94A3B8; font-size:24px; font-weight:700; padding:14px;
            }
            QLabel#codeReady { 
                background-color:#0B1120; border:1px solid #6D3CCB; border-radius:12px;
                color:#22D3EE; font-size:28px; font-weight:700; padding:14px;
            }
            QLineEdit {
                background-color:#0B1120; border:1px solid #26314A; border-radius:10px;
                padding:11px 14px; color:#F1F5F9; font-size:14px;
                selection-background-color:#6D3CCB;
            }
            QLineEdit:focus { border-color:#6D3CCB; }
            QPushButton#primaryBtn {
                background-color:#6D3CCB; border:1px solid #8055D9;
                border-radius:10px; padding:11px 20px; color:white; font-weight:700; font-size:14px;
            }
            QPushButton#primaryBtn:hover { background-color:#7C4FE0; }
            QPushButton#primaryBtn:disabled { background-color:#2A2F4A; color:#64708A; border-color:#2A2F4A; }
            QPushButton#ghostBtn {
                background-color:transparent; border:1px solid #26314A; border-radius:10px;
                padding:11px 20px; color:#F1F5F9; font-weight:600; font-size:14px;
            }
            QPushButton#ghostBtn:hover { background-color:#1A243D; border-color:#6D3CCB; }
            QPushButton#ghostBtn:disabled { color:#4B566E; border-color:#1E2740; }
        """)

    def _build_my_groups_card(self):
        card = QFrame(objectName="card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(24, 22, 24, 26)
        lay.setSpacing(10)

        lay.addWidget(QLabel("Nhóm của tôi", objectName="cardTitle"))

        self.groups_lay = QVBoxLayout()
        self.groups_lay.setSpacing(8)
        lay.addLayout(self.groups_lay)

        self._render_groups()
        return card

    def _build_invite_card(self):
        card = QFrame(objectName="card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(24, 22, 24, 22); lay.setSpacing(14)
        lay.addWidget(QLabel("🔗  Mời bạn bè", objectName="cardTitle"))
        lay.addWidget(QLabel("Chọn kế hoạch và tạo mã để mời bạn bè.", objectName="cardHint")) 

        self.plan_combo = QComboBox()
        self.plan_combo.addItem("Đang tải kế hoạch...", None)
        lay.addWidget(self.plan_combo)

        self.code_label = QLabel("······", objectName="code")
        self.code_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.code_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse) 
        font = QFont("Consolas")
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 8)
        self.code_label.setFont(font)
        lay.addWidget(self.code_label)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.btn_create = QPushButton("Tạo mã mới", objectName="primaryBtn")
        self.btn_create.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_create.clicked.connect(self._create_invite)

        self.btn_copy = QPushButton("📋  Sao chép", objectName="ghostBtn")
        self.btn_copy.setEnabled(False)
        self.btn_copy.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_copy.clicked.connect(self._copy_invite)

        row.addWidget(self.btn_create, 1)
        row.addWidget(self.btn_copy, 1)
        lay.addLayout(row)
        lay.addStretch()
        return card

    def _build_join_card(self):
        card = QFrame(objectName="card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(14)

        title = QLabel("🚪  Tham gia nhóm", objectName="cardTitle")
        subtitle = QLabel("Nhập mã mời mà bạn bè đã gửi cho bạn.", objectName="cardHint")
        subtitle.setWordWrap(True)
        lay.addWidget(title)
        lay.addWidget(subtitle)

        self.join_input = QLineEdit()
        self.join_input.setPlaceholderText("Ví dụ: A1B2C3")
        self.join_input.setMaxLength(12)
        self.join_input.returnPressed.connect(self._join_group)
        lay.addWidget(self.join_input)

        self.btn_join = QPushButton("Tham gia", objectName="primaryBtn")
        self.btn_join.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_join.clicked.connect(self._join_group)
        lay.addWidget(self.btn_join)

        self.join_status = QLabel("")
        self.join_status.setWordWrap(True)
        self.join_status.hide()
        lay.addWidget(self.join_status)
        lay.addStretch()
        return card

    def _load_plans(self):
        payload = ClientPayloadBuilder.build_plan_list_payload(
            req_id=ClientPayloadBuilder.next_request_id()
        )
        self.api.send(
            payload=payload,
            token=self.token,
            on_response=self._on_plans_loaded,
            on_error=lambda _: self.plan_combo.clear()
        )

    def _on_plans_loaded(self, resp: dict):
        self.plan_combo.clear()
        if not resp.get("success"):
            self.plan_combo.addItem("Chưa có kế hoạch nào", None)
            return
            
        plans = resp.get("data", {}).get("plans", [])
        if not plans:
            self.plan_combo.addItem("Chưa có kế hoạch nào", None)
            return
            
        for p in plans:
            self.plan_combo.addItem(p.get("planName", "Kế hoạch"), p.get("planId"))

    def _create_invite(self):
        plan_id = self.plan_combo.currentData()
        if not plan_id:
            self.join_status.setStyleSheet("color:#F87171; font-size:13px;")
            self.join_status.setText("Vui lòng tạo ít nhất 1 Kế hoạch trước khi mời bạn bè.")
            self.join_status.show()
            return

        expires_at = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()

        payload = ClientPayloadBuilder.build_group_create_invite_payload(
            req_id=ClientPayloadBuilder.next_request_id(),
            plan_id=plan_id,
            expires_at=expires_at,
            max_uses=10
        )

        self.btn_create.setEnabled(False)
        self.btn_create.setText("Đang tạo...")

        self.api.send(
            payload=payload,
            token=self.token,
            on_response=self._on_create_success,
            on_error=lambda e: self._handle_error(e)
        )

    def _on_create_success(self, resp: dict):
        self.btn_create.setEnabled(True)
        self.btn_create.setText("Tạo mã mới")

        if resp.get("success"):
            code = resp.get("data", {}).get("inviteCode", "LỖI_API")
            self.code_label.setText(code)
            self.code_label.setObjectName("codeReady")
            self.code_label.style().unpolish(self.code_label)
            self.code_label.style().polish(self.code_label)
            self.btn_copy.setEnabled(True)

            if self.plan_combo.currentData():
                self._add_group_if_missing(self.plan_combo.currentText().strip())
        else:
            self._handle_error(resp.get("message", "Không thể tạo mã."))

    def _copy_invite(self):
        QGuiApplication.clipboard().setText(self.code_label.text()) 
        self.btn_copy.setText("✓  Đã sao chép")
        QTimer.singleShot(1600, lambda: self.btn_copy.setText("📋  Sao chép"))

    def _join_group(self):
        code = self.join_input.text().strip().upper()
        if not code:
            self.join_status.setStyleSheet("color:#F87171; font-size:13px; font-weight:600;")
            self.join_status.setText("Hãy nhập mã mời trước khi tham gia.")
            self.join_status.show()
            return 
        payload = ClientPayloadBuilder.build_group_join_payload(
            req_id=ClientPayloadBuilder.next_request_id(),
            invite_code=code
        )
        
        self.btn_join.setEnabled(False)
        self.btn_join.setText("Đang xử lý...")

        self.api.send(
            payload=payload,
            token=self.token,
            on_response=self._on_join_success,
            on_error=lambda e: self._handle_error(e)
        )

    def _on_join_success(self, resp: dict):
        self.btn_join.setEnabled(True)
        self.btn_join.setText("Tham gia")

        if resp.get("success"):
            data = resp.get("data") or {}
            plan_name = data.get("planName", "nhóm")
            self.join_status.setStyleSheet("color:#34D399; font-size:13px; font-weight:600;")
            self.join_status.setText(f"Tham gia thành công nhóm: {plan_name}")
            self.join_status.show()
            self.join_input.clear()
            self._add_group_if_missing(plan_name, data.get("groupId"))
            self._load_groups()
        else:
            msg = resp.get("message", "Mã không hợp lệ hoặc đã hết hạn.")
            self._handle_error(msg)
            if "đã tham gia" in msg.lower():
                self._load_groups()

    def _handle_error(self, msg: str):
        self.btn_create.setEnabled(True)
        self.btn_create.setText("Tạo mã mới")
        self.btn_join.setEnabled(True)
        self.btn_join.setText("Tham gia")
        
        self.join_status.setStyleSheet("color:#F87171; font-size:13px; font-weight:600;")
        self.join_status.setText(msg)
        self.join_status.show()

class PodiumItem(QFrame): # UC 21
    MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}
    HEIGHTS = {1: 210, 2: 178, 3: 160}

    def __init__(self, place: int, name: str, minutes: int, me: bool, parent=None):
        super().__init__(parent)
        self.setObjectName(f"podium{place}")
        self.setFixedHeight(self.HEIGHTS[place])
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 14, 12, 14)
        lay.setSpacing(6)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        medal = QLabel(self.MEDALS[place])
        medal.setAlignment(Qt.AlignmentFlag.AlignCenter)
        medal.setStyleSheet("font-size: 26px;")

        avatar = make_avatar(name, 56 if place == 1 else 48)

        nm = QLabel(name + (" (Bạn)" if me else ""))
        nm.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nm.setWordWrap(True)
        nm.setStyleSheet("color:#F1F5F9; font-size:14px; font-weight:700;")

        h, m = divmod(minutes, 60) 
        tm = f"{h}h {m:02d}p" if h else f"{m}p"
        time = QLabel(tm)
        time.setAlignment(Qt.AlignmentFlag.AlignCenter)
        time.setStyleSheet("color:#22D3EE; font-size:16px; font-weight:700;")

        lay.addWidget(medal, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(avatar, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(nm)
        lay.addWidget(time)


class RankRow(QFrame):
    def __init__(self, rank: int, name: str, minutes: int, top_minutes: int, me: bool, parent=None):
        super().__init__(parent)
        self.setObjectName("rowMe" if me else "row")

        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 12, 18, 12)
        lay.setSpacing(14)

        rank_lbl = QLabel(f"{rank}")
        rank_lbl.setFixedWidth(28)
        rank_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        rank_lbl.setStyleSheet("color:#8B98B0; font-size:15px; font-weight:700;")
        lay.addWidget(rank_lbl)

        lay.addWidget(make_avatar(name, 38))

        mid = QVBoxLayout()
        mid.setSpacing(6)
        nm = QLabel(name + ("  ·  Bạn" if me else ""))
        nm.setStyleSheet(f"color:{'#C4B5FD' if me else '#F1F5F9'}; font-size:14px; font-weight:600;")
        
        bar = QProgressBar()
        bar.setRange(0, 1000)
        bar.setValue(int(minutes / top_minutes * 1000) if top_minutes else 0) # So với top 1
        bar.setTextVisible(False) # Ẩn dòng chữ số phần trăm mặc định của QProgressBar trên thanh
        bar.setFixedHeight(6)
        mid.addWidget(nm)
        mid.addWidget(bar)
        lay.addLayout(mid, 1)

        h, m = divmod(minutes, 60)
        tm = f"{h}h {m:02d}p" if h else f"{m}p"
        time = QLabel(tm)
        time.setMinimumWidth(64)
        time.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        time.setStyleSheet("color:#22D3EE; font-size:14px; font-weight:700;")
        lay.addWidget(time)

class LeaderboardPage(QWidget):
    def __init__(self, token, parent=None):
        super().__init__(parent)
        self.token = token
        self.api = APIRequestManager(self)
        self.periods = ["Tuần này", "Tháng này", "Mọi lúc"]
        self.period_codes = ["WEEKLY", "MONTHLY", "ALL_TIME"]
        self.current_period = "WEEKLY"
        self._build_ui()
        QTimer.singleShot(100, self._load_leaderboard)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        header = QHBoxLayout()
        title_lay = QVBoxLayout()
        title_lay.setSpacing(4)

        title = QLabel("Bảng xếp hạng")
        title.setObjectName("h1")
        self.subtitle = QLabel("Xếp theo tổng thời gian học.")
        self.subtitle.setObjectName("sub")

        title_lay.addWidget(title)
        title_lay.addWidget(self.subtitle)
        header.addLayout(title_lay)
        header.addStretch()
        header.addWidget(self._build_filter(), 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(header)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("QScrollArea { border:none; background:transparent; }")
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        
        self.content = QWidget()
        self.content.setStyleSheet("background: transparent;")
        self.content_lay = QVBoxLayout(self.content)
        self.content_lay.setContentsMargins(0, 0, 6, 24)
        self.content_lay.setSpacing(10)
        
        self.scroll.setWidget(self.content) # tự động có thanh cuộn khi content dài quá phạm vi của khung
        root.addWidget(self.scroll, 1)

        self.setStyleSheet("""
            QLabel#h1 { color:#F1F5F9; font-size:26px; font-weight:700; background:transparent; }
            QLabel#sub { color:#8B98B0; font-size:13px; background:transparent; }
            QFrame#podium1 { border-radius:16px; border:1px solid rgba(251,191,36,0.55); background:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(251,191,36,0.18), stop:1 #141B2D); }
            QFrame#podium2 { border-radius:16px; border:1px solid rgba(203,213,225,0.40); background:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(203,213,225,0.12), stop:1 #141B2D); }
            QFrame#podium3 { border-radius:16px; border:1px solid rgba(217,119,6,0.50); background:qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(217,119,6,0.15), stop:1 #141B2D); }
            QFrame#row { background-color:#141B2D; border:1px solid #26314A; border-radius:12px; }
            QFrame#row:hover { border-color:#3A4766; }
            QFrame#rowMe { background-color:#1B1840; border:1px solid #6D3CCB; border-radius:12px; }
            QProgressBar { background-color:#0B1120; border:none; border-radius:3px; }
            QProgressBar::chunk { background-color:#6D3CCB; border-radius:3px; }
            QFrame#filterBar { background-color:#141B2D; border:1px solid #26314A; border-radius:12px; }
        """)
        
    def _build_filter(self): # Thanh chọn mốc thời gian
        bar = QFrame(objectName="filterBar")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(2)

        self.btn_group = QButtonGroup(self)
        self.btn_group.setExclusive(True) # Chỉ được chọn 1 nút tại 1 thời điểm
        for i, text in enumerate(self.periods):
            btn = QPushButton(text)
            btn.setCheckable(True)
            btn.setProperty("viewBtn", True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if i == 0:
                btn.setChecked(True)
            btn.setStyleSheet("""
                QPushButton[viewBtn="true"] {
                    background: transparent; border: none; border-radius: 9px;
                    padding: 8px 18px; color: #8B98B0; font-weight: 600; font-size: 13px;
                }
                QPushButton[viewBtn="true"]:hover { color: #F1F5F9; }
                QPushButton[viewBtn="true"]:checked { background-color: #6D3CCB; color: white; }
            """)
            self.btn_group.addButton(btn, i)
            lay.addWidget(btn)
            
        self.btn_group.idClicked.connect(self._on_filter_changed) 
        return bar

    def _on_filter_changed(self, idx):
        self.current_period = self.period_codes[idx]
        self._load_leaderboard()

    def _load_leaderboard(self):
        payload = ClientPayloadBuilder.build_leaderboard_payload(
            req_id=ClientPayloadBuilder.next_request_id(),
            period=self.current_period,
            limit=50
        )
        self.api.send(
            payload=payload,
            token=self.token,
            on_response=self._on_api_response,
            on_error=lambda e: (print("Leaderboard lỗi:", e), self._render_data([], 0))
        )

    def _on_api_response(self, resp: dict):
        if not resp.get("success"):
            self._render_data([], 0)
            return
            
        data = resp.get("data", {})
        my_rank = int(data.get("currentUserRank", 0))
        lb_data = data.get("leaderboard", [])
        
        render_data = []
        for item in lb_data:
            name = item.get("displayName", "Người dùng")
            mins = int(item.get("totalStudyMinutes", 0))
            item_rank = int(item.get("rank", 0))
            is_me = (item_rank == my_rank) and (my_rank > 0)
            render_data.append((name, mins, is_me))

        self._render_data(render_data, my_rank)

    def _render_data(self, data: list, my_rank: int):
        if my_rank > 0:
            self.subtitle.setText(f"Xếp theo tổng thời gian học. Thứ hạng của bạn: #{my_rank}")
        else:
            self.subtitle.setText("Xếp theo tổng thời gian học.")

        while self.content_lay.count():
            item = self.content_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
            elif item.layout() is not None:
                while item.layout().count():
                    child = item.layout().takeAt(0)
                    if child.widget():
                        child.widget().deleteLater()

        if not data:
            empty = QLabel("Chưa có dữ liệu học tập trong khoảng thời gian này.")
            empty.setStyleSheet("color:#8B98B0; font-size:13px;")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.content_lay.addWidget(empty)
            self.content_lay.addStretch()
            return

        top_minutes = data[0][1] if data[0][1] > 0 else 1

        if len(data) >= 3:
            podium = QHBoxLayout()
            podium.setSpacing(14)
            for place in (2, 1, 3):
                name, minutes, me = data[place - 1]
                podium.addWidget(PodiumItem(place, name, minutes, me), 1, Qt.AlignmentFlag.AlignBottom)
            self.content_lay.addLayout(podium)
            self.content_lay.addSpacing(10)
            rest = data[3:]
            start_rank = 4
        else:
            rest = data
            start_rank = 1

        for i, (name, minutes, me) in enumerate(rest):
            self.content_lay.addWidget(RankRow(start_rank + i, name, minutes, top_minutes, me))
            
        self.content_lay.addStretch()

# WINDOW CHÍNH GỘP 2 TAB
class CommunityWindow(QWidget):
    def __init__(self, token: str = "", parent=None):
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

        self.btn_group = QPushButton("👥  Nhóm học tập")
        self.btn_leaderboard = QPushButton("🏆  Bảng xếp hạng")
        
        for idx, btn in enumerate((self.btn_group, self.btn_leaderboard)):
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
        self.btn_group.setChecked(True)
        root.addWidget(tab_bar)

        self.stack = QStackedWidget()
        self.group_page = GroupPage(token)
        self.leaderboard_page = LeaderboardPage(token)
        self.stack.addWidget(self.group_page)
        self.stack.addWidget(self.leaderboard_page)
        root.addWidget(self.stack, 1)

    def _switch_tab(self, idx: int):
        self.stack.setCurrentIndex(idx)
        self.btn_group.setChecked(idx == 0)
        self.btn_leaderboard.setChecked(idx == 1)
