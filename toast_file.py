from PyQt5 import QtWidgets, QtCore


class Toast(QtWidgets.QWidget):
    def __init__(self, parent=None, texto="", timeout=3000):
        super().__init__(parent)

        self.setWindowFlags(
            QtCore.Qt.ToolTip | QtCore.Qt.FramelessWindowHint
        )
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)

        layout = QtWidgets.QVBoxLayout(self)
        label = QtWidgets.QLabel(texto)
        label.setStyleSheet("""
            QLabel {
                color: white;
                font-size: 20px;
            }
        """)

        container = QtWidgets.QFrame()
        container.setStyleSheet("""
            QFrame {
                background-color: rgba(30, 30, 30, 220);
                border-radius: 10px;
                padding: 10px;
            }
        """)
        c_layout = QtWidgets.QVBoxLayout(container)
        c_layout.addWidget(label)

        layout.addWidget(container)

        self.adjustSize()
        self.opacity = QtWidgets.QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.opacity)

        self.anim = QtCore.QPropertyAnimation(self.opacity, b"opacity")
        self.anim.setDuration(500)
        self.anim.setStartValue(0)
        self.anim.setEndValue(1)

        self.anim.start()

        QtCore.QTimer.singleShot(timeout, self.fade_out)

    def show_(self):
        if self.parent():
            geo = self.parent().geometry()
            x = geo.x() + geo.width() - self.width() - 200
            y = geo.y() + geo.height() - self.height() - 150
            self.move(x, y)

        self.show()

    def fade_out(self):
        self.anim = QtCore.QPropertyAnimation(self.opacity, b"opacity")
        self.anim.setDuration(500)
        self.anim.setStartValue(1)
        self.anim.setEndValue(0)
        self.anim.finished.connect(self.close)
        self.anim.start()