"""Check the deployment target of every Intel binary bundled by PyInstaller."""

import plistlib
from pathlib import Path

from macholib.MachO import MachO
from macholib.mach_o import CPU_TYPE_NAMES, LC_BUILD_VERSION, LC_VERSION_MIN_MACOSX
from macholib.util import iter_platform_files
from packaging.version import Version


def intel_target(binary):
    for header in MachO(str(binary)).headers:
        if CPU_TYPE_NAMES.get(header.header.cputype) != "x86_64":
            continue
        for cmd, data, _ in header.commands:
            if cmd.cmd == LC_BUILD_VERSION and data.platform == 1:  # macOS
                value = data.minos
            elif cmd.cmd == LC_VERSION_MIN_MACOSX:
                value = data.version
            else:
                continue
            return Version(f"{value >> 16}.{(value >> 8) & 255}.{value & 255}")
    raise SystemExit(f"No se encontró una versión de macOS para x86_64 en {binary}")


def check_bundle(contents):
    with (contents / "Info.plist").open("rb") as stream:
        info = plistlib.load(stream)
    if Version(info.get("LSMinimumSystemVersion", "0")) > Version("12.0"):
        raise SystemExit("Info.plist requiere un sistema posterior a macOS 12.0")

    binaries = {Path(path).resolve() for path in iter_platform_files(str(contents))}
    if (contents / "MacOS" / "DoubleSided").resolve() not in binaries:
        raise SystemExit("No se encontró el ejecutable de DoubleSided")
    for binary in sorted(binaries):
        target = intel_target(binary)
        if target > Version("12.0"):
            raise SystemExit(f"{binary} requiere macOS {target}")
    print(f"{len(binaries)} binarios con soporte declarado para x86_64 y macOS 12.0")


if __name__ == "__main__":
    check_bundle(Path("dist/DoubleSided.app/Contents"))
