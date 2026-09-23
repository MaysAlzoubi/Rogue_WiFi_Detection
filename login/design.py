from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import (
    QPainter,
    QColor,
    QLinearGradient,
    QPen,
)
from PySide6.QtWidgets import QWidget


# ==========================================================
# LOGIN BACKGROUND
# ==========================================================

class LoginBackground(QWidget):

    def __init__(self, parent=None):

        super().__init__(parent)

        self.setAttribute(
            Qt.WA_TranslucentBackground
        )

    # ======================================================
    # PAINT BACKGROUND
    # ======================================================

    def paintEvent(self, event):

        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.Antialiasing
        )

        width = self.width()
        height = self.height()

        # --------------------------------------------------
        # DARK GRADIENT
        # --------------------------------------------------

        gradient = QLinearGradient(
            0,
            0,
            width,
            height
        )

        gradient.setColorAt(
            0.0,
            QColor("#020817")
        )

        gradient.setColorAt(
            0.45,
            QColor("#06152B")
        )

        gradient.setColorAt(
            1.0,
            QColor("#010611")
        )

        painter.fillRect(
            self.rect(),
            gradient
        )

        # --------------------------------------------------
        # NETWORK LINES
        # --------------------------------------------------

        pen = QPen(
            QColor(
                0,
                190,
                255,
                42
            )
        )

        pen.setWidth(
            2
        )

        painter.setPen(
            pen
        )

        for offset in range(
            -120,
            height + 200,
            120
        ):

            points = [
                QPoint(
                    0,
                    offset
                ),

                QPoint(
                    width // 4,
                    offset - 80
                ),

                QPoint(
                    width // 2,
                    offset + 35
                ),

                QPoint(
                    (width * 3) // 4,
                    offset - 55
                ),

                QPoint(
                    width,
                    offset + 25
                ),
            ]

            for i in range(
                len(points) - 1
            ):

                painter.drawLine(
                    points[i],
                    points[i + 1]
                )

        # --------------------------------------------------
        # NETWORK NODES
        # --------------------------------------------------

        nodes = [
            (75, 110),
            (180, 230),
            (width - 120, 125),
            (width - 210, 270),
            (110, height - 120),
            (width - 100, height - 145),
        ]

        for x, y in nodes:

            if (
                0 <= x < width
                and
                0 <= y < height
            ):

                painter.setPen(
                    Qt.NoPen
                )

                # Outer glow
                painter.setBrush(
                    QColor(
                        0,
                        200,
                        255,
                        28
                    )
                )

                painter.drawEllipse(
                    x - 15,
                    y - 15,
                    30,
                    30
                )

                # Inner glow
                painter.setBrush(
                    QColor(
                        0,
                        200,
                        255,
                        65
                    )
                )

                painter.drawEllipse(
                    x - 8,
                    y - 8,
                    16,
                    16
                )

                # Core
                painter.setBrush(
                    QColor(
                        "#20D5FF"
                    )
                )

                painter.drawEllipse(
                    x - 3,
                    y - 3,
                    6,
                    6
                )

        # --------------------------------------------------
        # DOT GRID
        # --------------------------------------------------

        painter.setBrush(
            QColor(
                100,
                190,
                255,
                22
            )
        )

        for x in range(
            25,
            width,
            35
        ):

            for y in range(
                25,
                height,
                35
            ):

                painter.drawEllipse(
                    x,
                    y,
                    2,
                    2
                )

        painter.end()


# ==========================================================
# INPUT STYLE
# ==========================================================

def input_style():

    return """
        QLineEdit {

            background-color:
                rgba(5, 18, 38, 235);

            border:
                1px solid rgba(50, 120, 170, 150);

            border-radius:
                11px;

            padding:
                13px 15px;

            color:
                #FFFFFF;

            font-size:
                14px;

            selection-background-color:
                #087ED8;
        }

        QLineEdit:focus {

            border:
                2px solid #19D7FF;

            background-color:
                rgba(7, 24, 48, 245);
        }

        QLineEdit::placeholder {

            color:
                #7189A3;
        }
    """


# ==========================================================
# LOGIN BUTTON STYLE
# ==========================================================

def login_button_style():

    return """
        QPushButton {

            background-color:
                #087ED8;

            color:
                #FFFFFF;

            border:
                1px solid #19D7FF;

            border-radius:
                11px;

            padding:
                14px;

            font-size:
                15px;

            font-weight:
                bold;
        }

        QPushButton:hover {

            background-color:
                #0A9AE8;

            border:
                1px solid #62E9FF;
        }

        QPushButton:pressed {

            background-color:
                #0569B5;
        }
    """