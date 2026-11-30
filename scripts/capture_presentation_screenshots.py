import os
import time
from playwright.sync_api import sync_playwright

OUTPUT_DIR = os.path.join(os.getcwd(), "screenshots")
os.makedirs(OUTPUT_DIR, exist_ok=True)

def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="msedge",
            headless=True
        )

        # High-DPI context (2x scaling) for ultra crisp screenshots in print/posters/reports
        context = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            device_scale_factor=2
        )
        page = context.new_page()

        print("1. Capturing Landing Page Hero...")
        page.goto("http://localhost:5173/", wait_until="domcontentloaded")
        # Wait for the intro animation to conclude and the main content to be ready
        page.wait_for_selector("#main", state="visible", timeout=15000)
        time.sleep(4) # Let Three.js / GSAP entrance animations finish

        hero_file = os.path.join(OUTPUT_DIR, "01_website_hero.png")
        page.screenshot(path=hero_file)
        print(f"Captured: {hero_file}")

        print("2. Capturing Capabilities & AI Architecture Section...")
        page.evaluate("window.scrollTo(0, 950)")
        time.sleep(2)
        capabilities_file = os.path.join(OUTPUT_DIR, "02_website_capabilities.png")
        page.screenshot(path=capabilities_file)
        print(f"Captured: {capabilities_file}")

        print("3. Capturing Courtroom & Evidence Simulation Section...")
        page.evaluate("window.scrollTo(0, 1950)")
        time.sleep(2)
        courtroom_file = os.path.join(OUTPUT_DIR, "03_website_courtroom_evidence.png")
        page.screenshot(path=courtroom_file)
        print(f"Captured: {courtroom_file}")

        print("4. Capturing Full Landing Page...")
        page.evaluate("window.scrollTo(0, 0)")
        time.sleep(1)
        fullpage_file = os.path.join(OUTPUT_DIR, "04_website_fullpage.png")
        page.screenshot(path=fullpage_file, full_page=True)
        print(f"Captured: {fullpage_file}")

        print("5. Capturing Login Portal...")
        page.goto("http://localhost:5173/login", wait_until="domcontentloaded")
        time.sleep(2)
        login_file = os.path.join(OUTPUT_DIR, "05_website_login.png")
        page.screenshot(path=login_file)
        print(f"Captured: {login_file}")

        print("6. Capturing Workspace Preview...")
        page.goto("http://localhost:5173/workspace/preview", wait_until="domcontentloaded")
        time.sleep(2)
        workspace_file = os.path.join(OUTPUT_DIR, "06_website_workspace_preview.png")
        page.screenshot(path=workspace_file)
        print(f"Captured: {workspace_file}")

        browser.close()
        print("All presentation screenshots captured successfully!")

if __name__ == "__main__":
    run()
