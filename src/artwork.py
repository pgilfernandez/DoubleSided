from pathlib import Path

from PySide6.QtCore import QEasingCurve, QSettings, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QApplication, QWidget


def reduced_motion():
    hints = QApplication.styleHints()
    if not hasattr(hints, "accessibility"):
        # Qt 6.9 on Monterey predates QAccessibilityHints.
        preferences = Path.home() / "Library/Preferences/com.apple.universalaccess.plist"
        return QSettings(str(preferences), QSettings.NativeFormat).value("reduceMotion", False, bool)
    accessibility = hints.accessibility()
    return accessibility.motionPreference().name == "ReducedMotion"


def animate(owner, start, end, duration, callback):
    animation = QVariantAnimation(owner)
    animation.setDuration(0 if reduced_motion() else duration)
    animation.setEasingCurve(QEasingCurve.OutCubic)
    animation.setStartValue(float(start))
    animation.setEndValue(float(end))
    animation.valueChanged.connect(callback)
    return animation


def sheet(painter, side):
    colors = {"A": ("#78ffda", "#009977", "#07516b"),
              "B": ("#ffa6d7", "#df277e", "#8b1c69"),
              None: ("#f0ebff", "#9487cb", None)}
    top, bottom, mark = colors[side]
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(15, 5, 50, 12))
    for k in range(1, 7):
        painter.drawRoundedRect(-32-k, -37-k, 64+2*k, 82+2*k, 10+k, 10+k)
    gradient = QLinearGradient(-32, -41, 28, 40)
    gradient.setColorAt(0, QColor(top))
    gradient.setColorAt(1, QColor(bottom))
    painter.setPen(QPen(QColor(255, 255, 255, 180), 1.2))
    painter.setBrush(gradient)
    painter.drawRoundedRect(-32, -41, 64, 82, 9, 9)
    if mark:
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(mark))
        painter.drawRoundedRect(-21, -26, 20, 5, 2, 2)
        painter.setBrush(QColor(255, 255, 255, 205))
        for i in range(4):
            painter.drawRoundedRect(-21, -10+i*9, 26 if i == 3 else 42, 3, 1, 1)


class Stack(QWidget):
    def __init__(self, side):
        super().__init__()
        self.setFixedSize(170, 124)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.side = side
        self.lift = 0
        self.motion = animate(self, 0, 1, 220, self.move_paper)

    def move_paper(self, value):
        self.lift = value
        self.update()

    def pose(self, level):
        self.motion.stop()
        self.motion.setStartValue(float(self.lift))
        self.motion.setEndValue(float(level))
        if reduced_motion():
            self.move_paper(0)
        else:
            self.motion.start()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(85, 62 - 4*self.lift)
        direction = 1 if self.side == "A" else -1
        if self.isRightToLeft():
            direction *= -1
        for n in (2, 1, 0):
            p.save()
            p.rotate(direction * (8 - 12*n - n*self.lift*2))
            p.translate(-direction*n*(6 + self.lift*3), n*2)
            sheet(p, None if n else self.side)
            p.restore()


class Interleave(QWidget):
    def __init__(self, window):
        super().__init__(window)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hide()
        self.phase = 0
        self.motion = animate(self, 0, 2, 1200, self.advance)
        self.motion.setEasingCurve(QEasingCurve.Linear)
        self.motion.setLoopCount(-1)

    def advance(self, phase):
        self.phase = phase
        self.update()

    def run(self):
        if not reduced_motion():
            self.resize(self.parent().size())
            self.raise_()
            self.show()
            self.motion.start()

    def stop(self):
        self.motion.stop()
        self.hide()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        parent = self.parent()
        for index, zone in enumerate((parent.a, parent.b)):
            t = (self.phase + index) % 2
            if t > 1:
                continue
            start = zone.stack.mapTo(parent, zone.stack.rect().center())
            p.save()
            p.translate(start.x()*(1-t) + parent.width()*t/2, start.y() + 38*t*t)
            p.setOpacity(min(1, (1-t)*5, t*8))
            p.scale(1-t*.32, 1-t*.32)
            sheet(p, zone.side)
            p.restore()
