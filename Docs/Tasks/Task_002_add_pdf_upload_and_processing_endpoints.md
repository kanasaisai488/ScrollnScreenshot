# Task 002: Add PDF Upload and Processing Endpoints

## Goal

Add API support for real browser uploads and a direct PDF-to-Markdown pipeline.

## Changes

- Add `POST /api/pdfs/upload` with `multipart/form-data` and field name `file`.
- Validate uploaded PDFs by opening them with PyMuPDF before final save.
- Extend `GET /api/pdfs` with:
  - `name`
  - `size_mb`
  - `book_name`
  - `has_pages`
  - `has_md`
- Keep `POST /api/split-pdf` for split-only processing.
- Add `POST /api/pdf-to-markdown` with streamed progress events:
  - `start`
  - `split_progress`
  - `stage`
  - `ocr_processing`
  - `ocr_progress`
  - `error`
  - `done`
- Keep `POST /api/ocr` for existing book folders.

## Acceptance

- A valid upload is stored in `input/pdf/`.
- Split-only and direct PDF-to-Markdown both work from stored uploads.
- Invalid uploads return clear 4xx errors and leave no finished artifacts behind.
