"""
Shared PDF and OCR helpers for the Flask app and CLI scripts.
"""

from __future__ import annotations

import base64
import glob
import os
import tempfile

import fitz
import requests
import yaml

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG_PATH = os.path.join(BASE_DIR, "configs", "ocr_model.yaml")
DEFAULT_OUTPUT_DIR = os.path.join(BASE_DIR, "output")
DEFAULT_INPUT_PDF_DIR = os.path.join(BASE_DIR, "input", "pdf")

DEFAULTS = {
    "server_url": "http://127.0.0.1:8080",
    "max_tokens": 4096,
    "temperature": 0.1,
    "timeout": 120,
    "prompt": (
        "Extract all text from this image exactly as it appears. "
        "Preserve the original formatting, including:\n"
        "- Headings and subheadings (use markdown heading levels)\n"
        "- Paragraphs and line breaks\n"
        "- Tables (format as markdown tables)\n"
        "- Lists (bulleted or numbered)\n"
        "- Bold, italic, and other emphasis\n"
        "- Footnotes or annotations\n"
        "Output clean, well-structured markdown. Do not add any commentary or "
        "explanation, only output the extracted text content."
    ),
}


def ensure_runtime_dirs(
    input_pdf_dir: str | None = DEFAULT_INPUT_PDF_DIR,
    output_dir: str | None = DEFAULT_OUTPUT_DIR,
) -> None:
    if input_pdf_dir:
        os.makedirs(input_pdf_dir, exist_ok=True)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)


def sanitize_book_name(name: str) -> str:
    cleaned = "".join(c for c in name if c.isalnum() or c in (" ", "-", "_")).strip()
    return cleaned or "document"


def resolve_unique_book_name(
    base_name: str,
    input_pdf_dir: str = DEFAULT_INPUT_PDF_DIR,
    output_dir: str = DEFAULT_OUTPUT_DIR,
) -> str:
    candidate = sanitize_book_name(base_name)
    suffix = 2
    while True:
        pdf_path = os.path.join(input_pdf_dir, f"{candidate}.pdf")
        book_path = os.path.join(output_dir, candidate)
        if not os.path.exists(pdf_path) and not os.path.exists(book_path):
            return candidate
        candidate = f"{sanitize_book_name(base_name)}_{suffix}"
        suffix += 1


def get_book_output_dir(book_name: str, output_dir: str = DEFAULT_OUTPUT_DIR) -> str:
    return os.path.join(output_dir, book_name)


def get_markdown_path(book_name: str, output_dir: str = DEFAULT_OUTPUT_DIR) -> str:
    return os.path.join(get_book_output_dir(book_name, output_dir), f"{book_name}.md")


def get_page_files(book_name: str, output_dir: str = DEFAULT_OUTPUT_DIR) -> list[str]:
    pattern = os.path.join(get_book_output_dir(book_name, output_dir), "page_*.png")
    return sorted(glob.glob(pattern))


def clear_page_images(book_name: str, output_dir: str = DEFAULT_OUTPUT_DIR) -> None:
    for page_path in get_page_files(book_name, output_dir):
        try:
            os.remove(page_path)
        except FileNotFoundError:
            continue


def list_book_folders(output_dir: str = DEFAULT_OUTPUT_DIR) -> list[dict]:
    ensure_runtime_dirs(input_pdf_dir=None, output_dir=output_dir)
    books = []
    for name in sorted(os.listdir(output_dir)):
        path = os.path.join(output_dir, name)
        if os.path.isdir(path):
            pages = get_page_files(name, output_dir)
            books.append(
                {
                    "name": name,
                    "pages": len(pages),
                    "has_md": os.path.isfile(get_markdown_path(name, output_dir)),
                }
            )
    return books


def build_pdf_entry(
    pdf_name: str,
    input_pdf_dir: str = DEFAULT_INPUT_PDF_DIR,
    output_dir: str = DEFAULT_OUTPUT_DIR,
) -> dict:
    path = os.path.join(input_pdf_dir, pdf_name)
    book_name = os.path.splitext(pdf_name)[0]
    return {
        "name": pdf_name,
        "size_mb": round(os.path.getsize(path) / (1024 * 1024), 1),
        "book_name": book_name,
        "has_pages": bool(get_page_files(book_name, output_dir)),
        "has_md": os.path.isfile(get_markdown_path(book_name, output_dir)),
    }


def list_pdf_files(
    input_pdf_dir: str = DEFAULT_INPUT_PDF_DIR,
    output_dir: str = DEFAULT_OUTPUT_DIR,
) -> list[dict]:
    ensure_runtime_dirs(input_pdf_dir=input_pdf_dir, output_dir=output_dir)
    pdfs = []
    for filename in sorted(os.listdir(input_pdf_dir)):
        if filename.lower().endswith(".pdf"):
            pdfs.append(build_pdf_entry(filename, input_pdf_dir, output_dir))
    return pdfs


def load_config(config_path: str = DEFAULT_CONFIG_PATH) -> dict:
    config = dict(DEFAULTS)
    if os.path.isfile(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as file_obj:
                user_config = yaml.safe_load(file_obj)
            if isinstance(user_config, dict):
                config.update(user_config)
        except Exception:
            pass
    return config


def check_server(server_url: str, timeout: int = 5) -> bool:
    try:
        requests.get(f"{server_url}/health", timeout=timeout)
        return True
    except Exception:
        try:
            requests.get(f"{server_url}/v1/models", timeout=timeout)
            return True
        except Exception:
            return False


def encode_image_base64(image_path: str) -> str:
    with open(image_path, "rb") as file_obj:
        return base64.b64encode(file_obj.read()).decode("utf-8")


def ocr_single_image(image_path: str, config: dict) -> str:
    api_endpoint = f"{config['server_url']}/v1/chat/completions"
    payload = {
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{encode_image_base64(image_path)}"
                        },
                    },
                    {"type": "text", "text": config["prompt"]},
                ],
            }
        ],
        "temperature": config["temperature"],
        "max_tokens": config["max_tokens"],
    }
    response = requests.post(
        api_endpoint,
        headers={"Content-Type": "application/json"},
        json=payload,
        timeout=config["timeout"],
    )
    response.raise_for_status()
    result = response.json()
    return result["choices"][0]["message"]["content"].strip()


def format_page_markdown(page_number: int, text: str) -> str:
    return f"<!-- Page {page_number} -->\n\n{text}"


def format_ocr_error(page_name: str, message: str) -> str:
    return f"<!-- OCR ERROR: {page_name} - {message} -->"


def write_book_markdown(
    book_name: str,
    page_blocks: list[str],
    output_dir: str = DEFAULT_OUTPUT_DIR,
) -> str:
    output_path = get_markdown_path(book_name, output_dir)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    combined = "\n\n---\n\n".join(page_blocks)
    with open(output_path, "w", encoding="utf-8") as file_obj:
        file_obj.write(f"# {book_name}\n\n{combined}\n")
    return output_path


def count_pdf_pages(pdf_path: str) -> int:
    with fitz.open(pdf_path) as doc:
        return len(doc)


def iter_split_pdf(
    pdf_path: str,
    book_name: str,
    dpi: int = 300,
    output_dir: str = DEFAULT_OUTPUT_DIR,
):
    output_path = get_book_output_dir(book_name, output_dir)
    os.makedirs(output_path, exist_ok=True)
    clear_page_images(book_name, output_dir)

    with fitz.open(pdf_path) as doc:
        total = len(doc)
        zoom = max(int(dpi), 72) / 72
        matrix = fitz.Matrix(zoom, zoom)

        for page_index in range(total):
            page = doc[page_index]
            pix = page.get_pixmap(matrix=matrix)
            page_path = os.path.join(output_path, f"page_{page_index + 1:03d}.png")
            pix.save(page_path)
            yield {
                "current": page_index + 1,
                "total": total,
                "page_path": page_path,
            }


def save_uploaded_pdf(
    file_storage,
    input_pdf_dir: str = DEFAULT_INPUT_PDF_DIR,
    output_dir: str = DEFAULT_OUTPUT_DIR,
) -> dict:
    ensure_runtime_dirs(input_pdf_dir=input_pdf_dir, output_dir=output_dir)

    filename = (file_storage.filename or "").strip()
    if not filename:
        raise ValueError("No PDF file was selected.")
    if os.path.splitext(filename)[1].lower() != ".pdf":
        raise ValueError("Only PDF files are supported.")

    base_name = sanitize_book_name(os.path.splitext(filename)[0])
    book_name = resolve_unique_book_name(base_name, input_pdf_dir, output_dir)
    final_path = os.path.join(input_pdf_dir, f"{book_name}.pdf")

    fd, temp_path = tempfile.mkstemp(prefix="upload_", suffix=".pdf", dir=input_pdf_dir)
    os.close(fd)

    try:
        file_storage.save(temp_path)
        with fitz.open(temp_path) as doc:
            if len(doc) == 0:
                raise ValueError("The uploaded PDF has no pages.")
        os.replace(temp_path, final_path)
    except (fitz.FileDataError, fitz.EmptyFileError, ValueError) as exc:
        try:
            os.remove(temp_path)
        except FileNotFoundError:
            pass
        raise ValueError(str(exc) or "The uploaded file is not a valid PDF.") from exc
    except Exception:
        try:
            os.remove(temp_path)
        except FileNotFoundError:
            pass
        raise

    return build_pdf_entry(os.path.basename(final_path), input_pdf_dir, output_dir)
