import random
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from api_client import ClientPayloadBuilder
from api_worker import APIWorker


class PomodoroMiniPlayer(QWidget):
    """Cửa sổ Mini-player nổi độc lập, dùng chung trạng thái & API với PomodoroWindow."""
    closed = Signal()

    def __init__(self, owner: "PomodoroWindow"):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.WindowStaysOnTopHint)
        self.owner = owner
        self.setWindowTitle("Pomodoro Mini")
        self.setMinimumSize(360, 170)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        self.phase_lbl = QLabel(owner.phase_label.text(), alignment=Qt.AlignmentFlag.AlignCenter)
        self.time_lbl = QLabel(owner.time_label.text(), alignment=Qt.AlignmentFlag.AlignCenter)
        self.time_lbl.setStyleSheet("font-size: 38px; font-weight: bold;")

        btns = QHBoxLayout()
        self.btn_start = QPushButton("Bắt đầu", clicked=owner.start_session)
        self.btn_pause = QPushButton("Tạm dừng", clicked=owner.pause_session)
        self.btn_resume = QPushButton("Tiếp tục", clicked=owner.resume_session)
        self.btn_stop = QPushButton("Dừng", clicked=owner.stop_session)
        self.btn_exit = QPushButton("Thoát", clicked=self._on_exit_clicked)

        for b in (self.btn_start, self.btn_pause, self.btn_resume, self.btn_stop, self.btn_exit):
            btns.addWidget(b)

        layout.addWidget(self.phase_lbl)
        layout.addWidget(self.time_lbl)
        layout.addLayout(btns)

        self.adjustSize()
        self.sync_from_owner()

    def _on_exit_clicked(self):
        # Luồng: Thoát mini-player về trạng thái Ghim mà không làm hỏng tab chính
        self.owner.set_mini_player_enabled(False, sync_server=True)

    def sync_from_owner(self):
        self.phase_lbl.setText(self.owner.phase_label.text())
        self.time_lbl.setText(self.owner.time_label.text())

        is_idle = self.owner.timer_state == "IDLE"
        is_running = self.owner.timer_state == "RUNNING"
        is_paused = self.owner.timer_state == "PAUSED"

        self.btn_start.setEnabled(is_idle)
        self.btn_pause.setEnabled(is_running)
        self.btn_resume.setEnabled(is_paused)
        self.btn_stop.setEnabled(not is_idle)

    def closeEvent(self, event):
        self.closed.emit()
        super().closeEvent(event)


class PomodoroWindow(QWidget):
    """
    UC1: Chạy / Tạm dừng / Tiếp tục / Dừng Pomodoro
    UC2: Đọc và cập nhật thời gian tập trung, nghỉ
    UC3: Đọc và đồng bộ tùy chọn Mini-player

    Khởi tạo từ màn hình đã đăng nhập:
        self.pomodoro_window = PomodoroWindow(token)
        self.pomodoro_window.show()
    """
    session_stop = Signal(dict)
    mini_player_toggled = Signal(bool)

    def __init__(self, token: str):
        super().__init__()

        self.token = token
        self.session_id = None
        self.focus_minutes = 25
        self.break_minutes = 5
        self.remaining_seconds = self.focus_minutes * 60
        self.current_phase = "FOCUS"   # FOCUS / BREAK
        self.timer_state = "IDLE"      # IDLE / RUNNING / PAUSED
        self.is_mini_player = False
        self.mini_popup: PomodoroMiniPlayer | None = None
        self._allow_close = False

        self.timer = QTimer(self)
        self.timer.setInterval(1000)  # đồng hồ tự đếm lùi mỗi 1s
        self.timer.timeout.connect(self.update_countdown)

        self.workers = []  # Giữ các APIWorker đang chạy để không bị hủy sớm

        self.setWindowTitle("Study Management - Pomodoro")
        self.resize(760, 620)
        self.setMinimumSize(520, 480)

        self.build_ui()                    # UC1
        self.load_settings()               # UC2
        self.load_mini_player_preference() # UC3
        self.load_plans()                  # gọi API để lấy ds kế hoạch

    # === GIAO DIỆN ===
    def build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(30, 26, 30, 26)
        main_layout.setSpacing(18)

        header_widget = QWidget()
        header = QHBoxLayout(header_widget)
        header.setContentsMargins(0, 0, 0, 0)
        header.addWidget(QLabel("◈ StudyManagement", objectName="brandTitle"))
        header.addStretch()
        header.addWidget(QLabel("POMODORO TIMER", objectName="headerTag"))
        main_layout.addWidget(header_widget)

        # Chọn kế hoạch học trước khi bắt đầu phiên pomodoro
        plan_layout = QHBoxLayout()
        plan_layout.addWidget(QLabel("Kế hoạch học tập:"))
        self.plan_combo = QComboBox()  # tạo ds thả xuống
        self.plan_combo.addItem("Không gắn kế hoạch", None)
        plan_layout.addWidget(self.plan_combo)
        main_layout.addLayout(plan_layout)

        # Thẻ đồng hồ
        self.timer_card = QFrame(objectName="timerCard")
        timer_layout = QVBoxLayout(self.timer_card)
        timer_layout.setContentsMargins(26, 24, 26, 24)
        timer_layout.setSpacing(12)

        self.phase_label = QLabel("THỜI GIAN TẬP TRUNG", objectName="phaseLabel", alignment=Qt.AlignmentFlag.AlignCenter)
        self.time_label = QLabel("25:00", objectName="timeLabel", alignment=Qt.AlignmentFlag.AlignCenter)
        self.status_label = QLabel("Sẵn sàng bắt đầu phiên học", objectName="statusLabel", alignment=Qt.AlignmentFlag.AlignCenter)

        timer_layout.addWidget(self.phase_label)
        timer_layout.addWidget(self.time_label)
        timer_layout.addWidget(self.status_label)

        buttons = QHBoxLayout()
        self.start_button = QPushButton("Bắt đầu", clicked=self.start_session)
        self.pause_button = QPushButton("Tạm dừng", clicked=self.pause_session)
        self.resume_button = QPushButton("Tiếp tục", clicked=self.resume_session)
        self.stop_button = QPushButton("Dừng phiên", clicked=self.stop_session)

        self.start_button.setObjectName("primaryButton")
        self.stop_button.setObjectName("dangerButton")

        for btn in (self.start_button, self.pause_button, self.resume_button, self.stop_button):
            buttons.addWidget(btn)
        timer_layout.addLayout(buttons)
        main_layout.addWidget(self.timer_card)

        # Cài đặt thời gian
        settings_card = QFrame(objectName="settingsCard")
        settings_layout = QVBoxLayout(settings_card)
        settings_layout.setContentsMargins(20, 18, 20, 18)
        settings_layout.setSpacing(12)

        settings_layout.addWidget(QLabel("Cài đặt thời gian", objectName="sectionTitle"))

        form = QFormLayout()
        form.setHorizontalSpacing(18)
        form.setVerticalSpacing(12)

        self.focus_spin = QSpinBox()
        self.focus_spin.setRange(1, 180)
        self.focus_spin.setSuffix(" phút")
        self.focus_spin.setValue(self.focus_minutes)

        self.break_spin = QSpinBox()
        self.break_spin.setRange(1, 60)
        self.break_spin.setSuffix(" phút")
        self.break_spin.setValue(self.break_minutes)

        form.addRow("Thời gian tập trung:", self.focus_spin)
        form.addRow("Thời gian nghỉ:", self.break_spin)
        settings_layout.addLayout(form)

        self.save_settings_button = QPushButton("Lưu", clicked=self.update_settings)
        settings_layout.addWidget(self.save_settings_button, alignment=Qt.AlignmentFlag.AlignRight)
        main_layout.addWidget(settings_card)

        # Mini-player
        bottom = QHBoxLayout()
        self.mini_button = QPushButton("Ghim", clicked=self.toggle_mini_player)
        self.mini_button.setObjectName("secondaryButton")
        bottom.addStretch()
        bottom.addWidget(self.mini_button)
        main_layout.addLayout(bottom)

        self.setStyleSheet("""
            QWidget {background-color: #0B1020; color: #F1F5F9; font-size: 14px;}
            QLabel { background: transparent; }
            QLabel#brandTitle {color: #C4B5FD; font-size: 19px; font-weight: bold;}
            QLabel#headerTag {color: #A78BFA; font-size: 11px; font-weight: bold; letter-spacing: 1px;}
            QFrame#timerCard, QFrame#settingsCard {background-color: #171D2E; border: 1px solid #28334B; border-radius: 15px;}
            QLabel#phaseLabel {color: #A78BFA; font-size: 12px; font-weight: bold; letter-spacing: 1px;}
            QLabel#timeLabel {color: #F8FAFC; font-size: 62px; font-weight: bold;}
            QLabel#statusLabel { color: #94A3B8; font-size: 12px; }
            QLabel#sectionTitle {color: #F8FAFC; font-size: 17px; font-weight: bold;}
            QSpinBox {background-color: #0F172A; color: #F8FAFC; border: 1px solid #35415A; border-radius: 7px; padding: 8px; min-width: 110px;}
            QPushButton {background-color: #263248; color: #E2E8F0; border: 1px solid #35415A; border-radius: 8px; padding: 9px 14px; font-weight: bold;}
            QPushButton:hover { background-color: #35435D; }
            QPushButton:disabled { color: #64748B; background-color: #1E293B;}
            QPushButton#primaryButton { background-color: #6D3CCB; border: 1px solid #8055D9; color: white;}
            QPushButton#primaryButton:hover { background-color: #8055D9; }
            QPushButton#dangerButton {background-color: #7F1D1D; border: 1px solid #991B1B; color: white;}
            QPushButton#secondaryButton {color: #DDD6FE; border: 1px solid #6245A5;}
        """)
        self.refresh_controls()

    # === HÀM DÙNG CHUNG ĐỂ GỌI API ===
    def send_api(self, endpoint: str, action: str, data: dict, on_success, on_error=None):
        payload = {
            "action": action,
            "requestId": random.randint(1000, 999999),
            "data": data,
        }
        url = f"{ClientPayloadBuilder.BASE_URL}{endpoint}"
        headers = ClientPayloadBuilder.build_auth_header(self.token)

        worker = APIWorker(url, payload, headers)
        self.workers.append(worker)

        def cleanup():
            if worker in self.workers:
                self.workers.remove(worker)

        def handle_response(response):
            cleanup()
            if response.get("success") is not True:
                QMessageBox.warning(
                    self,
                    "API không thành công",
                    response.get("message") or "Máy chủ không xử lý được yêu cầu.",
                )
                if on_error:
                    on_error(response)
                return
            on_success(response)

        def handle_error(error_message):
            cleanup()
            QMessageBox.warning(self, "Lỗi kết nối", error_message)
            if on_error:
                on_error({"success": False, "message": error_message})

        worker.response_signal.connect(handle_response)
        worker.error_signal.connect(handle_error)
        worker.start()

    # Lấy danh sách kế hoạch học tập
    def load_plans(self):
        def on_loaded(response):
            plans = (response.get("data") or {}).get("plans") or []
            if not isinstance(plans, list):  # nếu plans sai format thì return tránh crash
                return

            current_plan_id = self.plan_combo.currentData()
            self.plan_combo.clear()  # xóa để tránh bị trùng khi bấm Tải lại
            self.plan_combo.addItem("Không gắn kế hoạch", None)  # default choice
            for plan in plans:  # đưa plans từ Backend vào ComboBox
                if not isinstance(plan, dict):
                    continue
                plan_id = plan.get("planId")
                plan_name = plan.get("planName")
                if plan_id is not None and str(plan_name).strip():
                    self.plan_combo.addItem(str(plan_name), plan_id)

            if current_plan_id is not None:
                idx = self.plan_combo.findData(current_plan_id)
                if idx >= 0:
                    self.plan_combo.setCurrentIndex(idx)

        def on_failed(_response):
            self.status_label.setText("Không thể tải danh sách kế hoạch!")

        self.send_api("/api/plan/list", "PLAN_GET_LIST", {}, on_loaded, on_failed)

    # === UC2: CẬP NHẬT CẤU HÌNH POMODORO ===
    def load_settings(self):
        def on_loaded(res):
            data = res.get("data") or {}
            if isinstance(data.get("focusMinutes"), int) and data["focusMinutes"] > 0:
                self.focus_minutes = data["focusMinutes"]
                self.focus_spin.setValue(self.focus_minutes)
            if isinstance(data.get("breakMinutes"), int) and data["breakMinutes"] > 0:
                self.break_minutes = data["breakMinutes"]
                self.break_spin.setValue(self.break_minutes)
            if self.timer_state == "IDLE" and self.current_phase == "FOCUS":
                self.remaining_seconds = self.focus_minutes * 60
                self.update_time_label()

        self.send_api("/api/pomodoro/settings/get", "POMODORO_SETTINGS_GET", {}, on_loaded)

    def update_settings(self):
        if self.timer_state != "IDLE":
            QMessageBox.information(self, "Thông báo", "Hãy dừng phiên hiện tại trước khi đổi cấu hình.")
            return

        focus, rest = self.focus_spin.value(), self.break_spin.value()
        # Bắt lỗi nhập liệu cục bộ (UC2)
        if focus <= 0 or rest <= 0:
            QMessageBox.warning(self, "Dữ liệu không hợp lệ", "Thời gian tập trung và nghỉ phải lớn hơn 0 phút.")
            return

        self.save_settings_button.setEnabled(False)

        def ok(res):
            self.save_settings_button.setEnabled(True)
            data = res.get("data") or {}
            self.focus_minutes = data.get("focusMinutes", focus)
            self.break_minutes = data.get("breakMinutes", rest)
            self.remaining_seconds = self.focus_minutes * 60
            self.update_time_label()
            QMessageBox.information(self, "Thành công", res.get("message") or "Đã lưu cấu hình.")

        self.send_api(
            "/api/pomodoro/settings/update",
            "POMODORO_SETTINGS_UPDATE",
            {"focusMinutes": focus, "breakMinutes": rest},
            ok,
            lambda _: self.save_settings_button.setEnabled(True),
        )

    # Hàm dùng chung để reset trạng thái phiên về IDLE tại client
    def _reset_session_local(self, status_text: str, next_phase: str = "FOCUS"):
        self.timer.stop()
        self.timer_state = "IDLE"
        self.session_id = None
        self.current_phase = next_phase
        self.remaining_seconds = (self.focus_minutes if next_phase == "FOCUS" else self.break_minutes) * 60
        self.status_label.setText(status_text)
        self.update_time_label()
        self.refresh_controls()

    # === UC1: START / PAUSE / RESUME / STOP ===
    def start_session(self):
        if self.timer_state != "IDLE":
            return

        focus = self.focus_spin.value()
        rest = self.break_spin.value()
        # Lấy planId từ ComboBox (nếu chọn "Không gắn kế hoạch" thì trả về None)
        selected_plan_id = self.plan_combo.currentData()

        self.start_button.setEnabled(False)
        self.status_label.setText("Đang tạo phiên Pomodoro...")

        def success(response):
            session_id = (response.get("data") or {}).get("sessionId")
            if session_id is None:
                self.start_button.setEnabled(True)
                self.status_label.setText("Máy chủ không trả về sessionId.")
                QMessageBox.warning(self, "Lỗi dữ liệu", "Phản hồi POMODORO_START không có sessionId.")
                return

            # Cập nhật trạng thái khi thành công
            self.session_id = session_id
            self.focus_minutes = focus
            self.break_minutes = rest
            self.current_phase = "FOCUS"
            self.remaining_seconds = focus * 60
            self.timer_state = "RUNNING"
            self.timer.start()

            self.status_label.setText(response.get("message") or "Phiên học đang chạy.")
            self.update_time_label()
            self.refresh_controls()

        def error(_response):
            self.start_button.setEnabled(True)
            self.status_label.setText("Không thể bắt đầu phiên học.")

        # Sử dụng Builder chuẩn của nhóm để tạo dữ liệu
        payload = ClientPayloadBuilder.build_pomodoro_start_payload(
            req_id=ClientPayloadBuilder.next_request_id(),
            focus_minutes=focus,
            break_minutes=rest,
            plan_id=selected_plan_id,
        )
        self.send_api("/api/pomodoro/start", "POMODORO_START", payload["data"], success, error)

    def pause_session(self):
        if self.timer_state != "RUNNING" or self.session_id is None:
            return
        self.pause_button.setEnabled(False)

        def success(response):
            self.timer.stop()
            self.timer_state = "PAUSED"
            self.status_label.setText(response.get("message") or "Phiên học đã tạm dừng.")
            self.refresh_controls()

        self.send_api(
            "/api/pomodoro/pause",
            "POMODORO_PAUSE",
            {"sessionId": self.session_id},
            success,
            lambda _: self.pause_button.setEnabled(True),
        )

    def resume_session(self):
        if self.timer_state != "PAUSED" or self.session_id is None:
            return
        self.resume_button.setEnabled(False)

        def success(response):
            self.timer_state = "RUNNING"
            self.timer.start()
            self.status_label.setText(response.get("message") or "Phiên học đã tiếp tục.")
            self.update_time_label()
            self.refresh_controls()

        self.send_api(
            "/api/pomodoro/resume",
            "POMODORO_RESUME",
            {"sessionId": self.session_id},
            success,
            lambda _: self.resume_button.setEnabled(True),
        )

    def stop_session(self):
        if self.timer_state == "IDLE" or self.session_id is None:
            return

        confirm = QMessageBox.question(
            self,
            "Dừng phiên Pomodoro",
            "Bạn có chắc muốn kết thúc phiên học hiện tại?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return

        self.stop_button.setEnabled(False)

        def success(response):
            data = response.get("data") or {}
            self._reset_session_local(response.get("message") or "Đã kết thúc phiên Pomodoro.", "FOCUS")

            summary = (
                f"Dự kiến: {data.get('plannedDurationSeconds', 0)} giây\n"
                f"Thực tế: {data.get('actualDurationSeconds', 0)} giây"
            )
            badges = data.get("newlyUnlockedBadges") or []
            badge_names = [
                b.get("badgeName", "Huy hiệu mới")
                for b in badges
                if isinstance(b, dict) and b.get("isUnlocked", True)
            ]
            if badge_names:
                summary += "\n\nHuy hiệu mới: " + ", ".join(badge_names)

            QMessageBox.information(self, "Kết quả phiên học", summary)
            self.session_stop.emit(data)
            self.load_plans()  # update plan list after finish session

        def error(response):
            self.stop_button.setEnabled(True)
            msg = str((response or {}).get("message") or "").lower()
            if "không tìm thấy phiên" in msg or "không ở trạng thái chạy" in msg:
                self._reset_session_local("Phiên cũ không còn trên máy chủ, đã đặt lại về sẵn sàng.", "FOCUS")

        self.send_api("/api/pomodoro/stop", "POMODORO_STOP", {"sessionId": self.session_id}, success, error)

    # === ĐẾM NGƯỢC VÀ CHUYỂN GIỮA HỌC / NGHỈ ===
    def update_countdown(self):
        if self.timer_state != "RUNNING":
            return
        if self.remaining_seconds > 0:
            self.remaining_seconds -= 1
            self.update_time_label()
        if self.remaining_seconds <= 0:
            self.switch_phase()

    def switch_phase(self):
        # Luồng: Hết giờ thì dừng hẳn về IDLE, đổi pha và báo để user chủ động bấm Bắt đầu
        if self.current_phase == "FOCUS":
            msg = "Đã hết giờ tập trung. Hãy bấm Bắt đầu để vào thời gian nghỉ."
            self._reset_session_local(msg, "BREAK")
        else:
            msg = "Đã hết giờ nghỉ. Hãy bấm Bắt đầu phiên tập trung tiếp theo."
            self._reset_session_local(msg, "FOCUS")
        QMessageBox.information(self, "Hết giờ Pomodoro", msg)

    def update_time_label(self):
        minutes, seconds = divmod(max(0, self.remaining_seconds), 60)
        self.time_label.setText(f"{minutes:02d}:{seconds:02d}")
        self.phase_label.setText("THỜI GIAN TẬP TRUNG" if self.current_phase == "FOCUS" else "THỜI GIAN NGHỈ")
        self._sync_mini_popup()

    def refresh_controls(self):
        is_idle = self.timer_state == "IDLE"
        is_running = self.timer_state == "RUNNING"
        is_paused = self.timer_state == "PAUSED"

        self.start_button.setEnabled(is_idle)
        self.pause_button.setEnabled(is_running)
        self.resume_button.setEnabled(is_paused)
        self.stop_button.setEnabled(not is_idle)

        self.focus_spin.setEnabled(is_idle)
        self.break_spin.setEnabled(is_idle)
        self.save_settings_button.setEnabled(is_idle)
        self.plan_combo.setEnabled(is_idle)  # khóa ComboBox chọn plan khi running/paused
        self._sync_mini_popup()

    # === UC3: MINI-PLAYER ===
    def _sync_mini_popup(self):
        if self.mini_popup is not None and self.mini_popup.isVisible():
            self.mini_popup.sync_from_owner()

    def _ensure_mini_popup(self) -> PomodoroMiniPlayer:
        if self.mini_popup is None:
            self.mini_popup = PomodoroMiniPlayer(self)

            def _on_mini_closed():
                # Tránh gọi API sync lặp lại nếu trạng thái đã tắt rồi
                if self.is_mini_player:
                    self.set_mini_player_enabled(False, sync_server=True)
                else:
                    self.mini_button.setText("Ghim")

            self.mini_popup.closed.connect(_on_mini_closed)
        return self.mini_popup

    def load_mini_player_preference(self):
        self.send_api(
            "/api/pomodoro/miniplayer/get",
            "POMODORO_GET_PREFERENCE",
            {},
            self.on_mini_player_preference_loaded,
        )

    def on_mini_player_preference_loaded(self, response):
        # Chỉ lưu preference, không tự bật popup đè lúc mới đăng nhập
        data = response.get("data") or {}
        self.is_mini_player = bool(data.get("isMiniPlayer", False))
        self.mini_button.setText("Ghim")

    def set_mini_player_enabled(self, enabled: bool, sync_server: bool = False):
        def apply_state():
            self.is_mini_player = enabled
            self.mini_button.setEnabled(True)
            if enabled:
                self.mini_button.setText("Thoát")
                popup = self._ensure_mini_popup()
                popup.sync_from_owner()
                popup.show()
                popup.raise_()
                popup.activateWindow()
            else:
                self.mini_button.setText("Ghim")
                if self.mini_popup is not None and self.mini_popup.isVisible():
                    self.mini_popup.hide()
            self.mini_player_toggled.emit(self.is_mini_player)

        if not sync_server:
            apply_state()
            return

        self.mini_button.setEnabled(False)

        def on_error(err_res):
            self.mini_button.setEnabled(True)
            if "404" in str((err_res or {}).get("message", "")):
                apply_state()

        self.send_api(
            "/api/pomodoro/miniplayer/sync",
            "POMODORO_SYNC_PREFERENCE",
            {"isMiniPlayer": enabled},
            lambda _: apply_state(),
            on_error,
        )

    def toggle_mini_player(self):
        self.set_mini_player_enabled(not self.is_mini_player, sync_server=True)

    # Xử lý case close toàn bộ app: gửi API Stop và thông báo cho MainWindow khi Backend xử lý xong
    def stop_for_app_exit(self, on_success, on_error):
        if self.timer_state == "IDLE" or self.session_id is None:
            on_success()
            return

        self.stop_button.setEnabled(False)

        def success(response):
            data = response.get("data") or {}
            self._reset_session_local("Đã kết thúc phiên Pomodoro.", "FOCUS")
            self.session_stop.emit(data)
            on_success()

        def error(response):
            self.stop_button.setEnabled(True)
            msg = str((response or {}).get("message") or "").lower()
            if "không tìm thấy phiên" in msg or "không ở trạng thái chạy" in msg:
                self._reset_session_local("Phiên cũ không còn trên máy chủ, đã đặt lại về sẵn sàng.", "FOCUS")
                on_success()
                return
            on_error()

        self.send_api("/api/pomodoro/stop", "POMODORO_STOP", {"sessionId": self.session_id}, success, error)

    def closeEvent(self, event):
        if self.mini_popup is not None:
            self.mini_popup.close()

        # Nếu API Stop đã thành công hoặc chưa có phiên Pomodoro thì đóng bình thường
        if self._allow_close or self.timer_state == "IDLE" or self.session_id is None:
            self.timer.stop()
            event.accept()
            return

        # Hỏi xác nhận trước khi đóng cửa sổ
        confirm = QMessageBox.question(
            self,
            "Kết thúc phiên Pomodoro",
            "Bạn có muốn kết thúc phiên học hiện tại và đóng cửa sổ không?\n\n"
            "Thời gian học thực tế sẽ được ghi nhận.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            event.ignore()
            return

        # Chọn xác nhận kết thúc phiên
        event.ignore()
        self.stop_button.setEnabled(False)

        def success(response):
            data = response.get("data") or {}
            self._reset_session_local("Đã kết thúc phiên Pomodoro.", "FOCUS")
            self._allow_close = True
            self.close()
            self.session_stop.emit(data)

        def error(response):
            self.stop_button.setEnabled(True)
            msg = str((response or {}).get("message") or "").lower()
            if "không tìm thấy phiên" in msg or "không ở trạng thái chạy" in msg:
                self._reset_session_local("Phiên cũ không còn trên máy chủ, đã đặt lại về sẵn sàng.", "FOCUS")
                self._allow_close = True
                self.close()

        self.send_api("/api/pomodoro/stop", "POMODORO_STOP", {"sessionId": self.session_id}, success, error)