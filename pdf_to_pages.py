"""
Split stored PDFs into per-page PNG images.
"""

from __future__ import annotations

import os
import sys

from pipeline import DEFAULT_INPUT_PDF_DIR, DEFAULT_OUTPUT_DIR, iter_split_pdf, list_pdf_files

DPI = 300


def split_pdf_entry(pdf_entry: dict) -> None:
    book_name = pdf_entry["book_name"]
    pdf_path = os.path.join(DEFAULT_INPUT_PDF_DIR, pdf_entry["name"])
    output_path = os.path.join(DEFAULT_OUTPUT_DIR, book_name)

    print(f"\n  Book:   {book_name}")
    print(f"  Source: {os.path.abspath(pdf_path)}")
    print(f"  Output: {os.path.abspath(output_path)}")
    print(f"  DPI:    {DPI}\n")

    total = 0
    for update in iter_split_pdf(pdf_path, book_name, dpi=DPI, output_dir=DEFAULT_OUTPUT_DIR):
        total = update["total"]
        print(
            f"    [{update['current']:03d}/{update['total']:03d}] "
            f"Saved: {update['page_path']}"
        )

    print(f"\n  Done. {total} pages saved to {os.path.abspath(output_path)}")


def main() -> None:
    print("=== PDF to Pages Splitter ===\n")

    pdfs = list_pdf_files(DEFAULT_INPUT_PDF_DIR, DEFAULT_OUTPUT_DIR)
    if not pdfs:
        print(f"No PDF files found in '{os.path.abspath(DEFAULT_INPUT_PDF_DIR)}'.")
        print("Upload a PDF in the web UI or place one there and run again.")
        sys.exit(0)

    print("Available PDFs:")
    for index, pdf in enumerate(pdfs, 1):
        print(f"  [{index}] {pdf['name']} ({pdf['size_mb']:.1f} MB)")
    print("  [0] Process ALL")

    choice_str = input("\nSelect a PDF number (or 0 for all): ").strip()
    try:
        choice = int(choice_str)
    except ValueError:
        print("Invalid selection.")
        sys.exit(1)

    if choice == 0:
        selected = pdfs
    elif 1 <= choice <= len(pdfs):
        selected = [pdfs[choice - 1]]
    else:
        print("Invalid selection.")
        sys.exit(1)

    for pdf in selected:
        split_pdf_entry(pdf)

    print(f"\n{'=' * 50}")
    print("All done. Run ocr_to_markdown.py next to OCR the pages.")


if __name__ == "__main__":
    main()
