from pathlib import Path

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFileDialog, QHBoxLayout, QLabel,
    QProgressBar, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from pdf_merger import DocumentError, merge, page_count


class Task(QThread):
    progress = Signal(int)

    def __init__(self, operation):
        super().__init__()
        self.operation = operation
        self.error = None

    def run(self):
        try:
            self.result = self.operation(self.progress.emit)
        except DocumentError as exc:
            self.error = str(exc)
        except PermissionError:
            self.error = "Comprueba los permisos de lectura y escritura y si el archivo está en uso."
        except FileNotFoundError:
            self.error = "No se encuentra el archivo. Vuelve a seleccionarlo."
        except OSError as exc:
            self.error = f"Error de archivo. {exc.strerror}"
        except Exception:
            self.error = "No se pudo procesar el PDF. Comprueba que se abre correctamente."


class DropZone(QPushButton):
    selected = Signal(object)

    def __init__(self, side, color, background, border, hover):
        super().__init__()
        self.side = side
        self.path = None
        self.pages = 0
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(250, 220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setStyleSheet(f"""
            DropZone {{border: 2px dashed {border}; border-radius: 16px; background: {background}}}
            DropZone[loaded="true"] {{border-style: solid}}
            DropZone:hover, DropZone[over="true"] {{
                border-color: {color}; background: {hover};
            }}
            DropZone[keyFocus="true"] {{border-color: {color}; border-width: 3px}}
            QPushButton#clear {{background: white; color: #42516b; border-radius: 13px;
                          font-size: 19px; border: 1px solid {border}}}
            QPushButton#clear:hover, QPushButton#clear:focus {{border-color: {color}; color: {color}}}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(6)
        layout.addStretch()
        badge = QLabel(side)
        badge.setStyleSheet(f"background:{color}; color:white; font-size:26px; font-weight:700; border-radius:9px")
        badge.setFixedSize(44, 54)
        badge.setAlignment(Qt.AlignCenter)
        layout.addWidget(badge, 0, Qt.AlignCenter)
        layout.addSpacing(6)
        title = QLabel(f"Cara {side}")
        title.setStyleSheet("font-size:21px; font-weight:700")
        layout.addWidget(title, 0, Qt.AlignCenter)
        self.name = QLabel()
        self.name.setTextFormat(Qt.PlainText)
        self.name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.name.setAlignment(Qt.AlignCenter)
        self.name.setStyleSheet("font-weight:600")
        layout.addWidget(self.name)
        self.detail = QLabel()
        self.detail.setStyleSheet(f"color:{color}")
        layout.addWidget(self.detail, 0, Qt.AlignCenter)
        layout.addStretch()
        self.clear = QPushButton("×", self)
        self.clear.setObjectName("clear")
        self.clear.setFixedSize(28, 28)
        self.clear.setAccessibleName(f"Quitar cara {side}")
        self.clear.setToolTip(f"Quitar cara {side}")
        self.clear.clicked.connect(lambda: self.selected.emit(None))
        self.clicked.connect(self.browse)
        self.set_file(None, 0)

    def browse(self):
        name, _ = QFileDialog.getOpenFileName(self, f"Cara {self.side}", "", "PDF (*.pdf *.PDF)")
        if name:
            self.selected.emit(Path(name))

    def set_file(self, path, pages):
        self.path, self.pages = path, pages
        self.set_state("loaded", bool(path))
        self.clear.setVisible(bool(path))
        self.setToolTip(str(path) if path else "")
        self.setAccessibleName(f"Seleccionar cara {self.side}" + (f". {path}" if path else ""))
        self.detail.setText(("1 página" if pages == 1 else f"{pages} páginas")
                            if path else "o haz clic para elegirlo")
        self.refresh_name()

    def refresh_name(self):
        self.name.setText(self.name.fontMetrics().elidedText(
            self.path.name, Qt.ElideMiddle, self.width() - 34
        ) if self.path else "Arrastra un PDF aquí")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.clear.move(self.width() - 42, 14)
        self.refresh_name()

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.set_state("keyFocus", event.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason))

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.set_state("keyFocus", False)

    def set_state(self, name, value):
        self.setProperty(name, value)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile():
            self.set_state("over", True)
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self.set_state("over", False)

    def dropEvent(self, event):
        self.set_state("over", False)
        path = Path(event.mimeData().urls()[0].toLocalFile())
        event.acceptProposedAction()
        self.selected.emit(path)


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DoubleSided")
        self.resize(690, 540)
        self.task = None
        self.setObjectName("window")
        self.setStyleSheet("""
            #window {background:white}
            #window QLabel, #window QCheckBox {color:#192749; font-size:15px}
            #window QLabel {background:transparent}
            QPushButton#merge {background:#3758df; border:none; border-radius:12px;
                               color:white; font-size:21px; font-weight:700}
            QPushButton#merge:hover, QPushButton#merge:focus {background:#2445c6}
            QPushButton#merge:disabled {background:#dde4f5; color:#526385}
            QProgressBar {background:#e2e8fa; border:none; border-radius:3px}
            QProgressBar::chunk {background:#3758df; border-radius:3px}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 26, 32, 28)
        layout.setSpacing(10)
        header = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(QApplication.windowIcon().pixmap(46, 46))
        header.addWidget(logo)
        header.addSpacing(4)
        heading = QVBoxLayout()
        heading.setSpacing(1)
        title = QLabel("DoubleSided")
        title.setStyleSheet("font-size:25px; font-weight:700")
        heading.addWidget(title)
        subtitle = QLabel("Combina anversos y reversos en un solo PDF.")
        subtitle.setStyleSheet("color:#56637b")
        heading.addWidget(subtitle)
        header.addLayout(heading, 1)
        layout.addLayout(header)
        layout.addSpacing(8)
        row = QHBoxLayout()
        row.setSpacing(18)
        self.a = DropZone("A", "#08754e", "#f1fbf6", "#78caa4", "#dcf6e9")
        self.b = DropZone("B", "#b32468", "#fff3f8", "#ec91bb", "#ffe1ef")
        for zone in (self.a, self.b):
            row.addWidget(zone, 1)
            zone.selected.connect(lambda path, z=zone: self.choose(z, path))
        layout.addLayout(row, 1)
        self.reverse = QCheckBox("Invertir el orden de las páginas de la cara B")
        self.reverse.setChecked(True)
        self.rotate_b = QCheckBox("Girar 180° las páginas de la cara B")
        options = QVBoxLayout()
        options.setSpacing(6)
        for option in (self.reverse, self.rotate_b):
            option.setCursor(Qt.PointingHandCursor)
            option.toggled.connect(self.validate)
            options.addWidget(option)
        layout.addLayout(options)
        layout.setAlignment(options, Qt.AlignHCenter)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setAlignment(Qt.AlignCenter)
        self.output = None
        self.open_pdf = QPushButton("Abrir PDF")
        self.open_pdf.setCursor(Qt.PointingHandCursor)
        self.open_pdf.setStyleSheet("""
            QPushButton {background:#dcf6e9; color:#086344; border-radius:8px;
                         padding:7px 14px; font-size:14px; font-weight:600}
            QPushButton:hover, QPushButton:focus {background:#bcedd6}
        """)
        self.open_pdf.clicked.connect(self.open_result)
        feedback = QHBoxLayout()
        feedback.setAlignment(Qt.AlignCenter)
        feedback.addWidget(self.status)
        feedback.addWidget(self.open_pdf)
        layout.addLayout(feedback)
        self.bar = QProgressBar()
        self.bar.setFixedHeight(6)
        self.bar.setTextVisible(False)
        self.bar.hide()
        layout.addWidget(self.bar)
        self.button = QPushButton("Unir")
        self.button.setObjectName("merge")
        self.button.setCursor(Qt.PointingHandCursor)
        self.button.setMinimumHeight(56)
        self.button.clicked.connect(self.join)
        layout.addWidget(self.button)
        self.validate()

    def message(self, text, error=False):
        self.output = None
        self.open_pdf.hide()
        self.status.setToolTip("")
        self.status.setWordWrap(error)
        self.status.setStyleSheet("color:#b32929" if error else "color:#56637b")
        self.status.setText(text)

    def validate(self):
        a, b = self.a, self.b
        ready = bool(a.path and b.path)
        mismatch = ready and a.pages != b.pages
        self.button.setEnabled(ready and not mismatch and not self.task)
        if mismatch:
            self.message("Los PDF deben tener el mismo número de páginas.", True)
        elif ready:
            self.message(f"{2 * a.pages} páginas en total")
        else:
            self.message("El resultado se guardará en la carpeta de la cara A.")

    def choose(self, zone, path):
        other = self.b.path if zone is self.a else self.a.path
        if not path:
            zone.set_file(None, 0)
            self.validate()
            return

        def inspect(progress):
            pages = page_count(path)
            if other and path.samefile(other):
                raise DocumentError("Selecciona dos archivos distintos.")
            return pages

        zone.set_file(None, 0)
        self.start(inspect, lambda pages: zone.set_file(path, pages), "Leyendo PDF…")

    def join(self):
        a, b, reverse = self.a.path, self.b.path, self.reverse.isChecked()
        rotate_b = self.rotate_b.isChecked()
        self.start(lambda progress: merge(a, b, reverse, progress, rotate_b=rotate_b),
                   self.success, "Uniendo páginas…")

    def start(self, operation, done, message):
        self.task = Task(operation)
        self.done = done
        self.setEnabled(False)
        self.message(message)
        self.bar.setRange(0, 0)
        self.bar.show()
        self.task.progress.connect(self.update_progress)
        self.task.finished.connect(self.finish)
        self.task.start()

    def update_progress(self, value):
        self.bar.setRange(0, 100)
        self.bar.setValue(value)
        if value == 95:
            self.message("Guardando PDF…")

    def finish(self):
        task, self.task = self.task, None
        self.bar.hide()
        self.setEnabled(True)
        if not task.error:
            self.done(task.result)
        if self.output is None:
            self.validate()
        if task.error:
            self.message(task.error, True)

    def closeEvent(self, event):
        if self.task:
            event.ignore()
        else:
            event.accept()

    def success(self, result):
        path, pages = result
        self.output = path
        self.status.setStyleSheet("color:#08754e; font-weight:600")
        self.status.setText(f"Terminado · {pages} páginas")
        self.status.setToolTip(str(path))
        self.open_pdf.setToolTip(str(path))
        self.open_pdf.show()

    def open_result(self):
        if self.output and not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.output))):
            self.message(f"No se pudo abrir {self.output}", True)
