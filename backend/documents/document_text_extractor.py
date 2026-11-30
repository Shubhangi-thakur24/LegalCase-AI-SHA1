
from pathlib import Path

from docx import Document


def extract_docx_text(file_path: str | Path) -> str:
    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError("Document file not found")

    if path.suffix.lower() != ".docx":
        raise ValueError("Only DOCX files are supported")

    try:
        document = Document(path)
    except Exception as exc:
        raise ValueError("The DOCX file is invalid or corrupted") from exc

    paragraphs = [
        paragraph.text.strip()
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    ]

    table_text = [
        "\n".join(
            " | ".join(cell.text.strip() for cell in row.cells)
            for row in table.rows
        )
        for table in document.tables
    ]

    return "\n".join(paragraphs + table_text)


def extract_txt_text(file_path: str | Path) -> str:
    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError("Document file not found")

    if path.suffix.lower() != ".txt":
        raise ValueError("Only TXT files are supported")

    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        try:
            return path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            try:
                return path.read_text(encoding="latin-1")
            except Exception as exc:
                raise ValueError("The TXT file could not be decoded") from exc
