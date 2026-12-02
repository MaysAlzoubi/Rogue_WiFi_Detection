import qtawesome as qta
import csv
import re
from pathlib import Path
from PySide6.QtCore import Qt, QSettings, QTimer, QDateTime, QSize, QThread, Signal
from shiboken6 import isValid as is_qt_object_valid
from PySide6.QtGui import QColor, QFont, QPixmap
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
    QTextEdit,
    QFormLayout,
    QGridLayout,
    QHeaderView,
    QApplication,
    QMenu,
    QCheckBox,
    QComboBox,
    QScrollArea,
    QProgressBar,
    QSizePolicy,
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

            # Apply to every combo box in every page and dialog. Hiding the
            # native drop-down subcontrol removes the heavy arrow/button area;
            # the combo remains fully usable by clicking anywhere on it.
            subtle_combo_style = """
                QComboBox {
                    padding-right: 9px;
                }
                QComboBox::drop-down {
                    width: 0px;
                    border: none;
                    background: transparent;
                }
                QComboBox::down-arrow {
                    image: none;
                    width: 0px;
                    height: 0px;
                    border: none;
                }
            """
            app.setStyleSheet(app.styleSheet() + "\\n" + subtle_combo_style)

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
        self.sidebar = sidebar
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
        # PROJECT LOGO AND SYSTEM TITLE
        # --------------------------------------------------
        logo_label = QLabel()
        logo_label.setAlignment(Qt.AlignCenter)
        logo_label.setFixedHeight(82)
        logo_label.setStyleSheet(
            "background:transparent;border:none;"
        )
        logo_path = Path(__file__).resolve().parent / "logo.png"
        logo_pixmap = QPixmap(str(logo_path))
        if not logo_pixmap.isNull():
            logo_label.setPixmap(
                logo_pixmap.scaled(
                    76,
                    76,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )
            )
        else:
            logo_label.setToolTip(
                "Project logo not found: logo.png"
            )
        sidebar_layout.addWidget(logo_label)

        system_title = QLabel(
            "ROGUE WI-FI"
        )
        system_title.setAlignment(Qt.AlignCenter)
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
        system_subtitle.setAlignment(Qt.AlignCenter)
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

        # Sidebar toggle remains visible even when the sidebar is hidden.
        self.sidebar_toggle_button = QPushButton()
        self.sidebar_toggle_button.setFixedSize(38, 38)
        self.sidebar_toggle_button.setCursor(Qt.PointingHandCursor)
        self.sidebar_toggle_button.setIcon(qta.icon("fa5s.bars", color="#D7E7F5"))
        self.sidebar_toggle_button.setIconSize(QSize(18, 18))
        self.sidebar_toggle_button.setToolTip("Hide / show navigation sidebar")
        self.sidebar_toggle_button.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: 1px solid transparent;
                border-radius: 8px;
            }
            QPushButton:hover {
                background: #103454;
                border: 1px solid #1B5A82;
            }
        """)
        self.sidebar_toggle_button.clicked.connect(self.toggle_sidebar)
        topbar_layout.addWidget(self.sidebar_toggle_button)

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

        # Global AI Security Assistant entry point (UI preview only).
        self.ai_assistant_button = QPushButton("  AI Assistant")
        self.ai_assistant_button.setIcon(qta.icon("fa5s.robot", color="#19D7FF"))
        self.ai_assistant_button.setIconSize(QSize(17, 17))
        self.ai_assistant_button.setCursor(Qt.PointingHandCursor)
        self.ai_assistant_button.setMinimumHeight(38)
        self.ai_assistant_button.setStyleSheet("""
            QPushButton {
                color: #DDF8FF;
                background: #0A2945;
                border: 1px solid #14749A;
                border-radius: 9px;
                padding: 7px 12px;
                font-weight: 700;
            }
            QPushButton:hover {
                background: #0D3A5C;
                border: 1px solid #19D7FF;
            }
        """)
        self.ai_assistant_button.clicked.connect(self.toggle_ai_assistant)
        topbar_layout.addWidget(self.ai_assistant_button)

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

        # The assistant is a shared side panel beside the stacked pages, so it
        # remains available while navigating between all six application pages.
        workspace_layout = QHBoxLayout()
        workspace_layout.setContentsMargins(0, 0, 0, 0)
        workspace_layout.setSpacing(14)
        workspace_layout.addWidget(self.pages, 1)
        self.ai_panel = self.create_ai_assistant_panel()
        self.ai_panel.hide()
        workspace_layout.addWidget(self.ai_panel)
        content_layout.addLayout(workspace_layout, 1)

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
    def toggle_sidebar(self):
        """Hide or restore the left navigation panel."""
        is_visible = self.sidebar.isVisible()
        self.sidebar.setVisible(not is_visible)
        if not is_visible:
            self.sidebar.setFixedWidth(230)
            self.sidebar_toggle_button.setToolTip("Hide navigation sidebar")
        else:
            self.sidebar_toggle_button.setToolTip("Show navigation sidebar")

    def update_topbar_clock(self):
        """Update the clock only while its QLabel is still a live Qt object."""
        timer = getattr(self, "topbar_clock_timer", None)
        clock_label = getattr(self, "topbar_datetime", None)

        # Qt may already have deleted the label while a timer event is queued.
        if clock_label is None or not is_qt_object_valid(clock_label):
            if timer is not None and is_qt_object_valid(timer):
                timer.stop()
            return

        now = QDateTime.currentDateTime()
        try:
            clock_label.setText(
                now.toString("dddd, MMM d, yyyy") + "\n" +
                now.toString("hh:mm AP")
            )
        except RuntimeError:
            # Stop any pending updates if the underlying C++ QLabel was deleted.
            if timer is not None and is_qt_object_valid(timer):
                timer.stop()

    def closeEvent(self, event):
        """Stop UI timers before the dashboard widgets are destroyed."""
        for timer_name in ("topbar_clock_timer", "auto_scan_timer"):
            timer = getattr(self, timer_name, None)
            if timer is not None and is_qt_object_valid(timer):
                timer.stop()

        worker = getattr(self, "scan_worker", None)
        if worker is not None and worker.isRunning():
            worker.quit()
            worker.wait(1500)

        super().closeEvent(event)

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
        if hasattr(self, "topbar_clock_timer") and is_qt_object_valid(self.topbar_clock_timer):
            self.topbar_clock_timer.stop()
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
        self.update_ai_suggestions(index)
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

    def show_details_dialog(self, window_title, fields, note_title=None, note_text=None):
        """Show network and alert details in the standard navy project dialog."""
        dialog = QDialog(self)
        dialog.setWindowTitle(window_title)
        dialog.setMinimumWidth(570)
        dialog.setStyleSheet("""
            QDialog {
                background-color: #061529;
                color: #D7E7F5;
            }
            QLabel {
                background: transparent;
                color: #D7E7F5;
                border: none;
                font-family: "Segoe UI";
                font-size: 11pt;
            }
            QPushButton {
                background-color: #087ED8;
                color: #FFFFFF;
                border: 1px solid #19D7FF;
                border-radius: 7px;
                padding: 8px 14px;
                font-family: "Segoe UI";
                font-size: 11pt;
            }
            QPushButton:hover {
                background-color: #0A9AE8;
            }
        """)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(17, 16, 17, 16)
        layout.setSpacing(9)

        for label_text, value in fields:
            row = QHBoxLayout()
            row.setSpacing(8)
            label = QLabel(f"{label_text}:")
            label.setStyleSheet("color:#19D7FF;font-weight:700;background:transparent;")
            label.setMinimumWidth(142)
            value_label = QLabel(str(value if value not in (None, "") else "—"))
            value_label.setWordWrap(True)
            value_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            row.addWidget(label, 0, Qt.AlignTop)
            row.addWidget(value_label, 1)
            layout.addLayout(row)

        if note_title and note_text:
            layout.addSpacing(5)
            note_heading = QLabel(note_title + ":")
            note_heading.setStyleSheet("color:#19D7FF;font-weight:700;background:transparent;")
            layout.addWidget(note_heading)
            note_label = QLabel(note_text)
            note_label.setWordWrap(True)
            note_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            layout.addWidget(note_label)

        close_button = QPushButton("Close")
        close_button.setMinimumHeight(51)
        close_button.clicked.connect(dialog.accept)
        layout.addWidget(close_button)
        dialog.exec()

    def show_scan_network_details(self, network):
        details = [
            ("SSID", network.get("ssid", "Hidden network")),
            ("BSSID", network.get("bssid", "—")),
            ("Signal Strength", f"{network.get('signal', '—')}%"),
            ("Channel", network.get("channel", "—")),
            ("Security", network.get("security", "Not reported by scanner")),
            ("Status", network.get("status", "Unknown")),
            ("Last Seen", network.get("last_seen", getattr(self, "last_scan_time", "—"))),
        ]
        self.show_details_dialog("Access Point Details", details)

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
        # Scroll the complete page vertically, not just the table.
        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        page_scroll = QScrollArea()
        page_scroll.setWidgetResizable(True)
        page_scroll.setFrameShape(QFrame.NoFrame)
        page_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        page_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        page_scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollBar:vertical {
                background: #041326; width: 11px; margin: 2px;
                border-radius: 5px;
            }
            QScrollBar::handle:vertical {
                background: #17618A; min-height: 35px; border-radius: 5px;
            }
            QScrollBar::handle:vertical:hover { background: #159BD0; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)

        page_content = QWidget()
        page_content.setMinimumWidth(0)
        outer = QVBoxLayout(page_content)
        outer.setContentsMargins(18, 12, 18, 20)
        outer.setSpacing(16)

        page_scroll.setWidget(page_content)
        page_layout.addWidget(page_scroll)

        # -------------------- Summary cards --------------------
        stats_row = QHBoxLayout()
        stats_row.setSpacing(14)
        self.trusted_stat_labels = {}

        def make_stat(title, key, icon, accent):
            card = QFrame()
            card.setMinimumHeight(82)
            card.setStyleSheet(
                f"QFrame{{background:#071D33;border:1px solid {accent};border-radius:12px;}}"
            )
            layout = QHBoxLayout(card)
            layout.setContentsMargins(16, 10, 16, 10)
            icon_label = QLabel()
            icon_label.setFixedSize(48, 48)
            icon_label.setAlignment(Qt.AlignCenter)
            icon_label.setPixmap(qta.icon(icon, color=accent).pixmap(QSize(25, 25)))
            icon_label.setStyleSheet(
                "QLabel{background:#0B3852;border:none;border-radius:24px;}"
            )
            text_col = QVBoxLayout()
            number = QLabel("0")
            number.setStyleSheet("color:#FFFFFF;font-size:23px;font-weight:700;border:none;background:transparent;")
            caption = QLabel(title)
            caption.setStyleSheet("color:#C6D9E8;font-size:11px;border:none;background:transparent;")
            text_col.addWidget(number)
            text_col.addWidget(caption)
            layout.addWidget(icon_label)
            layout.addLayout(text_col)
            layout.addStretch()
            self.trusted_stat_labels[key] = number
            return card

        stats_row.addWidget(make_stat("Authorized Access Points", "total", "fa5s.shield-alt", "#00CFA8"), 1)
        stats_row.addWidget(make_stat("Home Networks", "home", "fa5s.home", "#168FE0"), 1)
        stats_row.addWidget(make_stat("Office Networks", "office", "fa5s.building", "#168FE0"), 1)
        outer.addLayout(stats_row)

        # -------------------- Registration and information --------------------
        top = QHBoxLayout()
        top.setSpacing(14)

        form_card = QFrame()
        form_card.setMinimumHeight(310)
        form_card.setStyleSheet("QFrame{background:#071B30;border:1px solid #155078;border-radius:12px;}")
        form_layout = QVBoxLayout(form_card)
        form_layout.setContentsMargins(18, 14, 18, 14)
        form_layout.setSpacing(9)

        form_title = QLabel("＋  Add New Trusted Network")
        form_title.setStyleSheet("color:#FFFFFF;font-size:16px;font-weight:700;border:none;background:transparent;")
        form_hint = QLabel("Register an authorized access point (AP) to the trusted list.")
        form_hint.setStyleSheet("color:#8CAFC9;border:none;background:transparent;font-size:11px;")
        form_layout.addWidget(form_title)
        form_layout.addWidget(form_hint)

        fields = QGridLayout()
        fields.setHorizontalSpacing(14)
        fields.setVerticalSpacing(8)
        fields.setColumnStretch(0, 1)
        fields.setColumnStretch(1, 1)

        label_style = "color:#D6E8F5;font-size:11px;border:none;background:transparent;"
        input_style = ("QLineEdit,QComboBox{background:#061529;color:#EAF5FF;border:1px solid #174365;"
                       "border-radius:6px;padding:7px;min-height:20px;} "
                       "QLineEdit:focus,QComboBox:focus{border:1px solid #19D7FF;} "
                       "QComboBox QAbstractItemView{background:#071B30;color:#EAF5FF;selection-background-color:#087ED8;}")

        self.trusted_ssid_input = QLineEdit()
        self.trusted_ssid_input.setPlaceholderText("e.g., Office Wi-Fi")
        self.trusted_bssid_input = QLineEdit()
        self.trusted_bssid_input.setPlaceholderText("e.g., F4:91:1E:35:84:00")
        self.trusted_type_input = QComboBox()
        self.trusted_type_input.addItems(["Home", "Office", "Public", "Other"])
        self.trusted_reason_input = QLineEdit()
        self.trusted_reason_input.setPlaceholderText("e.g., Main office access point")
        self.trusted_description_input = QLineEdit()
        self.trusted_description_input.setPlaceholderText("Optional notes")

        fields_data = [
            (0, 0, "SSID (Network Name)", self.trusted_ssid_input),
            (0, 1, "BSSID (MAC Address)", self.trusted_bssid_input),
            (2, 0, "Network Type", self.trusted_type_input),
            (2, 1, "Reason for Approval", self.trusted_reason_input),
        ]
        for row, col, caption, widget in fields_data:
            label = QLabel(caption)
            label.setStyleSheet(label_style)
            widget.setMinimumHeight(38)
            widget.setStyleSheet(input_style)
            fields.addWidget(label, row, col)
            fields.addWidget(widget, row + 1, col)

        desc_label = QLabel("Description (Optional)")
        desc_label.setStyleSheet(label_style)
        self.trusted_description_input.setMinimumHeight(38)
        self.trusted_description_input.setStyleSheet(input_style)
        fields.addWidget(desc_label, 4, 0, 1, 2)
        fields.addWidget(self.trusted_description_input, 5, 0, 1, 2)
        form_layout.addLayout(fields)

        self.trusted_add_button = QPushButton("＋  Add to Trusted List")
        self.trusted_add_button.setMinimumHeight(42)
        self.trusted_add_button.setCursor(Qt.PointingHandCursor)
        self.trusted_add_button.setStyleSheet("QPushButton{background:#078ED8;color:white;border:1px solid #19D7FF;border-radius:7px;font-weight:bold;padding:8px;} QPushButton:hover{background:#0AA4E8;}")
        self.trusted_add_button.clicked.connect(self.add_trusted_from_form)
        form_layout.addWidget(self.trusted_add_button)
        top.addWidget(form_card, 3)

        # Selected network details card
        info_card = QFrame()
        info_card.setMinimumHeight(310)
        info_card.setStyleSheet("QFrame{background:#071B30;border:1px solid #087EAA;border-radius:12px;}")
        info_layout = QVBoxLayout(info_card)
        info_layout.setContentsMargins(18, 14, 18, 14)
        info_layout.setSpacing(7)
        info_title = QLabel("ⓘ  Network Information")
        info_title.setStyleSheet("color:#FFFFFF;font-size:16px;font-weight:700;border:none;background:transparent;")
        info_sub = QLabel("Select a network from the table to view its details.")
        info_sub.setStyleSheet("color:#8CAFC9;border:none;background:transparent;font-size:11px;")
        info_layout.addWidget(info_title)
        info_layout.addWidget(info_sub)
        info_layout.setSpacing(9)
        self.trusted_info_labels = {}
        for key, caption in (("ssid", "SSID"), ("bssid", "BSSID"), ("network_type", "Network Type"), ("approval_reason", "Reason for Approval"), ("description", "Description"), ("added_at", "Added At"), ("updated_at", "Last Updated")):
            line = QHBoxLayout()
            line.setSpacing(12)
            line.setContentsMargins(0, 3, 0, 3)
            name = QLabel(caption)
            name.setFixedWidth(118)
            name.setStyleSheet("color:#A9C5DA;border:none;background:transparent;font-size:11px;")
            value = QLabel("—")
            value.setWordWrap(True)
            value.setMinimumHeight(22)
            value.setTextInteractionFlags(Qt.TextSelectableByMouse)
            value.setStyleSheet("color:#FFFFFF;border:none;background:transparent;font-size:11px;padding:2px 0;")
            line.addWidget(name)
            line.addWidget(value, 1)
            info_layout.addLayout(line)
            self.trusted_info_labels[key] = value

        action_row = QHBoxLayout()
        self.trusted_edit_button = QPushButton("✎  Edit Selected")
        self.trusted_remove_button = QPushButton("▤  Remove Selected")
        for button in (self.trusted_edit_button, self.trusted_remove_button):
            button.setEnabled(False)
            button.setCursor(Qt.PointingHandCursor)
            button.setStyleSheet("QPushButton{background:#0A2A45;color:#D9F3FF;border:1px solid #17608A;border-radius:6px;padding:7px;font-weight:bold;font-size:10px;} QPushButton:hover{background:#10446A;}")
        self.trusted_edit_button.clicked.connect(self.edit_selected_trusted)
        self.trusted_remove_button.clicked.connect(self.remove_selected_trusted)
        action_row.addWidget(self.trusted_edit_button)
        action_row.addWidget(self.trusted_remove_button)
        info_layout.addLayout(action_row)
        top.addWidget(info_card, 2)
        outer.addLayout(top)

        # -------------------- Authorized AP table --------------------
        table_header = QHBoxLayout()
        table_heading = QLabel("☷  Authorized Access Points")
        table_heading.setStyleSheet("color:#FFFFFF;font-size:16px;font-weight:700;background:transparent;")
        table_header.addWidget(table_heading)
        table_header.addStretch()
        self.trusted_import_button = QPushButton("⇩  Import CSV")
        self.trusted_export_button = QPushButton("⇧  Export CSV")
        for button in (self.trusted_import_button, self.trusted_export_button):
            button.setCursor(Qt.PointingHandCursor)
            button.setStyleSheet("QPushButton{background:#08243D;color:#C9EFFF;border:1px solid #17608A;border-radius:7px;padding:7px 12px;font-weight:bold;} QPushButton:hover{background:#10446A;}")
        self.trusted_import_button.clicked.connect(self.import_trusted_csv)
        self.trusted_export_button.clicked.connect(self.export_trusted_csv)
        table_header.addWidget(self.trusted_import_button)
        table_header.addWidget(self.trusted_export_button)
        outer.addLayout(table_header)

        self.trusted_table = self.create_table(["SSID", "BSSID", "Network Type", "Description", "Added At"])
        self.trusted_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.trusted_table.setSelectionMode(QTableWidget.SingleSelection)
        self.trusted_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.trusted_table.setAlternatingRowColors(True)
        self.trusted_table.setMinimumHeight(280)
        self.trusted_table.setMaximumHeight(16777215)
        self.trusted_table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.trusted_table.verticalHeader().setDefaultSectionSize(42)
        self.trusted_table.itemSelectionChanged.connect(self.show_selected_trusted_details)
        self.trusted_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        outer.addWidget(self.trusted_table, 0)
        return page

    def import_trusted_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import Trusted Networks", "", "CSV Files (*.csv)")
        if not path:
            return
        added = 0
        skipped = 0
        try:
            with open(path, "r", newline="", encoding="utf-8-sig") as file:
                reader = csv.DictReader(file)
                for row in reader:
                    ssid = (row.get("SSID") or row.get("ssid") or "").strip()
                    bssid = (row.get("BSSID") or row.get("bssid") or "").strip()
                    network_type = (row.get("Network Type") or row.get("network_type") or "Other").strip()
                    description = (row.get("Description") or row.get("description") or "").strip()
                    reason = (row.get("Reason for Approval") or row.get("approval_reason") or "").strip()
                    if ssid and re.fullmatch(r"[0-9A-Fa-f]{2}([:-][0-9A-Fa-f]{2}){5}", bssid):
                        if self.database.add_trusted_network(ssid, bssid, description, network_type, reason):
                            added += 1
                        else:
                            skipped += 1
                    else:
                        skipped += 1
            self.refresh_trusted()
            self.refresh_dashboard()
            QMessageBox.information(self, "Import Complete", f"Added: {added}\nSkipped: {skipped}")
        except Exception as error:
            QMessageBox.critical(self, "Import Failed", str(error))

    def export_trusted_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export Trusted Networks", "trusted_networks.csv", "CSV Files (*.csv)")
        if not path:
            return
        try:
            rows = self.database.get_trusted_networks()
            with open(path, "w", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file)
                writer.writerow(["SSID", "BSSID", "Network Type", "Reason for Approval", "Description", "Added At", "Last Updated"])
                for network in rows:
                    writer.writerow([network["ssid"], network["bssid"], network["network_type"], network["approval_reason"], network["description"], network["added_at"], network["updated_at"]])
            QMessageBox.information(self, "Export Complete", f"Exported {len(rows)} trusted networks.")
        except Exception as error:
            QMessageBox.critical(self, "Export Failed", str(error))

    def add_trusted_from_form(self):
        ssid = self.trusted_ssid_input.text().strip()
        bssid = self.trusted_bssid_input.text().strip()
        network_type = self.trusted_type_input.currentText()
        reason = self.trusted_reason_input.text().strip()
        description = self.trusted_description_input.text().strip()
        if not ssid or not bssid:
            QMessageBox.warning(self, "Missing Information", "Please enter both SSID and BSSID.")
            return
        if not re.fullmatch(r"[0-9A-Fa-f]{2}([:-][0-9A-Fa-f]{2}){5}", bssid):
            QMessageBox.warning(self, "Invalid BSSID", "Enter a valid MAC/BSSID, for example AA:BB:CC:11:22:33.")
            return
        if not self.database.add_trusted_network(ssid, bssid, description, network_type, reason):
            QMessageBox.warning(self, "Network Exists", "This BSSID is already in the trusted list.")
            return
        for widget in (self.trusted_ssid_input, self.trusted_bssid_input, self.trusted_reason_input, self.trusted_description_input):
            widget.clear()
        self.trusted_type_input.setCurrentIndex(0)
        self.refresh_trusted()
        self.refresh_dashboard()
        QMessageBox.information(self, "Network Added", "Trusted network added successfully.")

    def show_selected_trusted_details(self):
        row = self.trusted_table.currentRow()
        if row < 0:
            self.trusted_edit_button.setEnabled(False)
            self.trusted_remove_button.setEnabled(False)
            return
        network_id_item = self.trusted_table.item(row, 0)
        network_id = network_id_item.data(Qt.UserRole) if network_id_item else None
        if network_id is None:
            return
        network = self.database.get_trusted_network_by_id(network_id)
        if not network:
            return
        for key in self.trusted_info_labels:
            raw_value = network[key]
            display_value = str(raw_value or "—")
            if key in ("added_at", "updated_at") and raw_value:
                # Separate date and time visually to prevent the two rows
                # from looking cramped in the information panel.
                display_value = str(raw_value).replace("T", "   ")
            self.trusted_info_labels[key].setText(display_value)
        self.trusted_edit_button.setEnabled(True)
        self.trusted_remove_button.setEnabled(True)

    def edit_selected_trusted(self):
        row = self.trusted_table.currentRow()
        if row < 0:
            return
        item = self.trusted_table.item(row, 0)
        network_id = item.data(Qt.UserRole) if item else None
        network = self.database.get_trusted_network_by_id(network_id) if network_id else None
        if not network:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Edit Trusted Network")
        dialog.setMinimumWidth(420)
        dialog.setStyleSheet("QDialog{background:#061529;color:#FFFFFF;} QLabel{color:#D7E7F5;} QLineEdit,QComboBox{background:#07182D;color:#FFFFFF;border:1px solid #245273;border-radius:6px;padding:8px;} QPushButton{background:#087ED8;color:white;border:1px solid #19D7FF;border-radius:7px;padding:9px;font-weight:bold;}")
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        ssid = QLineEdit(network["ssid"])
        bssid = QLineEdit(network["bssid"])
        kind = QComboBox(); kind.addItems(["Home", "Office", "Public", "Other"]); kind.setCurrentText(network["network_type"] or "Other")
        reason = QLineEdit(network["approval_reason"] or "")
        description = QLineEdit(network["description"] or "")
        for label, widget in (("SSID:", ssid), ("BSSID:", bssid), ("Network Type:", kind), ("Reason for Approval:", reason), ("Description:", description)):
            form.addRow(label, widget)
        layout.addLayout(form)
        save = QPushButton("Save Changes")
        save.clicked.connect(lambda: self._save_trusted_edit(dialog, network_id, ssid.text(), bssid.text(), kind.currentText(), reason.text(), description.text()))
        layout.addWidget(save)
        dialog.exec()

    def _save_trusted_edit(self, dialog, network_id, ssid, bssid, network_type, reason, description):
        if not ssid.strip() or not re.fullmatch(r"[0-9A-Fa-f]{2}([:-][0-9A-Fa-f]{2}){5}", bssid.strip()):
            QMessageBox.warning(self, "Invalid Information", "Enter a network name and a valid BSSID.")
            return
        success = self.database.update_trusted_network(network_id, ssid, bssid, description, network_type, reason)
        if not success:
            QMessageBox.warning(self, "Update Failed", "The BSSID may already belong to another trusted network.")
            return
        dialog.accept()
        self.refresh_trusted()
        self.refresh_dashboard()

    def remove_selected_trusted(self):
        row = self.trusted_table.currentRow()
        if row < 0:
            return
        item = self.trusted_table.item(row, 0)
        network_id = item.data(Qt.UserRole) if item else None
        network = self.database.get_trusted_network_by_id(network_id) if network_id else None
        if not network:
            return
        answer = QMessageBox.question(self, "Remove Trusted Network", f"Remove {network['ssid']} from the trusted list?\nIt may be classified as suspicious in the next scan.", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return
        if self.database.remove_trusted_network(network["bssid"]):
            self.refresh_trusted()
            self.refresh_dashboard()

    # ======================================================
    # ALERT PAGE
    # ======================================================
    def create_alerts_page(self):
        page = QWidget()
        page.setStyleSheet("background-color:#020B18;")
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setStyleSheet("""
            QScrollArea { background:#020B18; border:none; }
            QScrollBar:vertical { background:#061529; width:10px; margin:2px; }
            QScrollBar::handle:vertical { background:#245273; min-height:28px; border-radius:5px; }
            QScrollBar::handle:vertical:hover { background:#19D7FF; }
        """)

        content = QWidget()
        content.setStyleSheet("background:#020B18;")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(8, 5, 8, 12)
        layout.setSpacing(10)

        # Keep only the shared page heading: "Security Alerts".
        # Do not add a second in-page "Alerts" heading or icon row.

        # Summary cards start immediately below the shared heading.
        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.alert_total_card = self.create_alert_stat_card("Total Alerts", "0", "Suspicious networks detected", "#FF5570", "fa5s.exclamation-triangle")
        self.alert_new_card = self.create_alert_stat_card("New Alerts", "0", "Require immediate review", "#FF5570", "fa5s.exclamation-circle")
        self.alert_review_card = self.create_alert_stat_card("Under Review", "0", "Being investigated", "#E7BD28", "fa5s.hourglass-half")
        self.alert_resolved_card = self.create_alert_stat_card("Resolved", "0", "No further action required", "#21D6A0", "fa5s.check-circle")
        for card in (self.alert_total_card, self.alert_new_card, self.alert_review_card, self.alert_resolved_card):
            cards.addWidget(card)
        layout.addLayout(cards)

        # Alerts table panel
        table_panel = QFrame()
        table_panel.setObjectName("alertsTablePanel")
        table_panel.setStyleSheet("""
            QFrame#alertsTablePanel { background:#04152B; border:1px solid #145078; border-radius:11px; }
        """)
        table_layout = QVBoxLayout(table_panel)
        table_layout.setContentsMargins(10, 9, 10, 8)
        table_layout.setSpacing(8)

        toolbar = QHBoxLayout()
        section_icon = QLabel()
        section_icon.setPixmap(qta.icon("fa5s.list", color="#19D7FF").pixmap(18, 18))
        toolbar.addWidget(section_icon)
        section_title = QLabel("Recent Alerts")
        section_title.setStyleSheet("color:#EAF4FF;font-size:13px;font-weight:800;background:transparent;border:none;")
        toolbar.addWidget(section_title)
        toolbar.addStretch()

        self.alert_status_filter = QComboBox()
        self.alert_status_filter.addItems(["All Statuses", "New", "Under Review", "Resolved"])
        self.alert_status_filter.setMinimumWidth(112)
        self.alert_date_filter = QComboBox()
        self.alert_date_filter.addItems(["All Time", "Last 7 Days", "Last 30 Days"])
        self.alert_date_filter.setMinimumWidth(112)
        self.alert_search = QLineEdit()
        self.alert_search.setPlaceholderText("Search alerts...")
        self.alert_search.setClearButtonEnabled(True)
        self.alert_search.setMinimumWidth(165)
        self.alert_search.setMaximumWidth(220)
        for control in (self.alert_status_filter, self.alert_date_filter):
            control.setMinimumHeight(31)
            control.setStyleSheet("QComboBox{background:#071B34;color:#D7E7F5;border:1px solid #245273;border-radius:6px;padding:4px 7px;} QComboBox QAbstractItemView{background:#071B34;color:#D7E7F5;selection-background-color:#0C4267;}")
            control.currentTextChanged.connect(self.apply_alert_filters)
            toolbar.addWidget(control)
        self.alert_search.setMinimumHeight(31)
        self.alert_search.setStyleSheet("QLineEdit{background:#071B34;color:#EAF4FF;border:1px solid #245273;border-radius:15px;padding:5px 10px;} QLineEdit:focus{border:1px solid #19D7FF;}")
        self.alert_search.textChanged.connect(self.apply_alert_filters)
        toolbar.addWidget(self.alert_search)
        table_layout.addLayout(toolbar)

        self.alerts_table = self.create_table(
            ["#", "SSID", "BSSID (MAC Address)", "Signal", "Type", "Risk Level", "Detected At", "Status", "Action"]
        )
        self.alerts_table.setMinimumHeight(220)
        self.alerts_table.setMaximumHeight(260)
        self.alerts_table.verticalHeader().setDefaultSectionSize(34)
        header = self.alerts_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        for col, width in ((0, 35), (3, 65), (5, 75), (7, 65), (8, 72)):
            header.setSectionResizeMode(col, QHeaderView.Fixed)
            self.alerts_table.setColumnWidth(col, width)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(6, QHeaderView.Stretch)
        self.alerts_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.alerts_table.setSelectionMode(QTableWidget.SingleSelection)
        self.alerts_table.setStyleSheet(self.alerts_table.styleSheet() + """
            QTableWidget::item:selected {
                background-color: #104466;
                color: #F2F8FF;
            }
            QTableWidget::item:hover {
                background-color: #0B2A45;
            }
        """)
        self.alerts_table.itemSelectionChanged.connect(self.on_alert_selected)
        table_layout.addWidget(self.alerts_table)

        table_footer = QHBoxLayout()
        self.alerts_count_label = QLabel("Showing 0 alerts")
        self.alerts_count_label.setStyleSheet("color:#9AB1C9;font-size:9pt;background:transparent;border:none;")
        table_footer.addWidget(self.alerts_count_label)
        table_footer.addStretch()
        self.alerts_prev_button = QPushButton("‹")
        self.alerts_page_label = QLabel("1")
        self.alerts_next_button = QPushButton("›")
        for button in (self.alerts_prev_button, self.alerts_next_button):
            button.setFixedSize(29, 27)
            button.setCursor(Qt.PointingHandCursor)
            button.setStyleSheet("QPushButton{background:#09223C;color:#D7E7F5;border:1px solid #245273;border-radius:6px;font-size:16px;} QPushButton:hover{background:#0C4267;}")
        self.alerts_page_label.setFixedSize(28, 27)
        self.alerts_page_label.setAlignment(Qt.AlignCenter)
        self.alerts_page_label.setStyleSheet("background:#087ED8;color:white;border-radius:6px;font-weight:bold;")
        self.alerts_prev_button.clicked.connect(lambda: self.change_alert_page(-1))
        self.alerts_next_button.clicked.connect(lambda: self.change_alert_page(1))
        table_footer.addWidget(self.alerts_prev_button)
        table_footer.addWidget(self.alerts_page_label)
        table_footer.addWidget(self.alerts_next_button)
        table_layout.addLayout(table_footer)
        # Use the full available width for the alerts table.
        # Details are placed underneath to prevent clipped columns on smaller windows.
        layout.addWidget(table_panel)

        # Selected alert details: network facts + AI helper + signal level.
        details_panel = QFrame()
        details_panel.setObjectName("alertDetailsPanel")
        details_panel.setStyleSheet("QFrame#alertDetailsPanel{background:#04152B;border:1px solid #145078;border-radius:11px;}")
        details_layout = QVBoxLayout(details_panel)
        details_layout.setContentsMargins(12, 9, 12, 10)
        details_layout.setSpacing(8)
        details_heading = QHBoxLayout()
        details_icon = QLabel()
        details_icon.setPixmap(qta.icon("fa5s.exclamation-triangle", color="#FF6378").pixmap(17, 17))
        details_heading.addWidget(details_icon)
        details_title = QLabel("Alert Details")
        details_title.setStyleSheet("color:#F1F7FF;font-size:12px;font-weight:800;background:transparent;border:none;")
        details_heading.addWidget(details_title)
        details_heading.addStretch()
        details_layout.addLayout(details_heading)

        detail_columns = QHBoxLayout()
        detail_columns.setSpacing(12)

        # Network information column
        network_box = QFrame()
        network_box.setStyleSheet("QFrame{background:transparent;border:none;}")
        network_layout = QVBoxLayout(network_box)
        network_layout.setContentsMargins(0, 0, 0, 0)
        network_layout.setSpacing(4)
        network_title = QLabel("ⓘ  Network Information")
        network_title.setStyleSheet("color:#C7DDF0;font-size:10px;font-weight:800;background:transparent;border:none;")
        network_layout.addWidget(network_title)
        self.alert_detail_labels = {}
        for key, label_text in (
            ("ssid", "SSID"),
            ("bssid", "BSSID"),
            ("signal", "Signal Strength"),
            ("channel", "Channel"),
            ("security", "Security"),
            ("created_at", "Detected At"),
            ("status", "Status"),
            ("risk", "Risk Level"),
        ):
            row = QHBoxLayout()
            name_label = QLabel(label_text + ":")
            name_label.setFixedWidth(92)
            name_label.setStyleSheet("color:#8EA8C1;font-size:9px;background:transparent;border:none;")
            value_label = QLabel("—")
            value_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            value_label.setWordWrap(True)
            value_label.setStyleSheet("color:#DCEAF6;font-size:9px;background:transparent;border:none;")
            row.addWidget(name_label)
            row.addWidget(value_label, 1)
            network_layout.addLayout(row)
            self.alert_detail_labels[key] = value_label
        detail_columns.addWidget(network_box, 4)

        separator1 = QFrame()
        separator1.setFrameShape(QFrame.VLine)
        separator1.setStyleSheet("color:#17415F;")
        detail_columns.addWidget(separator1)

        # AI assistant prompt instead of the former reason/recommendation text.
        ai_box = QFrame()
        ai_box.setStyleSheet("QFrame{background:transparent;border:none;}")
        ai_layout = QVBoxLayout(ai_box)
        ai_layout.setContentsMargins(2, 0, 2, 0)
        ai_layout.setSpacing(8)
        ai_title_row = QHBoxLayout()
        ai_icon = QLabel()
        ai_icon.setPixmap(qta.icon("fa5s.robot", color="#19D7FF").pixmap(18, 18))
        ai_title_row.addWidget(ai_icon)
        ai_title = QLabel("AI Security Assistant")
        ai_title.setStyleSheet("color:#C7DDF0;font-size:10px;font-weight:800;background:transparent;border:none;")
        ai_title_row.addWidget(ai_title)
        ai_layout.addLayout(ai_title_row)
        ai_description = QLabel("Want to understand why this alert was generated or what to check next?")
        ai_description.setWordWrap(True)
        ai_description.setStyleSheet("color:#AFC5D8;font-size:10px;background:transparent;border:none;")
        ai_layout.addWidget(ai_description)
        self.alert_ask_ai_button = QPushButton("  Ask AI About This Alert")
        self.alert_ask_ai_button.setMinimumHeight(35)
        self.alert_ask_ai_button.setCursor(Qt.PointingHandCursor)
        self.alert_ask_ai_button.setIcon(qta.icon("fa5s.robot", color="#FFFFFF"))
        self.alert_ask_ai_button.setStyleSheet("QPushButton{background:#073B5B;color:#EAF7FF;border:1px solid #159BC5;border-radius:7px;padding:7px 10px;font-weight:700;} QPushButton:hover{background:#0A5276;}")
        self.alert_ask_ai_button.clicked.connect(self.ask_ai_about_selected_alert)
        ai_layout.addWidget(self.alert_ask_ai_button)
        ai_layout.addStretch()
        detail_columns.addWidget(ai_box, 4)

        separator2 = QFrame()
        separator2.setFrameShape(QFrame.VLine)
        separator2.setStyleSheet("color:#17415F;")
        detail_columns.addWidget(separator2)

        # Signal strength column
        signal_box = QFrame()
        signal_box.setStyleSheet("QFrame{background:transparent;border:none;}")
        signal_layout = QVBoxLayout(signal_box)
        signal_layout.setContentsMargins(0, 0, 0, 0)
        signal_layout.setSpacing(8)
        signal_title = QLabel("⌁  Signal Strength")
        signal_title.setStyleSheet("color:#C7DDF0;font-size:10px;font-weight:800;background:transparent;border:none;")
        signal_layout.addWidget(signal_title)
        self.alert_signal_value = QLabel("—")
        self.alert_signal_value.setAlignment(Qt.AlignCenter)
        self.alert_signal_value.setStyleSheet("color:#F2F7FF;font-size:22px;font-weight:800;background:transparent;border:none;")
        signal_layout.addWidget(self.alert_signal_value)
        self.alert_signal_bar = QProgressBar()
        self.alert_signal_bar.setRange(0, 100)
        self.alert_signal_bar.setTextVisible(False)
        self.alert_signal_bar.setFixedHeight(12)
        self.alert_signal_bar.setStyleSheet("QProgressBar{background:#102A43;border:1px solid #1B4969;border-radius:6px;} QProgressBar::chunk{background:#FF5570;border-radius:5px;}")
        signal_layout.addWidget(self.alert_signal_bar)
        self.alert_signal_status = QLabel("No alert selected")
        self.alert_signal_status.setAlignment(Qt.AlignCenter)
        self.alert_signal_status.setStyleSheet("color:#9AB1C9;font-size:9px;background:transparent;border:none;")
        signal_layout.addWidget(self.alert_signal_status)
        signal_layout.addStretch()
        detail_columns.addWidget(signal_box, 2)
        details_layout.addLayout(detail_columns)

        action_row = QHBoxLayout()
        action_row.addStretch()
        self.alert_resolve_button = QPushButton("  Mark as Resolved")
        self.alert_resolve_button.setIcon(qta.icon("fa5s.check", color="#FFFFFF"))
        self.alert_export_button = QPushButton("  Export Alert")
        self.alert_export_button.setIcon(qta.icon("fa5s.download", color="#FFFFFF"))
        for button in (self.alert_resolve_button, self.alert_export_button):
            button.setMinimumHeight(34)
            button.setCursor(Qt.PointingHandCursor)
        self.alert_resolve_button.setStyleSheet("QPushButton{background:#063D36;color:#DFFFF5;border:1px solid #13B98C;border-radius:6px;padding:7px 12px;font-weight:700;} QPushButton:hover{background:#07594B;}")
        self.alert_export_button.setStyleSheet("QPushButton{background:#09223C;color:#D7E7F5;border:1px solid #245273;border-radius:6px;padding:7px 12px;font-weight:700;} QPushButton:hover{background:#0C4267;}")
        self.alert_resolve_button.clicked.connect(self.resolve_selected_alert)
        self.alert_export_button.clicked.connect(
            lambda checked=False: self.export_selected_alert()
        )
        action_row.addWidget(self.alert_resolve_button)
        action_row.addWidget(self.alert_export_button)
        details_layout.addLayout(action_row)
        layout.addWidget(details_panel)

        # Let the table use the full page width and keep all columns readable.
        table_panel.setMinimumWidth(0)
        details_panel.setMinimumWidth(0)
        self.alerts_table.setMinimumHeight(270)
        self.alerts_table.setMaximumHeight(320)

        self.alert_rows_cache = []
        self.alert_filtered_rows = []
        self.alert_current_page = 0
        self.alert_page_size = 5
        self.selected_alert = None
        scroll.setWidget(content)
        page_layout.addWidget(scroll)
        return page

    def create_alert_stat_card(self, title, value, description, accent, icon_name):
        card = QFrame()
        card.setMinimumHeight(58)
        card.setStyleSheet(f"QFrame{{background:#081B30;border:1px solid {accent};border-radius:9px;}}")
        row = QHBoxLayout(card)
        row.setContentsMargins(9, 6, 8, 6)
        icon_label = QLabel()
        icon_label.setFixedSize(36, 36)
        icon_label.setAlignment(Qt.AlignCenter)
        # Use explicit dark-tinted fills; Qt treats 8-digit hex colors as
        # ARGB, so appending "22" to a hex color can produce unintended hues.
        icon_backgrounds = {
            "#FF5570": "#3A1C31",
            "#E7BD28": "#382F18",
            "#21D6A0": "#103A36",
        }
        icon_borders = {
            "#FF5570": "#8D354E",
            "#E7BD28": "#80691E",
            "#21D6A0": "#187A62",
        }
        icon_label.setPixmap(qta.icon(icon_name, color=accent).pixmap(19, 19))
        icon_label.setStyleSheet(
            f"background:{icon_backgrounds.get(accent, '#102A43')};"
            f"border:1px solid {icon_borders.get(accent, '#245273')};"
            "border-radius:18px;"
        )
        row.addWidget(icon_label)
        text_layout = QVBoxLayout()
        text_layout.setSpacing(0)
        title_label = QLabel(title)
        title_label.setStyleSheet("color:#E7F0FA;font-size:9px;font-weight:700;background:transparent;border:none;")
        value_label = QLabel(str(value))
        value_label.setObjectName("alertStatValue")
        value_label.setStyleSheet(f"color:{accent};font-size:17px;font-weight:900;background:transparent;border:none;")
        desc_label = QLabel(description)
        desc_label.setStyleSheet("color:#8EA8C1;font-size:8px;background:transparent;border:none;")
        text_layout.addWidget(title_label)
        text_layout.addWidget(value_label)
        text_layout.addWidget(desc_label)
        row.addLayout(text_layout, 1)
        return card

    # ======================================================
    # SETTINGS PAGE
    # ======================================================
    def create_settings_page(self):
        page = QWidget()
        page.setStyleSheet("background-color:#020B18;")
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setStyleSheet("""
            QScrollArea { background:#020B18; border:none; }
            QScrollBar:vertical { background:#041326; width:11px; margin:2px; }
            QScrollBar::handle:vertical { background:#17618A; min-height:35px; border-radius:5px; }
            QScrollBar::handle:vertical:hover { background:#159BD0; }
        """)

        content = QWidget()
        content.setStyleSheet("background:#020B18;")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(12, 8, 12, 18)
        layout.setSpacing(16)

        description = QLabel(
            "Configure system monitoring, notifications, account, and data management."
        )
        description.setStyleSheet("color:#8EA8C1; font-size:12px; background:transparent;")
        layout.addWidget(description)

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(16)

        # Monitoring Settings
        monitoring = self.create_settings_card(
            "Monitoring Settings",
            "Configure Wi-Fi scanning and monitoring options.",
            "fa5s.wifi",
        )
        self.auto_scan_checkbox = QCheckBox("Automatic Scanning")
        self.auto_scan_checkbox.setMinimumHeight(30)
        self.auto_scan_checkbox.setStyleSheet(self.settings_checkbox_style())
        self.auto_scan_checkbox.toggled.connect(self.update_scan_status_label)

        interval_row = QHBoxLayout()
        interval_label = QLabel("Scan Interval")
        interval_label.setStyleSheet("color:#D7E7F5; background:transparent;")
        self.scan_interval_combo = QComboBox()
        self.scan_interval_combo.addItem("30 seconds", 30)
        self.scan_interval_combo.addItem("1 minute", 60)
        self.scan_interval_combo.addItem("5 minutes", 300)
        self.scan_interval_combo.addItem("10 minutes", 600)
        self.scan_interval_combo.setMinimumWidth(170)
        self.scan_interval_combo.setMinimumHeight(34)
        self.scan_interval_combo.setStyleSheet(self.settings_combo_style())
        interval_row.addWidget(interval_label)
        interval_row.addStretch()
        interval_row.addWidget(self.scan_interval_combo)

        status_row = QHBoxLayout()
        status_label = QLabel("Scanning Status")
        status_label.setStyleSheet("color:#D7E7F5; background:transparent;")
        self.scanning_status_label = QLabel()
        self.scanning_status_label.setAlignment(Qt.AlignCenter)
        self.scanning_status_label.setMinimumWidth(112)
        status_row.addWidget(status_label)
        status_row.addStretch()
        status_row.addWidget(self.scanning_status_label)

        monitoring.layout().addWidget(self.auto_scan_checkbox)
        monitoring.layout().addLayout(interval_row)
        monitoring.layout().addLayout(status_row)

        # Notification Settings
        notifications = self.create_settings_card(
            "Notification Settings",
            "Manage system alerts and notifications.",
            "fa5s.bell",
        )
        self.security_alerts_checkbox = QCheckBox(
            "Enable security alert notifications"
        )
        self.alert_sound_checkbox = QCheckBox(
            "Play a sound for suspicious APs"
        )
        for checkbox in (self.security_alerts_checkbox, self.alert_sound_checkbox):
            checkbox.setMinimumHeight(30)
            checkbox.setStyleSheet(self.settings_checkbox_style())
            notifications.layout().addWidget(checkbox)

        # Security & Account
        account = self.create_settings_card(
            "Security & Account",
            "Manage your administrator account information.",
            "fa5s.user-shield",
        )
        account_row = QHBoxLayout()
        username_caption = QLabel("Current Username")
        username_caption.setStyleSheet("color:#D7E7F5; background:transparent;")
        self.account_username_label = QLabel(
            self.login_controller.get_username() or "Unavailable"
        )
        self.account_username_label.setStyleSheet("""
            QLabel {
                color:#EAF4FF; background:#0A223B;
                border:1px solid #245273; border-radius:7px;
                padding:8px 12px; font-weight:600;
            }
        """)
        account_row.addWidget(username_caption)
        account_row.addStretch()
        account_row.addWidget(self.account_username_label)
        account.layout().addLayout(account_row)

        account_buttons = QHBoxLayout()
        change_username_button = QPushButton("Change Username")
        change_password_button = QPushButton("Change Password")
        for button in (change_username_button, change_password_button):
            button.setMinimumHeight(42)
            button.setCursor(Qt.PointingHandCursor)
            button.setStyleSheet(self.settings_button_style())
        change_username_button.clicked.connect(self.open_username_change_dialog)
        change_password_button.clicked.connect(self.open_password_change_dialog)
        account_buttons.addWidget(change_username_button)
        account_buttons.addWidget(change_password_button)
        account.layout().addLayout(account_buttons)

        # Data Management
        data = self.create_settings_card(
            "Data Management",
            "Export records and create a safe database backup.",
            "fa5s.database",
        )
        for label_text, button_text, icon_name, callback in (
            ("Export Detected APs (CSV)", "Export", "fa5s.download", self.export_detected_aps),
            ("Export Alerts (CSV)", "Export", "fa5s.download", self.export_alerts),
            ("Create Database Backup", "Backup", "fa5s.database", self.backup_database),
        ):
            row = QHBoxLayout()
            label = QLabel(label_text)
            label.setStyleSheet("color:#D7E7F5; background:transparent;")
            button = QPushButton(button_text)
            button.setIcon(qta.icon(icon_name, color="#19D7FF"))
            button.setMinimumWidth(112)
            button.setMinimumHeight(38)
            button.setStyleSheet(self.settings_button_style())
            button.clicked.connect(callback)
            row.addWidget(label)
            row.addStretch()
            row.addWidget(button)
            data.layout().addLayout(row)

        # About System
        about = self.create_settings_card(
            "About System",
            "System information and implementation details.",
            "fa5s.info-circle",
        )
        about_grid = QGridLayout()
        about_grid.setHorizontalSpacing(18)
        about_grid.setVerticalSpacing(8)
        about_items = [
            ("System", "Rogue Wi-Fi Access Point Detection System"),
            ("Technologies", "Python, PySide6, SQLite"),
            ("Detection Method", "BSSID Comparison (Monitoring & Trusted List)"),
            ("Version", "1.0"),
        ]
        for column, (heading, value) in enumerate(about_items):
            item_widget = QWidget()
            # Do not paint a separate dark rectangle behind each information
            # cell. Let the About System card background show through.
            item_widget.setAutoFillBackground(False)
            item_widget.setAttribute(Qt.WA_StyledBackground, False)
            item_widget.setAttribute(Qt.WA_TranslucentBackground, True)
            item_widget.setStyleSheet(
                "QWidget { background-color: rgba(0,0,0,0); border: none; }"
            )
            item_layout = QVBoxLayout(item_widget)
            item_layout.setContentsMargins(8, 4, 8, 4)
            item_layout.setSpacing(5)
            heading_label = QLabel(heading)
            heading_label.setStyleSheet(
                "color:#19D7FF; font-weight:700; background-color:rgba(0,0,0,0); border:none;"
            )
            value_label = QLabel(value)
            value_label.setWordWrap(True)
            value_label.setStyleSheet(
                "color:#D7E7F5; background-color:rgba(0,0,0,0); border:none; font-size:11px;"
            )
            item_layout.addWidget(heading_label)
            item_layout.addWidget(value_label)
            column_index = column * 2
            about_grid.addWidget(item_widget, 0, column_index)
            if column < len(about_items) - 1:
                separator = QFrame()
                separator.setFrameShape(QFrame.VLine)
                separator.setStyleSheet("color:#245273;")
                about_grid.addWidget(separator, 0, column_index + 1)
        for about_column in (0, 2, 4, 6):
            about_grid.setColumnStretch(about_column, 1)
        about.layout().addLayout(about_grid)

        grid.addWidget(monitoring, 0, 0)
        grid.addWidget(notifications, 0, 1)
        grid.addWidget(account, 1, 0)
        grid.addWidget(data, 1, 1)
        grid.addWidget(about, 2, 0, 1, 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)

        save_row = QHBoxLayout()
        save_row.addStretch()
        self.save_settings_button = QPushButton("Save Settings")
        self.save_settings_button.setIcon(qta.icon("fa5s.save", color="#041226"))
        self.save_settings_button.setMinimumSize(210, 44)
        self.save_settings_button.setCursor(Qt.PointingHandCursor)
        self.save_settings_button.setStyleSheet("""
            QPushButton {
                background:#19C7E8; color:#041226;
                border:1px solid #42E2FF; border-radius:9px;
                padding:10px 20px; font-weight:800; font-size:12px;
            }
            QPushButton:hover { background:#42DDF5; }
            QPushButton:pressed { background:#0AA6C5; }
        """)
        self.save_settings_button.clicked.connect(self.save_settings)
        save_row.addWidget(self.save_settings_button)
        save_row.addStretch()
        layout.addLayout(save_row)
        layout.addStretch(1)

        scroll.setWidget(content)
        page_layout.addWidget(scroll)
        return page

    def settings_checkbox_style(self):
        return """
            QCheckBox {
                color:#D7E7F5; spacing:10px; background:transparent;
                border:none; padding:4px 0;
            }
            QCheckBox::indicator {
                width:18px; height:18px; border:1px solid #6F8BA5;
                border-radius:5px; background:#07182D;
            }
            QCheckBox::indicator:hover { border:1px solid #19D7FF; }
            QCheckBox::indicator:checked {
                background:#087ED8; border:1px solid #19D7FF;
            }
        """

    def settings_combo_style(self):
        return """
            QComboBox {
                background:#07182D; color:#EAF4FF;
                border:1px solid #245273; border-radius:7px;
                padding:6px 10px;
            }
            QComboBox:hover { border:1px solid #19D7FF; }
            QComboBox QAbstractItemView {
                background:#07182D; color:#EAF4FF;
                selection-background-color:#104466;
                selection-color:#FFFFFF;
                border:1px solid #245273;
            }
        """

    def settings_button_style(self):
        return """
            QPushButton {
                background:#082D4C; color:#D9F2FF;
                border:1px solid #168BC0; border-radius:7px;
                padding:7px 12px; font-weight:700;
            }
            QPushButton:hover { background:#0A4268; }
            QPushButton:pressed { background:#061D34; }
        """

    def create_settings_card(self, heading, subtitle="", icon_name="fa5s.cog"):
        card = QFrame()
        card.setObjectName("settingsCard")
        card.setStyleSheet("""
            QFrame#settingsCard {
                background:#07182D;
                border:1px solid #176087;
                border-radius:13px;
            }
        """)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 13, 16, 14)
        card_layout.setSpacing(9)

        header = QHBoxLayout()
        icon_label = QLabel()
        icon_label.setFixedSize(42, 42)
        icon_label.setAlignment(Qt.AlignCenter)
        icon_label.setStyleSheet(
            "background:#0B3852; border:1px solid #145078; border-radius:10px;"
        )
        icon_label.setPixmap(qta.icon(icon_name, color="#19D7FF").pixmap(25, 25))

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        heading_label = QLabel(heading)
        heading_label.setStyleSheet(
            "color:#FFFFFF; font-size:15px; font-weight:800; background:transparent;"
        )
        title_box.addWidget(heading_label)
        if subtitle:
            subtitle_label = QLabel(subtitle)
            subtitle_label.setWordWrap(True)
            subtitle_label.setStyleSheet(
                "color:#AFC5D8; font-size:10px; background:transparent;"
            )
            title_box.addWidget(subtitle_label)

        header.addWidget(icon_label)
        header.addSpacing(7)
        header.addLayout(title_box, 1)
        card_layout.addLayout(header)

        divider = QFrame()
        divider.setFrameShape(QFrame.HLine)
        divider.setStyleSheet("color:#245273; background:#245273; max-height:1px;")
        card_layout.addWidget(divider)
        return card

    def update_scan_status_label(self, enabled=None):
        if not hasattr(self, "scanning_status_label"):
            return
        is_running = self.auto_scan_timer.isActive()
        if enabled is False:
            is_running = False
        if is_running:
            self.scanning_status_label.setText("●  Running")
            self.scanning_status_label.setStyleSheet(
                "color:#20D99A; background:#052B2A; border:1px solid #087A63;"
                "border-radius:15px; padding:6px 10px; font-weight:700;"
            )
        else:
            self.scanning_status_label.setText("●  Stopped")
            self.scanning_status_label.setStyleSheet(
                "color:#AFC5D8; background:#10243A; border:1px solid #35516B;"
                "border-radius:15px; padding:6px 10px; font-weight:700;"
            )

    def export_detected_aps(self):
        self.export_database_rows(
            self.database.get_detected_aps(),
            "Export Detected Access Points",
            "detected_access_points.csv",
        )

    def export_alerts(self):
        self.export_database_rows(
            self.database.get_alerts(),
            "Export Security Alerts",
            "security_alerts.csv",
        )

    def export_database_rows(self, rows, dialog_title, default_name):
        if not rows:
            QMessageBox.information(self, "No Data", "There are no records to export yet.")
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self, dialog_title, default_name, "CSV Files (*.csv)"
        )
        if not file_path:
            return
        if not file_path.lower().endswith(".csv"):
            file_path += ".csv"

        try:
            records = [dict(row) for row in rows]
            fieldnames = list(records[0].keys())
            with open(file_path, "w", newline="", encoding="utf-8-sig") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(records)
            QMessageBox.information(
                self, "Export Complete",
                f"Successfully exported {len(records)} record(s)."
            )
        except Exception as error:
            QMessageBox.critical(self, "Export Failed", str(error))

    def backup_database(self):
        from pathlib import Path
        from datetime import datetime
        import sqlite3

        source_path = Path(self.database.database_path)
        if not source_path.exists():
            QMessageBox.warning(self, "Backup Failed", "The database file could not be found.")
            return

        default_name = f"rogue_wifi_backup_{datetime.now():%Y%m%d_%H%M%S}.db"
        destination, _ = QFileDialog.getSaveFileName(
            self, "Create Database Backup", default_name,
            "SQLite Database (*.db)"
        )
        if not destination:
            return
        if not destination.lower().endswith(".db"):
            destination += ".db"

        try:
            source_connection = sqlite3.connect(str(source_path))
            destination_connection = sqlite3.connect(destination)
            try:
                source_connection.backup(destination_connection)
            finally:
                destination_connection.close()
                source_connection.close()
            QMessageBox.information(
                self, "Backup Complete",
                "The database backup was created successfully."
            )
        except Exception as error:
            QMessageBox.critical(self, "Backup Failed", str(error))

    def open_username_change_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Change Administrator Username")
        dialog.setMinimumWidth(390)
        dialog.setStyleSheet("""
            QDialog { background:#061529; }
            QLabel { color:#D7E7F5; background:transparent; }
            QLineEdit {
                background:#07182D; color:#FFFFFF; border:1px solid #245273;
                border-radius:6px; padding:8px;
            }
            QPushButton {
                background:#087ED8; color:#FFFFFF; border:1px solid #19D7FF;
                border-radius:7px; padding:9px; font-weight:bold;
            }
            QPushButton:hover { background:#0A9AE8; }
        """)
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        current_password = QLineEdit()
        current_password.setEchoMode(QLineEdit.Password)
        current_password.setPlaceholderText("Enter current password")
        new_username = QLineEdit()
        new_username.setPlaceholderText("Enter new username")
        form.addRow("Current Password:", current_password)
        form.addRow("New Username:", new_username)
        layout.addLayout(form)
        save_button = QPushButton("Update Username")
        save_button.clicked.connect(lambda: self._save_username_change(
            dialog, current_password.text(), new_username.text()
        ))
        layout.addWidget(save_button)
        dialog.exec()

    def _save_username_change(self, dialog, current_password, new_username):
        new_username = new_username.strip()
        if not new_username:
            QMessageBox.warning(dialog, "Missing Username", "Enter a new username.")
            return
        success, message = self.login_controller.change_credentials(
            current_password, new_username=new_username
        )
        if not success:
            QMessageBox.warning(dialog, "Update Failed", message)
            return
        self.account_username_label.setText(new_username)
        if hasattr(self, "profile_name_label"):
            self.profile_name_label.setText(new_username)
        QMessageBox.information(dialog, "Username Updated", message)
        dialog.accept()

    def open_password_change_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Change Administrator Password")
        dialog.setMinimumWidth(390)
        dialog.setStyleSheet("""
            QDialog { background:#061529; }
            QLabel { color:#D7E7F5; background:transparent; }
            QLineEdit {
                background:#07182D; color:#FFFFFF; border:1px solid #245273;
                border-radius:6px; padding:8px;
            }
            QPushButton {
                background:#087ED8; color:#FFFFFF; border:1px solid #19D7FF;
                border-radius:7px; padding:9px; font-weight:bold;
            }
            QPushButton:hover { background:#0A9AE8; }
        """)
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        current_password = QLineEdit()
        current_password.setEchoMode(QLineEdit.Password)
        current_password.setPlaceholderText("Enter current password")
        new_password = QLineEdit()
        new_password.setEchoMode(QLineEdit.Password)
        new_password.setPlaceholderText("At least 8 characters")
        confirm_password = QLineEdit()
        confirm_password.setEchoMode(QLineEdit.Password)
        confirm_password.setPlaceholderText("Re-enter new password")
        form.addRow("Current Password:", current_password)
        form.addRow("New Password:", new_password)
        form.addRow("Confirm Password:", confirm_password)
        layout.addLayout(form)
        save_button = QPushButton("Update Password")
        save_button.clicked.connect(lambda: self._save_password_change(
            dialog, current_password.text(), new_password.text(),
            confirm_password.text()
        ))
        layout.addWidget(save_button)
        dialog.exec()

    def _save_password_change(self, dialog, current_password, new_password, confirm_password):
        if len(new_password) < 8:
            QMessageBox.warning(dialog, "Weak Password", "The new password must contain at least 8 characters.")
            return
        if new_password != confirm_password:
            QMessageBox.warning(dialog, "Password Mismatch", "The new password and confirmation do not match.")
            return
        success, message = self.login_controller.change_credentials(
            current_password, new_password=new_password
        )
        if not success:
            QMessageBox.warning(dialog, "Update Failed", message)
            return
        QMessageBox.information(dialog, "Password Updated", message)
        dialog.accept()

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
        self.account_username_label.setText(updated_username)
        if hasattr(self, "profile_name_label"):
            self.profile_name_label.setText(updated_username)
        QMessageBox.information(dialog, "Account Updated", message)
        dialog.accept()
    def load_settings(self):
        auto_scan = self.settings.value("auto_scan", False, type=bool)
        interval = self.settings.value("scan_interval", 300, type=int)
        security_alerts = self.settings.value("security_alerts", True, type=bool)
        alert_sound = self.settings.value("alert_sound", False, type=bool)

        interval_index = self.scan_interval_combo.findData(interval)
        self.scan_interval_combo.setCurrentIndex(
            interval_index if interval_index >= 0 else 2
        )
        self.auto_scan_checkbox.setChecked(auto_scan)
        self.security_alerts_checkbox.setChecked(security_alerts)
        self.alert_sound_checkbox.setChecked(alert_sound)
        self.update_auto_scan()
        self.update_scan_status_label()

    def save_settings(self):
        interval = self.scan_interval_combo.currentData() or 300
        self.settings.setValue("theme", "Dark Mode")
        self.settings.setValue("auto_scan", self.auto_scan_checkbox.isChecked())
        self.settings.setValue("scan_interval", int(interval))
        self.settings.setValue(
            "security_alerts", self.security_alerts_checkbox.isChecked()
        )
        self.settings.setValue(
            "alert_sound", self.alert_sound_checkbox.isChecked()
        )
        self.settings.sync()

        self.update_auto_scan()
        self.update_scan_status_label()
        QMessageBox.information(
            self, "Settings Saved",
            "Your monitoring and notification settings have been saved."
        )

    def update_auto_scan(self):
        if self.auto_scan_checkbox.isChecked():
            interval_seconds = self.scan_interval_combo.currentData() or 300
            self.auto_scan_timer.start(int(interval_seconds) * 1000)
        else:
            self.auto_scan_timer.stop()
        self.update_scan_status_label()

    def apply_theme(self, theme):
        """
        Apply a consistent theme to every existing widget.
        Light Mode converts dark surfaces to light surfaces and pale text to
        dark text. Dark Mode restores each widget's original stylesheet.
        """
        def rgb(hex_color):
            value = hex_color.lstrip("#")
            if len(value) == 3:
                value = "".join(ch * 2 for ch in value)
            if len(value) != 6:
                return None
            try:
                return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))
            except ValueError:
                return None

        def luminance(color):
            values = [v / 255 for v in color]
            values = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in values]
            return 0.2126 * values[0] + 0.7152 * values[1] + 0.0722 * values[2]

        def light_surface(prefix, hex_value):
            color = rgb(hex_value)
            if color is None:
                return match.group(0)
            r, g, b = color
            lum = luminance(color)
            # Keep vivid semantic colors (red/green/yellow/bright cyan).
            saturation = max(color) - min(color)
            if saturation > 105 and max(color) > 170 and (r > 150 or g > 150):
                return match.group(0)
            if lum < 0.12:
                replacement = "#F3F6FA"
            elif lum < 0.25:
                replacement = "#FFFFFF"
            elif lum < 0.38:
                replacement = "#F8FAFC"
            else:
                return match.group(0)
            return prefix + replacement

        def light_text(prefix, raw):
            color = rgb(raw) if raw.startswith("#") else None
            if raw.lower() == "white":
                return prefix + "#172B4D"
            if color is None:
                return match.group(0)
            r, g, b = color
            lum = luminance(color)
            saturation = max(color) - min(color)
            # Keep saturated status colors, darken pale cyan/blue text,
            # and convert white/light gray text to a readable navy.
            if saturation > 105 and max(color) > 170:
                return match.group(0)
            if lum > 0.52:
                if b > r * 1.12 and b > g * 0.95:
                    return prefix + "#486581"
                return prefix + "#172B4D"
            return match.group(0)

        widgets = [self] + self.findChildren(QWidget)
        for widget in widgets:
            if not widget.property("originalStyleSheetSaved"):
                widget.setProperty("originalStyleSheet", widget.styleSheet())
                widget.setProperty("originalStyleSheetSaved", True)
            original = widget.property("originalStyleSheet") or ""
            if theme == "Light Mode":
                themed = original
                # Convert only background declarations, not border/icon colors.
                themed = re.sub(
                    r"((?:background-color|background)\s*:\s*)#([0-9A-Fa-f]{6})\b",
                    lambda m: light_surface(m.group(1), "#" + m.group(2)),
                    themed,
                    flags=re.IGNORECASE,
                )
                themed = re.sub(
                    r"(color\s*:\s*)(#[0-9A-Fa-f]{3,6}|white)\b",
                    lambda m: light_text(m.group(1), m.group(2)),
                    themed,
                    flags=re.IGNORECASE,
                )
                # Common Qt styles sometimes use named white text or pale blue.
                themed = themed.replace("color: white", "color: #172B4D")
                themed = themed.replace("color:white", "color:#172B4D")
                widget.setStyleSheet(themed)
            else:
                widget.setStyleSheet(original)

        app = QApplication.instance()
        if app:
            from PySide6.QtGui import QPalette
            palette = QPalette()
            if theme == "Light Mode":
                palette.setColor(QPalette.Window, QColor("#F3F6FA"))
                palette.setColor(QPalette.WindowText, QColor("#172B4D"))
                palette.setColor(QPalette.Base, QColor("#FFFFFF"))
                palette.setColor(QPalette.AlternateBase, QColor("#F8FAFC"))
                palette.setColor(QPalette.Text, QColor("#243B53"))
                palette.setColor(QPalette.Button, QColor("#FFFFFF"))
                palette.setColor(QPalette.ButtonText, QColor("#172B4D"))
                palette.setColor(QPalette.Highlight, QColor("#D6EDF7"))
                palette.setColor(QPalette.HighlightedText, QColor("#12324A"))
            else:
                palette.setColor(QPalette.Window, QColor("#020B18"))
                palette.setColor(QPalette.WindowText, QColor("#FFFFFF"))
                palette.setColor(QPalette.Base, QColor("#061529"))
                palette.setColor(QPalette.AlternateBase, QColor("#081C32"))
                palette.setColor(QPalette.Text, QColor("#D7E7F5"))
                palette.setColor(QPalette.Button, QColor("#07182D"))
                palette.setColor(QPalette.ButtonText, QColor("#FFFFFF"))
                palette.setColor(QPalette.Highlight, QColor("#104466"))
                palette.setColor(QPalette.HighlightedText, QColor("#F2F8FF"))
            app.setPalette(palette)

            if theme == "Light Mode":
                app.setStyleSheet("""
                    QToolTip {
                        color: #172B4D;
                        background: #FFFFFF;
                        border: 1px solid #B8C7D6;
                    }
                    QMenu {
                        color: #243B53;
                        background: #FFFFFF;
                        border: 1px solid #B8C7D6;
                    }
                    QMenu::item:selected {
                        color: #12324A;
                        background: #D6EDF7;
                    }
                """)
            else:
                app.setStyleSheet("")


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
        details = [
            ("SSID", ap.get("ssid") or "Hidden network"),
            ("BSSID", ap.get("bssid", "—")),
            ("Signal Strength", f"{ap.get('signal')}%" if ap.get("signal") is not None else "—"),
            ("Channel", ap.get("channel", "—")),
            ("Authentication", ap.get("authentication") or "Not reported"),
            ("Encryption", ap.get("encryption") or "Not reported"),
            ("Status", ap.get("status", "Unknown")),
            ("Last Seen", ap.get("detected_at", "—")),
        ]
        self.show_details_dialog("Access Point Details", details)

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
        self.trusted_table.setRowCount(len(rows))
        counts = {"total": len(rows), "home": 0, "office": 0}
        for row_index, network in enumerate(rows):
            kind = (network["network_type"] or "Other").strip().lower()
            if kind == "home":
                counts["home"] += 1
            elif kind == "office":
                counts["office"] += 1
            values = [network["ssid"], network["bssid"], network["network_type"] or "Other", network["description"] or "—", network["added_at"]]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(Qt.UserRole, network["id"])
                self.trusted_table.setItem(row_index, column, item)
        for key, value in counts.items():
            self.trusted_stat_labels[key].setText(str(value))
        if rows:
            self.trusted_table.selectRow(0)
        else:
            for label in self.trusted_info_labels.values():
                label.setText("—")
            self.trusted_edit_button.setEnabled(False)
            self.trusted_remove_button.setEnabled(False)

    # ======================================================
    # ALERTS: FILTERING, TABLE, DETAILS AND ACTIONS
    # ======================================================
    def _alert_value(self, alert, key, default=""):
        try:
            value = alert.get(key, default)
        except AttributeError:
            try:
                value = alert[key]
            except (KeyError, TypeError, IndexError):
                value = default
        return default if value is None else value

    def _alert_risk(self, signal):
        try:
            value = float(str(signal).replace("%", "").strip())
        except (TypeError, ValueError):
            return "Unknown"
        # UI indicator based on signal strength only; it is not a maliciousness score.
        return "High" if value < 40 else "Medium" if value < 70 else "Low"

    def apply_alert_filters(self):
        if not hasattr(self, "alert_rows_cache"):
            return
        status_filter = self.alert_status_filter.currentText()
        date_filter = self.alert_date_filter.currentText()
        search = self.alert_search.text().strip().lower()
        filtered = []
        from datetime import datetime, timedelta
        now = datetime.now()
        for alert in self.alert_rows_cache:
            status = str(self._alert_value(alert, "status", "New"))
            if status_filter != "All Statuses" and status.lower() != status_filter.lower():
                continue
            if search:
                searchable = " ".join(str(self._alert_value(alert, key, "")) for key in ("ssid", "bssid", "alert_type", "message", "status")).lower()
                if search not in searchable:
                    continue
            if date_filter != "All Time":
                raw_date = str(self._alert_value(alert, "created_at", ""))
                parsed = None
                for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S"):
                    try:
                        parsed = datetime.strptime(raw_date[:19], fmt)
                        break
                    except ValueError:
                        pass
                if parsed is not None:
                    days = 7 if date_filter == "Last 7 Days" else 30
                    if parsed < now - timedelta(days=days):
                        continue
            filtered.append(alert)
        self.alert_filtered_rows = filtered
        self.alert_current_page = 0
        self.render_alerts_table()

    def change_alert_page(self, direction):
        max_page = max(0, (len(self.alert_filtered_rows) - 1) // self.alert_page_size)
        self.alert_current_page = max(0, min(max_page, self.alert_current_page + direction))
        self.render_alerts_table()

    def render_alerts_table(self):
        rows = self.alert_filtered_rows
        total = len(rows)
        start = self.alert_current_page * self.alert_page_size
        current = rows[start:start + self.alert_page_size]
        self.alerts_table.setRowCount(len(current))
        for row_index, alert in enumerate(current):
            signal = self._alert_value(alert, "signal", "—")
            try:
                signal_number = int(float(str(signal).replace("%", "")))
            except (TypeError, ValueError):
                signal_number = 0
            risk = self._alert_risk(signal)
            status = str(self._alert_value(alert, "status", "New"))
            values = [
                start + row_index + 1,
                self._alert_value(alert, "ssid", "Hidden network") or "Hidden network",
                self._alert_value(alert, "bssid", "—"),
                f"{signal_number}%",
                self._alert_value(alert, "alert_type", "Suspicious AP"),
                risk,
                self._alert_value(alert, "created_at", "—"),
                status,
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if col == 0:
                    item.setData(Qt.UserRole, alert)
                    item.setTextAlignment(Qt.AlignCenter)
                elif col == 3:
                    item.setForeground(QColor("#37D6A0" if signal_number >= 70 else "#F4C542" if signal_number >= 40 else "#FF6177"))
                    item.setTextAlignment(Qt.AlignCenter)
                elif col == 5:
                    item.setTextAlignment(Qt.AlignCenter)
                    item.setForeground(QColor("#FF6177" if risk == "High" else "#F4C542" if risk == "Medium" else "#37D6A0"))
                elif col == 7:
                    item.setTextAlignment(Qt.AlignCenter)
                    item.setForeground(QColor("#37D6A0" if status.lower() == "resolved" else "#F4C542" if status.lower() == "under review" else "#FF6177"))
                self.alerts_table.setItem(row_index, col, item)

            view_button = QPushButton("View")
            view_button.setCursor(Qt.PointingHandCursor)
            view_button.setFixedHeight(25)
            view_button.setStyleSheet("QPushButton{background:#073653;color:#BFEFFF;border:1px solid #147EAA;border-radius:5px;padding:2px 8px;font-size:9px;} QPushButton:hover{background:#0A5276;}")
            view_button.clicked.connect(
                lambda checked=False, a=alert: self.open_alert_from_table(a)
            )
            self.alerts_table.setCellWidget(row_index, 8, view_button)

        self.alerts_count_label.setText(
            f"Showing {start + 1 if total else 0} – {min(start + len(current), total)} of {total} alerts"
        )
        self.alerts_page_label.setText(str(self.alert_current_page + 1))
        self.alerts_prev_button.setEnabled(self.alert_current_page > 0)
        self.alerts_next_button.setEnabled((self.alert_current_page + 1) * self.alert_page_size < total)
        if current:
            self.alerts_table.selectRow(0)
            self.on_alert_selected()
        else:
            self.selected_alert = None
            self.update_alert_details(None)

    def on_alert_selected(self):
        selected = self.alerts_table.selectionModel().selectedRows()
        if not selected:
            return
        item = self.alerts_table.item(selected[0].row(), 0)
        if item:
            alert = item.data(Qt.UserRole)
            if alert:
                self.select_alert_record(alert)

    def select_alert_record(self, alert):
        self.selected_alert = dict(alert)
        self.update_alert_details(self.selected_alert)
        for row in range(self.alerts_table.rowCount()):
            item = self.alerts_table.item(row, 0)
            if item and item.data(Qt.UserRole) and str(self._alert_value(item.data(Qt.UserRole), "bssid")) == str(self._alert_value(alert, "bssid")):
                self.alerts_table.selectRow(row)
                break

    def update_alert_details(self, alert):
        if alert is None:
            for label in self.alert_detail_labels.values():
                label.setText("—")
            self.alert_signal_value.setText("—")
            self.alert_signal_bar.setValue(0)
            self.alert_signal_status.setText("No alert selected")
            self.alert_resolve_button.setEnabled(False)
            self.alert_export_button.setEnabled(False)
            self.alert_ask_ai_button.setEnabled(False)
            return

        signal = self._alert_value(alert, "signal", "—")
        try:
            signal_number = max(0, min(100, int(float(str(signal).replace("%", "")))))
        except (TypeError, ValueError):
            signal_number = 0
        risk = self._alert_risk(signal)
        details = {
            "ssid": self._alert_value(alert, "ssid", "Hidden network") or "Hidden network",
            "bssid": self._alert_value(alert, "bssid", "—"),
            "signal": f"{signal_number}%",
            "channel": self._alert_value(alert, "channel", "—"),
            "security": self._alert_value(alert, "security", self._alert_value(alert, "encryption", "—")),
            "created_at": self._alert_value(alert, "created_at", "—"),
            "status": self._alert_value(alert, "status", "New"),
            "risk": risk,
        }
        for key, value in details.items():
            self.alert_detail_labels[key].setText(str(value))
        self.alert_signal_value.setText(f"{signal_number}%")
        self.alert_signal_bar.setValue(signal_number)
        color = "#FF5570" if signal_number < 40 else "#E7BD28" if signal_number < 70 else "#21D6A0"
        self.alert_signal_bar.setStyleSheet(
            f"QProgressBar{{background:#102A43;border:1px solid #1B4969;border-radius:6px;}}"
            f"QProgressBar::chunk{{background:{color};border-radius:5px;}}"
        )
        self.alert_signal_status.setText(
            "Weak Signal" if signal_number < 40 else "Medium Signal" if signal_number < 70 else "Strong Signal"
        )
        is_resolved = str(details["status"]).strip().lower() == "resolved"
        if is_resolved:
            self.alert_resolve_button.setText("  Reopen Alert")
            self.alert_resolve_button.setIcon(qta.icon("fa5s.undo", color="#FFFFFF"))
            self.alert_resolve_button.setStyleSheet(
                "QPushButton{background:#123B62;color:#E6F5FF;border:1px solid #28A9D8;border-radius:6px;padding:7px 12px;font-weight:700;} "
                "QPushButton:hover{background:#18527F;}"
            )
        else:
            self.alert_resolve_button.setText("  Mark as Resolved")
            self.alert_resolve_button.setIcon(qta.icon("fa5s.check", color="#FFFFFF"))
            self.alert_resolve_button.setStyleSheet(
                "QPushButton{background:#063D36;color:#DFFFF5;border:1px solid #13B98C;border-radius:6px;padding:7px 12px;font-weight:700;} "
                "QPushButton:hover{background:#07594B;}"
            )
        self.alert_resolve_button.setEnabled(True)
        self.alert_export_button.setEnabled(True)
        self.alert_ask_ai_button.setEnabled(True)

    def resolve_selected_alert(self):
        if not self.selected_alert:
            return
        alert_id = self._alert_value(self.selected_alert, "id", None)
        if alert_id is None:
            QMessageBox.warning(self, "Cannot Update Alert", "This alert record does not contain an ID.")
            return

        current_status = str(self._alert_value(self.selected_alert, "status", "New")).strip().lower()
        reopening = current_status == "resolved"
        method_name = "reopen_alert" if reopening else "close_alert"
        updater = getattr(self.database, method_name, None)
        if not callable(updater):
            QMessageBox.warning(
                self, "Database Update Needed",
                f"The database module does not provide the required {method_name} method."
            )
            return

        try:
            result = updater(alert_id)
            if result is False:
                raise RuntimeError("The database did not update the alert status.")
            self.refresh_alerts()
            self.refresh_dashboard()
            QMessageBox.information(
                self,
                "Alert Reopened" if reopening else "Alert Resolved",
                "The selected alert has been reopened and its status is now New."
                if reopening else "The selected alert has been marked as resolved."
            )
        except Exception as error:
            QMessageBox.warning(self, "Update Failed", str(error))

    def open_alert_from_table(self, alert):
        """Select the row, refresh the side-by-side details, and open its details dialog."""
        self.select_alert_record(alert)
        self.view_selected_alert()

    def view_selected_alert(self):
        if not self.selected_alert:
            return

        alert = self.selected_alert
        signal = self._alert_value(alert, "signal", "—")
        signal_text = str(signal)
        if signal_text not in ("—", "") and not signal_text.endswith("%"):
            signal_text += "%"

        details = [
            ("SSID", self._alert_value(alert, "ssid", "—")),
            ("BSSID", self._alert_value(alert, "bssid", "—")),
            ("Signal Strength", signal_text),
            ("Type", self._alert_value(alert, "alert_type", "Suspicious Access Point")),
            ("Status", self._alert_value(alert, "status", "New")),
            ("Detected", self._alert_value(alert, "created_at", "—")),
        ]
        risk_note = (
            "The risk level is a visual indicator based on signal strength.\n"
            "It does not prove that the access point is malicious."
        )
        self.show_details_dialog(
            "Alert Details",
            details,
            note_title="Risk Note",
            note_text=risk_note,
        )

    def export_selected_alert(self):
        """Export the currently selected alert to a CSV file."""
        alert = self.selected_alert

        # If the selection reference was cleared, recover it from the table's
        # currently selected row before reporting that no alert is selected.
        if not alert and hasattr(self, "alerts_table"):
            selected_rows = self.alerts_table.selectionModel().selectedRows()
            if selected_rows:
                item = self.alerts_table.item(selected_rows[0].row(), 0)
                if item:
                    alert = item.data(Qt.UserRole)

        if not alert:
            QMessageBox.warning(
                self,
                "No Alert Selected",
                "Please select an alert from the table before exporting it.",
            )
            return

        alert_id = self._alert_value(alert, "id", "")
        bssid = str(self._alert_value(alert, "bssid", "alert")).strip()
        safe_bssid = re.sub(r"[^A-Za-z0-9_-]+", "_", bssid).strip("_") or "alert"
        default_name = f"security_alert_{safe_bssid}.csv"

        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Alert",
            default_name,
            "CSV Files (*.csv)",
        )
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"

        fields = [
            "id", "ssid", "bssid", "signal", "alert_type",
            "status", "created_at", "message",
        ]
        try:
            row = {
                key: self._alert_value(alert, key, "")
                for key in fields
            }
            with open(path, "w", newline="", encoding="utf-8-sig") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=fields)
                writer.writeheader()
                writer.writerow(row)

            QMessageBox.information(
                self,
                "Export Complete",
                f"The selected alert was exported successfully.\n\nSaved to:\n{path}",
            )
        except Exception as error:
            QMessageBox.critical(
                self,
                "Export Failed",
                f"Could not export the selected alert.\n{error}",
            )

    def ask_ai_about_selected_alert(self):
        if not self.selected_alert:
            return
        alert = self.selected_alert
        prompt = (
            "Explain this security alert using its recorded details. "
            f"SSID: {self._alert_value(alert, 'ssid', '—')}; "
            f"BSSID: {self._alert_value(alert, 'bssid', '—')}; "
            f"Signal: {self._alert_value(alert, 'signal', '—')}; "
            f"Type: {self._alert_value(alert, 'alert_type', '—')}; "
            f"Status: {self._alert_value(alert, 'status', '—')}. "
            "Explain what the fields mean and suggest safe verification steps. "
            "Do not assume the AP is malicious only because it is untrusted."
        )
        self.update_ai_suggestions(4)
        self.toggle_ai_assistant()
        self.ai_question_input.setText(prompt)
        self.ai_question_input.setFocus()

    def refresh_alerts(self):
        rows = [dict(row) for row in self.database.get_alerts()]
        if hasattr(self, "notification_badge"):
            self.update_notification_badge()
        self.alert_rows_cache = rows
        total = len(rows)
        new_count = sum(1 for item in rows if str(self._alert_value(item, "status", "New")).lower() == "new")
        review_count = sum(1 for item in rows if str(self._alert_value(item, "status", "")).lower() == "under review")
        resolved_count = sum(1 for item in rows if str(self._alert_value(item, "status", "")).lower() == "resolved")
        self.alert_total_card.findChild(QLabel, "alertStatValue").setText(str(total))
        self.alert_new_card.findChild(QLabel, "alertStatValue").setText(str(new_count))
        self.alert_review_card.findChild(QLabel, "alertStatValue").setText(str(review_count))
        self.alert_resolved_card.findChild(QLabel, "alertStatValue").setText(str(resolved_count))
        self.apply_alert_filters()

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

    # ======================================================
    # AI SECURITY ASSISTANT - UI PREVIEW (NO API CONNECTION)
    # ======================================================
    def create_ai_assistant_panel(self):
        panel = QFrame()
        panel.setObjectName("aiAssistantPanel")
        panel.setMinimumWidth(330)
        panel.setMaximumWidth(370)
        panel.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
        panel.setStyleSheet("""
            QFrame#aiAssistantPanel {
                background-color: #061A30;
                border: 1px solid #176087;
                border-radius: 13px;
            }
            QLabel { background: transparent; border: none; }
            QPushButton { border-radius: 7px; }
        """)

        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(14, 13, 14, 13)
        panel_layout.setSpacing(10)

        # Keep the title row fixed while the assistant content scrolls below it.
        header = QHBoxLayout()
        header.setSpacing(8)

        assistant_icon = QLabel()
        assistant_icon.setFixedSize(30, 34)
        assistant_icon.setAlignment(Qt.AlignCenter)
        assistant_icon.setPixmap(
            qta.icon("fa5s.robot", color="#19D7FF").pixmap(25, 25)
        )
        header.addWidget(assistant_icon)

        title_area = QVBoxLayout()
        title_area.setSpacing(3)
        title = QLabel("AI Security Assistant")
        title.setWordWrap(True)
        title.setStyleSheet(
            "color:#F2F8FF;font-size:12pt;font-weight:800;"
        )
        subtitle = QLabel("Your wireless security helper")
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("color:#89A8C4;font-size:8pt;")
        title_area.addWidget(title)
        title_area.addWidget(subtitle)
        header.addLayout(title_area, 1)

        new_chat_button = QPushButton("New Chat")
        new_chat_button.setCursor(Qt.PointingHandCursor)
        new_chat_button.setMinimumHeight(36)
        new_chat_button.setStyleSheet(
            "QPushButton{color:#B9D7EC;background:#0A2A46;"
            "border:1px solid #1B4D6B;padding:6px 8px;}"
            "QPushButton:hover{color:white;border-color:#19D7FF;}"
        )
        new_chat_button.clicked.connect(self.start_new_ai_chat)
        header.addWidget(new_chat_button)

        close_button = QPushButton("×")
        close_button.setFixedSize(27, 30)
        close_button.setCursor(Qt.PointingHandCursor)
        close_button.setStyleSheet(
            "QPushButton{color:#AFC5D8;background:transparent;border:none;"
            "font-size:18pt;font-weight:bold;}"
            "QPushButton:hover{color:#FFFFFF;background:#123653;}"
        )
        close_button.clicked.connect(self.toggle_ai_assistant)
        header.addWidget(close_button)
        panel_layout.addLayout(header)

        # Scroll the panel body so the input and action buttons remain reachable
        # even when the application window is short or the display is scaled.
        body_scroll = QScrollArea()
        body_scroll.setObjectName("aiAssistantScroll")
        body_scroll.setWidgetResizable(True)
        body_scroll.setFrameShape(QFrame.NoFrame)
        body_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        body_scroll.setStyleSheet("""
            QScrollArea#aiAssistantScroll {
                background: transparent;
                border: none;
            }
            QScrollArea#aiAssistantScroll QWidget#aiAssistantBody {
                background: transparent;
            }
            QScrollBar:vertical {
                background: #07172A;
                width: 10px;
                margin: 3px 1px 3px 4px;
                border-radius: 5px;
            }
            QScrollBar::handle:vertical {
                background: #286184;
                min-height: 35px;
                border-radius: 5px;
            }
            QScrollBar::handle:vertical:hover {
                background: #19BFEA;
            }
            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QScrollBar::add-page:vertical,
            QScrollBar::sub-page:vertical {
                background: transparent;
            }
        """)

        body = QWidget()
        body.setObjectName("aiAssistantBody")
        body.setStyleSheet("background:transparent;")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 2, 3, 3)
        body_layout.setSpacing(10)

        mode_label = QLabel("PREVIEW MODE  •  API NOT CONNECTED")
        mode_label.setWordWrap(True)
        mode_label.setAlignment(Qt.AlignCenter)
        mode_label.setStyleSheet(
            "color:#F2C46D;background:#302A1B;border:1px solid #6B572A;"
            "border-radius:6px;padding:8px;font-size:8pt;font-weight:700;"
        )
        body_layout.addWidget(mode_label)

        section_label = QLabel("SUGGESTED QUESTIONS")
        section_label.setStyleSheet(
            "color:#8FAFC9;font-size:8pt;font-weight:800;"
            "letter-spacing:1px;padding-top:3px;"
        )
        body_layout.addWidget(section_label)

        self.ai_suggestions_layout = QVBoxLayout()
        self.ai_suggestions_layout.setSpacing(7)
        body_layout.addLayout(self.ai_suggestions_layout)

        conversation_label = QLabel("CONVERSATION")
        conversation_label.setStyleSheet(
            "color:#8FAFC9;font-size:8pt;font-weight:800;"
            "letter-spacing:1px;padding-top:4px;"
        )
        body_layout.addWidget(conversation_label)

        self.ai_chat_transcript = QTextEdit()
        self.ai_chat_transcript.setReadOnly(True)
        self.ai_chat_transcript.setAcceptRichText(True)
        self.ai_chat_transcript.setLineWrapMode(QTextEdit.WidgetWidth)
        self.ai_chat_transcript.setMinimumHeight(180)
        self.ai_chat_transcript.setMaximumHeight(260)
        self.ai_chat_transcript.setStyleSheet("""
            QTextEdit {
                color:#DCEAF6;
                background:#031226;
                border:1px solid #153C5B;
                border-radius:9px;
                padding:10px;
                font-family:"Segoe UI";
                font-size:10pt;
                line-height:1.4;
                selection-background-color:#087ED8;
            }
        """)
        body_layout.addWidget(self.ai_chat_transcript)

        input_label = QLabel("ASK ANYTHING")
        input_label.setStyleSheet(
            "color:#8FAFC9;font-size:8pt;font-weight:800;"
            "letter-spacing:1px;"
        )
        body_layout.addWidget(input_label)

        self.ai_question_input = QLineEdit()
        self.ai_question_input.setPlaceholderText("Ask about Wi-Fi security...")
        self.ai_question_input.setMinimumHeight(42)
        self.ai_question_input.setStyleSheet(
            "QLineEdit{color:#F0F7FF;background:#0A2945;"
            "border:1px solid #1B4D6B;border-radius:8px;padding:8px 10px;}"
            "QLineEdit:focus{border:1px solid #19D7FF;}"
        )
        self.ai_question_input.returnPressed.connect(self.send_ai_preview_message)
        body_layout.addWidget(self.ai_question_input)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        clear_button = QPushButton("Clear Chat")
        clear_button.setMinimumHeight(38)
        clear_button.setCursor(Qt.PointingHandCursor)
        clear_button.setStyleSheet(
            "QPushButton{color:#AFC5D8;background:#0A223B;"
            "border:1px solid #244B68;padding:8px;}"
            "QPushButton:hover{background:#123653;}"
        )
        clear_button.clicked.connect(self.clear_ai_chat)
        actions.addWidget(clear_button)

        self.ai_send_button = QPushButton("Send  ➤")
        self.ai_send_button.setMinimumHeight(38)
        self.ai_send_button.setCursor(Qt.PointingHandCursor)
        self.ai_send_button.setStyleSheet(
            "QPushButton{color:white;background:#087ED8;"
            "border:1px solid #19D7FF;padding:8px 15px;font-weight:800;}"
            "QPushButton:hover{background:#0A9AE8;}"
        )
        self.ai_send_button.clicked.connect(self.send_ai_preview_message)
        actions.addWidget(self.ai_send_button)
        body_layout.addLayout(actions)
        body_layout.addStretch(1)

        body_scroll.setWidget(body)
        panel_layout.addWidget(body_scroll, 1)

        self.ai_chat_transcript.append(
            "<b style='color:#19D7FF'>Assistant</b><br>"
            "Hi! I can help explain your Rogue Wi-Fi Detection System. "
            "This is a visual preview; live AI responses will be enabled "
            "when the API is connected."
        )
        self.update_ai_suggestions(0)
        return panel

    def toggle_ai_assistant(self):
        if not hasattr(self, "ai_panel"):
            return
        is_open = self.ai_panel.isVisible()
        self.ai_panel.setVisible(not is_open)
        if not is_open:
            self.ai_question_input.setFocus()

    def update_ai_suggestions(self, page_index):
        if not hasattr(self, "ai_suggestions_layout"):
            return
        suggestions_by_page = {
            0: [
                "What is the current security status?",
                "Summarize the latest security alerts.",
                "What do the dashboard statistics mean?",
            ],
            1: [
                "Explain the latest Wi-Fi scan results.",
                "Which networks should I review?",
                "What does BSSID mean?",
            ],
            2: [
                "Why is an access point marked suspicious?",
                "Explain the difference between trusted and suspicious APs.",
                "What information does a detected AP record contain?",
            ],
            3: [
                "How do I register an authorized access point?",
                "Why should I verify a BSSID before trusting it?",
                "What is the purpose of the trusted list?",
            ],
            4: [
                "Why was a security alert generated?",
                "What should I check when an alert appears?",
                "How do I review an alert?",
            ],
            5: [
                "What does automatic scanning do?",
                "How does the scan interval work?",
                "Which settings affect alert notifications?",
            ],
        }
        while self.ai_suggestions_layout.count():
            item = self.ai_suggestions_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        for question in suggestions_by_page.get(page_index, suggestions_by_page[0]):
            button = QPushButton(question)
            button.setCursor(Qt.PointingHandCursor)
            button.setMinimumHeight(34)
            button.setStyleSheet("QPushButton{color:#C8E3F4;text-align:left;background:#0A2945;border:1px solid #174B6B;border-radius:7px;padding:7px 9px;font-size:8pt;} QPushButton:hover{color:#FFFFFF;background:#103858;border-color:#19BFEA;}")
            button.clicked.connect(lambda checked=False, text=question: self.use_ai_suggestion(text))
            self.ai_suggestions_layout.addWidget(button)

    def use_ai_suggestion(self, question):
        self.ai_question_input.setText(question)
        self.send_ai_preview_message()

    def send_ai_preview_message(self):
        question = self.ai_question_input.text().strip()
        if not question:
            return
        self.ai_chat_transcript.append(
            f"<br><b style='color:#8CCBFF'>You</b><br>{self._ai_html_escape(question)}"
        )
        self.ai_question_input.clear()
        self.ai_chat_transcript.append(
            "<br><b style='color:#19D7FF'>Assistant</b><br>Thanks for your question. The chat interface is ready, but it is currently in preview mode and is not connected to an AI service yet. Once the API is connected, I will be able to answer this question using the relevant system information."
        )
        self.ai_chat_transcript.verticalScrollBar().setValue(
            self.ai_chat_transcript.verticalScrollBar().maximum()
        )

    @staticmethod
    def _ai_html_escape(value):
        return (str(value).replace("&", "&amp;")
                .replace("<", "&lt;").replace(">", "&gt;")
                .replace('"', "&quot;").replace("'", "&#39;"))

    def clear_ai_chat(self):
        self.ai_chat_transcript.clear()
        self.ai_chat_transcript.append(
            "<b style='color:#19D7FF'>Assistant</b><br>New conversation started. What would you like to know?"
        )

    def start_new_ai_chat(self):
        self.clear_ai_chat()
        self.ai_question_input.clear()
        self.ai_question_input.setFocus()




