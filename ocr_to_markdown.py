"""
OCR stored page images into one Markdown file per book.
"""

from __future__ import annotations

import os
import sys
import time

from pipeline import (
    DEFAULT_OUTPUT_DIR,
    check_server,
    format_ocr_error,
    format_page_markdown,
    get_page_files,
    list_book_folders,
    load_config,
    ocr_single_image,
    write_book_markdown,
)


def process_book(book_name: str, config: dict) -> str:
    pages = get_page_files(book_name, DEFAULT_OUTPUT_DIR)
    if not pages:
        print(f"  No pages found for '{book_name}', skipping.")
        return ""

    output_md = os.path.join(DEFAULT_OUTPUT_DIR, book_name, f"{book_name}.md")
    print(f"\n  Processing: {book_name} ({len(pages)} pages)")
    print(f"  Output:     {os.path.abspath(output_md)}\n")

    page_blocks = []
    for index, page_path in enumerate(pages, 1):
        page_name = os.path.basename(page_path)
        print(f"    [{index:03d}/{len(pages):03d}] OCR: {page_name} ...", end=" ", flush=True)

        start_time = time.time()
        try:
            text = ocr_single_image(page_path, config)
            page_blocks.append(format_page_markdown(index, text))
            print(f"done ({time.time() - start_time:.1f}s)")
        except Exception as exc:
            page_blocks.append(format_ocr_error(page_name, str(exc)))
            print(f"error ({time.time() - start_time:.1f}s)")

    saved_path = write_book_markdown(book_name, page_blocks, DEFAULT_OUTPUT_DIR)
    print(f"\n  Saved: {os.path.abspath(saved_path)}")
    return saved_path


def main() -> None:
    print("=== OCR to Markdown Pipeline ===\n")

    config = load_config()
    server_url = config["server_url"]
    print(f"Server: {server_url}")

    print("Checking server connection...", end=" ", flush=True)
    if not check_server(server_url):
        print("FAILED")
        print(f"\n[ERROR] Cannot reach the server at {server_url}")
        print("        Make sure your llama.cpp server is running.")
        sys.exit(1)
    print("OK\n")

    books = [book for book in list_book_folders(DEFAULT_OUTPUT_DIR) if book["pages"] > 0]
    if not books:
        print(f"No book folders with screenshots found in '{os.path.abspath(DEFAULT_OUTPUT_DIR)}'.")
        print("Run scroll_and_capture.py or pdf_to_pages.py first.")
        sys.exit(0)

    print("Available books:")
    for index, book in enumerate(books, 1):
        print(f"  [{index}] {book['name']} ({book['pages']} pages)")
    print("  [0] Process ALL books")

    choice_str = input("\nSelect a book number (or 0 for all): ").strip()
    try:
        choice = int(choice_str)
    except ValueError:
        print("Invalid selection.")
        sys.exit(1)

    if choice == 0:
        selected = books
    elif 1 <= choice <= len(books):
        selected = [books[choice - 1]]
    else:
        print("Invalid selection.")
        sys.exit(1)

    print(f"\n{'=' * 50}")
    for book in selected:
        process_book(book["name"], config)

    print(f"\n{'=' * 50}")
    print("All done.")


if __name__ == "__main__":
    main()
