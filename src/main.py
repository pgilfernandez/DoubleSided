import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from i18n import LANGUAGE
from interface import Window


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setLayoutDirection(Qt.RightToLeft if LANGUAGE == "ar" else Qt.LeftToRight)
    app.setApplicationName("DoubleSided")
    app.setStyle("Fusion")
    app.setWindowIcon(QIcon(str(Path(__file__).with_name("icon.png"))))
    window = Window()
    window.show()
    sys.exit(app.exec())
