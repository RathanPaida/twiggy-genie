"""Run with python -m evals.browser after installing Playwright Chromium."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from .offline import configure, server


def smoke(browser, width):
    page = browser.new_page(viewport={"width": width, "height": 860})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(12000)
    page.add_init_script("""window.SpeechRecognition=class {
      start(){window.recognitionLang=this.lang; this.onresult({results:[[{transcript:'एक डोसा'}]]});this.onend()}
    };window.speechSynthesis.speak=msg=>window.voiceLang=msg.lang""")
    page.goto(os.environ["PUBLIC_URL"])
    page.fill("[name=email]", f"shop{width}@example.org")
    page.fill("[name=password]", "local-smoke-test")
    page.click("#enter")
    page.click("#settings")
    page.select_option("#area", "0")
    page.fill("#editPrefs [name=budget]", "600")
    page.click("#editPrefs button")
    expect(page.locator("#preferences")).to_contain_text("600")
    page.click("#explore")
    page.fill("#find", "Plain Dosa")
    page.click("#filters button")
    expect(page.locator("#venues")).to_contain_text("Plain Dosa")
    page.locator("#venues .food button").first.click()
    expect(page.locator("#menuMsg")).to_contain_text("Added")
    page.click("#closePanel")
    page.locator("#items input").fill("Less salt")
    page.locator("#items input").press("Enter")
    page.wait_for_function("basketData.items[0]?.note==='Less salt'")
    page.get_by_role("button", name="Increase Plain Dosa").click()
    expect(page.locator("#items")).to_contain_text("2 ×")
    page.fill("#promo input", "SAVE10")
    page.click("#promo button")
    expect(page.locator("#bill")).to_contain_text("SAVE10")
    page.get_by_role("button", name="Review cart").click()
    expect(page.locator("#feed .receipt").last).to_contain_text("GST")
    page.fill("#text", "yes")
    page.click("#send")
    expect(page.locator("#steps")).to_be_visible()
    page.once("dialog", lambda dialog: dialog.accept())
    page.click("#tracker button")
    expect(page.locator("#tracker")).to_contain_text("CANCELLED")
    page.click("#orders")
    page.get_by_role("button", name="Reorder").click()
    expect(page.locator("#items")).to_contain_text("Plain Dosa")
    page.once("dialog", lambda dialog: dialog.accept())
    page.get_by_role("button", name="Clear cart").click()
    expect(page.locator("#total")).to_have_text("₹0")
    page.select_option("#locale", "hi-IN")
    page.get_by_role("button", name="Speak").click()
    expect(page.locator("#text")).to_have_value("एक डोसा")
    expect(page.locator("#voiceStatus")).to_contain_text("Review")
    page.click("#send")
    page.wait_for_function("window.voiceLang==='hi-IN'&&window.recognitionLang==='hi-IN'")
    expect(page.locator("#feed .venue").first).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    expect(page.locator("#send")).to_be_enabled()
    for code, message in (("not-allowed", "blocked"), ("network", "offline"),
                          ("audio-capture", "No usable"), ("no-speech", "No speech")):
        page.evaluate("""code=>SpeechRecognition.prototype.start=function(){
          this.onerror({error:code});this.onend()
        }""", code)
        page.click("#mic")
        expect(page.locator("#voiceStatus")).to_contain_text(message)
        expect(page.locator("#localMic")).to_be_visible()
        expect(page.locator("#send")).to_be_enabled()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("()=>{SpeechRecognition.prototype.start=function(){throw new DOMException('blocked','NotAllowedError')}}")
    page.click("#mic")
    expect(page.locator("#voiceStatus")).to_contain_text("blocked")
    page.evaluate("()=>{SpeechRecognition.prototype.start=function(){window.pendingEar=this}}")
    page.click("#mic")
    expect(page.locator("#send")).to_be_disabled()
    page.click("#mic")
    page.evaluate("pendingEar.onresult({results:[[{transcript:'yes'}]]})")
    expect(page.locator("#text")).to_have_value("")
    expect(page.locator("#send")).to_be_enabled()
    page.check("#useLocal")
    page.click("#mic")
    expect(page.locator("#localMic")).to_be_visible()
    page.uncheck("#useLocal")
    expect(page.locator("#localMic")).to_be_hidden()
    assert not errors, errors
    if Path(".local").is_dir():
        page.screenshot(path=f".local/store-{width}.png", full_page=True)
    page.close()


if __name__ == "__main__":
    env = configure()
    os.environ["SECONDS_PER_STAGE"] = "30"
    with server(*env), sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("BROWSER_CHANNEL") or None, headless=True)
        for width in (1280, 375):
            smoke(browser, width)
            print("Browser smoke passed at", width)
        browser.close()
