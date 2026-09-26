import qtawesome as qta

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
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
)

from database import Database
from detection_engine import DetectionEngine


# ==========================================================
# DASHBOARD WINDOW
# ==========================================================

class DashboardWindow(QWidget):

    def __init__(self):

        super().__init__()

        self.database = Database()
        self.engine = DetectionEngine()

        self.last_scan_result = None

        self.setWindowTitle(
            "Rogue Wi-Fi Access Point Detection System"
        )

        self.resize(
            1200,
            750
        )

        self.setup_ui()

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

        content_layout.setContentsMargins(
            30,
            25,
            30,
            25
        )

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

        self.detected_page = (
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
            self.detected_page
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

            QPushButton:pressed {
                background-color: #0D3150;
            }
        """)

        return button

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

        self.header_title.setText(
            title
        )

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

        layout = QVBoxLayout(
            page
        )

        layout.setSpacing(
            18
        )

        # --------------------------------------------------
        # STAT CARDS
        # --------------------------------------------------

        cards_layout = QHBoxLayout()

        self.total_card = self.create_stat_card(
            "Total APs",
            "0",
            "#19D7FF"
        )

        self.trusted_card = self.create_stat_card(
            "Trusted APs",
            "0",
            "#37E6A4"
        )

        self.suspicious_card = self.create_stat_card(
            "Suspicious APs",
            "0",
            "#FFB84D"
        )

        self.alert_card = self.create_stat_card(
            "Active Alerts",
            "0",
            "#FF5C70"
        )

        cards_layout.addWidget(
            self.total_card
        )

        cards_layout.addWidget(
            self.trusted_card
        )

        cards_layout.addWidget(
            self.suspicious_card
        )

        cards_layout.addWidget(
            self.alert_card
        )

        layout.addLayout(
            cards_layout
        )

        # --------------------------------------------------
        # SCAN BUTTON
        # --------------------------------------------------

        scan_now = QPushButton(
            "  START WI-FI SCAN"
        )

        scan_now.setIcon(
            qta.icon(
                "fa5s.wifi",
                color="#FFFFFF"
            )
        )

        scan_now.setCursor(
            Qt.PointingHandCursor
        )

        scan_now.setMinimumHeight(
            50
        )

        scan_now.setStyleSheet("""
            QPushButton {
                background-color: #087ED8;
                color: #FFFFFF;
                border: 1px solid #19D7FF;
                border-radius: 9px;
                font-size: 14px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #0A9AE8;
            }

            QPushButton:pressed {
                background-color: #0569B5;
            }
        """)

        scan_now.clicked.connect(
            self.run_scan
        )

        layout.addWidget(
            scan_now
        )

        # --------------------------------------------------
        # STATUS
        # --------------------------------------------------

        self.dashboard_status = QLabel(
            "System ready."
        )

        self.dashboard_status.setStyleSheet("""
            QLabel {
                color: #718AA5;
                font-size: 13px;
                background: transparent;
                border: none;
            }
        """)

        layout.addWidget(
            self.dashboard_status
        )

        layout.addStretch()

        return page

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

        card.setMinimumHeight(
            125
        )

        card.setStyleSheet("""
            QFrame {
                background-color: #07182D;
                border: 1px solid #153754;
                border-radius: 12px;
            }
        """)

        layout = QVBoxLayout(
            card
        )

        title_label = QLabel(
            title
        )

        title_label.setStyleSheet("""
            QLabel {
                color: #718AA5;
                font-size: 12px;
                background: transparent;
                border: none;
            }
        """)

        value_label = QLabel(
            value
        )

        value_label.setObjectName(
            "value"
        )

        value_label.setStyleSheet(
            f"""
            QLabel {{
                color: {accent};
                font-size: 30px;
                font-weight: bold;
                background: transparent;
                border: none;
            }}
            """
        )

        layout.addWidget(
            title_label
        )

        layout.addWidget(
            value_label
        )

        return card

    # ======================================================
    # SCAN PAGE
    # ======================================================

    def create_scan_page(self):

        page = QWidget()

        layout = QVBoxLayout(
            page
        )

        self.scan_info = QLabel(
            "Press the button to scan nearby Wi-Fi networks."
        )

        self.scan_info.setStyleSheet("""
            QLabel {
                color: #8EA8C1;
                font-size: 13px;
                background: transparent;
                border: none;
            }
        """)

        layout.addWidget(
            self.scan_info
        )

        scan_button = QPushButton(
            "SCAN NOW"
        )

        scan_button.setMinimumHeight(
            48
        )

        scan_button.setStyleSheet("""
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

        scan_button.clicked.connect(
            self.run_scan
        )

        layout.addWidget(
            scan_button
        )

        self.scan_table = self.create_table(
            [
                "SSID",
                "BSSID",
                "Signal",
                "Channel",
                "Status"
            ]
        )

        layout.addWidget(
            self.scan_table
        )

        # --------------------------------------------------
        # RIGHT-CLICK MENU
        # --------------------------------------------------

        # Allows the administrator to add a detected AP
        # directly to the Trusted Networks list without
        # manually typing its SSID and BSSID.
        self.scan_table.setContextMenuPolicy(
            Qt.CustomContextMenu
        )

        self.scan_table.customContextMenuRequested.connect(
            self.show_scan_context_menu
        )

        return page

    # ======================================================
    # DETECTED AP PAGE
    # ======================================================

    def create_detected_page(self):

        page = QWidget()

        layout = QVBoxLayout(
            page
        )

        self.detected_table = self.create_table(
            [
                "SSID",
                "BSSID",
                "Signal",
                "Channel",
                "Status",
                "Detected At"
            ]
        )

        layout.addWidget(
            self.detected_table
        )

        return page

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

        page = QWidget()

        layout = QVBoxLayout(
            page
        )

        title = QLabel(
            "System Settings"
        )

        title.setStyleSheet("""
            QLabel {
                color: #FFFFFF;
                font-size: 18px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
        """)

        layout.addWidget(
            title
        )

        info = QLabel(
            "Rogue Wi-Fi Detection System\n\n"
            "Technology: Python + PySide6 + SQLite\n"
            "Detection Method: Comparison-based\n"
            "Automatic Blocking: Disabled"
        )

        info.setStyleSheet("""
            QLabel {
                color: #8EA8C1;
                font-size: 13px;
                background: transparent;
                border: none;
            }
        """)

        layout.addWidget(
            info
        )

        layout.addStretch()

        return page

    # ======================================================
    # CREATE TABLE
    # ======================================================

    def create_table(
        self,
        headers
    ):

        table = QTableWidget()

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
                font-weight: bold;
            }

            QTableWidget::item {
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

        self.dashboard_status.setText(
            "Scanning nearby Wi-Fi networks..."
        )

        self.scan_info.setText(
            "Scanning nearby Wi-Fi networks..."
        )

        QApplication.processEvents()

        try:

            result = self.engine.run_detection()

        except Exception as error:

            QMessageBox.critical(
                self,
                "Scan Error",
                str(error)
            )

            return

        if not result["success"]:

            QMessageBox.warning(
                self,
                "Scan Error",
                result.get(
                    "error",
                    "Unknown scan error."
                )
            )

            return

        networks = result.get(
            "networks",
            []
        )

        # --------------------------------------------------
        # SAVE LAST SCAN RESULT
        # --------------------------------------------------

        self.last_scan_result = result

        # --------------------------------------------------
        # UPDATE SCAN TABLE
        # --------------------------------------------------

        self.scan_table.setRowCount(
            len(networks)
        )

        for row, network in enumerate(
            networks
        ):

            self.scan_table.setItem(
                row,
                0,
                QTableWidgetItem(
                    str(
                        network.get(
                            "ssid",
                            ""
                        )
                    )
                )
            )

            self.scan_table.setItem(
                row,
                1,
                QTableWidgetItem(
                    str(
                        network.get(
                            "bssid",
                            ""
                        )
                    )
                )
            )

            self.scan_table.setItem(
                row,
                2,
                QTableWidgetItem(
                    f"{network.get('signal', 0)}%"
                )
            )

            self.scan_table.setItem(
                row,
                3,
                QTableWidgetItem(
                    str(
                        network.get(
                            "channel",
                            ""
                        )
                    )
                )
            )

            status = network.get(
                "status",
                "Unknown"
            )

            status_item = QTableWidgetItem(
                status
            )

            if status == "Trusted":

                status_item.setForeground(
                    QColor("#37E6A4")
                )

            elif status == "Suspicious":

                status_item.setForeground(
                    QColor("#FFB84D")
                )

            self.scan_table.setItem(
                row,
                4,
                status_item
            )

        # --------------------------------------------------
        # UPDATE DASHBOARD
        # --------------------------------------------------

        self.update_dashboard_from_scan(
            result
        )

        # --------------------------------------------------
        # REFRESH TABLES
        # --------------------------------------------------

        self.refresh_detected()

        self.refresh_trusted()

        self.refresh_alerts()

        # --------------------------------------------------
        # STATUS
        # --------------------------------------------------

        total = result.get(
            "total",
            len(networks)
        )

        self.dashboard_status.setText(
            f"Scan completed, {total} AP(s) detected."
        )

        self.scan_info.setText(
            f"Scan completed, {total} AP(s) detected."
        )

    # ======================================================
    # UPDATE DASHBOARD FROM CURRENT SCAN
    # ======================================================

    def update_dashboard_from_scan(
        self,
        result
    ):

        total = result.get(
            "total",
            0
        )

        trusted = result.get(
            "trusted",
            0
        )

        suspicious = result.get(
            "suspicious",
            0
        )

        # --------------------------------------------------
        # IMPORTANT:
        # Active Alerts = suspicious APs in CURRENT scan
        # --------------------------------------------------

        active_alerts = suspicious

        self.set_card_value(
            self.total_card,
            total
        )

        self.set_card_value(
            self.trusted_card,
            trusted
        )

        self.set_card_value(
            self.suspicious_card,
            suspicious
        )

        self.set_card_value(
            self.alert_card,
            active_alerts
        )

    # ======================================================
    # REFRESH DASHBOARD
    # ======================================================

    def refresh_dashboard(self):

        # If a scan has already happened in this session,
        # use its result.

        if self.last_scan_result is not None:

            self.update_dashboard_from_scan(
                self.last_scan_result
            )

            return

        # --------------------------------------------------
        # Otherwise load the latest stored scan
        # --------------------------------------------------

        detected = self.database.get_detected_aps()

        if not detected:

            self.set_card_value(
                self.total_card,
                0
            )

            self.set_card_value(
                self.trusted_card,
                0
            )

            self.set_card_value(
                self.suspicious_card,
                0
            )

            self.set_card_value(
                self.alert_card,
                0
            )

            self.dashboard_status.setText(
                "No scan results available."
            )

            return

        # --------------------------------------------------
        # FIND LATEST DETECTION TIME
        # --------------------------------------------------

        latest_time = max(
            ap["detected_at"]
            for ap in detected
        )

        latest_scan = [
            ap
            for ap in detected
            if ap["detected_at"] == latest_time
        ]

        total = len(
            latest_scan
        )

        trusted_count = sum(
            1
            for ap in latest_scan
            if ap["status"] == "Trusted"
        )

        suspicious_count = sum(
            1
            for ap in latest_scan
            if ap["status"] == "Suspicious"
        )

        # --------------------------------------------------
        # ACTIVE ALERTS = CURRENT SUSPICIOUS APs
        # --------------------------------------------------

        active_alerts = suspicious_count

        self.set_card_value(
            self.total_card,
            total
        )

        self.set_card_value(
            self.trusted_card,
            trusted_count
        )

        self.set_card_value(
            self.suspicious_card,
            suspicious_count
        )

        self.set_card_value(
            self.alert_card,
            active_alerts
        )

        self.dashboard_status.setText(
            f"Last scan: {total} AP(s) detected."
        )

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

    def refresh_detected(self):

        rows = self.database.get_detected_aps()

        self.detected_table.setRowCount(
            len(rows)
        )

        for row, ap in enumerate(rows):

            values = [
                ap["ssid"],
                ap["bssid"],
                f"{ap['signal']}%",
                ap["channel"],
                ap["status"],
                ap["detected_at"]
            ]

            for column, value in enumerate(
                values
            ):

                item = QTableWidgetItem(
                    str(value)
                )

                if column == 4:

                    if ap["status"] == "Trusted":

                        item.setForeground(
                            QColor("#37E6A4")
                        )

                    elif ap["status"] == "Suspicious":

                        item.setForeground(
                            QColor("#FFB84D")
                        )

                self.detected_table.setItem(
                    row,
                    column,
                    item
                )

    # ======================================================
    # REFRESH TRUSTED NETWORKS
    # ======================================================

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

        ssid_item = self.scan_table.item(row, 0)
        bssid_item = self.scan_table.item(row, 1)
        status_item = self.scan_table.item(row, 4)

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