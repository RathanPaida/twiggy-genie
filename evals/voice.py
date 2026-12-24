"""Optional online test. Uses Chrome's virtual microphone, never the computer's mic."""
import logging
import os
import secrets
from contextlib import nullcontext

from playwright.sync_api import expect, sync_playwright

from .offline import configure, server


def check(browser, origin):
    page = browser.new_page(viewport={"width": 375, "height": 850})
    page.set_default_timeout(100000)
    page.add_init_script("""window.SpeechRecognition=window.webkitSpeechRecognition=undefined;
        const original=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices)
        navigator.mediaDevices.getUserMedia=async opts=>window.captured=await original(opts)""")
    page.goto(origin)
    page.fill("[name=email]", f"voice-{secrets.token_hex(8)}@example.org")
    page.fill("[name=password]", secrets.token_urlsafe(24))
    page.fill("[name=city]", "Bengaluru")
    page.click("#enter")
    page.click("#localMic")
    page.wait_for_function("!active", timeout=190000)
    assert page.evaluate("loaded"), page.inner_text("#voiceHelp")
    print("Whisper loaded")
    page.click("#localMic")
    expect(page.locator("#mic")).to_have_text("Stop")
    page.wait_for_timeout(1800)
    page.click("#mic")
    page.wait_for_function("!active")
    assert page.evaluate("captured.getTracks().every(t=>t.readyState==='ended')")
    assert page.evaluate("loaded && document.documentElement.scrollWidth<=innerWidth")
    expect(page.locator("#send")).to_be_enabled()
    assert not page.locator("#feed .me").count()
    print("Virtual input processed without sending a message. Microphone released.")
    page.get_by_role("button", name="Sign out").click()
    expect(page.locator("#enter")).to_be_visible()


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    site = os.getenv("VOICE_SITE")
    with (nullcontext() if site else server(*configure())), sync_playwright() as pw:
        chrome = pw.chromium.launch(channel="chrome", args=[
            "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])
        check(chrome, site or os.environ["PUBLIC_URL"])
        chrome.close()
