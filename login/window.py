from pathlib import Path

import qtawesome as qta

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QPainter, QColor, QPen
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QMessageBox,
    QCheckBox,
    QGraphicsDropShadowEffect,
)

from login.logic import LoginController
from login.design import (
    LoginBackground,
    input_style,
    login_button_style,
)

from dashboard import DashboardWindow


# ==========================================================
# NEON LOGIN CARD
# ==========================================================

class NeonCard(QFrame):

    def __init__(self, parent=None):

        super().__init__(parent)

        self.setAttribute(
            Qt.WA_TranslucentBackground
        )

        self.setStyleSheet("""
            QFrame {
                background-color: rgba(4, 16, 35, 245);
                border: none;
                border-radius: 24px;
            }
        """)

    def paintEvent(self, event):

        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.Antialiasing
        )

        rect = self.rect().adjusted(
            5,
            5,
            -5,
            -5
        )

        # --------------------------------------------------
        # NEON GLOW
        # --------------------------------------------------

        glow_layers = [
            (14, 18),
            (11, 28),
            (8, 42),
            (6, 65),
        ]

        for width, alpha in glow_layers:

            glow_pen = QPen(
                QColor(
                    0,
                    190,
                    255,
                    alpha
                )
            )

            glow_pen.setWidth(
                width
            )

            painter.setPen(
                glow_pen
            )

            painter.setBrush(
                Qt.NoBrush
            )

            painter.drawRoundedRect(
                rect,
                24,
                24
            )

        # --------------------------------------------------
        # MAIN CRISP BORDER
        # --------------------------------------------------

        main_pen = QPen(
            QColor(
                24,
                220,
                255,
                255
            )
        )

        main_pen.setWidth(
            4
        )

        painter.setPen(
            main_pen
        )

        painter.setBrush(
            Qt.NoBrush
        )

        painter.drawRoundedRect(
            rect,
            24,
            24
        )

        painter.end()

        super().paintEvent(event)


# ==========================================================
# LOGIN WINDOW
# ==========================================================

class LoginWindow(QWidget):

    def __init__(self):

        super().__init__()

        self.controller = LoginController()

        self.password_visible = False

        self.dashboard_window = None

        self.setWindowTitle(
            "Rogue Wi-Fi Access Point Detection System"
        )

        self.resize(
            1100,
            700
        )

        self.setup_ui()

    # ======================================================
    # SETUP UI
    # ======================================================

    def setup_ui(self):

        # --------------------------------------------------
        # BACKGROUND
        # --------------------------------------------------

        self.background = LoginBackground(
            self
        )

        self.background.setGeometry(
            self.rect()
        )

        self.background.lower()

        # --------------------------------------------------
        # MAIN LAYOUT
        # --------------------------------------------------

        main_layout = QVBoxLayout(
            self
        )

        main_layout.setContentsMargins(
            0,
            0,
            0,
            0
        )

        center_layout = QVBoxLayout()

        center_layout.setAlignment(
            Qt.AlignCenter
        )

        # --------------------------------------------------
        # LOGIN CARD
        # --------------------------------------------------

        card = NeonCard()

        card.setFixedWidth(
            470
        )

        card_layout = QVBoxLayout(
            card
        )

        card_layout.setContentsMargins(
            42,
            32,
            42,
            32
        )

        card_layout.setSpacing(
            14
        )

        # ==================================================
        # LOGO
        # ==================================================

        logo = QLabel()

        logo.setAlignment(
            Qt.AlignCenter
        )

        logo_path = (
            Path(__file__).resolve().parent.parent
            / "logo.png"
        )

        pixmap = QPixmap(
            str(logo_path)
        )

        if not pixmap.isNull():

            pixmap = pixmap.scaled(
                105,
                105,
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )

            logo.setPixmap(
                pixmap
            )

        logo.setStyleSheet("""
            QLabel {
                background: transparent;
                border: none;
            }
        """)

        card_layout.addWidget(
            logo
        )

        # ==================================================
        # TITLE
        # ==================================================

        title = QLabel(
            "Rogue Wi-Fi Access Point"
        )

        title.setAlignment(
            Qt.AlignCenter
        )

        title.setStyleSheet("""
            QLabel {
                color: #FFFFFF;
                font-size: 25px;
                font-weight: 700;
                background: transparent;
                border: none;
            }
        """)

        # TITLE GLOW
        title_glow = QGraphicsDropShadowEffect()

        title_glow.setBlurRadius(
            18
        )

        title_glow.setXOffset(
            0
        )

        title_glow.setYOffset(
            0
        )

        title_glow.setColor(
            QColor(
                120,
                220,
                255,
                190
            )
        )

        title.setGraphicsEffect(
            title_glow
        )

        card_layout.addWidget(
            title
        )

        # ==================================================
        # SUBTITLE
        # ==================================================

        subtitle = QLabel(
            "Detection System"
        )

        subtitle.setAlignment(
            Qt.AlignCenter
        )

        subtitle.setStyleSheet("""
            QLabel {
                color: #18D4FF;
                font-size: 22px;
                font-weight: 700;
                background: transparent;
                border: none;
            }
        """)

        # SUBTITLE GLOW
        subtitle_glow = QGraphicsDropShadowEffect()

        subtitle_glow.setBlurRadius(
            22
        )

        subtitle_glow.setXOffset(
            0
        )

        subtitle_glow.setYOffset(
            0
        )

        subtitle_glow.setColor(
            QColor(
                0,
                220,
                255,
                230
            )
        )

        subtitle.setGraphicsEffect(
            subtitle_glow
        )

        card_layout.addWidget(
            subtitle
        )

        # ==================================================
        # DESCRIPTION
        # ==================================================

        description = QLabel(
            "Monitor  •  Detect  •  Secure"
        )

        description.setAlignment(
            Qt.AlignCenter
        )

        description.setStyleSheet("""
            QLabel {
                color: #8FA8C4;
                font-size: 13px;
                background: transparent;
                border: none;
            }
        """)

        # DESCRIPTION GLOW
        description_glow = QGraphicsDropShadowEffect()

        description_glow.setBlurRadius(
            12
        )

        description_glow.setXOffset(
            0
        )

        description_glow.setYOffset(
            0
        )

        description_glow.setColor(
            QColor(
                0,
                190,
                255,
                120
            )
        )

        description.setGraphicsEffect(
            description_glow
        )

        card_layout.addWidget(
            description
        )

        card_layout.addSpacing(
            14
        )

        # ==================================================
        # USERNAME
        # ==================================================

        self.username_input = QLineEdit()

        self.username_input.setPlaceholderText(
            "Username"
        )

        self.username_input.setMinimumHeight(
            52
        )

        self.username_input.setStyleSheet(
            input_style()
        )

        self.username_input.addAction(
            qta.icon(
                "fa5s.user",
                color="#18CFFF"
            ),
            QLineEdit.LeadingPosition
        )

        card_layout.addWidget(
            self.username_input
        )

        # ==================================================
        # PASSWORD
        # ==================================================

        self.password_input = QLineEdit()

        self.password_input.setPlaceholderText(
            "Password"
        )

        self.password_input.setEchoMode(
            QLineEdit.Password
        )

        self.password_input.setMinimumHeight(
            52
        )

        self.password_input.setStyleSheet(
            input_style()
        )

        self.password_input.addAction(
            qta.icon(
                "fa5s.lock",
                color="#18CFFF"
            ),
            QLineEdit.LeadingPosition
        )

        self.password_eye_action = (
            self.password_input.addAction(
                qta.icon(
                    "fa5s.eye",
                    color="#718AA5"
                ),
                QLineEdit.TrailingPosition
            )
        )

        self.password_eye_action.triggered.connect(
            self.toggle_password
        )

        card_layout.addWidget(
            self.password_input
        )

        # ==================================================
        # OPTIONS
        # ==================================================

        options_layout = QHBoxLayout()

        options_layout.setContentsMargins(
            2,
            0,
            2,
            0
        )

        # Remember me

        self.remember_checkbox = QCheckBox(
            "Remember me"
        )

        self.remember_checkbox.setStyleSheet("""
            QCheckBox {
                color: #91A6BD;
                font-size: 12px;
                background: transparent;
            }

            QCheckBox:hover {
                color: #18CFFF;
            }

            QCheckBox::indicator {
                width: 15px;
                height: 15px;
                border-radius: 4px;
                border: 1px solid #45627D;
                background: #07172C;
            }

            QCheckBox::indicator:checked {
                background: #0AA8E8;
                border: 1px solid #18D4FF;
            }
        """)

        # Forgot password

        forgot_button = QPushButton(
            "Forgot password?"
        )

        forgot_button.setCursor(
            Qt.PointingHandCursor
        )

        forgot_button.setStyleSheet("""
            QPushButton {
                color: #18CFFF;
                background: transparent;
                border: none;
                font-size: 12px;
            }

            QPushButton:hover {
                color: #FFFFFF;
            }
        """)

        forgot_button.clicked.connect(
            self.forgot_password
        )

        options_layout.addWidget(
            self.remember_checkbox
        )

        options_layout.addStretch()

        options_layout.addWidget(
            forgot_button
        )

        card_layout.addLayout(
            options_layout
        )

        card_layout.addSpacing(
            6
        )

        # ==================================================
        # LOGIN BUTTON
        # ==================================================

        self.login_button = QPushButton(
            "LOGIN     →"
        )

        self.login_button.setCursor(
            Qt.PointingHandCursor
        )

        self.login_button.setMinimumHeight(
            54
        )

        self.login_button.setStyleSheet(
            login_button_style()
        )

        # Button glow

        button_glow = QGraphicsDropShadowEffect()

        button_glow.setBlurRadius(
            25
        )

        button_glow.setXOffset(
            0
        )

        button_glow.setYOffset(
            0
        )

        button_glow.setColor(
            QColor(
                0,
                200,
                255,
                150
            )
        )

        self.login_button.setGraphicsEffect(
            button_glow
        )

        self.login_button.clicked.connect(
            self.handle_login
        )

        # Enter key support
        self.password_input.returnPressed.connect(
            self.handle_login
        )

        self.username_input.returnPressed.connect(
            self.handle_login
        )

        card_layout.addWidget(
            self.login_button
        )

        card_layout.addSpacing(
            10
        )

        # ==================================================
        # AUTHORIZED PERSONNEL
        # ==================================================

        authorized_layout = QHBoxLayout()

        left_line = QFrame()

        left_line.setFrameShape(
            QFrame.HLine
        )

        left_line.setStyleSheet("""
            QFrame {
                color: #31506A;
                background: #31506A;
                border: none;
                max-height: 1px;
            }
        """)

        right_line = QFrame()

        right_line.setFrameShape(
            QFrame.HLine
        )

        right_line.setStyleSheet("""
            QFrame {
                color: #31506A;
                background: #31506A;
                border: none;
                max-height: 1px;
            }
        """)

        authorized = QLabel(
            "  Authorized Personnel Only  "
        )

        authorized.setAlignment(
            Qt.AlignCenter
        )

        authorized.setStyleSheet("""
            QLabel {
                color: #7189A3;
                font-size: 11px;
                background: transparent;
                border: none;
            }
        """)

        authorized_layout.addWidget(
            left_line
        )

        authorized_layout.addWidget(
            authorized
        )

        authorized_layout.addWidget(
            right_line
        )

        card_layout.addLayout(
            authorized_layout
        )

        # ==================================================
        # ADD CARD TO CENTER
        # ==================================================

        center_layout.addWidget(
            card
        )

        main_layout.addLayout(
            center_layout
        )

    # ======================================================
    # TOGGLE PASSWORD
    # ======================================================

    def toggle_password(self):

        self.password_visible = (
            not self.password_visible
        )

        if self.password_visible:

            self.password_input.setEchoMode(
                QLineEdit.Normal
            )

            self.password_eye_action.setIcon(
                qta.icon(
                    "fa5s.eye-slash",
                    color="#18CFFF"
                )
            )

        else:

            self.password_input.setEchoMode(
                QLineEdit.Password
            )

            self.password_eye_action.setIcon(
                qta.icon(
                    "fa5s.eye",
                    color="#718AA5"
                )
            )

    # ======================================================
    # HANDLE LOGIN
    # ======================================================

    def handle_login(self):

        username = (
            self.username_input.text().strip()
        )

        password = (
            self.password_input.text()
        )

        # --------------------------------------------------
        # EMPTY FIELDS
        # --------------------------------------------------

        if not username or not password:

            QMessageBox.warning(
                self,
                "Login Required",
                "Please enter your username and password."
            )

            return

        # --------------------------------------------------
        # AUTHENTICATION
        # --------------------------------------------------

        if self.controller.authenticate(
            username,
            password
        ):

            # Open Dashboard
            self.dashboard_window = (
                DashboardWindow()
            )

            self.dashboard_window.show()

            # Close Login
            self.close()

        else:

            QMessageBox.warning(
                self,
                "Login Failed",
                "Invalid username or password."
            )

            self.password_input.clear()

            self.password_input.setFocus()

    # ======================================================
    # FORGOT PASSWORD
    # ======================================================

    def forgot_password(self):

        QMessageBox.information(
            self,
            "Password Recovery",
            "Please contact the system administrator."
        )

    # ======================================================
    # RESIZE EVENT
    # ======================================================

    def resizeEvent(
        self,
        event
    ):

        if hasattr(
            self,
            "background"
        ):

            self.background.setGeometry(
                self.rect()
            )

        super().resizeEvent(
            event
        )