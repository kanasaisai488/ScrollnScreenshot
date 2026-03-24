"""
Auto-Scroll & Screenshot Capture
=================================
Captures a series of screenshots from a specific monitor while
auto-scrolling with Page Down. Designed for capturing Google Play
Books pages in a full-screen browser.

Usage:
    1. Open your book in the browser, full-screen on your target monitor.
    2. Run:  python scroll_and_capture.py
    3. Switch to the browser during the countdown.
    4. Press Ctrl+C to stop at any time.

Output:
    Numbered PNG files in the ./output folder (page_001.png, page_002.png, ...)
"""

import os
import sys
import time

import mss
import pyautogui
from PIL import Image

# ─── Configuration ────────────────────────────────────────────────────────────
SCROLL_DELAY = 1.5        # Seconds to wait after each Page Down (let page render)
MAX_PAGES = 500           # Safety cap – max number of screenshots
OUTPUT_DIR = "./output"   # Folder to save PNGs
MONITOR_INDEX = 2         # Which monitor to capture (1 = primary, 2 = second, etc.)
                          # mss uses 1-based indexing; 0 = virtual screen covering all monitors
COUNTDOWN = 5             # Seconds of countdown before capturing starts
# ──────────────────────────────────────────────────────────────────────────────


def countdown(seconds: int) -> None:
    """Print a countdown so the user can switch to the browser window."""
    print(f"\n>>> Starting capture in {seconds} seconds – switch to your browser now!")
    for i in range(seconds, 0, -1):
        print(f"    {i}...")
        time.sleep(1)
    print("    GO!\n")


def capture_monitor(sct: mss.mss, monitor_index: int) -> Image.Image:
    """Capture a screenshot of the specified monitor and return as a PIL Image."""
    monitor = sct.monitors[monitor_index]
    raw = sct.grab(monitor)
    # mss returns BGRA; convert to RGB via PIL
    img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
    return img


def main() -> None:
    # Ensure base output directory exists
    base_output_dir = "output"
    os.makedirs(base_output_dir, exist_ok=True)

    # Ask for book name
    book_name = input("Enter the book name (used for folder name): ").strip()
    if not book_name:
        book_name = "default_book"
    
    # Sanitize book name for folder usage (basic check)
    book_name = "".join(c for c in book_name if c.isalnum() or c in (" ", "-", "_")).strip()
    output_path = os.path.join(base_output_dir, book_name)
    os.makedirs(output_path, exist_ok=True)

    # Show available monitors
    with mss.mss() as sct:
        print("\n=== Auto-Scroll & Screenshot Capture ===")
        print(f"Target Book: {book_name}")
        print("Detected monitors:")
        for idx, m in enumerate(sct.monitors):
            label = "all screens" if idx == 0 else f"monitor {idx}"
            print(f"  [{idx}] {label}: {m['width']}x{m['height']} at ({m['left']}, {m['top']})")

        # Validate monitor index
        if MONITOR_INDEX < 0 or MONITOR_INDEX >= len(sct.monitors):
            print(f"\n[ERROR] MONITOR_INDEX={MONITOR_INDEX} is out of range. "
                  f"Valid range: 0–{len(sct.monitors) - 1}")
            sys.exit(1)

        print(f"\nCapturing: monitor {MONITOR_INDEX}")
        print(f"Scroll delay: {SCROLL_DELAY}s  |  Max pages: {MAX_PAGES}")
        print(f"Output folder: {os.path.abspath(output_path)}")

        # Countdown
        countdown(COUNTDOWN)

        # Disable pyautogui fail-safe pause
        pyautogui.PAUSE = 0.1

        page = 0
        try:
            while page < MAX_PAGES:
                page += 1
                filename = os.path.join(output_path, f"page_{page:03d}.png")

                # Screenshot
                img = capture_monitor(sct, MONITOR_INDEX)
                img.save(filename, "PNG")
                print(f"  [{page:03d}] Saved: {filename}")

                # Scroll down
                pyautogui.press("pagedown")

                # Wait for the page to settle / render
                time.sleep(SCROLL_DELAY)

        except KeyboardInterrupt:
            print("\n\n>>> Stopped by user (Ctrl+C).")

    # Summary
    print(f"\n=== Done! ===")
    print(f"Total pages captured: {page}")
    print(f"Saved to: {os.path.abspath(OUTPUT_DIR)}")


if __name__ == "__main__":
    main()
