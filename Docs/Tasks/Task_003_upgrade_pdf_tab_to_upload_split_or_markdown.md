# Task 003: Upgrade PDF Tab to Upload Split or Markdown

## Goal

Replace the disk-only PDF tab with a real upload-first workflow while keeping split-only and direct PDF-to-Markdown actions available.

## Changes

- Add a PDF file picker and `Upload PDF` button.
- Keep a stored-PDF list in the tab for re-runs.
- Auto-select the just-uploaded PDF after a successful upload.
- Add two explicit actions:
  - `Split Only`
  - `PDF to Markdown`
- Reuse the progress bar and log area for:
  - split progress
  - OCR progress
  - final Markdown save confirmation
- Leave the screen-capture tab and manual OCR tab in place.

## Acceptance

- Uploading from the browser no longer requires manually copying files into `input/pdf/`.
- The PDF tab shows split status and full pipeline status clearly.
- Existing book folders still appear in the OCR tab.
