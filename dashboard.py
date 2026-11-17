import qtawesome as qta
import csv
from PySide6.QtCore import Qt, QSettings, QTimer, QDateTime, QSize, QThread, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QMessageBox,
    QDialog,
    QLineEdit,
    QFormLayout,
    QHeaderView,
    QApplication,
    QMenu,
    QCheckBox,
    QComboBox,
    QScrollArea,
    QProgressBar,
    QFileDialog,
)
from database import Database
from detection_engine import DetectionEngine
from login.logic import LoginController
class ScanWorker(QThread):
    """Run the Wi-Fi scan away from the GUI thread."""
    result_ready = Signal(object)
    error_occurred = Signal(str)

    def run(self):
        try:
            # Create the engine inside this thread so its SQLite connection
            # is created and used in the same thread.
            engine = DetectionEngine()
            result = engine.run_detection()
            self.result_ready.emit(result)
        except Exception as error:
            self.error_occurred.emit(str(error))


# ==========================================================
# DASHBOARD WINDOW
# ==========================================================
class DashboardWindow(QWidget):
    def __init__(self):
        super().__init__()

        # Apply one clean, readable font across the whole application UI.
        # QApplication font is inherited by the dashboard pages and dialogs.
        app = QApplication.instance()
        if app is not None:
            app_font = QFont("Segoe UI")
            app_font.setPointSize(10)
            app.setFont(app_font)

        self.database = Database()
        self.engine = DetectionEngine()
        self.login_controller = LoginController()
        self.last_scan_result = None
        self.scan_worker = None
        self.detected_rows_cache = []
        self.detected_page_index = 0
        self.detected_page_size = 25
        self.settings = QSettings("RogueWiFiDetection", "RogueWiFiDetection")
        self.auto_scan_timer = QTimer(self)
        self.auto_scan_timer.timeout.connect(self.run_scan)
        self.setWindowTitle(
            "Rogue Wi-Fi Access Point Detection System"
        )
        self.resize(
            1200,
            750
        )
        self.setup_ui()
        self.load_settings()
        self.refresh_dashboard()
    # ======================================================
    # SETUP UI
    # ======================================================
    def setup_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(
            0,
            0,
            0,
            0
        )
        main_layout.setSpacing(0)
        # ==================================================
        # SIDEBAR
        # ==================================================
        sidebar = QFrame()
        sidebar.setFixedWidth(230)
        sidebar.setStyleSheet("""
            QFrame {
                background-color: #041226;
                border-right: 1px solid #123451;
            }
        """)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(
            18,
            25,
            18,
            20
        )
        sidebar_layout.setSpacing(8)
        # --------------------------------------------------
        # SYSTEM TITLE
        # --------------------------------------------------
        system_title = QLabel(
            "ROGUE WI-FI"
        )
        system_title.setStyleSheet("""
            QLabel {
                color: #19D7FF;
                font-size: 20px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
        """)
        system_subtitle = QLabel(
            "Detection System"
        )
        system_subtitle.setStyleSheet("""
            QLabel {
                color: #FFFFFF;
                font-size: 13px;
                background: transparent;
                border: none;
            }
        """)
        sidebar_layout.addWidget(
            system_title
        )
        sidebar_layout.addWidget(
            system_subtitle
        )
        sidebar_layout.addSpacing(25)
        # ==================================================
        # NAVIGATION BUTTONS
        # ==================================================
        self.dashboard_button = self.create_nav_button(
            "Dashboard",
            "fa5s.home"
        )
        self.scan_button = self.create_nav_button(
            "Wi-Fi Scan",
            "fa5s.wifi"
        )
        self.detected_button = self.create_nav_button(
            "Detected APs",
            "fa5s.broadcast-tower"
        )
        self.trusted_button = self.create_nav_button(
            "Trusted Networks",
            "fa5s.shield-alt"
        )
        self.alerts_button = self.create_nav_button(
            "Alerts",
            "fa5s.exclamation-triangle"
        )
        self.settings_button = self.create_nav_button(
            "Settings",
            "fa5s.cog"
        )
        sidebar_layout.addWidget(
            self.dashboard_button
        )
        sidebar_layout.addWidget(
            self.scan_button
        )
        sidebar_layout.addWidget(
            self.detected_button
        )
        sidebar_layout.addWidget(
            self.trusted_button
        )
        sidebar_layout.addWidget(
            self.alerts_button
        )
        sidebar_layout.addWidget(
            self.settings_button
        )
        sidebar_layout.addStretch()
        # --------------------------------------------------
        # LOG OUT BUTTON
        # --------------------------------------------------
        self.logout_button = QPushButton("Log Out")
        self.logout_button.setCursor(Qt.PointingHandCursor)
        self.logout_button.setMinimumHeight(42)
        self.logout_button.setStyleSheet("""
            QPushButton {
                text-align: left;
                padding: 10px 14px;
                color: #FF7B86;
                background: #241827;
                border: 1px solid #633440;
                border-radius: 8px;
                font-size: 13px;
                font-weight: bold;
            }
            QPushButton:hover {
                color: #FFFFFF;
                background-color: #8F2638;
                border: 1px solid #FF7B86;
            }
        """)
        self.logout_button.clicked.connect(self.logout)
        sidebar_layout.addWidget(self.logout_button)
        admin_label = QLabel(
            "Administrator"
        )
        admin_label.setStyleSheet("""
            QLabel {
                color: #6F8BA5;
                font-size: 12px;
                padding: 8px;
                background: transparent;
                border: none;
            }
        """)
        sidebar_layout.addWidget(
            admin_label
        )
        main_layout.addWidget(
            sidebar
        )
        # ==================================================
        # CONTENT AREA
        # ==================================================
        content = QFrame()
        content.setStyleSheet("""
            QFrame {
                background-color: #020B18;
            }
        """)
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        # --------------------------------------------------
        # TOP BAR: search, notifications and administrator profile
        # --------------------------------------------------
        topbar_container = QWidget()
        topbar_container.setStyleSheet("background:transparent;border:none;")
        topbar_container_layout = QVBoxLayout(topbar_container)
        topbar_container_layout.setContentsMargins(0, 0, 0, 0)
        topbar_container_layout.setSpacing(5)

        topbar = QFrame()
        topbar.setObjectName("topbar")
        topbar.setFixedHeight(66)
        topbar.setStyleSheet("""
            QFrame#topbar {
                background-color: #061B35;
                border: none;
                border-bottom: 1px solid #123F68;
                border-radius: 0px;
            }
        """)

        topbar_layout = QHBoxLayout(topbar)
        topbar_layout.setContentsMargins(18, 7, 16, 7)
        topbar_layout.setSpacing(16)

        # Global-looking search field, matching the reference layout.
        self.topbar_search = QLineEdit()
        self.topbar_search.setPlaceholderText(
            "⌕  Search networks, SSID or MAC address..."
        )
        self.topbar_search.setFixedSize(485, 40)
        self.topbar_search.setClearButtonEnabled(True)
        self.topbar_search.setStyleSheet("""
            QLineEdit {
                color: #EAF4FF;
                background-color: #0A294B;
                border: 1px solid #174C7A;
                border-radius: 19px;
                padding: 0 15px;
                font-family: "Segoe UI";
                font-size: 9pt;
                selection-background-color: #087FD0;
            }
            QLineEdit:focus {
                border: 1px solid #19BFEA;
                background-color: #0B2E53;
            }
            QLineEdit::placeholder {
                color: #9AB1C9;
            }
        """)
        self.topbar_search.textChanged.connect(self.handle_topbar_search)
        topbar_layout.addWidget(self.topbar_search)
        topbar_layout.addStretch(1)

        # Notification bell and unread badge.
        notification_wrap = QWidget()
        notification_wrap.setFixedSize(42, 42)
        notification_wrap.setStyleSheet("background:transparent;border:none;")

        self.notification_button = QPushButton(notification_wrap)
        self.notification_button.setIcon(
            qta.icon("fa5s.bell", color="#D7E7F5")
        )
        self.notification_button.setIconSize(QSize(21, 21))
        self.notification_button.setGeometry(1, 2, 38, 38)
        self.notification_button.setCursor(Qt.PointingHandCursor)
        self.notification_button.setToolTip("View security alerts")
        self.notification_button.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 19px;
            }
            QPushButton:hover {
                background-color: #103454;
            }
        """)
        self.notification_button.clicked.connect(self.go_to_alerts)

        self.notification_badge = QLabel("0", notification_wrap)
        self.notification_badge.setAlignment(Qt.AlignCenter)
        self.notification_badge.setFixedSize(16, 16)
        self.notification_badge.move(25, 0)
        self.notification_badge.setStyleSheet("""
            QLabel {
                color: white;
                background-color: #F0445E;
                border: 1px solid #061B35;
                border-radius: 8px;
                font-size: 8pt;
                font-weight: bold;
                padding: 0;
            }
        """)
        topbar_layout.addWidget(notification_wrap)

        # Administrator avatar, username, role and bold dropdown arrow.
        profile_area = QWidget()
        profile_area.setStyleSheet("background:transparent;border:none;")
        profile_layout = QHBoxLayout(profile_area)
        profile_layout.setContentsMargins(0, 0, 0, 0)
        profile_layout.setSpacing(7)

        self.profile_button = QPushButton()
        self.profile_button.setIcon(
            qta.icon("fa5s.user-circle", color="#FFFFFF")
        )
        self.profile_button.setIconSize(QSize(34, 34))
        self.profile_button.setFixedSize(40, 42)
        self.profile_button.setCursor(Qt.PointingHandCursor)
        self.profile_button.setToolTip("Administrator account")
        self.profile_button.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 21px;
            }
            QPushButton:hover {
                background-color: #103454;
            }
        """)
        self.profile_button.clicked.connect(self.show_user_menu)
        profile_layout.addWidget(self.profile_button)

        profile_text = QWidget()
        profile_text_layout = QVBoxLayout(profile_text)
        profile_text_layout.setContentsMargins(0, 0, 0, 0)
        profile_text_layout.setSpacing(0)

        # Display the username of the account that is currently stored in
        # the login database instead of a hard-coded "admin" label.
        try:
            current_username = self.login_controller.get_username() or "admin"
        except (AttributeError, Exception):
            current_username = "admin"
        self.profile_name_label = QLabel(current_username)
        self.profile_name_label.setStyleSheet("""
            QLabel {
                color: #F2F7FF;
                background: transparent;
                border: none;
                font-family: "Segoe UI";
                font-size: 9pt;
                font-weight: 700;
            }
        """)
        self.profile_role_label = QLabel("Administrator")
        self.profile_role_label.setStyleSheet("""
            QLabel {
                color: #9DB4CC;
                background: transparent;
                border: none;
                font-family: "Segoe UI";
                font-size: 8pt;
            }
        """)
        profile_text_layout.addWidget(self.profile_name_label)
        profile_text_layout.addWidget(self.profile_role_label)
        profile_layout.addWidget(profile_text)

        self.profile_arrow_button = QPushButton("⌄")
        self.profile_arrow_button.setCursor(Qt.PointingHandCursor)
        self.profile_arrow_button.setFixedSize(25, 42)
        self.profile_arrow_button.setToolTip("Open account menu")
        self.profile_arrow_button.setStyleSheet("""
            QPushButton {
                color: #EAF3FF;
                background: transparent;
                border: none;
                font-family: "Segoe UI";
                font-size: 17pt;
                font-weight: 900;
                padding: 0;
            }
            QPushButton:hover {
                color: #19D7FF;
                background-color: #103454;
                border-radius: 6px;
            }
        """)
        self.profile_arrow_button.clicked.connect(self.show_user_menu)
        profile_layout.addWidget(self.profile_arrow_button)
        topbar_layout.addWidget(profile_area)

        topbar_container_layout.addWidget(topbar)

        # Date and time sit directly under the bar, aligned to the right.
        self.topbar_datetime = QLabel()
        self.topbar_datetime.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.topbar_datetime.setMinimumHeight(27)
        self.topbar_datetime.setStyleSheet("""
            QLabel {
                color: #9DB4CC;
                background: transparent;
                border: none;
                font-family: "Segoe UI";
                font-size: 8pt;
                padding-right: 10px;
            }
        """)
        topbar_container_layout.addWidget(self.topbar_datetime)

        content_layout.addWidget(topbar_container)

        # The top bar spans edge-to-edge; the remaining page content stays inset.
        content_body = QWidget()
        content_body.setStyleSheet(
            "background-color:#020B18;border:none;"
        )
        body_layout = QVBoxLayout(content_body)
        body_layout.setContentsMargins(30, 18, 30, 25)
        body_layout.setSpacing(0)
        content_layout.addWidget(content_body, 1)
        content_layout = body_layout

        self.topbar_clock_timer = QTimer(self)
        self.topbar_clock_timer.timeout.connect(self.update_topbar_clock)
        self.topbar_clock_timer.start(1000)
        self.update_topbar_clock()
        self.update_notification_badge()

        # --------------------------------------------------
        # HEADER
        # --------------------------------------------------
        self.header_title = QLabel(
            "Security Dashboard"
        )
        self.header_title.setStyleSheet("""
            QLabel {
                color: #FFFFFF;
                font-size: 27px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
        """)
        content_layout.addWidget(
            self.header_title
        )
        self.header_subtitle = QLabel(
            "Wireless network monitoring and rogue AP detection"
        )
        self.header_subtitle.setStyleSheet("""
            QLabel {
                color: #718AA5;
                font-size: 13px;
                background: transparent;
                border: none;
            }
        """)
        content_layout.addWidget(
            self.header_subtitle
        )
        content_layout.addSpacing(20)
        # ==================================================
        # STACKED PAGES
        # ==================================================
        self.pages = QStackedWidget()
        self.dashboard_page = (
            self.create_dashboard_page()
        )
        self.scan_page = (
            self.create_scan_page()
        )
        self.detected_page_widget = (
            self.create_detected_page()
        )
        self.trusted_page = (
            self.create_trusted_page()
        )
        self.alerts_page = (
            self.create_alerts_page()
        )
        self.settings_page = (
            self.create_settings_page()
        )
        self.pages.addWidget(
            self.dashboard_page
        )
        self.pages.addWidget(
            self.scan_page
        )
        self.pages.addWidget(
            self.detected_page_widget
        )
        self.pages.addWidget(
            self.trusted_page
        )
        self.pages.addWidget(
            self.alerts_page
        )
        self.pages.addWidget(
            self.settings_page
        )
        self.set_active_nav_button(self.dashboard_button)
        content_layout.addWidget(
            self.pages
        )
        main_layout.addWidget(
            content
        )
        # ==================================================
        # NAVIGATION CONNECTIONS
        # ==================================================
        self.dashboard_button.clicked.connect(
            lambda: self.show_page(
                0,
                "Security Dashboard"
            )
        )
        self.scan_button.clicked.connect(
            lambda: self.show_page(
                1,
                "Wi-Fi Scanner"
            )
        )
        self.detected_button.clicked.connect(
            lambda: self.show_page(
                2,
                "Detected Access Points"
            )
        )
        self.trusted_button.clicked.connect(
            lambda: self.show_page(
                3,
                "Trusted Networks"
            )
        )
        self.alerts_button.clicked.connect(
            lambda: self.show_page(
                4,
                "Security Alerts"
            )
        )
        self.settings_button.clicked.connect(
            lambda: self.show_page(
                5,
                "Settings"
            )
        )

        self.set_active_nav_button(self.dashboard_button)
    # ======================================================
    # TOP BAR ACTIONS
    # ======================================================
    def update_topbar_clock(self):
        now = QDateTime.currentDateTime()
        self.topbar_datetime.setText(
            now.toString("dddd, MMM d, yyyy") + "\n" +
            now.toString("hh:mm AP")
        )

    def handle_topbar_search(self, text):
        """Forward the top-bar search text to the Wi-Fi Scan page filter."""
        scan_search = getattr(self, "scan_search", None)
        if scan_search is not None:
            scan_search.setText(text)

    def update_notification_badge(self):
        try:
            alerts = self.database.get_alerts()
            new_count = sum(
                1 for alert in alerts
                if str(alert.get("status", "")).lower() == "new"
            )
        except Exception:
            new_count = 0

        if new_count > 0:
            self.notification_badge.setText(
                str(new_count) if new_count < 100 else "99+"
            )
            self.notification_badge.show()
        else:
            self.notification_badge.hide()

    def go_to_alerts(self):
        self.show_page(4, "Security Alerts")
        self.refresh_alerts()
        self.update_notification_badge()

    def show_user_menu(self):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #07182D;
                color: #D7E7F5;
                border: 1px solid #17486B;
                padding: 6px;
            }
            QMenu::item {
                padding: 9px 24px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background-color: #0B3152;
            }
        """)
        account_action = menu.addAction(
            qta.icon("fa5s.user-cog", color="#19D7FF"),
            "Account Settings"
        )
        menu.addSeparator()
        logout_action = menu.addAction(
            qta.icon("fa5s.sign-out-alt", color="#FF7B86"),
            "Log Out"
        )
        selected = menu.exec(
            self.profile_button.mapToGlobal(
                self.profile_button.rect().bottomLeft()
            )
        )
        if selected == account_action:
            self.open_account_settings()
        elif selected == logout_action:
            self.logout()

    # ======================================================
    # LOG OUT
    # ======================================================
    def logout(self):
        reply = QMessageBox.question(
            self,
            "Confirm Logout",
            "Are you sure you want to log out?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return
        # Stop background scanning before leaving the dashboard.
        if hasattr(self, "auto_scan_timer"):
            self.auto_scan_timer.stop()
        try:
            # Import here to avoid a circular import during startup.
            from login.window import LoginWindow
            self.login_window = LoginWindow()
            self.login_window.show()
            self.close()
        except Exception as error:
            QMessageBox.critical(
                self,
                "Logout Error",
                "Could not open the login window.\n\n"
                f"Details: {error}"
            )
    # ======================================================
    # NAVIGATION BUTTON
    # ======================================================
    def create_nav_button(
        self,
        text,
        icon_name
    ):
        button = QPushButton(
            text
        )
        button.setIcon(
            qta.icon(
                icon_name,
                color="#18CFFF"
            )
        )
        button.setCursor(
            Qt.PointingHandCursor
        )
        button.setMinimumHeight(
            45
        )
        button.setStyleSheet("""
            QPushButton {
                text-align: left;
                padding: 10px 14px;
                color: #8EA8C1;
                background: transparent;
                border: none;
                border-radius: 8px;
                font-size: 13px;
            }
            QPushButton:hover {
                color: #FFFFFF;
                background-color: #09213A;
            }

            QPushButton[active="true"] {
                color: #FFFFFF;
                background-color: #0B2742;
                border: 1px solid #123B5B;
                font-weight: bold;
            }

            QPushButton:pressed {
                background-color: #0D3150;
            }
        """)
        return button
    # ======================================================
    # ACTIVE NAVIGATION BUTTON
    # ======================================================

    def set_active_nav_button(self, active_button):
        """Highlight the navigation button for the currently open page."""
        navigation_buttons = (
            self.dashboard_button,
            self.scan_button,
            self.detected_button,
            self.trusted_button,
            self.alerts_button,
            self.settings_button,
        )

        for button in navigation_buttons:
            button.setProperty("active", button is active_button)
            button.style().unpolish(button)
            button.style().polish(button)
            button.update()

    # ======================================================
    # SHOW PAGE
    # ======================================================
    def show_page(
        self,
        index,
        title
    ):
        self.pages.setCurrentIndex(
            index
        )

        navigation_buttons = (
            self.dashboard_button,
            self.scan_button,
            self.detected_button,
            self.trusted_button,
            self.alerts_button,
            self.settings_button,
        )
        if 0 <= index < len(navigation_buttons):
            self.set_active_nav_button(navigation_buttons[index])

        self.header_title.setText(
            title
        )
        # The Wi-Fi Scan page has its own larger heading, so hide the
        # shared content heading there to avoid duplicate titles.
        self.header_title.setVisible(index != 1)
        self.header_subtitle.setVisible(index != 1)
        if index == 0:
            self.refresh_dashboard()
        elif index == 2:
            self.refresh_detected()
        elif index == 3:
            self.refresh_trusted()
        elif index == 4:
            self.refresh_alerts()
    # ======================================================
    # DASHBOARD PAGE
    # ======================================================
    def create_dashboard_page(self):
        page = QWidget()
        page.setStyleSheet("background-color:#020B18;")

        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea{background:#020B18;border:none;}"
            "QScrollBar:vertical{background:#061529;width:10px;margin:2px;}"
            "QScrollBar::handle:vertical{background:#245273;min-height:28px;border-radius:5px;}"
            "QScrollBar::handle:vertical:hover{background:#19D7FF;}"
        )

        content = QWidget()
        content.setStyleSheet("background-color:#020B18;")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(8, 8, 12, 22)
        layout.setSpacing(18)

        # The main application header already identifies this page as "Security Dashboard".
        # Start directly with the KPI cards to avoid a repeated heading.

        # Dashboard summary cards only; scanning controls remain on Wi-Fi Scan.
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(16)

        self.total_card = self.create_stat_card(
            "Total APs", "0", "#19D7FF"
        )
        self.trusted_card = self.create_stat_card(
            "Trusted APs", "0", "#37E6A4"
        )
        self.suspicious_card = self.create_stat_card(
            "Suspicious APs", "0", "#FFB84D"
        )
        self.alert_card = self.create_stat_card(
            "Active Alerts", "0", "#FF5C70"
        )

        for card in (
            self.total_card,
            self.trusted_card,
            self.suspicious_card,
            self.alert_card,
        ):
            cards_layout.addWidget(card)

        layout.addLayout(cards_layout)

        # Main dashboard area: comparison chart + system status.
        upper_row = QHBoxLayout()
        upper_row.setSpacing(16)

        comparison_panel = self.create_dashboard_panel(
            "Network Security Overview",
            "Trusted and suspicious access points from the latest scan"
        )
        comparison_layout = comparison_panel.layout()

        self.trusted_percent_label = QLabel("Trusted  0%")
        self.suspicious_percent_label = QLabel("Suspicious  0%")
        for label, color in (
            (self.trusted_percent_label, "#37E6A4"),
            (self.suspicious_percent_label, "#FF5C70"),
        ):
            label.setStyleSheet(
                f"color:{color};font-size:10pt;font-weight:700;"
                "background:transparent;border:none;"
            )

        self.trusted_progress = QProgressBar()
        self.suspicious_progress = QProgressBar()
        for bar, color in (
            (self.trusted_progress, "#37E6A4"),
            (self.suspicious_progress, "#FF5C70"),
        ):
            bar.setRange(0, 100)
            bar.setValue(0)
            bar.setTextVisible(False)
            bar.setFixedHeight(13)
            bar.setStyleSheet(f"""
                QProgressBar {{
                    background-color:#102A43;
                    border:1px solid #173B59;
                    border-radius:6px;
                }}
                QProgressBar::chunk {{
                    background-color:{color};
                    border-radius:5px;
                }}
            """)

        comparison_layout.addWidget(self.trusted_percent_label)
        comparison_layout.addWidget(self.trusted_progress)
        comparison_layout.addSpacing(12)
        comparison_layout.addWidget(self.suspicious_percent_label)
        comparison_layout.addWidget(self.suspicious_progress)
        comparison_layout.addStretch(1)

        upper_row.addWidget(comparison_panel, 3)

        status_panel = self.create_dashboard_panel(
            "System Status",
            "Current monitoring and data status"
        )
        status_layout = status_panel.layout()

        status_line = QHBoxLayout()
        self.system_status_dot = QLabel("●")
        self.system_status_dot.setStyleSheet(
            "color:#37E6A4;font-size:17pt;background:transparent;border:none;"
        )
        self.system_status_label = QLabel("Ready")
        self.system_status_label.setStyleSheet(
            "color:#37E6A4;font-size:14pt;font-weight:700;"
            "background:transparent;border:none;"
        )
        status_line.addWidget(self.system_status_dot)
        status_line.addWidget(self.system_status_label)
        status_line.addStretch(1)
        status_layout.addLayout(status_line)

        self.system_status_detail = QLabel(
            "System is ready. No scan has been recorded yet."
        )
        self.system_status_detail.setWordWrap(True)
        self.system_status_detail.setStyleSheet(
            "color:#8EA8C1;font-size:9pt;background:transparent;border:none;"
        )
        status_layout.addWidget(self.system_status_detail)

        self.dashboard_status = QLabel("System ready.")
        self.dashboard_status.setWordWrap(True)
        self.dashboard_status.setStyleSheet(
            "color:#8EA8C1;font-size:9pt;background:transparent;border:none;"
        )
        status_layout.addWidget(self.dashboard_status)

        self.last_scan_label = QLabel("Last scan: Not available")
        self.last_scan_label.setStyleSheet(
            "color:#B7CBE0;font-size:9pt;background:transparent;border:none;"
        )
        status_layout.addWidget(self.last_scan_label)
        status_layout.addStretch(1)

        upper_row.addWidget(status_panel, 2)
        layout.addLayout(upper_row)

        # Recent alerts and recent detection activity; no repeated scan table.
        lower_row = QHBoxLayout()
        lower_row.setSpacing(16)

        alerts_panel = self.create_dashboard_panel(
            "Recent Security Alerts",
            "Latest alerts generated by the detection engine"
        )
        self.dashboard_alerts_layout = alerts_panel.layout()
        self.dashboard_alerts_empty = QLabel("No security alerts to display.")
        self.dashboard_alerts_empty.setStyleSheet(
            "color:#8EA8C1;font-size:9pt;background:transparent;border:none;"
            "padding:10px 2px;"
        )
        self.dashboard_alerts_layout.addWidget(self.dashboard_alerts_empty)
        self.dashboard_alert_rows = []

        lower_row.addWidget(alerts_panel, 1)

        activity_panel = self.create_dashboard_panel(
            "Recent Detection Activity",
            "Latest access points recorded by the system"
        )
        self.dashboard_activity_layout = activity_panel.layout()
        self.dashboard_activity_empty = QLabel(
            "No detection activity available yet."
        )
        self.dashboard_activity_empty.setStyleSheet(
            "color:#8EA8C1;font-size:9pt;background:transparent;border:none;"
            "padding:10px 2px;"
        )
        self.dashboard_activity_layout.addWidget(
            self.dashboard_activity_empty
        )
        self.dashboard_activity_rows = []

        lower_row.addWidget(activity_panel, 1)
        layout.addLayout(lower_row)

        scroll.setWidget(content)
        page_layout.addWidget(scroll)
        return page

    def create_dashboard_panel(self, title, subtitle):
        panel = QFrame()
        panel.setStyleSheet("""
            QFrame {
                background-color:#071B32;
                border:1px solid #1A496B;
                border-radius:13px;
            }
        """)
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(19, 17, 19, 17)
        panel_layout.setSpacing(11)
        panel.setMinimumHeight(205)

        heading = QLabel(title)
        heading.setStyleSheet("""
            QLabel {
                color:#F2F7FF;
                font-size:13pt;
                font-weight:800;
                background:transparent;
                border:none;
            }
        """)
        description = QLabel(subtitle)
        description.setWordWrap(True)
        description.setStyleSheet("""
            QLabel {
                color:#819BB5;
                font-size:9pt;
                background:transparent;
                border:none;
            }
        """)
        panel_layout.addWidget(heading)
        panel_layout.addWidget(description)

        separator = QFrame()
        separator.setFixedHeight(1)
        separator.setStyleSheet(
            "background-color:#173651;border:none;"
        )
        panel_layout.addWidget(separator)
        return panel

    def create_dashboard_item(self, title, detail, status, accent):
        row = QFrame()
        row.setStyleSheet("""
            QFrame {
                background-color:#0A2340;
                border:1px solid #1A4567;
                border-radius:8px;
            }
        """)
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(10, 7, 10, 7)
        row_layout.setSpacing(8)

        dot = QLabel("●")
        dot.setStyleSheet(
            f"color:{accent};font-size:12pt;background:transparent;border:none;"
        )
        row_layout.addWidget(dot)

        text_area = QWidget()
        text_area.setStyleSheet("background:transparent;border:none;")
        text_layout = QVBoxLayout(text_area)
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(2)

        title_label = QLabel(str(title))
        title_label.setStyleSheet(
            "color:#EAF3FF;font-size:9pt;font-weight:700;"
            "background:transparent;border:none;"
        )
        detail_label = QLabel(str(detail))
        detail_label.setStyleSheet(
            "color:#819BB5;font-size:8pt;background:transparent;border:none;"
        )
        detail_label.setWordWrap(True)
        text_layout.addWidget(title_label)
        text_layout.addWidget(detail_label)
        row_layout.addWidget(text_area, 1)

        status_label = QLabel(str(status))
        status_label.setStyleSheet(
            f"color:{accent};font-size:8pt;font-weight:700;"
            "background:transparent;border:none;"
        )
        row_layout.addWidget(status_label)
        return row

    # ======================================================
    # CREATE STAT CARD
    # ======================================================
    def create_stat_card(
        self,
        title,
        value,
        accent
    ):
        card = QFrame()
        card.setMinimumHeight(148)
        card.setStyleSheet(f"""
            QFrame {{
                background-color:#081D35;
                border:1px solid #1A4A6D;
                border-top:3px solid {accent};
                border-radius:12px;
            }}
        """)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 15, 18, 14)
        layout.setSpacing(8)

        title_label = QLabel(title)
        title_label.setStyleSheet("""
            QLabel {
                color:#B5C9DE;
                font-family:"Segoe UI";
                font-size:11pt;
                font-weight:700;
                background:transparent;
                border:none;
            }
        """)

        value_label = QLabel(str(value))
        value_label.setObjectName("value")
        value_label.setStyleSheet(f"""
            QLabel {{
                color:{accent};
                font-family:"Segoe UI";
                font-size:34pt;
                font-weight:800;
                background:transparent;
                border:none;
            }}
        """)

        hint_label = QLabel({
            "Total APs": "Access points detected",
            "Trusted APs": "Authorized networks",
            "Suspicious APs": "Unknown or untrusted networks",
            "Active Alerts": "Unresolved security alerts",
        }.get(title, "System summary"))
        hint_label.setStyleSheet("""
            QLabel {
                color:#7895B2;
                font-family:"Segoe UI";
                font-size:9pt;
                background:transparent;
                border:none;
            }
        """)

        layout.addWidget(title_label)
        layout.addWidget(value_label)
        layout.addWidget(hint_label)
        layout.addStretch(1)
        return card

    # ======================================================
    # SCAN PAGE
    # ======================================================
    def create_scan_page(self):
        # Make the whole Wi-Fi Scan page vertically scrollable. This keeps
        # the footer below the table instead of clipping it on shorter screens.
        page = QWidget()
        page.setStyleSheet("background-color:#020B18;")
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        page_scroll = QScrollArea()
        page_scroll.setWidgetResizable(True)
        page_scroll.setFrameShape(QFrame.NoFrame)
        page_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        page_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        page_scroll.setStyleSheet(
            "QScrollArea{background:#020B18;border:none;}"
            "QScrollArea QWidget{background:#020B18;}"
            "QScrollBar:vertical{background:#061529;width:11px;margin:2px;}"
            "QScrollBar::handle:vertical{background:#245273;min-height:30px;border-radius:5px;}"
            "QScrollBar::handle:vertical:hover{background:#19D7FF;}"
        )
        page_scroll.viewport().setStyleSheet("background-color:#020B18;")

        content = QWidget()
        content.setStyleSheet("background-color:#020B18;")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 8, 8)
        layout.setSpacing(12)

        # Page heading and scan actions
        heading = QHBoxLayout()
        heading_icon = QLabel()
        heading_icon.setPixmap(qta.icon("fa5s.wifi", color="#19D7FF").pixmap(38, 38))
        heading.addWidget(heading_icon)
        heading_text = QVBoxLayout()
        title = QLabel("Wi-Fi Network Scan")
        title.setStyleSheet("color:#FFFFFF;font-size:23px;font-weight:bold;background:transparent;border:none;")
        subtitle = QLabel("Scan and view all wireless networks in range")
        subtitle.setStyleSheet("color:#8EA8C1;font-size:12px;background:transparent;border:none;")
        heading_text.addWidget(title)
        heading_text.addWidget(subtitle)
        heading.addLayout(heading_text)
        heading.addStretch()

        self.scan_page_button = QPushButton("  Start Scan")
        self.scan_page_button.setIcon(qta.icon("fa5s.sync-alt", color="#FFFFFF"))
        self.scan_page_button.setCursor(Qt.PointingHandCursor)
        self.scan_page_button.setMinimumHeight(40)
        self.scan_page_button.setStyleSheet("QPushButton{background:#087ED8;color:white;border:1px solid #19D7FF;border-radius:8px;padding:8px 16px;font-weight:bold;} QPushButton:hover{background:#0A9AE8;}")
        self.scan_page_button.clicked.connect(self.run_scan)
        self.scan_settings_button = QPushButton("  Scan Settings")
        self.scan_settings_button.setIcon(qta.icon("fa5s.cog", color="#D7E7F5"))
        self.scan_settings_button.setCursor(Qt.PointingHandCursor)
        self.scan_settings_button.setMinimumHeight(40)
        self.scan_settings_button.setStyleSheet("QPushButton{background:#071B34;color:#D7E7F5;border:1px solid #245273;border-radius:8px;padding:8px 12px;} QPushButton:hover{background:#0C2B4A;}")
        self.scan_settings_button.clicked.connect(lambda: self.show_page(5, "Settings"))
        heading.addWidget(self.scan_page_button)
        heading.addWidget(self.scan_settings_button)
        layout.addLayout(heading)

        # Summary cards
        cards = QHBoxLayout()
        cards.setSpacing(9)
        self.scan_total_card = self.create_scan_summary_card("Total Networks", "0", "Networks detected in range", "#19D7FF", "fa5s.wifi")
        self.scan_trusted_card = self.create_scan_summary_card("Trusted Networks", "0", "Known and authorized", "#37E6A4", "fa5s.shield-alt")
        self.scan_suspicious_card = self.create_scan_summary_card("Suspicious Networks", "0", "Potential rogue access points", "#FF5C70", "fa5s.exclamation-triangle")
        for card in (self.scan_total_card, self.scan_trusted_card, self.scan_suspicious_card):
            cards.addWidget(card)
        layout.addLayout(cards)

        # Results panel
        panel = QFrame()
        panel.setObjectName("scanResultsPanel")
        panel.setStyleSheet("QFrame#scanResultsPanel{background:#04152B;border:1px solid #0B4775;border-radius:12px;}")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(12, 12, 12, 10)
        panel_layout.setSpacing(9)
        toolbar = QHBoxLayout()
        section = QLabel("  Detected Wi-Fi Networks")
        section.setPixmap(qta.icon("fa5s.wifi", color="#19D7FF").pixmap(24, 24))
        section.setStyleSheet("color:#FFFFFF;font-size:16px;font-weight:bold;background:transparent;border:none;")
        toolbar.addWidget(section)
        toolbar.addStretch()
        self.scan_filter_combo = QComboBox()
        self.scan_filter_combo.addItems(["All Networks", "Trusted", "Suspicious"])
        self.scan_signal_combo = QComboBox()
        self.scan_signal_combo.addItems(["Any Signal", "Strong Signal", "Medium Signal", "Weak Signal"])
        for combo in (self.scan_filter_combo, self.scan_signal_combo):
            combo.setMinimumHeight(34)
            combo.setStyleSheet("QComboBox{background:#071B34;color:#D7E7F5;border:1px solid #17466D;border-radius:7px;padding:5px 8px;} QComboBox QAbstractItemView{background:#071B34;color:#D7E7F5;selection-background-color:#0C4267;}")
            combo.currentTextChanged.connect(self.apply_scan_filters)
            toolbar.addWidget(combo)
        self.scan_search = QLineEdit()
        self.scan_search.setPlaceholderText("Search SSID or MAC address...")
        self.scan_search.setMinimumWidth(190)
        self.scan_search.setMinimumHeight(34)
        self.scan_search.setStyleSheet("QLineEdit{background:#071B34;color:white;border:1px solid #17466D;border-radius:17px;padding:6px 12px;} QLineEdit:focus{border:1px solid #19D7FF;}")
        self.scan_search.textChanged.connect(self.apply_scan_filters)
        toolbar.addWidget(self.scan_search)
        panel_layout.addLayout(toolbar)

        self.scan_table = self.create_table(["#", "SSID", "MAC / BSSID", "Signal", "Channel", "Security", "Status", "Last Seen", "Action"])
        self.scan_table.setMinimumHeight(360)
        self.scan_table.setMaximumHeight(390)
        self.scan_table.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        # Keep descriptive columns wide enough to read while allowing
        # the Action column to use remaining space without stretching View.
        header = self.scan_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        # Keep the small identifier and action columns compact.
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        self.scan_table.setColumnWidth(0, 42)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        self.scan_table.setColumnWidth(3, 88)
        header.setSectionResizeMode(4, QHeaderView.Fixed)
        self.scan_table.setColumnWidth(4, 72)
        header.setSectionResizeMode(5, QHeaderView.Fixed)
        self.scan_table.setColumnWidth(5, 100)
        header.setSectionResizeMode(6, QHeaderView.Fixed)
        self.scan_table.setColumnWidth(6, 100)
        header.setSectionResizeMode(7, QHeaderView.Fixed)
        self.scan_table.setColumnWidth(7, 112)
        header.setSectionResizeMode(8, QHeaderView.Fixed)
        self.scan_table.setColumnWidth(8, 100)
        self.scan_table.verticalHeader().setDefaultSectionSize(34)
        self.scan_table.verticalHeader().setMinimumSectionSize(34)
        self.scan_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scan_table.setStyleSheet(self.scan_table.styleSheet() + " QTableWidget{background:#031329;border:1px solid #102F50;} QTableWidget::item{padding:6px;border-bottom:1px solid #102B45;} QHeaderView::section{background:#0A2545;color:#D7E7F5;}")
        panel_layout.addWidget(self.scan_table)

        footer = QHBoxLayout()
        footer.setContentsMargins(2, 4, 2, 0)
        footer.setSpacing(8)
        self.scan_results_label = QLabel("Showing 0 networks")
        self.scan_results_label.setStyleSheet("color:#8EA8C1;background:transparent;border:none;")
        self.scan_results_label.setMinimumHeight(34)
        self.scan_results_label.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        footer.addWidget(self.scan_results_label)
        footer.addStretch(1)
        self.scan_prev_button = QPushButton("‹")
        self.scan_page_number_label = QLabel("1")
        self.scan_next_button = QPushButton("›")
        for button in (self.scan_prev_button, self.scan_next_button):
            button.setFixedSize(34, 34)
            button.setStyleSheet("QPushButton{background:#071B34;color:#D7E7F5;border:1px solid #17466D;border-radius:7px;font-size:18px;} QPushButton:hover{background:#0C4267;}")
        self.scan_page_number_label.setFixedSize(34, 34)
        self.scan_page_number_label.setAlignment(Qt.AlignCenter)
        self.scan_page_number_label.setStyleSheet("background:#087ED8;color:white;border-radius:7px;font-weight:bold;")
        self.scan_prev_button.clicked.connect(lambda: self.change_scan_page(-1))
        self.scan_next_button.clicked.connect(lambda: self.change_scan_page(1))
        footer.addWidget(self.scan_prev_button)
        footer.addWidget(self.scan_page_number_label)
        footer.addWidget(self.scan_next_button)
        panel_layout.addLayout(footer)
        layout.addWidget(panel, 0)

        self.scan_info = QLabel("Press Start Scan to discover nearby Wi-Fi networks.")
        self.scan_info.setStyleSheet("color:#8EA8C1;font-size:12px;background:transparent;border:none;")
        self.scan_info.setMinimumHeight(22)
        layout.addWidget(self.scan_info)

        self.scan_networks = []
        self.scan_filtered_networks = []
        self.scan_current_page = 0
        self.scan_page_size = 10
        self.scan_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.scan_table.customContextMenuRequested.connect(self.show_scan_context_menu)
        self.apply_scan_filters()
        page_scroll.setWidget(content)
        page_layout.addWidget(page_scroll)
        return page

    def create_scan_summary_card(self, title, value, description, accent, icon_name):
        card = QFrame()
        card.setMinimumHeight(100)
        card.setStyleSheet("QFrame{background:#071B34;border:1px solid #17466D;border-radius:10px;}")
        row = QHBoxLayout(card)
        row.setContentsMargins(10, 8, 10, 8)
        icon_label = QLabel()
        icon_label.setFixedSize(48, 48)
        icon_label.setAlignment(Qt.AlignCenter)
        icon_label.setPixmap(qta.icon(icon_name, color=accent).pixmap(27, 27))
        icon_label.setStyleSheet(f"background:#0B2A49;border:1px solid {accent};border-radius:24px;")
        row.addWidget(icon_label)
        text_layout = QVBoxLayout()
        title_label = QLabel(title)
        title_label.setStyleSheet("color:#D7E7F5;font-size:13px;font-weight:bold;background:transparent;border:none;")
        value_label = QLabel(value)
        value_label.setObjectName("scanCardValue")
        value_label.setStyleSheet(f"color:{accent};font-size:21px;font-weight:bold;background:transparent;border:none;")
        desc_label = QLabel(description)
        desc_label.setWordWrap(True)
        desc_label.setStyleSheet("color:#718AA5;font-size:9px;background:transparent;border:none;")
        text_layout.addWidget(title_label)
        text_layout.addWidget(value_label)
        text_layout.addWidget(desc_label)
        row.addLayout(text_layout)
        return card

    def update_scan_summary_cards(self, networks):
        total = len(networks)
        trusted = sum(1 for item in networks if item.get("status") == "Trusted")
        suspicious = sum(1 for item in networks if item.get("status") == "Suspicious")
        self.scan_total_card.findChild(QLabel, "scanCardValue").setText(str(total))
        self.scan_trusted_card.findChild(QLabel, "scanCardValue").setText(str(trusted))
        self.scan_suspicious_card.findChild(QLabel, "scanCardValue").setText(str(suspicious))

    def apply_scan_filters(self):
        if not hasattr(self, "scan_networks"):
            return
        status_filter = self.scan_filter_combo.currentText()
        signal_filter = self.scan_signal_combo.currentText()
        search = self.scan_search.text().strip().lower()
        filtered = []
        for network in self.scan_networks:
            status = str(network.get("status", "Unknown"))
            try:
                signal = float(network.get("signal", 0))
            except (TypeError, ValueError):
                signal = 0
            if status_filter in ("Trusted", "Suspicious") and status != status_filter:
                continue
            if signal_filter == "Strong Signal" and signal < 70:
                continue
            if signal_filter == "Medium Signal" and not 40 <= signal < 70:
                continue
            if signal_filter == "Weak Signal" and signal >= 40:
                continue
            searchable = f"{network.get('ssid', '')} {network.get('bssid', '')}".lower()
            if search and search not in searchable:
                continue
            filtered.append(network)
        self.scan_filtered_networks = filtered
        self.scan_current_page = 0
        self.render_scan_table()

    def change_scan_page(self, direction):
        max_page = max(0, (len(self.scan_filtered_networks) - 1) // self.scan_page_size)
        self.scan_current_page = max(0, min(max_page, self.scan_current_page + direction))
        self.render_scan_table()

    def render_scan_table(self):
        if not hasattr(self, "scan_table"):
            return
        from datetime import datetime
        total = len(self.scan_filtered_networks)
        start = self.scan_current_page * self.scan_page_size
        current = self.scan_filtered_networks[start:start + self.scan_page_size]
        self.scan_table.setRowCount(len(current))
        for row, network in enumerate(current):
            ssid = str(network.get("ssid", "") or "<Hidden network>")
            bssid = str(network.get("bssid", ""))
            signal = network.get("signal", "—")
            channel = network.get("channel", "—")
            status = str(network.get("status", "Unknown"))
            # The current scanner does not expose security type or per-AP timestamps.
            security = network.get("security", "Not reported")
            last_seen = network.get("last_seen", getattr(self, "last_scan_time", "—"))
            values = [start + row + 1, ssid, bssid, "", channel, "", status, last_seen, ""]
            for column, value in enumerate(values):
                if column in (3, 5):
                    continue
                item = QTableWidgetItem(str(value))
                if column == 6:
                    item.setForeground(QColor("#37E6A4" if status == "Trusted" else "#FF5C70" if status == "Suspicious" else "#D7E7F5"))
                self.scan_table.setItem(row, column, item)

            # Security mode with a lock icon. The text comes from the scanner's
            # parsed 802.11 information elements, not a hard-coded guess.
            security_cell = QWidget()
            security_layout = QHBoxLayout(security_cell)
            security_layout.setContentsMargins(7, 0, 3, 0)
            security_layout.setSpacing(7)
            security_layout.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)

            security_text = str(security or "Unknown")
            if security_text.lower() == "open":
                security_icon = qta.icon("fa5s.lock-open", color="#D7E7F5")
            elif security_text.lower() in ("unknown", "not reported"):
                security_icon = qta.icon("fa5s.question-circle", color="#8EA8C1")
            else:
                security_icon = qta.icon("fa5s.lock", color="#D7E7F5")

            security_icon_label = QLabel()
            security_icon_label.setPixmap(security_icon.pixmap(15, 15))
            security_icon_label.setStyleSheet("background:transparent;border:none;")
            security_layout.addWidget(security_icon_label)

            security_label = QLabel(security_text)
            security_label.setStyleSheet(
                "color:#D7E7F5;background:transparent;border:none;font-size:11px;"
            )
            security_layout.addWidget(security_label)
            security_layout.addStretch(1)
            security_cell.setStyleSheet("background:transparent;")
            self.scan_table.setCellWidget(row, 5, security_cell)

            # Signal strength: four visual bars followed by the percentage.
            try:
                signal_value = max(0, min(100, int(float(signal))))
                if signal_value >= 70:
                    signal_color = "#25D6A0"   # strong
                elif signal_value >= 40:
                    signal_color = "#FFD43B"   # medium
                else:
                    signal_color = "#FF6B5F"   # weak
            except (TypeError, ValueError):
                signal_value = None
                signal_color = "#718AA5"

            signal_cell = QWidget()
            signal_cell.setStyleSheet("background-color: transparent;")
            signal_layout = QHBoxLayout(signal_cell)
            signal_layout.setContentsMargins(7, 0, 4, 0)
            signal_layout.setSpacing(2)
            signal_layout.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)

            bar_heights = [7, 11, 15, 19]
            active_bars = 0 if signal_value is None else max(1, min(4, (signal_value + 24) // 25))
            for bar_index, bar_height in enumerate(bar_heights):
                bar = QFrame()
                bar.setFixedSize(5, bar_height)
                bar_color = signal_color if bar_index < active_bars else "#263D56"
                bar.setStyleSheet(
                    f"QFrame{{background-color:{bar_color};border:none;border-radius:1px;}}"
                )
                signal_layout.addWidget(bar, 0, Qt.AlignBottom)

            signal_text = QLabel("—" if signal_value is None else f"{signal_value}%")
            signal_text.setMinimumWidth(39)
            signal_text.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
            signal_text.setStyleSheet(
                f"color:{signal_color};font-size:11px;background:transparent;border:none;padding-left:5px;"
            )
            signal_layout.addWidget(signal_text)
            signal_layout.addStretch(1)
            self.scan_table.setCellWidget(row, 3, signal_cell)

            view_button = QPushButton("View")
            view_button.setFixedSize(76, 28)
            view_button.setCursor(Qt.PointingHandCursor)
            view_button.setStyleSheet(
                "QPushButton{color:#19D7FF;background:#071B34;"
                "border:1px solid #087ED8;border-radius:6px;padding:2px 6px;}"
                "QPushButton:hover{background:#0C4267;}"
            )
            view_button.clicked.connect(
                lambda checked=False, data=network: self.show_scan_network_details(data)
            )
            self.scan_table.setCellWidget(row, 8, view_button)
            self.scan_table.setRowHeight(row, 34)
        self.scan_results_label.setText(f"Showing {start + 1 if total else 0}–{min(start + self.scan_page_size, total)} of {total} networks")
        self.scan_page_number_label.setText(str(self.scan_current_page + 1))
        self.scan_prev_button.setEnabled(self.scan_current_page > 0)
        self.scan_next_button.setEnabled((self.scan_current_page + 1) * self.scan_page_size < total)

    def show_scan_network_details(self, network):
        dialog = QDialog(self)
        dialog.setWindowTitle("Access Point Details")
        dialog.setMinimumWidth(390)
        dialog.setStyleSheet("QDialog{background:#061529;color:#D7E7F5;} QLabel{color:#D7E7F5;background:transparent;} QPushButton{background:#087ED8;color:white;border:1px solid #19D7FF;border-radius:6px;padding:7px 14px;}")
        dialog_layout = QVBoxLayout(dialog)
        details = [
            ("SSID", network.get("ssid", "Hidden network")),
            ("BSSID", network.get("bssid", "—")),
            ("Signal Strength", f"{network.get('signal', '—')}%"),
            ("Channel", network.get("channel", "—")),
            ("Security", network.get("security", "Not reported by scanner")),
            ("Status", network.get("status", "Unknown")),
            ("Last Seen", network.get("last_seen", getattr(self, "last_scan_time", "—"))),
        ]
        for label, value in details:
            line = QHBoxLayout()
            name = QLabel(f"{label}:")
            name.setStyleSheet("color:#19D7FF;font-weight:bold;")
            value_label = QLabel(str(value))
            value_label.setWordWrap(True)
            line.addWidget(name)
            line.addWidget(value_label, 1)
            dialog_layout.addLayout(line)
        close_button = QPushButton("Close")
        close_button.clicked.connect(dialog.accept)
        dialog_layout.addWidget(close_button)
        dialog.exec()

    # ======================================================
    # DETECTED AP PAGE
    # ======================================================
    def create_detected_page(self):
        # Keep the whole Detected AP page vertically scrollable. This lets
        # the user reach the table and pagination even on smaller screens.
        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        page_scroll = QScrollArea()
        page_scroll.setWidgetResizable(True)
        page_scroll.setFrameShape(QFrame.NoFrame)
        page_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        page_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        page_scroll.setStyleSheet(
            "QScrollArea{background:transparent;border:none;}"
            "QScrollBar:vertical{background:#061529;width:10px;margin:2px;}"
            "QScrollBar::handle:vertical{background:#245477;min-height:35px;border-radius:4px;}"
            "QScrollBar::handle:vertical:hover{background:#19A9D6;}"
            "QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}"
        )

        page_content = QWidget()
        page_content.setStyleSheet("background:transparent;")
        layout = QVBoxLayout(page_content)
        layout.setContentsMargins(10, 8, 10, 16)
        layout.setSpacing(12)

        # Summary cards
        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)
        self.detected_stat_labels = {}
        card_specs = [
            ("total", "Total Detected", "#19D7FF", "#082A45"),
            ("trusted", "Trusted Networks", "#37E6A4", "#082F31"),
            ("suspicious", "Suspicious Networks", "#FFB84D", "#332817"),
        ]
        for key, title, accent, icon_bg in card_specs:
            card = QFrame()
            card.setMinimumHeight(76)
            card.setStyleSheet(
                f"QFrame{{background:#071B31;border:1px solid {accent};border-radius:11px;}}"
            )
            card_layout = QHBoxLayout(card)
            card_layout.setContentsMargins(14, 9, 14, 9)
            # Use meaningful icons instead of the unexplained coloured dot.
            icon_names = {
                "total": "fa5s.wifi",
                "trusted": "fa5s.shield-alt",
                "suspicious": "fa5s.exclamation-triangle",
            }
            icon = QLabel()
            icon.setAlignment(Qt.AlignCenter)
            icon.setFixedSize(48, 48)
            icon.setPixmap(
                qta.icon(icon_names[key], color=accent).pixmap(QSize(25, 25))
            )
            icon.setStyleSheet(
                f"background:{icon_bg};border:none;border-radius:24px;"
            )
            text_layout = QVBoxLayout()
            text_layout.setSpacing(1)
            title_label = QLabel(title)
            title_label.setStyleSheet("color:#C5D7E8;border:none;font-size:11px;font-weight:bold;background:transparent;")
            value_label = QLabel("0")
            value_label.setStyleSheet(f"color:{accent};border:none;font-size:22px;font-weight:bold;background:transparent;")
            text_layout.addWidget(title_label)
            text_layout.addWidget(value_label)
            card_layout.addWidget(icon)
            card_layout.addLayout(text_layout, 1)
            cards_row.addWidget(card, 1)
            self.detected_stat_labels[key] = value_label
        layout.addLayout(cards_row)

        # Search, filters and actions
        toolbar = QHBoxLayout()
        toolbar.setSpacing(9)
        self.detected_search = QLineEdit()
        self.detected_search.setPlaceholderText("⌕  Search by SSID or MAC address...")
        self.detected_search.setMinimumHeight(38)
        self.detected_search.setStyleSheet(
            "QLineEdit{background:#071B34;color:#FFFFFF;border:1px solid #17466D;border-radius:18px;padding:7px 13px;}"
            "QLineEdit:focus{border:1px solid #19D7FF;}"
        )
        self.detected_search_timer = QTimer(self)
        self.detected_search_timer.setSingleShot(True)
        self.detected_search_timer.setInterval(300)
        self.detected_search_timer.timeout.connect(lambda: self.refresh_detected(reload_data=False))
        self.detected_search.textChanged.connect(lambda _text: self.detected_search_timer.start())
        toolbar.addWidget(self.detected_search, 3)

        self.detected_network_filter = QComboBox()
        self.detected_network_filter.addItems(["All Networks", "Trusted Networks", "Suspicious Networks"])
        self.detected_network_filter.setMinimumHeight(38)
        self.detected_network_filter.setStyleSheet(
            "QComboBox{background:#071B34;color:#D7E7F5;border:1px solid #17466D;border-radius:17px;padding:6px 11px;}"
            "QComboBox QAbstractItemView{background:#071B34;color:#D7E7F5;selection-background-color:#0C4267;}"
        )
        self.detected_network_filter.currentTextChanged.connect(self.on_detected_filter_changed)
        toolbar.addWidget(self.detected_network_filter, 1)

        self.detected_filter = QComboBox()
        self.detected_filter.addItems(["All Status", "Suspicious", "Trusted"])
        self.detected_filter.setMinimumHeight(38)
        self.detected_filter.setStyleSheet(
            "QComboBox{background:#071B34;color:#D7E7F5;border:1px solid #17466D;border-radius:17px;padding:6px 11px;}"
            "QComboBox QAbstractItemView{background:#071B34;color:#D7E7F5;selection-background-color:#0C4267;}"
        )
        self.detected_filter.currentTextChanged.connect(self.on_detected_filter_changed)
        toolbar.addWidget(self.detected_filter, 1)

        self.detected_add_button = QPushButton("＋  Add to Trusted")
        self.detected_add_button.setMinimumHeight(38)
        self.detected_add_button.setStyleSheet(
            "QPushButton{background:#0799E5;color:white;border:1px solid #19D7FF;border-radius:7px;padding:7px 12px;font-weight:bold;}"
            "QPushButton:hover{background:#087ED8;}"
        )
        self.detected_add_button.clicked.connect(self.add_trusted_from_detected_page)
        toolbar.addWidget(self.detected_add_button)

        self.detected_export_button = QPushButton("⇩  Export CSV")
        self.detected_export_button.setMinimumHeight(38)
        self.detected_export_button.setStyleSheet(
            "QPushButton{background:#0A2038;color:#E5F0FA;border:1px solid #66829B;border-radius:7px;padding:7px 12px;font-weight:bold;}"
            "QPushButton:hover{background:#123653;}"
        )
        self.detected_export_button.clicked.connect(self.export_detected_csv)
        toolbar.addWidget(self.detected_export_button)
        layout.addLayout(toolbar)

        self.detected_table = self.create_table(
            ["SSID", "BSSID", "Signal", "Channel", "Status", "Detected At", "Actions"]
        )
        self.detected_table.setMinimumHeight(350)
        self.detected_table.setAlternatingRowColors(True)
        self.detected_table.setWordWrap(False)
        self.detected_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        detected_header = self.detected_table.horizontalHeader()
        detected_header.setSectionResizeMode(QHeaderView.Interactive)
        detected_header.setSectionResizeMode(0, QHeaderView.Stretch)
        detected_header.setSectionResizeMode(1, QHeaderView.Stretch)
        detected_header.setSectionResizeMode(2, QHeaderView.Fixed)
        detected_header.setSectionResizeMode(3, QHeaderView.Fixed)
        detected_header.setSectionResizeMode(4, QHeaderView.Fixed)
        detected_header.setSectionResizeMode(5, QHeaderView.Stretch)
        detected_header.setSectionResizeMode(6, QHeaderView.Fixed)
        self.detected_table.setColumnWidth(2, 78)
        self.detected_table.setColumnWidth(3, 76)
        self.detected_table.setColumnWidth(4, 105)
        self.detected_table.setColumnWidth(6, 285)
        self.detected_table.verticalHeader().setDefaultSectionSize(44)
        self.detected_table.setStyleSheet(
            self.detected_table.styleSheet() +
            " QTableWidget{background:#031329;border:1px solid #102F50;}"
            " QTableWidget::item{padding:5px;border-bottom:1px solid #102B45;}"
            " QHeaderView::section{background:#0A2545;color:#19D7FF;padding:8px;font-weight:bold;}"
        )
        # Let the page scroll, rather than trapping the user inside a short
        # table viewport with a second scrollbar.
        self.detected_table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.detected_table.setMinimumHeight(350)
        layout.addWidget(self.detected_table)

        # Pagination is placed in its own footer BELOW the table. Keeping it
        # separate prevents the controls from covering the last table rows.
        pagination_frame = QFrame()
        pagination_frame.setObjectName("detectedPaginationFooter")
        pagination_frame.setMinimumHeight(50)
        pagination_frame.setStyleSheet(
            "QFrame#detectedPaginationFooter{background:#071B31;border:1px solid #17466D;border-radius:8px;}"
        )
        pagination = QHBoxLayout(pagination_frame)
        pagination.setContentsMargins(12, 6, 12, 6)
        pagination.setSpacing(8)
        self.detected_page_label = QLabel("Showing 0 records")
        self.detected_page_label.setMinimumHeight(28)
        self.detected_page_label.setStyleSheet("color:#AFC4D8;background:transparent;border:none;")
        pagination.addWidget(self.detected_page_label)
        pagination.addStretch(1)
        self.detected_prev_button = QPushButton("‹  Previous")
        self.detected_next_button = QPushButton("Next  ›")
        for button in (self.detected_prev_button, self.detected_next_button):
            button.setFixedHeight(34)
            button.setMinimumWidth(104)
            button.setStyleSheet(
                "QPushButton{background:#0A2948;color:#D7E7F5;border:1px solid #17618F;border-radius:7px;padding:5px 12px;font-weight:600;}"
                "QPushButton:hover{background:#10416B;border-color:#19D7FF;}"
                "QPushButton:disabled{background:#09182A;color:#60758A;border-color:#263C50;}"
            )
        self.detected_prev_button.clicked.connect(self.previous_detected_page)
        self.detected_next_button.clicked.connect(self.next_detected_page)
        pagination.addWidget(self.detected_prev_button)
        pagination.addWidget(self.detected_next_button)
        layout.addWidget(pagination_frame)

        page_scroll.setWidget(page_content)
        page_layout.addWidget(page_scroll)
        return page

    def add_trusted_from_detected_page(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Add Trusted Access Point")
        dialog.setMinimumWidth(390)
        dialog.setStyleSheet("QDialog{background:#061529;color:#D7E7F5;} QLabel{color:#D7E7F5;} QLineEdit{background:#0A2038;color:white;border:1px solid #245477;border-radius:6px;padding:8px;}")
        form = QFormLayout(dialog)
        ssid_input = QLineEdit()
        ssid_input.setPlaceholderText("Network name (SSID)")
        bssid_input = QLineEdit()
        bssid_input.setPlaceholderText("AA:BB:CC:DD:EE:FF")
        description_input = QLineEdit()
        description_input.setPlaceholderText("Optional description")
        form.addRow("SSID:", ssid_input)
        form.addRow("BSSID / MAC:", bssid_input)
        form.addRow("Description:", description_input)
        buttons = QHBoxLayout()
        save_button = QPushButton("Add Network")
        cancel_button = QPushButton("Cancel")
        save_button.clicked.connect(dialog.accept)
        cancel_button.clicked.connect(dialog.reject)
        buttons.addWidget(save_button)
        buttons.addWidget(cancel_button)
        form.addRow(buttons)
        if dialog.exec() != QDialog.Accepted:
            return
        ssid = ssid_input.text().strip()
        bssid = bssid_input.text().strip().upper()
        if not ssid or not bssid:
            QMessageBox.warning(self, "Missing Information", "Enter both SSID and BSSID.")
            return
        if not self.database.add_trusted_network(ssid, bssid, description_input.text().strip() or "Added from Detected APs"):
            QMessageBox.warning(self, "Cannot Add Network", "This BSSID may already be trusted, or the details are invalid.")
            return
        self.refresh_trusted()
        self.refresh_detected(reload_data=True)
        self.refresh_dashboard()
        QMessageBox.information(self, "Network Added", "The network was added to Trusted Networks. Run a new scan to update its detection status.")

    def export_detected_csv(self):
        if not self.detected_rows_cache:
            self.refresh_detected(reload_data=True)
        path, _ = QFileDialog.getSaveFileName(self, "Export Detected Access Points", "detected_access_points.csv", "CSV Files (*.csv)")
        if not path:
            return
        columns = ["id", "ssid", "bssid", "signal", "channel", "authentication", "encryption", "status", "detected_at"]
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as file:
                writer = csv.DictWriter(file, fieldnames=columns, extrasaction="ignore")
                writer.writeheader()
                writer.writerows(self.detected_rows_cache)
            QMessageBox.information(self, "Export Complete", f"Exported {len(self.detected_rows_cache)} access points to:\n{path}")
        except OSError as error:
            QMessageBox.critical(self, "Export Failed", str(error))

    # ======================================================
    # TRUSTED NETWORK PAGE
    # ======================================================
    def create_trusted_page(self):
        page = QWidget()
        layout = QVBoxLayout(
            page
        )
        add_button = QPushButton(
            "＋  Add Trusted Network"
        )
        add_button.setMinimumHeight(
            45
        )
        add_button.setStyleSheet("""
            QPushButton {
                background-color: #087ED8;
                color: white;
                border: 1px solid #19D7FF;
                border-radius: 8px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #0A9AE8;
            }
            QPushButton:pressed {
                background-color: #0569B5;
            }
        """)
        add_button.clicked.connect(
            self.add_trusted_network
        )
        layout.addWidget(
            add_button
        )
        self.trusted_table = self.create_table(
            [
                "SSID",
                "BSSID",
                "Description",
                "Added At"
            ]
        )
        layout.addWidget(
            self.trusted_table
        )
        return page
    # ======================================================
    # ALERT PAGE
    # ======================================================
    def create_alerts_page(self):
        page = QWidget()
        layout = QVBoxLayout(
            page
        )
        self.alerts_table = self.create_table(
            [
                "SSID",
                "BSSID",
                "Signal",
                "Type",
                "Status",
                "Created"
            ]
        )
        layout.addWidget(
            self.alerts_table
        )
        return page
    # ======================================================
    # SETTINGS PAGE
    # ======================================================
    def create_settings_page(self):
        # A scroll area prevents the lower settings cards from being
        # clipped when the application window is not tall enough.
        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(12, 8, 12, 16)
        layout.setSpacing(14)
        title = QLabel("System Settings")
        title.setStyleSheet("""
            QLabel {
                color: #FFFFFF;
                font-size: 18px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
        """)
        layout.addWidget(title)
        description = QLabel(
            "Customize monitoring, notifications, and appearance."
        )
        description.setStyleSheet(
            "color: #8EA8C1; font-size: 12px; background: transparent; border: none;"
        )
        layout.addWidget(description)
        # Appearance
        appearance_card = self.create_settings_card("Appearance")
        appearance_layout = QHBoxLayout()
        appearance_label = QLabel("Theme Mode")
        appearance_label.setStyleSheet(
            "color: #D7E7F5; background: transparent; border: none;"
        )
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Dark Mode", "Light Mode"])
        self.theme_combo.setMinimumWidth(180)
        self.theme_combo.setMinimumHeight(32)
        appearance_layout.addWidget(appearance_label)
        appearance_layout.addStretch()
        appearance_layout.addWidget(self.theme_combo)
        appearance_card.layout().addLayout(appearance_layout)
        layout.addWidget(appearance_card)
        # Automatic scanning
        scan_card = self.create_settings_card("Automatic Scanning")
        self.auto_scan_checkbox = QCheckBox("Enable automatic Wi-Fi scanning")
        self.auto_scan_checkbox.setMinimumHeight(28)
        checkbox_style = """
            QCheckBox {
                color: #D7E7F5;
                spacing: 10px;
                background: transparent;
                border: none;
                padding: 5px 0;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
                border: 1px solid #6F8BA5;
                border-radius: 4px;
                background-color: #07182D;
            }
            QCheckBox::indicator:hover {
                border: 1px solid #19D7FF;
            }
            QCheckBox::indicator:checked {
                background-color: #087ED8;
                border: 1px solid #19D7FF;
            }
        """
        self.auto_scan_checkbox.setStyleSheet(checkbox_style)
        interval_layout = QHBoxLayout()
        interval_label = QLabel("Scan Interval")
        interval_label.setStyleSheet(
            "color: #D7E7F5; background: transparent; border: none;"
        )
        self.scan_interval_combo = QComboBox()
        self.scan_interval_combo.addItem("30 seconds", 30)
        self.scan_interval_combo.addItem("1 minute", 60)
        self.scan_interval_combo.addItem("5 minutes", 300)
        self.scan_interval_combo.setMinimumWidth(180)
        self.scan_interval_combo.setMinimumHeight(32)
        interval_layout.addWidget(interval_label)
        interval_layout.addStretch()
        interval_layout.addWidget(self.scan_interval_combo)
        scan_card.layout().addWidget(self.auto_scan_checkbox)
        scan_card.layout().addLayout(interval_layout)
        layout.addWidget(scan_card)
        # Notifications
        alerts_card = self.create_settings_card("Notifications")
        # Reuse the visible checkbox style defined above.
        self.security_alerts_checkbox = QCheckBox(
            "Enable security alert notifications"
        )
        self.alert_sound_checkbox = QCheckBox(
            "Play a sound for suspicious APs"
        )
        for checkbox in (self.security_alerts_checkbox, self.alert_sound_checkbox):
            checkbox.setStyleSheet(checkbox_style)
            checkbox.setMinimumHeight(34)
            alerts_card.layout().addWidget(checkbox)
        layout.addWidget(alerts_card)
        # System information
        info_card = self.create_settings_card("System Information")
        info = QLabel(
            "Rogue Wi-Fi Detection System\n"
            "Technology: Python + PySide6 + SQLite\n"
            "Detection Method: Comparison-based\n"
            "Automatic Blocking: Disabled"
        )
        info.setWordWrap(True)
        info.setMinimumHeight(82)
        info.setStyleSheet(
            "color: #8EA8C1; font-size: 12px; background: transparent; border: none;"
        )
        info_card.layout().addWidget(info)
        layout.addWidget(info_card)
        # Administrator account security
        account_card = self.create_settings_card("Account Security")
        account_description = QLabel(
            "Change the administrator username or password."
        )
        account_description.setWordWrap(True)
        account_description.setStyleSheet(
            "color: #8EA8C1; font-size: 12px; background: transparent; border: none;"
        )
        account_card.layout().addWidget(account_description)
        self.account_username_label = QLabel(
            f"Current username: {self.login_controller.get_username() or 'Unavailable'}"
        )
        self.account_username_label.setStyleSheet(
            "color: #D7E7F5; background: transparent; border: none;"
        )
        account_card.layout().addWidget(self.account_username_label)
        account_button = QPushButton("Manage Administrator Account")
        account_button.setMinimumHeight(42)
        account_button.setCursor(Qt.PointingHandCursor)
        account_button.setStyleSheet("""
            QPushButton {
                background-color: #087ED8;
                color: #FFFFFF;
                border: 1px solid #19D7FF;
                border-radius: 8px;
                padding: 8px 14px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #0A9AE8; }
        """)
        account_button.clicked.connect(self.open_account_settings)
        account_card.layout().addWidget(account_button)
        layout.addWidget(account_card)
        save_button = QPushButton("Save Settings")
        save_button.setMinimumHeight(46)
        save_button.setCursor(Qt.PointingHandCursor)
        save_button.setStyleSheet("""
            QPushButton {
                background-color: #087ED8;
                color: #FFFFFF;
                border: 1px solid #19D7FF;
                border-radius: 8px;
                padding: 9px 18px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #0A9AE8; }
        """)
        save_button.clicked.connect(self.save_settings)
        layout.addWidget(save_button)
        layout.addStretch(1)
        scroll.setWidget(content)
        page_layout.addWidget(scroll)
        return page
    def open_account_settings(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Administrator Account Security")
        dialog.setMinimumWidth(430)
        dialog.setStyleSheet("""
            QDialog { background-color: #061529; }
            QLabel { color: #D7E7F5; background: transparent; }
            QLineEdit {
                background-color: #07182D;
                color: #FFFFFF;
                border: 1px solid #245273;
                border-radius: 6px;
                padding: 8px;
            }
            QLineEdit:focus { border: 1px solid #19D7FF; }
            QPushButton {
                background-color: #087ED8;
                color: #FFFFFF;
                border: 1px solid #19D7FF;
                border-radius: 7px;
                padding: 9px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #0A9AE8; }
        """)
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        current_username = QLineEdit(self.login_controller.get_username() or "")
        current_username.setReadOnly(True)
        current_password = QLineEdit()
        current_password.setEchoMode(QLineEdit.Password)
        current_password.setPlaceholderText("Required to confirm your identity")
        new_username = QLineEdit()
        new_username.setPlaceholderText("Leave blank to keep current username")
        new_password = QLineEdit()
        new_password.setEchoMode(QLineEdit.Password)
        new_password.setPlaceholderText("Leave blank to keep current password")
        confirm_password = QLineEdit()
        confirm_password.setEchoMode(QLineEdit.Password)
        confirm_password.setPlaceholderText("Re-enter the new password")
        form.addRow("Current Username:", current_username)
        form.addRow("Current Password:", current_password)
        form.addRow("New Username:", new_username)
        form.addRow("New Password:", new_password)
        form.addRow("Confirm New Password:", confirm_password)
        layout.addLayout(form)
        show_passwords = QCheckBox("Show passwords")
        show_passwords.setStyleSheet("color: #D7E7F5; background: transparent;")
        def toggle_password_visibility(checked):
            mode = QLineEdit.Normal if checked else QLineEdit.Password
            current_password.setEchoMode(mode)
            new_password.setEchoMode(mode)
            confirm_password.setEchoMode(mode)
        show_passwords.toggled.connect(toggle_password_visibility)
        layout.addWidget(show_passwords)
        save_button = QPushButton("Save Account Changes")
        save_button.clicked.connect(
            lambda: self.save_account_changes(
                dialog,
                current_password.text(),
                new_username.text(),
                new_password.text(),
                confirm_password.text(),
            )
        )
        layout.addWidget(save_button)
        dialog.exec()
    def save_account_changes(
        self, dialog, current_password, new_username,
        new_password, confirm_password
    ):
        new_username = new_username.strip()
        if new_password or confirm_password:
            if new_password != confirm_password:
                QMessageBox.warning(
                    dialog, "Password Mismatch",
                    "The new password and confirmation do not match."
                )
                return
            if len(new_password) < 8:
                QMessageBox.warning(
                    dialog, "Weak Password",
                    "The new password must contain at least 8 characters."
                )
                return
        else:
            new_password = None
        username_value = new_username if new_username else None
        success, message = self.login_controller.change_credentials(
            current_password,
            new_username=username_value,
            new_password=new_password,
        )
        if not success:
            QMessageBox.warning(dialog, "Account Update Failed", message)
            return
        updated_username = self.login_controller.get_username() or "admin"
        self.account_username_label.setText(
            f"Current username: {updated_username}"
        )
        if hasattr(self, "profile_name_label"):
            self.profile_name_label.setText(updated_username)
        QMessageBox.information(dialog, "Account Updated", message)
        dialog.accept()
    def create_settings_card(self, heading):
        card = QFrame()
        card.setStyleSheet("""
            QFrame {
                background-color: #07182D;
                border: 1px solid #153754;
                border-radius: 10px;
            }
        """)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 12, 16, 12)
        card_layout.setSpacing(10)
        heading_label = QLabel(heading)
        heading_label.setStyleSheet("""
            QLabel {
                color: #19D7FF;
                font-size: 13px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
        """)
        card_layout.addWidget(heading_label)
        return card
    def load_settings(self):
        theme = self.settings.value("theme", "Dark Mode")
        auto_scan = self.settings.value("auto_scan", False, type=bool)
        interval = self.settings.value("scan_interval", 60, type=int)
        security_alerts = self.settings.value(
            "security_alerts", True, type=bool
        )
        alert_sound = self.settings.value("alert_sound", False, type=bool)
        self.theme_combo.setCurrentText(theme)
        interval_index = self.scan_interval_combo.findData(interval)
        self.scan_interval_combo.setCurrentIndex(
            interval_index if interval_index >= 0 else 1
        )
        self.auto_scan_checkbox.setChecked(auto_scan)
        self.security_alerts_checkbox.setChecked(security_alerts)
        self.alert_sound_checkbox.setChecked(alert_sound)
        self.apply_theme(theme)
        self.update_auto_scan()
    def save_settings(self):
        theme = self.theme_combo.currentText()
        interval = self.scan_interval_combo.currentData()
        self.settings.setValue("theme", theme)
        self.settings.setValue(
            "auto_scan", self.auto_scan_checkbox.isChecked()
        )
        self.settings.setValue("scan_interval", interval)
        self.settings.setValue(
            "security_alerts", self.security_alerts_checkbox.isChecked()
        )
        self.settings.setValue(
            "alert_sound", self.alert_sound_checkbox.isChecked()
        )
        self.settings.sync()
        self.apply_theme(theme)
        self.update_auto_scan()
        QMessageBox.information(
            self,
            "Settings Saved",
            "Your settings have been saved successfully."
        )
    def update_auto_scan(self):
        if self.auto_scan_checkbox.isChecked():
            interval_seconds = self.scan_interval_combo.currentData() or 60
            self.auto_scan_timer.start(int(interval_seconds) * 1000)
        else:
            self.auto_scan_timer.stop()
    def apply_theme(self, theme):
        replacements = {
            "#020B18": "#F4F7FB",
            "#041226": "#E8EEF5",
            "#061529": "#FFFFFF",
            "#07182D": "#FFFFFF",
            "#081C32": "#F1F5F9",
            "#0A223B": "#E2EAF2",
            "#09213A": "#DCE8F2",
            "#0D3150": "#D1E3F1",
            "#102B45": "#D5DFE9",
            "#123451": "#D7E1EA",
            "#153754": "#D7E1EA",
            "#245273": "#A9B8C8",
            "#8EA8C1": "#334155",
            "#718AA5": "#64748B",
            "#6F8BA5": "#64748B",
            "#D7E7F5": "#172B4D",
            "#FFFFFF": "#172B4D",
        }
        widgets = [self] + self.findChildren(QWidget)
        for widget in widgets:
            if not widget.property("originalStyleSheetSaved"):
                widget.setProperty("originalStyleSheet", widget.styleSheet())
                widget.setProperty("originalStyleSheetSaved", True)
            original = widget.property("originalStyleSheet") or ""
            if theme == "Light Mode":
                themed = original
                for old_color, new_color in replacements.items():
                    themed = themed.replace(old_color, new_color)
                widget.setStyleSheet(themed)
            else:
                widget.setStyleSheet(original)
        app = QApplication.instance()
        if app:
            from PySide6.QtGui import QPalette
            palette = QPalette()
            if theme == "Light Mode":
                palette.setColor(QPalette.Window, QColor("#F4F7FB"))
                palette.setColor(QPalette.WindowText, QColor("#172B4D"))
                palette.setColor(QPalette.Base, QColor("#FFFFFF"))
                palette.setColor(QPalette.AlternateBase, QColor("#F1F5F9"))
                palette.setColor(QPalette.Text, QColor("#172B4D"))
                palette.setColor(QPalette.Button, QColor("#E8EEF5"))
                palette.setColor(QPalette.ButtonText, QColor("#172B4D"))
            else:
                palette.setColor(QPalette.Window, QColor("#020B18"))
                palette.setColor(QPalette.WindowText, QColor("#FFFFFF"))
                palette.setColor(QPalette.Base, QColor("#061529"))
                palette.setColor(QPalette.AlternateBase, QColor("#081C32"))
                palette.setColor(QPalette.Text, QColor("#D7E7F5"))
                palette.setColor(QPalette.Button, QColor("#07182D"))
                palette.setColor(QPalette.ButtonText, QColor("#FFFFFF"))
            app.setPalette(palette)
    # ======================================================
    # CREATE TABLE
    # ======================================================
    def create_table(
        self,
        headers
    ):
        table = QTableWidget()
        table.setFont(QFont("Segoe UI", 10))
        table.horizontalHeader().setFont(QFont("Segoe UI", 10, QFont.Bold))
        table.verticalHeader().setDefaultSectionSize(38)
        table.setColumnCount(
            len(headers)
        )
        table.setHorizontalHeaderLabels(
            headers
        )
        table.setEditTriggers(
            QTableWidget.NoEditTriggers
        )
        table.setSelectionBehavior(
            QTableWidget.SelectRows
        )
        table.setAlternatingRowColors(
            True
        )
        table.verticalHeader().setVisible(
            False
        )
        table.horizontalHeader().setSectionResizeMode(
            QHeaderView.Stretch
        )
        table.setStyleSheet("""
            QTableWidget {
                background-color: #061529;
                color: #D7E7F5;
                border: 1px solid #153754;
                gridline-color: #102B45;
                alternate-background-color: #081C32;
            }
            QHeaderView::section {
                background-color: #0A223B;
                color: #19D7FF;
                padding: 10px;
                border: none;
                font-family: "Segoe UI";
                font-size: 10pt;
                font-weight: bold;
            }
            QTableWidget::item {
                font-family: "Segoe UI";
                font-size: 10pt;
                padding: 8px;
            }
            QTableWidget::item:selected {
                background-color: #0C4267;
            }
        """)
        return table
    # ======================================================
    # RUN WI-FI SCAN
    # ======================================================
    def run_scan(self):
        # Avoid overlapping manual or automatic scans.
        if self.scan_worker is not None and self.scan_worker.isRunning():
            self.dashboard_status.setText(
                "A Wi-Fi scan is already running. Please wait..."
            )
            return

        self.dashboard_status.setText("Scanning nearby Wi-Fi networks...")
        self.scan_info.setText("Scanning nearby Wi-Fi networks...")

        self.scan_worker = ScanWorker(self)
        self.scan_worker.result_ready.connect(self.handle_scan_result)
        self.scan_worker.error_occurred.connect(self.handle_scan_error)
        self.scan_worker.finished.connect(self.on_scan_worker_finished)
        self.scan_worker.start()

    def on_scan_worker_finished(self):
        # The worker has fully stopped before its reference is released.
        worker = self.scan_worker
        self.scan_worker = None
        if worker is not None:
            worker.deleteLater()

    def handle_scan_error(self, error_message):
        self.dashboard_status.setText("Wi-Fi scan failed.")
        self.scan_info.setText("Wi-Fi scan failed.")
        QMessageBox.critical(self, "Scan Error", error_message)

    def handle_scan_result(self, result):
        if not result.get("success"):
            message = result.get("error") or "Unknown scan error."
            self.handle_scan_error(message)
            return

        networks = result.get("networks", [])
        self.last_scan_result = result

        from datetime import datetime
        self.scan_networks = networks
        self.last_scan_time = datetime.now().strftime("%H:%M:%S")
        self.update_scan_summary_cards(networks)
        self.apply_scan_filters()
        self.update_dashboard_from_scan(result)

        # Reload database-backed tables once after a completed scan.
        self.refresh_detected()
        self.refresh_trusted()
        self.refresh_alerts()

        total = result.get("total", len(networks))
        status_message = f"Scan completed, {total} AP(s) detected."
        self.dashboard_status.setText(status_message)
        self.scan_info.setText(status_message)

        if (
            result.get("suspicious", 0) > 0
            and self.settings.value("security_alerts", True, type=bool)
        ):
            self.dashboard_status.setText(
                f"Security alert: {result.get('suspicious', 0)} suspicious AP(s) found."
            )
            if self.settings.value("alert_sound", False, type=bool):
                QApplication.beep()

    # ======================================================
    # UPDATE DASHBOARD FROM CURRENT SCAN
    # ======================================================
    def update_dashboard_from_scan(self, result):
        total = result.get("total", 0)
        trusted = result.get("trusted", 0)
        suspicious = result.get("suspicious", 0)

        self.set_card_value(self.total_card, total)
        self.set_card_value(self.trusted_card, trusted)
        self.set_card_value(self.suspicious_card, suspicious)
        self.set_card_value(self.alert_card, suspicious)

        self.refresh_dashboard_panels(
            total=total,
            trusted=trusted,
            suspicious=suspicious,
            scan_time=getattr(self, "last_scan_time", None),
        )

    # ======================================================
    # REFRESH DASHBOARD
    # ======================================================
    def refresh_dashboard(self):
        # sqlite3.Row supports column indexing but not dict.get().
        # Convert database rows to dictionaries before using .get().
        detected = [
            dict(row) for row in self.database.get_detected_aps()
        ]

        if self.last_scan_result is not None:
            result = self.last_scan_result
            total = result.get("total", 0)
            trusted = result.get("trusted", 0)
            suspicious = result.get("suspicious", 0)
            scan_time = getattr(self, "last_scan_time", None)
        elif detected:
            latest_time = max(
                str(ap.get("detected_at", "")) for ap in detected
            )
            latest_scan = [
                ap for ap in detected
                if str(ap.get("detected_at", "")) == latest_time
            ]
            total = len(latest_scan)
            trusted = sum(1 for ap in latest_scan if ap.get("status") == "Trusted")
            suspicious = sum(1 for ap in latest_scan if ap.get("status") == "Suspicious")
            scan_time = latest_time
        else:
            total = trusted = suspicious = 0
            scan_time = None

        alerts = [
            dict(row) for row in self.database.get_alerts()
        ]
        active_alerts = sum(
            1 for alert in alerts
            if str(alert.get("status", "")).lower() == "new"
        )

        self.set_card_value(self.total_card, total)
        self.set_card_value(self.trusted_card, trusted)
        self.set_card_value(self.suspicious_card, suspicious)
        self.set_card_value(self.alert_card, active_alerts)

        self.dashboard_status.setText(
            f"Latest scan summary: {total} AP(s) recorded."
            if total else "No scan results available yet."
        )

        self.refresh_dashboard_panels(
            total=total,
            trusted=trusted,
            suspicious=suspicious,
            scan_time=scan_time,
            alerts=alerts,
            detected=detected,
        )

    def refresh_dashboard_panels(
        self, total=0, trusted=0, suspicious=0,
        scan_time=None, alerts=None, detected=None
    ):
        if alerts is None:
            alerts = self.database.get_alerts()
        if detected is None:
            detected = self.database.get_detected_aps()

        # Normalize both sqlite3.Row and dict records.
        alerts = [dict(row) for row in alerts]
        detected = [dict(row) for row in detected]

        trusted_pct = round(trusted * 100 / total) if total else 0
        suspicious_pct = round(suspicious * 100 / total) if total else 0
        self.trusted_progress.setValue(trusted_pct)
        self.suspicious_progress.setValue(suspicious_pct)
        self.trusted_percent_label.setText(
            f"Trusted  {trusted} ({trusted_pct}%)"
        )
        self.suspicious_percent_label.setText(
            f"Suspicious  {suspicious} ({suspicious_pct}%)"
        )

        if total:
            self.system_status_label.setText("Monitoring Data Available")
            self.system_status_detail.setText(
                "The system has recorded access points and completed detection."
            )
            self.last_scan_label.setText(
                f"Latest scan: {scan_time or 'Recorded'}"
            )
        else:
            self.system_status_label.setText("Ready")
            self.system_status_detail.setText(
                "System is ready. Start a scan from the Wi-Fi Scan page to collect data."
            )
            self.last_scan_label.setText("Last scan: Not available")

        # Rebuild latest alerts using actual database records.
        for row in self.dashboard_alert_rows:
            row.setParent(None)
            row.deleteLater()
        self.dashboard_alert_rows.clear()

        recent_alerts = sorted(
            list(alerts),
            key=lambda item: str(item.get("created_at", "")),
            reverse=True,
        )[:5]
        self.dashboard_alerts_empty.setVisible(not recent_alerts)
        for alert in recent_alerts:
            status = str(alert.get("status", "Recorded"))
            accent = "#FF5C70" if status.lower() == "new" else "#37E6A4"
            detail = (
                f"{alert.get('ssid', 'Unknown SSID')}  •  "
                f"{alert.get('created_at', '')}"
            )
            row = self.create_dashboard_item(
                alert.get("alert_type", "Security Alert"),
                detail,
                status,
                accent,
            )
            self.dashboard_alerts_layout.addWidget(row)
            self.dashboard_alert_rows.append(row)

        # Recent activity is based on recorded AP detections.
        for row in self.dashboard_activity_rows:
            row.setParent(None)
            row.deleteLater()
        self.dashboard_activity_rows.clear()

        recent_activity = sorted(
            list(detected),
            key=lambda item: str(item.get("detected_at", "")),
            reverse=True,
        )[:5]
        self.dashboard_activity_empty.setVisible(not recent_activity)
        for ap in recent_activity:
            status = str(ap.get("status", "Recorded"))
            accent = (
                "#37E6A4" if status == "Trusted"
                else "#FFB84D" if status == "Suspicious"
                else "#8EA8C1"
            )
            detail = (
                f"{ap.get('bssid', '')}  •  "
                f"{ap.get('detected_at', '')}"
            )
            row = self.create_dashboard_item(
                ap.get("ssid", "Unknown network"),
                detail,
                status,
                accent,
            )
            self.dashboard_activity_layout.addWidget(row)
            self.dashboard_activity_rows.append(row)

    # ======================================================
    # SET CARD VALUE
    # ======================================================
    def set_card_value(
        self,
        card,
        value
    ):
        label = card.findChild(
            QLabel,
            "value"
        )
        if label:
            label.setText(
                str(value)
            )
    # ======================================================
    # REFRESH DETECTED APs
    # ======================================================
    def on_detected_filter_changed(self, _value=None):
        self.detected_page_index = 0
        self.refresh_detected(reload_data=False)

    def previous_detected_page(self):
        if self.detected_page_index > 0:
            self.detected_page_index -= 1
            self.refresh_detected(reload_data=False)

    def next_detected_page(self):
        self.detected_page_index += 1
        self.refresh_detected(reload_data=False)

    def refresh_detected(self, reload_data=True):
        if not hasattr(self, "detected_table"):
            return

        # Fetch rows only when data changed. Search/filter operations reuse
        # the in-memory snapshot instead of querying SQLite for every keystroke.
        if reload_data or not self.detected_rows_cache:
            # The database keeps the full detection history. This page shows
            # only the newest record for each BSSID so repeated scans do not
            # fill the table with the same physical access point repeatedly.
            all_rows = [dict(row) for row in self.database.get_detected_aps()]
            newest_by_bssid = {}
            for record in all_rows:
                bssid = str(record.get("bssid") or "").strip().upper()
                if not bssid:
                    # Keep records without a BSSID distinct by their record ID.
                    key = f"__record_{record.get('id', id(record))}"
                else:
                    key = bssid
                current = newest_by_bssid.get(key)
                if current is None or int(record.get("id") or 0) > int(current.get("id") or 0):
                    newest_by_bssid[key] = record
            self.detected_rows_cache = sorted(
                newest_by_bssid.values(),
                key=lambda record: int(record.get("id") or 0),
                reverse=True,
            )

        # Update summary counts from the unique latest record for each BSSID.
        if hasattr(self, "detected_stat_labels"):
            trusted_total = sum(1 for item in self.detected_rows_cache if item.get("status") == "Trusted")
            suspicious_total = sum(1 for item in self.detected_rows_cache if item.get("status") == "Suspicious")
            self.detected_stat_labels["total"].setText(str(len(self.detected_rows_cache)))
            self.detected_stat_labels["trusted"].setText(str(trusted_total))
            self.detected_stat_labels["suspicious"].setText(str(suspicious_total))

        status_filter = (
            self.detected_filter.currentText()
            if hasattr(self, "detected_filter") else "All Status"
        )
        network_filter = (
            self.detected_network_filter.currentText()
            if hasattr(self, "detected_network_filter") else "All Networks"
        )
        search_text = (
            self.detected_search.text().strip().lower()
            if hasattr(self, "detected_search") else ""
        )

        filtered_rows = []
        for ap in self.detected_rows_cache:
            status = str(ap["status"] or "")
            searchable = f'{ap["ssid"] or ""} {ap["bssid"] or ""}'.lower()
            if status_filter in ("Trusted", "Suspicious") and status != status_filter:
                continue
            if network_filter == "Trusted Networks" and status != "Trusted":
                continue
            if network_filter == "Suspicious Networks" and status != "Suspicious":
                continue
            if search_text and search_text not in searchable:
                continue
            filtered_rows.append(ap)

        page_size = self.detected_page_size
        total_rows = len(filtered_rows)
        total_pages = max(1, (total_rows + page_size - 1) // page_size)
        self.detected_page_index = max(0, min(self.detected_page_index, total_pages - 1))
        first = self.detected_page_index * page_size
        page_rows = filtered_rows[first:first + page_size]

        self.detected_table.setUpdatesEnabled(False)
        self.detected_table.setRowCount(len(page_rows))
        header_height = self.detected_table.horizontalHeader().height()
        row_height = self.detected_table.verticalHeader().defaultSectionSize()
        # Give the table exactly enough height for its header and current page.
        # The outer page scroll area then scrolls the whole table; pagination
        # remains after it and can never float over or hide table rows.
        table_content_height = header_height + len(page_rows) * row_height + 6
        self.detected_table.setFixedHeight(max(90, table_content_height))

        for row, ap in enumerate(page_rows):
            values = [
                ap["ssid"] or "<Hidden network>",
                ap["bssid"] or "—",
                f'{ap["signal"]}%' if ap["signal"] is not None else "—",
                ap["channel"] if ap["channel"] is not None else "—",
                ap["status"] or "Unknown",
                ap["detected_at"] or "—",
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 4:
                    if ap["status"] == "Trusted":
                        item.setForeground(QColor("#37E6A4"))
                    elif ap["status"] == "Suspicious":
                        item.setForeground(QColor("#FFB84D"))
                self.detected_table.setItem(row, column, item)

            actions = QWidget()
            action_layout = QHBoxLayout(actions)
            action_layout.setContentsMargins(5, 3, 5, 3)
            action_layout.setSpacing(5)

            view_button = QPushButton("View")
            view_button.setFixedSize(58, 29)
            view_button.setStyleSheet(
                "QPushButton{background:#0A2948;color:#19D7FF;border:1px solid #17618F;border-radius:5px;padding:3px 8px;}"
                "QPushButton:hover{background:#10416B;}"
            )
            view_button.clicked.connect(
                lambda checked=False, record=dict(ap): self.show_detected_details(record)
            )
            action_layout.addWidget(view_button)

            trust_button = QPushButton(
                "Trusted" if ap["status"] == "Trusted" else "Add to Trusted"
            )
            trust_button.setFixedSize(112, 29)
            trust_button.setStyleSheet(
                "QPushButton{background:#0B302F;color:#37E6A4;border:1px solid #16765F;border-radius:5px;padding:3px 7px;}"
                "QPushButton:hover{background:#105044;}"
            )
            if ap["status"] == "Trusted":
                trust_button.setEnabled(False)
            else:
                trust_button.clicked.connect(
                    lambda checked=False, ssid=ap["ssid"], bssid=ap["bssid"]:
                    self.add_detected_to_trusted(ssid, bssid)
                )
            action_layout.addWidget(trust_button)

            delete_button = QPushButton("Delete")
            delete_button.setFixedSize(66, 29)
            delete_button.setStyleSheet(
                "QPushButton{background:#301B29;color:#FF7B86;border:1px solid #743747;border-radius:5px;padding:3px 8px;}"
                "QPushButton:hover{background:#542333;}"
            )
            record_id = ap["id"]
            delete_button.clicked.connect(
                lambda checked=False, rid=record_id: self.delete_detected_record(rid)
            )
            action_layout.addWidget(delete_button)

            self.detected_table.setCellWidget(row, 6, actions)
            self.detected_table.setRowHeight(row, 42)

        self.detected_table.setUpdatesEnabled(True)
        self.detected_page_label.setText(
            f"Showing {first + 1 if total_rows else 0}–{min(first + len(page_rows), total_rows)} "
            f"of {total_rows} unique access points  •  Page {self.detected_page_index + 1}/{total_pages}"
        )
        self.detected_prev_button.setEnabled(self.detected_page_index > 0)
        self.detected_next_button.setEnabled(self.detected_page_index < total_pages - 1)

    def show_detected_details(self, ap):
        dialog = QDialog(self)
        dialog.setWindowTitle("Detected Access Point Details")
        dialog.setMinimumWidth(430)
        dialog.setStyleSheet(
            "QDialog{background:#061529;color:#D7E7F5;}"
            "QLabel{color:#D7E7F5;background:transparent;}"
            "QPushButton{background:#087ED8;color:white;border:1px solid #19D7FF;border-radius:6px;padding:7px 14px;}"
        )
        layout = QVBoxLayout(dialog)
        title = QLabel(str(ap.get("ssid") or "Hidden network"))
        title.setStyleSheet("color:#19D7FF;font-size:16px;font-weight:bold;")
        layout.addWidget(title)

        fields = [
            ("BSSID / MAC", ap.get("bssid", "—")),
            ("Signal Strength", f'{ap.get("signal")}%' if ap.get("signal") is not None else "—"),
            ("Channel", ap.get("channel", "—")),
            ("Authentication", ap.get("authentication") or "Not reported"),
            ("Encryption", ap.get("encryption") or "Not reported"),
            ("Detection Status", ap.get("status", "Unknown")),
            ("Detected At", ap.get("detected_at", "—")),
        ]
        for label_text, value in fields:
            line = QHBoxLayout()
            label = QLabel(f"{label_text}:")
            label.setStyleSheet("color:#19D7FF;font-weight:bold;")
            value_label = QLabel(str(value))
            value_label.setWordWrap(True)
            line.addWidget(label)
            line.addWidget(value_label, 1)
            layout.addLayout(line)

        close_button = QPushButton("Close")
        close_button.clicked.connect(dialog.accept)
        layout.addWidget(close_button)
        dialog.exec()

    def add_detected_to_trusted(self, ssid, bssid):
        if not ssid or not bssid:
            QMessageBox.warning(self, "Cannot Add Network", "SSID or BSSID is missing.")
            return

        reply = QMessageBox.question(
            self,
            "Add to Trusted Networks",
            f"Add this access point to the trusted list?\\n\\nSSID: {ssid}\\nBSSID: {bssid}",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        success = self.database.add_trusted_network(ssid, bssid, "Added from Detected APs")
        if not success:
            QMessageBox.information(self, "Already Trusted", "This BSSID is already in Trusted Networks.")
            return

        self.refresh_trusted()
        self.refresh_detected(reload_data=True)
        self.refresh_dashboard()
        QMessageBox.information(
            self, "Network Added",
            "The access point was added to Trusted Networks. Run a new scan to refresh its detection status."
        )

    def delete_detected_record(self, record_id):
        reply = QMessageBox.question(
            self,
            "Delete Detection Record",
            "Delete this record from detection history?\\nThis will not block or remove the actual Wi-Fi access point.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        if self.database.delete_detected_ap(record_id):
            self.refresh_detected(reload_data=True)
            self.refresh_dashboard()
            QMessageBox.information(self, "Record Deleted", "The detection record was deleted.")
        else:
            QMessageBox.warning(self, "Delete Failed", "The detection record could not be found.")

    def refresh_trusted(self):
        rows = self.database.get_trusted_networks()
        self.trusted_table.setRowCount(
            len(rows)
        )
        for row, network in enumerate(
            rows
        ):
            values = [
                network["ssid"],
                network["bssid"],
                network["description"],
                network["added_at"]
            ]
            for column, value in enumerate(
                values
            ):
                self.trusted_table.setItem(
                    row,
                    column,
                    QTableWidgetItem(
                        str(value)
                    )
                )
    # ======================================================
    # REFRESH ALERTS
    # ======================================================
    def refresh_alerts(self):
        rows = self.database.get_alerts()
        if hasattr(self, "notification_badge"):
            self.update_notification_badge()
        self.alerts_table.setRowCount(
            len(rows)
        )
        for row, alert in enumerate(
            rows
        ):
            values = [
                alert["ssid"],
                alert["bssid"],
                f"{alert['signal']}%",
                alert["alert_type"],
                alert["status"],
                alert["created_at"]
            ]
            for column, value in enumerate(
                values
            ):
                item = QTableWidgetItem(
                    str(value)
                )
                if column == 4:
                    if alert["status"] == "New":
                        item.setForeground(
                            QColor("#FF5C70")
                        )
                    else:
                        item.setForeground(
                            QColor("#37E6A4")
                        )
                self.alerts_table.setItem(
                    row,
                    column,
                    item
                )
    # ======================================================
    # SCAN TABLE CONTEXT MENU
    # ======================================================
    def show_scan_context_menu(self, position):
        item = self.scan_table.itemAt(position)
        if item is None:
            return
        row = item.row()
        ssid_item = self.scan_table.item(row, 1)
        bssid_item = self.scan_table.item(row, 2)
        status_item = self.scan_table.item(row, 6)
        if ssid_item is None or bssid_item is None:
            return
        ssid = ssid_item.text().strip()
        bssid = bssid_item.text().strip().upper()
        status = status_item.text().strip() if status_item else ""
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #07182D;
                color: #D7E7F5;
                border: 1px solid #19D7FF;
                padding: 6px;
            }
            QMenu::item {
                padding: 9px 22px;
                border-radius: 5px;
            }
            QMenu::item:selected {
                background-color: #0C4267;
                color: #FFFFFF;
            }
        """)
        add_action = menu.addAction(
            qta.icon(
                "fa5s.shield-alt",
                color="#37E6A4"
            ),
            "Add to Trusted Networks"
        )
        # If the AP is already trusted, disable the action.
        if status == "Trusted":
            add_action.setEnabled(False)
        selected_action = menu.exec(
            self.scan_table.viewport().mapToGlobal(
                position
            )
        )
        if selected_action == add_action and status != "Trusted":
            self.add_scan_network_to_trusted(
                ssid,
                bssid
            )
    # ======================================================
    # ADD SCANNED NETWORK TO TRUSTED
    # ======================================================
    def add_scan_network_to_trusted(
        self,
        ssid,
        bssid
    ):
        if not ssid or not bssid:
            return
        reply = QMessageBox.question(
            self,
            "Add Trusted Network",
            (
                f"Add this access point to Trusted Networks?\n\n"
                f"SSID: {ssid}\n"
                f"BSSID: {bssid}"
            ),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes
        )
        if reply != QMessageBox.Yes:
            return
        success = self.database.add_trusted_network(
            ssid,
            bssid,
            "Added directly from Wi-Fi Scan"
        )
        if not success:
            QMessageBox.information(
                self,
                "Already Trusted",
                "This BSSID is already in the trusted list."
            )
            return
        self.refresh_trusted()
        QMessageBox.information(
            self,
            "Network Added",
            (
                f"{ssid} has been added to Trusted Networks.\n\n"
                "The scan will now run again so the status is updated."
            )
        )
        # Re-run the real Wi-Fi scan so the newly trusted AP
        # immediately changes from Suspicious to Trusted.
        self.run_scan()
    # ======================================================
    # ADD TRUSTED NETWORK
    # ======================================================
    def add_trusted_network(self):
        dialog = QDialog(
            self
        )
        dialog.setWindowTitle(
            "Add Trusted Network"
        )
        dialog.setMinimumWidth(
            420
        )
        dialog.setStyleSheet("""
            QDialog {
                background-color: #061529;
            }
            QLabel {
                color: #D7E7F5;
            }
            QLineEdit {
                background-color: #07182D;
                color: #FFFFFF;
                border: 1px solid #245273;
                border-radius: 6px;
                padding: 8px;
            }
            QLineEdit:focus {
                border: 1px solid #19D7FF;
            }
            QPushButton {
                background-color: #087ED8;
                color: #FFFFFF;
                border: 1px solid #19D7FF;
                border-radius: 7px;
                padding: 10px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #0A9AE8;
            }
        """)
        layout = QVBoxLayout(
            dialog
        )
        form = QFormLayout()
        ssid_input = QLineEdit()
        ssid_input.setPlaceholderText(
            "Example: AOU-WIFI"
        )
        bssid_input = QLineEdit()
        bssid_input.setPlaceholderText(
            "Example: AA:BB:CC:11:22:33"
        )
        description_input = QLineEdit()
        description_input.setPlaceholderText(
            "Optional description"
        )
        form.addRow(
            "SSID:",
            ssid_input
        )
        form.addRow(
            "BSSID:",
            bssid_input
        )
        form.addRow(
            "Description:",
            description_input
        )
        layout.addLayout(
            form
        )
        save_button = QPushButton(
            "Save Trusted Network"
        )
        save_button.clicked.connect(
            lambda: self.save_trusted_network(
                dialog,
                ssid_input.text(),
                bssid_input.text(),
                description_input.text()
            )
        )
        layout.addWidget(
            save_button
        )
        dialog.exec()
    # ======================================================
    # SAVE TRUSTED NETWORK
    # ======================================================
    def save_trusted_network(
        self,
        dialog,
        ssid,
        bssid,
        description
    ):
        ssid = ssid.strip()
        bssid = bssid.strip()
        description = description.strip()
        if not ssid or not bssid:
            QMessageBox.warning(
                self,
                "Missing Information",
                "Please enter both SSID and BSSID."
            )
            return
        success = (
            self.database.add_trusted_network(
                ssid,
                bssid,
                description
            )
        )
        if not success:
            QMessageBox.warning(
                self,
                "Network Exists",
                "This BSSID is already in the trusted list."
            )
            return
        dialog.accept()
        self.refresh_trusted()
        self.refresh_dashboard()
        QMessageBox.information(
            self,
            "Network Added",
            "Trusted network added successfully."
        )
