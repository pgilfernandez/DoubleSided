from pathlib import Path

from artwork import Stack, Interleave, animate, reduced_motion
from i18n import tr

from PySide6.QtCore import QSize, Qt, QThread, QUrl, Signal
from PySide6.QtGui import (
    QColor, QDesktopServices, QIcon, QLinearGradient, QPainter, QPen, QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFileDialog, QHBoxLayout, QLabel,
    QGraphicsDropShadowEffect, QGraphicsOpacityEffect, QProgressBar, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from pdf_merger import DocumentError, merge, page_count


def remove_icon(color):
    svg = Path(__file__).with_name("x.svg").read_bytes()
    image = QPixmap()
    image.loadFromData(svg.replace(b"currentColor", color.encode()), "SVG")
    return QIcon(image)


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
            self.error = tr("permission")
        except FileNotFoundError:
            self.error = tr("missing")
        except OSError as exc:
            self.error = tr("file_error", exc.strerror)
        except Exception:
            self.error = tr("failed")


class Switch(QCheckBox):
    def __init__(self, label):
        super().__init__(label)
        self.setStyleSheet("""
            QCheckBox {spacing:10px; padding:3px; background:transparent}
            QCheckBox::indicator {width:38px; height:22px; background:transparent; border:none}
        """)
        self.setMinimumHeight(30)
        self.position = 0.0
        self.slide = animate(self, 0, 1, 150, self.move_thumb)
        self.toggled.connect(self.toggle_thumb)

    def move_thumb(self, value):
        self.position = value
        self.update()

    def toggle_thumb(self, checked):
        self.slide.stop()
        if not self.isVisible() or reduced_motion():
            self.move_thumb(float(checked))
            return
        self.slide.setStartValue(self.position)
        self.slide.setEndValue(float(checked))
        self.slide.start()

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(self.width() - 41 if self.isRightToLeft() else 3,
                          (self.height() - 22) // 2)
        color = QColor("#b32468" if self.isChecked() else "#8793a7")
        if self.hasFocus():
            painter.setPen(QPen(QColor("#192749"), 1))
            painter.drawRoundedRect(-2, -2, 42, 26, 13, 13)
        painter.setPen(Qt.NoPen)
        painter.setBrush(color.darker(115) if self.underMouse() else color)
        painter.drawRoundedRect(0, 0, 38, 22, 11, 11)
        painter.setBrush(Qt.white)
        ratio = 1 - self.position if self.isRightToLeft() else self.position
        painter.drawEllipse(3 + round(16 * ratio), 3, 16, 16)


class DropZone(QPushButton):
    selected = Signal(object)

    def __init__(self, side):
        super().__init__()
        self.side = side
        self.path = None
        self.pages = 0
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(265, 300)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(6)
        layout.addStretch()
        self.stack = Stack(side)
        layout.addWidget(self.stack, 0, Qt.AlignCenter)
        title = QLabel(tr("side", side))
        title.setObjectName("side")
        layout.addWidget(title, 0, Qt.AlignCenter)
        self.name = QLabel()
        self.name.setTextFormat(Qt.PlainText)
        self.name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.name.setAlignment(Qt.AlignCenter)
        self.name.setStyleSheet("font-weight:600")
        layout.addWidget(self.name)
        self.detail = QLabel()
        self.detail.setObjectName("detail")
        layout.addWidget(self.detail, 0, Qt.AlignCenter)
        layout.addStretch()
        self.clear = QPushButton(self)
        self.clear.setObjectName("clear")
        self.clear.setFixedSize(36, 36)
        self.clear.setIconSize(QSize(24, 24))
        self.clear.setAccessibleName(tr("remove", side))
        self.clear.setToolTip(tr("remove", side))
        self.clear.clicked.connect(lambda: self.selected.emit(None))
        self.clicked.connect(self.browse)
        self.set_file(None, 0)

    def enterEvent(self, event):
        super().enterEvent(event)
        self.stack.pose(1)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.stack.pose(0)

    def browse(self):
        name, _ = QFileDialog.getOpenFileName(self, tr("side", self.side), "", "PDF (*.pdf *.PDF)")
        if name:
            self.selected.emit(Path(name))

    def set_file(self, path, pages):
        self.path, self.pages = path, pages
        self.set_state("loaded", bool(path))
        self.clear.setVisible(bool(path))
        self.setToolTip(str(path) if path else "")
        self.setAccessibleName(tr("select", self.side) + (f". {path}" if path else ""))
        self.detail.setText((tr("single") if pages == 1 else tr("pages", pages))
                            if path else tr("click"))
        self.refresh_name()

    def refresh_name(self):
        self.name.setText(self.name.fontMetrics().elidedText(
            self.path.name, Qt.ElideMiddle, self.width() - 34
        ) if self.path else tr("drop"))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.clear.move(self.width() - 48, 12)
        self.refresh_name()

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.set_state("keyFocus", event.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason))

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.set_state("keyFocus", False)

    def set_state(self, name, value):
        if name == "over":
            self.stack.pose(2 if value else 0)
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
        self.resize(790, 558)
        self.task = None
        self.setObjectName("window")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 26, 32, 28)
        layout.setSpacing(10)
        heading = QLabel(tr("subtitle"))
        heading.setAlignment(Qt.AlignCenter)
        heading.setWordWrap(True)
        heading.setStyleSheet("font-size:20px; font-weight:600")
        layout.addWidget(heading)
        layout.addSpacing(8)
        row = QHBoxLayout()
        row.setSpacing(18)
        self.a = DropZone("A")
        self.b = DropZone("B")
        for zone in (self.a, self.b):
            row.addWidget(zone, 1)
            zone.selected.connect(lambda path, z=zone: self.choose(z, path))
        layout.addLayout(row, 1)
        self.reverse = Switch(tr("reverse"))
        self.reverse.setChecked(True)
        self.rotate_b = Switch(tr("rotate"))
        options = QVBoxLayout()
        options.setSpacing(6)
        for option in (self.reverse, self.rotate_b):
            option.setCursor(Qt.PointingHandCursor)
            option.toggled.connect(self.validate)
            options.addWidget(option)
        self.b.layout().addLayout(options)
        self.b.layout().setAlignment(options, Qt.AlignHCenter)
        self.a.layout().addSpacing(options.sizeHint().height() + self.b.layout().spacing())
        self.status = QLabel()
        self.status.setObjectName("status")
        self.status.setTextFormat(Qt.PlainText)
        self.status.setAlignment(Qt.AlignCenter)
        self.output = None
        self.open_pdf = QPushButton(tr("open"))
        self.open_pdf.setCursor(Qt.PointingHandCursor)
        self.open_pdf.setObjectName("open")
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
        self.button = QPushButton(tr("merge"))
        self.button.setObjectName("merge")
        self.button.setCursor(Qt.PointingHandCursor)
        self.button.setMinimumHeight(56)
        self.button.clicked.connect(self.join)
        layout.addWidget(self.button)
        self.glow = QGraphicsDropShadowEffect(self.button)
        self.glow.setOffset(0, 3)
        self.glow.setBlurRadius(25)
        self.glow.setEnabled(False)
        self.button.setGraphicsEffect(self.glow)
        self.illuminate = animate(self, 0, 155, 320, self.set_glow)
        self.fade = QGraphicsOpacityEffect(self.status)
        self.fade.setEnabled(False)
        self.status.setGraphicsEffect(self.fade)
        self.confirm = animate(self, 0.3, 1, 260, self.fade.setOpacity)
        self.interleave = Interleave(self)
        self.hints = QApplication.styleHints()
        self.hints.colorSchemeChanged.connect(self.apply_theme)
        self.apply_theme(self.hints.colorScheme())
        self.validate()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.scale(self.width() / 800, self.height() / 550)
        base = QLinearGradient(0, 0, 100, 550)
        base.setColorAt(0, QColor("#352164" if self.dark else "#d2c2ff"))
        base.setColorAt(1, QColor("#100c29" if self.dark else "#fffbff"))
        painter.fillRect(0, 0, 800, 550, base)

        # Coordinates follow the original 800 × 550 design.
        def glow(x, y, radius, color):
            light = QRadialGradient(x, y, radius)
            tint = QColor(color)
            light.setColorAt(0, tint)
            tint.setAlpha(0)
            light.setColorAt(1, tint)
            painter.fillRect(0, 0, 800, 550, light)

        glow(40, 70, 420, "#98462bbb" if self.dark else "#958863ff")
        glow(710, 80, 440, "#967c176f" if self.dark else "#a5ff76c1")
        left, right = (590, 210) if self.isRightToLeft() else (210, 590)
        glow(left, 182, 180, "#480ba88c" if self.dark else "#af53ffd2")
        glow(right, 182, 180, "#48ed398e" if self.dark else "#85ff68ac")
        if self.button.isEnabled():
            glow(400, 510, 190, "#85783aed" if self.dark else "#688c52ff")

    def apply_theme(self, scheme):
        dark = scheme == Qt.ColorScheme.Dark
        self.dark = dark
        self.update()
        ink, muted = ("#ffffff", "#dfd9f6") if dark else ("#211838", "#504668")
        disabled = "#3e335b" if dark else "#dfd8ef"
        self.setStyleSheet(f"""
            QLabel, QCheckBox {{color:{ink}; font-size:15px; background:transparent}}
            QLabel#status {{color:{muted}}}
            QLabel#status[state="error"] {{color:{'#ffb5be' if dark else '#a51c36'}}}
            QLabel#status[state="done"] {{color:{'#63f4c8' if dark else '#006849'}; font-weight:600}}
            QPushButton#merge {{border:1px solid #aa81ef; border-radius:27px;
                background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #7037de,stop:1 #b51a80);
                color:white; font-size:21px; font-weight:700}}
            QPushButton#merge:hover, QPushButton#merge:focus {{background:#7838cc; border:2px solid {ink}}}
            QPushButton#merge:disabled {{background:{disabled}; color:{muted}; border:1px solid #937fae}}
            QPushButton#open {{background:#d2f9eb; color:#06543e; border-radius:14px;
                padding:7px 16px; font-size:14px; font-weight:600}}
            QPushButton#open:hover, QPushButton#open:focus {{background:#92efcd}}
            QProgressBar {{background:{disabled}; border:none; border-radius:3px}}
            QProgressBar::chunk {{background:#b175fb; border-radius:3px}}
        """)
        for zone, color, tint in (
            (self.a, "#63f4c8" if dark else "#007354", "57,220,170"),
            (self.b, "#ff9ed2" if dark else "#aa1761", "255,115,184"),
        ):
            zone.clear.setIcon(remove_icon(color))
            zone.setStyleSheet(f"""
                DropZone {{border:3px dashed {color}; border-radius:24px;
                    background:qlineargradient(x1:0,y1:0,x2:0,y2:1,
                    stop:0 rgba(255,255,255,{35 if dark else 148}),stop:1 rgba(255,255,255,{12 if dark else 192}))}}
                DropZone[loaded="true"] {{border-style:solid}}
                DropZone:hover, DropZone[over="true"] {{background:rgba({tint},62)}}
                DropZone[keyFocus="true"] {{border-color:{ink}}}
                QLabel#side {{color:{color}; font-size:24px; font-weight:700}}
                QLabel#detail {{color:{muted}}}
                QCheckBox {{color:{color}}}
                QPushButton#clear {{background:transparent; border:none; border-radius:18px}}
                QPushButton#clear:hover, QPushButton#clear:focus {{background:rgba({tint},78)}}
                QPushButton#clear:pressed {{background:rgba({tint},110)}}
            """)

    def set_glow(self, alpha):
        self.glow.setColor(QColor(160, 68, 242, round(alpha)))

    def set_status(self, text, state):
        self.confirm.stop()
        self.fade.setEnabled(state == "done" and not reduced_motion())
        if self.fade.isEnabled():
            self.fade.setOpacity(0.3)
            self.confirm.start()
        self.status.setProperty("state", state)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.setText(text)

    def message(self, text, error=False):
        self.output = None
        self.open_pdf.hide()
        self.status.setToolTip("")
        self.status.setWordWrap(error)
        self.set_status(text, "error" if error else "normal")

    def validate(self):
        a, b = self.a, self.b
        ready = bool(a.path and b.path)
        mismatch = ready and a.pages != b.pages
        enabled = ready and not mismatch and not self.task
        self.button.setEnabled(enabled)
        self.update()
        if enabled != self.glow.isEnabled():
            self.illuminate.stop()
            self.glow.setEnabled(enabled)
            if enabled:
                self.set_glow(155 if reduced_motion() else 0)
                if not reduced_motion():
                    self.illuminate.start()
        if mismatch:
            self.message(tr("mismatch"), True)
        elif ready:
            self.message(tr("total", 2 * a.pages))
        else:
            self.message(tr("destination"))

    def choose(self, zone, path):
        if not path:
            zone.set_file(None, 0)
            self.validate()
            return

        zone.set_file(None, 0)
        self.start(lambda _: page_count(path), lambda pages: zone.set_file(path, pages), tr("reading"))

    def join(self):
        a, b, reverse = self.a.path, self.b.path, self.reverse.isChecked()
        rotate_b = self.rotate_b.isChecked()
        self.interleave.run()
        self.start(lambda progress: merge(a, b, reverse, progress, rotate_b=rotate_b),
                   self.success, tr("merging"))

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
            self.message(tr("saving"))

    def finish(self):
        task, self.task = self.task, None
        self.interleave.stop()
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
        self.set_status("✓  " + tr("done", pages), "done")
        self.status.setToolTip(str(path))
        self.open_pdf.setToolTip(str(path))
        self.open_pdf.show()

    def open_result(self):
        if self.output and not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.output))):
            self.message(tr("open_error", self.output), True)
