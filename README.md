# ScrollnScreenshot

ScrollnScreenshot is a small local pipeline for capturing book pages, splitting PDFs into page images, and converting those pages into structured Markdown with a vision-capable `llama.cpp` server.

## Features

- Screen-capture workflow for browser-based books.
- PDF upload in the web UI.
- Split-only PDF rendering to `page_###.png` images.
- Direct `PDF -> Markdown` pipeline in the web UI.
- OCR-to-Markdown workflow for existing page-image folders.
- Shared pipeline code used by both the Flask app and the CLI scripts.

## Requirements

- Python 3.10+
- A running `llama.cpp` server with a vision model

Example:

```bash
./llama-server -m models/vision-model.gguf --mmproj models/mmproj-model.gguf --port 8080
```

## Install

```bash
pip install -r requirements.txt
```

## Run

Launch the web UI:

```bash
python app.py
```

Open `http://localhost:5000`.

## Web Workflows

### PDF Processing

1. Open the `PDF Processing` tab.
2. Upload a PDF.
3. Select the stored PDF from the list.
4. Choose one of:
   - `Split Only`: render PNG pages into `output/<book_name>/`
   - `PDF to Markdown`: split, OCR, and write `output/<book_name>/<book_name>.md`

Uploaded PDFs are stored in `input/pdf/`.

### OCR Existing Book Folders

Use the `OCR to Markdown` tab when `output/<book_name>/page_###.png` files already exist, such as after screen capture or a split-only run.

### Screen Capture

The screen-capture tab remains a helper for the terminal workflow:

```bash
python scroll_and_capture.py
```

## CLI Scripts

- `python pdf_to_pages.py`
- `python ocr_to_markdown.py`

Both scripts use the same shared logic as the web app.

## Project Layout

- `app.py`: Flask web UI and API routes.
- `pipeline.py`: shared PDF/OCR helpers.
- `scroll_and_capture.py`: browser-page capture workflow.
- `pdf_to_pages.py`: split stored PDFs into page images.
- `ocr_to_markdown.py`: OCR existing page-image folders into Markdown.
- `configs/ocr_model.yaml`: OCR server configuration.
- `Docs/Tasks/`: task-plan notes for the PDF upgrade work.

## Tests

Run the test suite with:

```bash
python -m unittest discover -s tests -v
```
