"""Safe, bounded text extraction from common office and text formats."""
import csv
import io
import re
import zipfile
from pathlib import PurePosixPath

from .config import MAX_UPLOAD_BYTES, MAX_EXTRACTED_CHARS, MAX_ARCHIVE_UNPACKED, MAX_ARCHIVE_FILES

SUPPORTED_EXTENSIONS={".pdf",".docx",".xlsx",".pptx",".csv",".txt",".md"}

class DocumentError(ValueError): pass

def _safe_name(filename: str) -> str:
    name=(filename or "document").replace("\\","/").split("/")[-1].strip()
    name=re.sub(r"[\x00-\x1f\x7f]","",name)
    if not name or name in {".",".."}: raise DocumentError("A valid filename is required.")
    return name[:180]

def _check_archive(data: bytes, expected: set[str]) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos=archive.infolist()
            if len(infos)>MAX_ARCHIVE_FILES: raise DocumentError("Office file contains too many archive entries.")
            total=sum(x.file_size for x in infos)
            if total>MAX_ARCHIVE_UNPACKED: raise DocumentError("Office file expands beyond the safe extraction limit.")
            if any(PurePosixPath(x.filename).is_absolute() or ".." in PurePosixPath(x.filename).parts for x in infos):
                raise DocumentError("Office archive contains an unsafe path.")
            names={x.filename for x in infos}
            if not expected.issubset(names): raise DocumentError("File does not match the expected Office document format.")
            if any(x.file_size>MAX_ARCHIVE_UNPACKED for x in infos): raise DocumentError("Office archive member is too large.")
    except zipfile.BadZipFile as exc:
        raise DocumentError("The Office document is not a valid ZIP package.") from exc

def validate_upload(filename: str, data: bytes) -> tuple[str,str]:
    name=_safe_name(filename)
    ext=PurePosixPath(name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise DocumentError("Unsupported file type. Upload PDF, DOCX, XLSX, PPTX, CSV, TXT or MD.")
    if not data: raise DocumentError("The uploaded file is empty.")
    if len(data)>MAX_UPLOAD_BYTES:
        raise DocumentError(f"File is too large. Maximum size is {MAX_UPLOAD_BYTES//(1024*1024)} MB.")
    if ext==".pdf" and not data.lstrip().startswith(b"%PDF-"):
        raise DocumentError("The file does not look like a valid PDF.")
    if ext==".docx": _check_archive(data,{"[Content_Types].xml","word/document.xml"})
    if ext==".xlsx": _check_archive(data,{"[Content_Types].xml","xl/workbook.xml"})
    if ext==".pptx": _check_archive(data,{"[Content_Types].xml","ppt/presentation.xml"})
    return name,ext

def _decode(data: bytes) -> str:
    try:return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:return data.decode("cp1252")
        except UnicodeDecodeError as exc:raise DocumentError("Text file encoding is not supported. Save it as UTF-8.") from exc

def extract_document(filename: str, data: bytes) -> dict:
    name,ext=validate_upload(filename,data)
    segments=[]
    page_count=0
    if ext in {".txt",".md"}:
        text=_decode(data)
        segments=[{"locator":"Text","text":text}]
    elif ext==".csv":
        try:
            stream=io.StringIO(_decode(data),newline="")
            reader=csv.reader(stream)
            for row_no,row in enumerate(reader,1):
                line=" | ".join(str(cell).strip() for cell in row if str(cell).strip())
                if line:segments.append({"locator":f"CSV row {row_no}","text":line})
                if row_no>100000:raise DocumentError("CSV exceeds the 100,000-row extraction limit.")
        except csv.Error as exc:raise DocumentError(f"Could not parse CSV: {exc}") from exc
    elif ext==".pdf":
        try:
            from pypdf import PdfReader
            reader=PdfReader(io.BytesIO(data),strict=False)
            if reader.is_encrypted:
                try:
                    if reader.decrypt("")==0:raise DocumentError("Password-protected PDFs are not supported.")
                except Exception as exc:
                    if isinstance(exc,DocumentError):raise
                    raise DocumentError("Password-protected PDFs are not supported.") from exc
            page_count=len(reader.pages)
            if page_count>2000:raise DocumentError("PDF exceeds the 2,000-page extraction limit.")
            for index,page in enumerate(reader.pages,1):
                text=page.extract_text() or ""
                if text.strip():segments.append({"locator":f"Page {index}","text":text})
        except ImportError as exc:raise DocumentError("PDF support is not installed. Run pip install -r requirements.txt.") from exc
        except DocumentError:raise
        except Exception as exc:raise DocumentError(f"Could not read PDF: {exc}") from exc
    elif ext==".docx":
        try:
            from docx import Document
            doc=Document(io.BytesIO(data))
            for index,para in enumerate(doc.paragraphs,1):
                if para.text.strip():segments.append({"locator":f"Paragraph {index}","text":para.text})
            for ti,table in enumerate(doc.tables,1):
                for ri,row in enumerate(table.rows,1):
                    values=[cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if values:segments.append({"locator":f"Table {ti}, row {ri}","text":" | ".join(values)})
        except ImportError as exc:raise DocumentError("DOCX support is not installed. Run pip install -r requirements.txt.") from exc
        except Exception as exc:raise DocumentError(f"Could not read DOCX: {exc}") from exc
    elif ext==".xlsx":
        try:
            from openpyxl import load_workbook
            book=load_workbook(io.BytesIO(data),read_only=True,data_only=True)
            try:
                for sheet in book.worksheets:
                    for row_no,row in enumerate(sheet.iter_rows(values_only=True),1):
                        values=[str(value).strip() for value in row if value is not None and str(value).strip()]
                        if values:segments.append({"locator":f"Sheet {sheet.title}, row {row_no}","text":" | ".join(values)})
                        if row_no>100000:raise DocumentError("A worksheet exceeds the 100,000-row extraction limit.")
            finally:book.close()
        except ImportError as exc:raise DocumentError("XLSX support is not installed. Run pip install -r requirements.txt.") from exc
        except DocumentError:raise
        except Exception as exc:raise DocumentError(f"Could not read XLSX: {exc}") from exc
    elif ext==".pptx":
        try:
            from pptx import Presentation
            deck=Presentation(io.BytesIO(data))
            if len(deck.slides)>1000:raise DocumentError("Presentation exceeds the 1,000-slide extraction limit.")
            page_count=len(deck.slides)
            for index,slide in enumerate(deck.slides,1):
                parts=[]
                for shape in slide.shapes:
                    if getattr(shape,"has_text_frame",False):
                        value=shape.text.strip()
                        if value:parts.append(value)
                    if getattr(shape,"has_table",False):
                        for row in shape.table.rows:
                            values=[cell.text.strip() for cell in row.cells if cell.text.strip()]
                            if values:parts.append(" | ".join(values))
                if parts:segments.append({"locator":f"Slide {index}","text":"\n".join(parts)})
        except ImportError as exc:raise DocumentError("PPTX support is not installed. Run pip install -r requirements.txt.") from exc
        except DocumentError:raise
        except Exception as exc:raise DocumentError(f"Could not read PPTX: {exc}") from exc
    total=sum(len(x["text"]) for x in segments)
    if total>MAX_EXTRACTED_CHARS:
        raise DocumentError(f"Extracted text exceeds the {MAX_EXTRACTED_CHARS:,}-character safety limit.")
    if not any(x["text"].strip() for x in segments):
        raise DocumentError("No readable text was found. Scanned PDFs need OCR before they can be searched.")
    return {"filename":name,"extension":ext.lstrip("."),"segments":segments,
            "page_count":page_count,"character_count":total}
