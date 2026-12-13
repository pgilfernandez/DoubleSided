import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pypdf import PdfReader, PdfWriter
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QImage, QPainter, QPdfWriter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import i18n
from interface import Window
from pdf_merger import DocumentError, merge, page_count

app = QApplication.instance() or QApplication([])


def create(path, widths, password=None):
    writer = PdfWriter()
    for width in widths:
        writer.add_blank_page(width, 500)
    if password:
        writer.encrypt(password)
    writer.write(str(path))


def widths(path):
    with path.open("rb") as stream:
        return [page.mediabox.width for page in PdfReader(stream).pages]


class MergeTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.a = Path(folder.name) / "Anversos región.pdf"
        self.b = self.a.parent / "otros" / "B.PDF"
        self.b.parent.mkdir()
        create(self.a, [101, 102, 103])
        create(self.b, [201, 202, 203])

    def test_localized_output(self):
        for language in i18n.MESSAGES:
            with self.subTest(language=language), patch.object(i18n, "LANGUAGE", language):
                stem = f"{self.a.stem}_{i18n.tr('merged_suffix')}"
                first, _ = merge(self.a, self.b)
                second, _ = merge(self.a, self.b)
                self.assertEqual(first.name, f"{stem}.pdf")
                self.assertEqual(second.name, f"{stem}_2.pdf")
        with patch.object(i18n, "LANGUAGE", i18n.language_for("ja-JP")):
            fallback, _ = merge(self.a, self.b)
            self.assertEqual(fallback.name, f"{self.a.stem}_merged_3.pdf")

    @patch.object(i18n, "LANGUAGE", "es")
    def test_reverse_and_location(self):
        before = [p.read_bytes() for p in (self.a, self.b)]
        result, total = merge(self.a, self.b)
        self.assertEqual(total, 6)
        self.assertEqual(result, self.a.with_name("Anversos región_unido.pdf"))
        self.assertEqual(widths(result), [101, 203, 102, 202, 103, 201])
        self.assertEqual(before, [p.read_bytes() for p in (self.a, self.b)])

    def test_rotate_only_back(self):
        writer = PdfWriter()
        for i, angle in enumerate((0, 90, 180)):
            writer.add_blank_page(201 + i, 500).rotate(angle)
        writer.write(str(self.b))
        original = self.b.read_bytes()
        for reverse in (True, False):
            for rotate in (True, False):
                result, _ = merge(self.a, self.b, reverse, rotate_b=rotate)
                expected = [180, 270, 0] if rotate else [0, 90, 180]
                if reverse:
                    expected.reverse()
                with result.open("rb") as stream:
                    angles = [p.rotation % 360 for p in PdfReader(stream).pages]
                self.assertEqual(angles[::2], [0, 0, 0])
                self.assertEqual(angles[1::2], expected)
        self.assertEqual(original, self.b.read_bytes())

    def test_forward_and_collision(self):
        first, _ = merge(self.a, self.b)
        second, _ = merge(self.a, self.b, False)
        self.assertEqual(second.stem, first.stem + "_2")
        self.assertEqual(widths(second), [101, 201, 102, 202, 103, 203])
        self.assertEqual(widths(first)[1], 203)

    def test_scanned_images(self):
        def scan(path, colors):
            pdf = QPdfWriter(str(path))
            painter = QPainter(pdf)
            for index, color in enumerate(colors):
                if index:
                    pdf.newPage()
                image = QImage(120, 160, QImage.Format_RGB32)
                image.fill(color)
                painter.drawImage(0, 0, image)
            painter.end()

        def streams(path):
            with path.open("rb") as stream:
                images = []
                for page in PdfReader(stream).pages:
                    objects = page["/Resources"]["/XObject"]
                    images.append(next(iter(objects.values())).get_object().get_data())
                return images

        scan(self.a, [Qt.red, Qt.blue])
        scan(self.b, [Qt.yellow, Qt.green])
        a, b = streams(self.a), streams(self.b)
        self.assertEqual(len(set(a + b)), 4)
        result, _ = merge(self.a, self.b)
        self.assertEqual(streams(result), [a[0], b[1], a[1], b[0]])

    def test_same_file(self):
        original = self.a.read_bytes()
        result, _ = merge(self.a, self.a, rotate_b=True)
        self.assertEqual(widths(result), [101, 103, 102, 102, 103, 101])
        with result.open("rb") as stream:
            self.assertEqual([page.rotation for page in PdfReader(stream).pages], [0, 180] * 3)
        self.assertEqual(original, self.a.read_bytes())

    def test_reject_invalid_pairs(self):
        create(self.b, [201])
        with self.assertRaises(DocumentError):
            merge(self.a, self.b)
        self.assertEqual(list(self.a.parent.glob("*.pdf")), [self.a])

    def test_unreadable(self):
        create(self.b, [201], "password")
        with self.assertRaises(DocumentError):
            page_count(self.b)
        create(self.b, [])
        with self.assertRaises(DocumentError):
            page_count(self.b)
        self.b.write_bytes(b"broken")
        with self.assertRaises(DocumentError):
            page_count(self.b)

    def test_failed_write(self):
        with patch.object(PdfWriter, "write", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                merge(self.a, self.b)
        self.assertEqual(list(self.a.parent.glob("*.pdf")), [self.a])

    def test_drop_zone_hover_and_border(self):
        window = Window()
        self.addCleanup(window.close)
        window.show()
        app.processEvents()
        for zone in (window.a, window.b):
            for path in (None, self.a, None):
                zone.set_file(path, 3 if path else 0)
                backgrounds = []
                for target in (window, zone):
                    QTest.mouseMove(target, QPoint(30, 30))
                    app.processEvents()
                    image = zone.grab().toImage()
                    scale = image.devicePixelRatio()
                    backgrounds.append(image.pixel(int(30 * scale), int(30 * scale)))
                    # A dashed edge alternates between the border and the fill.
                    edge = {image.pixel(int(x * scale), int(scale)) for x in range(40, 200)}
                    self.assertEqual(len(edge) == 1, bool(path))
                self.assertNotEqual(*backgrounds)

    def test_background_has_distinct_violet_and_magenta_lights(self):
        window = Window()
        self.addCleanup(window.close)
        for scheme in (Qt.ColorScheme.Light, Qt.ColorScheme.Dark):
            window.apply_theme(scheme)
            for width in (790, 1060):
                window.resize(width, 558)
                image = window.grab().toImage()
                y = image.height() // 16
                left = image.pixelColor(image.width() // 16, y)
                right = image.pixelColor(image.width() * 15 // 16, y)
                self.assertTrue(240 <= left.hue() <= 275)
                self.assertTrue(285 <= right.hue() <= 340)
                self.assertGreater(min(left.saturation(), right.saturation()), 65)

    def test_theme_and_width(self):
        window = Window()
        self.addCleanup(window.close)
        window.show()
        for scheme in (Qt.ColorScheme.Light, Qt.ColorScheme.Dark):
            window.apply_theme(scheme)
            app.processEvents()
            self.assertEqual(window.button.width(), window.width() - 2 * window.layout().contentsMargins().left())
            for zone in (window.a, window.b):
                image = zone.grab().toImage()
                scale = image.devicePixelRatio()
                # The first three logical pixels contain the alternating border.
                for y in range(4):
                    colors = {image.pixel(int(x * scale), int(y * scale)) for x in range(50, 180)}
                    self.assertEqual(len(colors) > 1, y < 3)

    @patch("artwork.reduced_motion", return_value=True)
    def test_reduced_motion(self, _):
        window = Window()
        self.addCleanup(window.close)
        window.interleave.run()
        self.assertTrue(window.interleave.isHidden())
        window.a.stack.pose(2)
        self.assertEqual(window.a.stack.lift, 0)

    def test_languages(self):
        for tag in ("es-MX", "en_US", "pt-BR", "pt-PT", "it-IT", "it-CH", "ar-EG", "zh-Hans-CN", "hi-IN", "bn-BD", "fr-CA", "de-DE", "de-AT", "ja-JP"):
            language = i18n.language_for(tag)
            self.assertEqual(language, "en" if tag == "ja-JP" else tag[:2])
            with patch.object(i18n, "LANGUAGE", language):
                window = Window()
                self.assertEqual(window.button.text(), i18n.MESSAGES[language]["merge"])
                self.assertEqual(i18n.MESSAGES[language].keys(), i18n.MESSAGES["en"].keys())
                for key, text in i18n.MESSAGES["en"].items():
                    self.assertEqual("{0}" in text, "123" in i18n.tr(key, 123))
                window.close()

    @patch.object(i18n, "LANGUAGE", "es")
    def test_window(self):
        window = Window()
        self.addCleanup(window.close)
        window.show()

        def wait():
            self.assertTrue(window.task.wait(5000))
            app.processEvents()
            self.assertIsNone(window.task)

        def drop(zone, path):
            mime = QMimeData()
            mime.setUrls([QUrl.fromLocalFile(str(path))])
            args = Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier
            try:
                enter = QDragEnterEvent(QPointF(10, 10), *args)
            except TypeError:  # Qt 6.9 accepts integer positions only.
                enter = QDragEnterEvent(QPoint(10, 10), *args)
            app.sendEvent(zone, enter)
            app.sendEvent(zone, QDropEvent(QPointF(10, 10), *args))
            wait()

        drop(window.a, self.a)
        self.assertFalse(window.button.isEnabled())
        drop(window.b, self.a)
        self.assertEqual(window.b.path, window.a.path)
        self.assertTrue(window.button.isEnabled())
        window.b.clear.click()
        self.assertIsNone(window.b.path)
        self.assertEqual(window.a.path, self.a)
        create(self.b, [201])
        drop(window.b, self.b)
        self.assertFalse(window.button.isEnabled())
        create(self.b, [201, 202, 203])
        drop(window.b, self.b)
        self.assertTrue(window.button.isEnabled())
        self.assertTrue(window.reverse.isChecked())
        self.assertFalse(window.rotate_b.isChecked())
        with patch("interface.QFileDialog.getOpenFileName", return_value=("", "")) as browse:
            for switch in (window.reverse, window.rotate_b):
                self.assertIs(switch.parentWidget(), window.b)
                QTest.mouseClick(switch, Qt.LeftButton, pos=QPoint(12, 14))
                if switch is window.reverse:
                    self.assertFalse(switch.isChecked())
                    QTest.keyClick(switch, Qt.Key_Space)
            browse.assert_not_called()
        self.assertTrue(window.rotate_b.isChecked())
        self.assertEqual(window.status.text(), "6 páginas en total")
        self.assertFalse(window.open_pdf.isVisible())
        window.button.click()
        wait()
        self.assertEqual(window.status.text(), "✓  Terminado · 6 páginas")
        self.assertTrue(window.open_pdf.isVisible())
        self.assertEqual(widths(window.output), [101, 203, 102, 202, 103, 201])
        with window.output.open("rb") as stream:
            self.assertEqual([p.rotation for p in PdfReader(stream).pages], [0, 180] * 3)
        with patch("interface.QDesktopServices.openUrl") as open_url:
            window.open_pdf.click()
            open_url.assert_called_once_with(QUrl.fromLocalFile(str(window.output)))
        window.reverse.click()
        self.assertFalse(window.open_pdf.isVisible())
        self.assertEqual(window.status.text(), "6 páginas en total")
        window.a.clear.click()
        self.assertFalse(window.button.isEnabled())
