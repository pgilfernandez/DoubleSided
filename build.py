import sys
from pathlib import Path

import PyInstaller.__main__


def build():
    icon = {"win32": "assets/icon.ico", "darwin": "assets/icon.icns"}.get(sys.platform)
    options = [
        "--noconfirm", "--windowed", "--name=DoubleSided",
        "--onedir" if sys.platform == "darwin" else "--onefile",
        "--add-data=src/icon.png:.",
        "--add-data=src/x.svg:.",
        "--add-data=src/LICENSE-lucide.txt:.",
    ]
    if icon:
        options.append(f"--icon={icon}")
    PyInstaller.__main__.run([*options, "src/main.py"])


if __name__ == "__main__":
    if not Path("src/main.py").is_file():
        sys.exit("Ejecuta build.py desde la raíz de DoubleSided.")
    build()
