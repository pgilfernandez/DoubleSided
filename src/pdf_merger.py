from contextlib import contextmanager
from itertools import count
from pathlib import Path

from pypdf import PdfReader, PdfWriter


class DocumentError(Exception):
    pass


@contextmanager
def document(path: Path):
    with path.open("rb") as stream:
        try:
            if path.suffix.lower() != ".pdf" or b"%PDF-" not in stream.read(1024):
                raise DocumentError("Selecciona un archivo PDF válido.")
            stream.seek(0)
            reader = PdfReader(stream)
            if reader.is_encrypted:
                raise DocumentError(f"El PDF «{path.name}» está protegido. Usa una copia sin cifrar.")
            if not len(reader.pages):
                raise DocumentError("El PDF no contiene páginas.")
        except (DocumentError, OSError):
            raise
        except Exception as error:
            raise DocumentError(f"No se puede leer «{path.name}». Comprueba si está dañado.") from error
        yield reader


def page_count(path: Path) -> int:
    with document(path) as reader:
        return len(reader.pages)


def save(writer: PdfWriter, source: Path) -> Path:
    for number in count(1):
        suffix = "" if number == 1 else f"_{number}"
        target = source.with_name(f"{source.stem}_unido{suffix}.pdf")
        try:
            output = target.open("xb")
        except FileExistsError:
            continue
        try:
            with output:
                writer.write(output)
        except Exception:
            target.unlink(missing_ok=True)
            raise
        return target


def merge(a: Path, b: Path, reverse=True, progress=None, *, rotate_b=False) -> tuple[Path, int]:
    if a.samefile(b):
        raise DocumentError("Selecciona dos archivos distintos.")
    with document(a) as front, document(b) as back:
        size = len(front.pages)
        if size != len(back.pages):
            raise DocumentError("Los PDF deben tener el mismo número de páginas.")
        writer = PdfWriter()
        previous = 0
        for i in range(size):
            writer.add_page(front.pages[i])
            verso = back.pages[size - 1 - i if reverse else i]
            if rotate_b:
                verso.rotate(180)
            writer.add_page(verso)
            percent = (i + 1) * 95 // size
            if progress and percent != previous:
                progress(percent)
                previous = percent
        return save(writer, a), size * 2
