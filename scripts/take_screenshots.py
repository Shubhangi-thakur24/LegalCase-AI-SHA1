import os
import sys
import time
from playwright.sync_api import sync_playwright

OUTPUT_DIR = os.path.join(os.getcwd(), "screenshots")
os.makedirs(OUTPUT_DIR, exist_ok=True)

def capture_screenshots():
    with sync_playwright() as p:
        # Launch using system msedge browser
        browser = p.chromium.launch(
            channel="msedge",
            headless=True
        )
        
        # 1. High-DPI context for posters and reports (device_scale_factor=2 for crisp print/poster quality)
        context = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            device_scale_factor=2,
            color_scheme="dark"
        )
        page = context.new_page()

        # Target 1: Landing Page (Hero section)
        print("Navigating to http://localhost:5173/...")
        page.goto("http://localhost:5173/", wait_until="networkidle")
        time.sleep(3) # Wait for animations and Three.js / GSAP to settle

        hero_path = os.path.join(OUTPUT_DIR, "website_landing_hero.png")
        page.screenshot(path=hero_path)
        print(f"Saved: {hero_path}")

        # Target 2: Full Landing Page
        full_path = os.path.join(OUTPUT_DIR, "website_landing_fullpage.png")
        page.screenshot(path=full_path, full_page=True)
        print(f"Saved: {full_path}")

        # Target 3: Login Page
        print("Navigating to http://localhost:5173/login...")
        page.goto("http://localhost:5173/login", wait_until="networkidle")
        time.sleep(2)
        login_path = os.path.join(OUTPUT_DIR, "website_login.png")
        page.screenshot(path=login_path)
        print(f"Saved: {login_path}")

        # Target 4: Register Page
        print("Navigating to http://localhost:5173/register...")
        page.goto("http://localhost:5173/register", wait_until="networkidle")
        time.sleep(2)
        register_path = os.path.join(OUTPUT_DIR, "website_register.png")
        page.screenshot(path=register_path)
        print(f"Saved: {register_path}")

        browser.close()
        print("All screenshots successfully captured!")

if __name__ == "__main__":
    capture_screenshots()
