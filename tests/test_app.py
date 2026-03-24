from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from unittest import mock

import fitz
from PIL import Image

import pipeline
from app import create_app


def create_pdf_bytes(page_count: int = 2) -> bytes:
    doc = fitz.open()
    for index in range(page_count):
        page = doc.new_page()
        page.insert_text((72, 72), f"Sample page {index + 1}")
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def create_png(path: str) -> None:
    Image.new("RGB", (32, 32), color="white").save(path, "PNG")


def read_sse_messages(response) -> list[dict]:
    payload = b"".join(response.response).decode("utf-8")
    messages = []
    for chunk in payload.split("\n\n"):
        if chunk.startswith("data: "):
            messages.append(json.loads(chunk[6:]))
    return messages


class AppRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.input_dir = os.path.join(self.temp_dir.name, "input", "pdf")
        self.output_dir = os.path.join(self.temp_dir.name, "output")
        self.config_path = os.path.join(self.temp_dir.name, "ocr_model.yaml")
        self.app = create_app(
            {
                "TESTING": True,
                "INPUT_PDF_DIR": self.input_dir,
                "OUTPUT_DIR": self.output_dir,
                "CONFIG_PATH": self.config_path,
            }
        )
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def upload_pdf(self, filename: str = "Alpha.pdf", page_count: int = 2):
        return self.client.post(
            "/api/pdfs/upload",
            data={"file": (io.BytesIO(create_pdf_bytes(page_count)), filename)},
            content_type="multipart/form-data",
        )

    def test_upload_pdf_stores_metadata_and_updates_listing(self) -> None:
        response = self.upload_pdf()
        self.assertEqual(response.status_code, 201)

        data = response.get_json()
        self.assertEqual(data["pdf"]["name"], "Alpha.pdf")
        self.assertEqual(data["pdf"]["book_name"], "Alpha")
        self.assertFalse(data["pdf"]["has_pages"])
        self.assertFalse(data["pdf"]["has_md"])
        self.assertTrue(os.path.isfile(os.path.join(self.input_dir, "Alpha.pdf")))

        listing = self.client.get("/api/pdfs")
        self.assertEqual(listing.status_code, 200)
        listing_data = listing.get_json()
        self.assertEqual(len(listing_data), 1)
        self.assertEqual(listing_data[0]["name"], "Alpha.pdf")
        self.assertEqual(listing_data[0]["book_name"], "Alpha")
        self.assertFalse(listing_data[0]["has_pages"])
        self.assertFalse(listing_data[0]["has_md"])
        self.assertIsNone(listing_data[0]["markdown_url"])

    def test_split_pdf_generates_page_images_without_markdown(self) -> None:
        self.upload_pdf(page_count=3)

        response = self.client.post(
            "/api/split-pdf",
            json={"pdf_name": "Alpha.pdf", "dpi": 144},
            buffered=True,
        )
        self.assertEqual(response.status_code, 200)

        messages = read_sse_messages(response)
        self.assertEqual(messages[0]["type"], "start")
        self.assertEqual(messages[-1]["type"], "done")
        self.assertTrue(
            os.path.isfile(os.path.join(self.output_dir, "Alpha", "page_001.png"))
        )
        self.assertTrue(
            os.path.isfile(os.path.join(self.output_dir, "Alpha", "page_003.png"))
        )
        self.assertFalse(
            os.path.isfile(os.path.join(self.output_dir, "Alpha", "Alpha.md"))
        )

    def test_pdf_to_markdown_writes_pages_and_combined_markdown(self) -> None:
        self.upload_pdf(page_count=2)

        def fake_ocr(image_path: str, config: dict) -> str:
            return f"content for {os.path.basename(image_path)}"

        with mock.patch.object(pipeline, "ocr_single_image", side_effect=fake_ocr):
            response = self.client.post(
                "/api/pdf-to-markdown",
                json={"pdf_name": "Alpha.pdf", "dpi": 144},
                buffered=True,
            )

        self.assertEqual(response.status_code, 200)
        messages = read_sse_messages(response)
        self.assertIn(
            {"type": "stage", "stage": "split", "label": "Splitting PDF into page images", "total": 2},
            messages,
        )
        self.assertIn(
            {"type": "stage", "stage": "ocr", "label": "Running OCR and building markdown", "total": 2},
            messages,
        )
        self.assertEqual(messages[-1]["type"], "done")

        markdown_path = os.path.join(self.output_dir, "Alpha", "Alpha.md")
        self.assertTrue(os.path.isfile(markdown_path))
        with open(markdown_path, "r", encoding="utf-8") as file_obj:
            markdown = file_obj.read()
        self.assertIn("content for page_001.png", markdown)
        self.assertIn("content for page_002.png", markdown)

        pdf_listing = self.client.get("/api/pdfs").get_json()
        self.assertEqual(pdf_listing[0]["markdown_url"], "/api/books/Alpha/markdown")

    def test_download_markdown_route_returns_attachment(self) -> None:
        self.upload_pdf(page_count=1)

        with mock.patch.object(pipeline, "ocr_single_image", return_value="downloadable text"):
            self.client.post(
                "/api/pdf-to-markdown",
                json={"pdf_name": "Alpha.pdf", "dpi": 144},
                buffered=True,
            )

        response = self.client.get("/api/books/Alpha/markdown")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Content-Type"], "text/markdown; charset=utf-8")
        self.assertIn('attachment; filename=Alpha.md', response.headers["Content-Disposition"])
        self.assertIn("downloadable text", response.get_data(as_text=True))
        response.close()

    def test_duplicate_uploads_are_suffixed(self) -> None:
        first = self.upload_pdf("Alpha.pdf")
        second = self.upload_pdf("Alpha.pdf")

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertEqual(first.get_json()["pdf"]["name"], "Alpha.pdf")
        self.assertEqual(second.get_json()["pdf"]["name"], "Alpha_2.pdf")
        self.assertTrue(os.path.isfile(os.path.join(self.input_dir, "Alpha.pdf")))
        self.assertTrue(os.path.isfile(os.path.join(self.input_dir, "Alpha_2.pdf")))

    def test_invalid_upload_returns_error_without_saved_pdf(self) -> None:
        response = self.client.post(
            "/api/pdfs/upload",
            data={"file": (io.BytesIO(b"not a pdf"), "broken.pdf")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.get_json())
        self.assertFalse(os.path.isfile(os.path.join(self.input_dir, "broken.pdf")))
        self.assertEqual(pipeline.list_pdf_files(self.input_dir, self.output_dir), [])

    def test_manual_ocr_route_still_works_for_existing_page_images(self) -> None:
        book_dir = os.path.join(self.output_dir, "CapturedBook")
        os.makedirs(book_dir, exist_ok=True)
        create_png(os.path.join(book_dir, "page_001.png"))

        with mock.patch.object(pipeline, "ocr_single_image", return_value="captured page text"):
            response = self.client.post(
                "/api/ocr",
                json={"book_name": "CapturedBook"},
                buffered=True,
            )

        self.assertEqual(response.status_code, 200)
        messages = read_sse_messages(response)
        self.assertEqual(messages[0]["type"], "start")
        self.assertEqual(messages[-1]["type"], "done")
        markdown_path = os.path.join(book_dir, "CapturedBook.md")
        self.assertTrue(os.path.isfile(markdown_path))
        with open(markdown_path, "r", encoding="utf-8") as file_obj:
            markdown = file_obj.read()
        self.assertIn("captured page text", markdown)


if __name__ == "__main__":
    unittest.main()
