"""End-to-end Chromium checks or a short recorded walkthrough using only fixtures."""

import argparse
import io
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
SIZE = {"width": 1360, "height": 840}


def run(page, recording):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def pause(ms=1300):
        if recording:
            page.wait_for_timeout(ms)

    def button(text):
        return page.get_by_role("button", name=text, exact=True)

    page.set_default_timeout(14000)
    expect(page.locator(".record")).to_have_count(6, timeout=90000)
    pause(2000)
    page.locator(".doc-title").first.click()
    pause()
    q = page.get_by_label("Question", exact=True)
    q.press_sequentially("How much notice is required to terminate?", delay=58 if recording else 0)
    pause(600)
    button("Ask question").click()
    expect(page.locator(".evidence").first).to_contain_text("30 days")
    expect(page.locator(".marker")).to_be_visible()
    expect(page.locator(".pdf-bar")).to_contain_text("3 / 3")
    pause(2600)
    button("Overview").click()
    expect(page.locator(".evidence").first).to_be_visible()
    pause(900)
    page.locator(".evidence").filter(has_text="Payment terms").first.click()
    expect(page.locator(".pdf-bar")).to_contain_text("1 / 3")
    pause(2200)
    page.locator("nav button").nth(1).click()
    page.locator(".choices select").last.select_option(index=2)
    pause(900)
    page.locator(".choices button").click()
    expect(page.locator("article")).to_have_count(9)
    pause(2400)
    page.mouse.move(730, 660)
    for _ in range(22):
        page.mouse.wheel(0, 15)
        if recording:
            page.wait_for_timeout(28)
    pause(1800)
    page.locator("article").nth(1).locator(".evidence").last.click()
    expect(page.locator(".marker")).to_be_visible()
    expect(page.locator(".evidence")).to_contain_text("60 days")
    pause(2300)

    # Distinguish an in-flight request from empty history, even on slow connections.
    def slow_history(route):
        time.sleep(0.65)
        route.continue_()

    page.route("**/api/history", slow_history)
    page.locator("nav button").last.click()
    expect(page.get_by_role("status")).to_contain_text("Loading saved reviews")
    expect(page.get_by_text("Your saved answers will appear here.")).to_have_count(0)
    expect(page.locator(".history-item")).to_have_count(2)
    expect(page.locator(".history-item").last).to_contain_text("1 source ·")
    pause(1600)
    page.locator(".history-item").last.click()
    expect(page.locator(".evidence").first).to_be_visible()
    with page.expect_download() as item:
        page.get_by_title("Export answer").click()
    assert "30 days" in item.value.path().read_text()
    pause()
    page.locator(".logo").click()
    pause(1900)
    if not recording:
        for action, value in [
            ("Extract contract information", "Fee · $12,000"),
            ("Screen contract risks", "Automatic renewal"),
        ]:
            page.locator(".doc-title").first.click()
            button(action).click()
            expect(page.locator(".claim").filter(has_text=value).first).to_be_visible()
            expect(page.locator(".marker")).to_be_visible()
            page.locator(".logo").click()
        button("Analytics").click()
        expect(page.locator(".bar").first).to_contain_text("Automatic renewal")
        button("Uploads").click()
        expect(page.locator(".metrics strong").first).to_have_text("0")
        button("Samples").click()
        expect(page.locator(".metrics strong").first).to_have_text("6")
        page.locator("nav button").nth(1).click()
        button("Redline A → B").click()
        expect(page.locator(".changes del").filter(has_text="30").first).to_be_visible()
        expect(page.locator(".changes ins").filter(has_text="60").first).to_be_visible()
        with page.expect_download() as exported:
            button("Export changes").click()
        assert "[-30-]" in exported.value.path().read_text()
        page.locator(".logo").click()
        page.locator(".doc-title").first.click()
        button("Payment terms").click()
        expect(page.locator(".evidence").first).to_be_visible()
        q.fill("When is it due?")
        button("Ask question").click()
        expect(page.locator(".claim").first).to_contain_text("30 days")
        expect(page.locator(".chatlog")).to_contain_text("Earlier messages (1)")
        button("New chat").click()
        expect(page.locator(".chatlog")).to_have_count(0)
        page.locator(".logo").click()
        page.get_by_label("Search contracts", exact=True).fill("Northstar")
        expect(page.locator(".record")).to_have_count(1)
        button("Clear search").click()
        page.locator(".actions .primary").click()
        data = io.BytesIO()
        c = canvas.Canvas(data)
        c.drawString(40, 700, "4.2   Payment terms")
        c.drawString(40, 650, "The invoice is payable in 19 days.")
        c.save()
        page.locator("input[type=file]").set_input_files(
            {
                "name": "Studio services.pdf",
                "mimeType": "application/pdf",
                "buffer": data.getvalue(),
            }
        )
        page.locator("input[name=party]").fill("QA Partner")
        button("Upload PDF").click()
        expect(page.locator(".record").first).to_contain_text("Indexed", timeout=20000)
        page.locator(".doc-title").first.click()
        button("Payment terms").click()
        expect(page.locator(".evidence").first).to_contain_text("19 days")
        page.locator(".logo").click()
        page.locator(".more button").first.click()
        button("Delete version").click()
        page.locator("dialog .red").click()
        expect(page.locator(".record")).to_have_count(6)
        for w in (320, 390, 768, 1024):
            page.set_viewport_size({"width": w, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth"), w
        page.set_viewport_size({"width": 390, "height": 844})
        page.locator(".pills button").first.click()
        page.locator(".evidence").first.click()
        expect(page.locator(".marker")).to_be_visible()
        button("Answers").click()
        expect(page.locator("aside")).to_be_visible()
    assert not errors, errors
    print("Browser flow passed.")


def main(video):
    with tempfile.TemporaryDirectory() as tmp:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        addr = f"http://127.0.0.1:{port}"
        env = {
            **os.environ,
            "DATA_DIR": tmp,
            "DATABASE_URL": "sqlite:///" + (Path(tmp) / "web.sqlite3").as_posix(),
            "REDIS_URL": "",
            "S3_BUCKET": "",
            "SECURE_COOKIE": "0",
            "HOSTED_WORKSPACE": "0",
            "OPENAI_API_KEY": "",
            "JWT_SECRET": "browser-test-use-only-disposable-key",
        }
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "backend.main:app",
                "--port",
                str(port),
                "--log-level",
                "warning",
            ],
            env=env,
            cwd=ROOT,
        )
        try:
            for _ in range(100):
                try:
                    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                        addr + "/api/health", timeout=1
                    ):
                        break
                except OSError:
                    time.sleep(0.1)
            with sync_playwright() as tool:
                browser = tool.chromium.launch(executable_path=os.getenv("CHROMIUM_BIN"))
                context = browser.new_context(
                    viewport=SIZE,
                    record_video_dir=tmp if video else None,
                    record_video_size=SIZE if video else None,
                    reduced_motion="no-preference" if video else "reduce",
                )
                page = context.new_page()
                page.goto(addr)
                run(page, video)
                context.close()
                if video:
                    page.video.save_as(video)
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", help="Write a WebM recording to the specified path")
    main(parser.parse_args().record)
