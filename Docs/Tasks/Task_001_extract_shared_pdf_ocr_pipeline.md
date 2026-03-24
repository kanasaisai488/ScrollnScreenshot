# Task 001: Extract Shared PDF OCR Pipeline

## Goal

Move PDF splitting, OCR helpers, naming rules, and artifact-path handling into one shared module so the web app and CLI scripts stop duplicating logic.

## Changes

- Add `pipeline.py` as the shared module.
- Centralize:
  - config loading
  - OCR server checks
  - PDF listing and book-folder listing
  - book-name sanitization and duplicate suffixing
  - PDF upload persistence
  - page rendering and Markdown writing
- Refactor `pdf_to_pages.py` and `ocr_to_markdown.py` to call the shared helpers.

## Acceptance

- The Flask app and both CLI scripts use the same storage rules.
- Uploaded PDF names and output folder names stay aligned.
- Duplicate uploads resolve to `_2`, `_3`, and so on instead of overwriting.
