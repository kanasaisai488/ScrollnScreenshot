# Task 004: Update README and Add Smoke Tests

## Goal

Document the new PDF workflow and cover the upgrade with lightweight automated tests.

## Changes

- Update `README.md` to describe:
  - upload-based PDF processing
  - split-only mode
  - direct PDF-to-Markdown mode
  - shared CLI and web behavior
- Add `tests/test_app.py` with `unittest` and Flask test client coverage.
- Include one manual smoke checklist:
  - upload a PDF and confirm it appears in the list
  - run split-only and confirm `page_###.png` files are written
  - run direct PDF-to-Markdown and confirm the combined `.md` is written
  - run manual OCR on an existing page-image folder and confirm it still works

## Acceptance

- The README matches the implemented UI and routes.
- Tests cover upload validation, split-only processing, PDF-to-Markdown, duplicate suffixing, invalid upload rejection, and legacy OCR behavior.
