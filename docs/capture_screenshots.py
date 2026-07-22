"""Capture README screenshots with Playwright against a running local server.

Prereq: server running at http://127.0.0.1:5000 with demo data seeded, and
accounts `minsoo`/`Password123` (normal) and `admin`/`Admin12345` (admin).

    python docs/capture_screenshots.py
"""
import os
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:5000"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "screenshots")
os.makedirs(OUT, exist_ok=True)


def login(page, username, password):
    page.goto(f"{BASE}/login")
    page.wait_for_selector('input[name="username"]')
    page.fill('input[name="username"]', username)
    page.fill('input[name="password"]', password)
    page.click('input[type="submit"], button[type="submit"]')
    page.wait_for_load_state("networkidle")


def shot(page, name, full=True):
    path = os.path.join(OUT, name)
    page.screenshot(path=path, full_page=full)
    print("saved", name)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1200, "height": 860},
                                  device_scale_factor=2)
        page = ctx.new_page()

        # 1) login page (logged out)
        page.goto(f"{BASE}/login")
        page.wait_for_load_state("networkidle")
        shot(page, "01_login.png", full=False)

        # login as a normal user
        login(page, "minsoo", "Password123")

        # 2) dashboard
        page.goto(f"{BASE}/dashboard")
        page.wait_for_load_state("networkidle")
        shot(page, "02_dashboard.png")

        # 3) product detail (first product card)
        href = page.get_attribute(".product-card a", "href")
        page.goto(f"{BASE}{href}")
        page.wait_for_load_state("networkidle")
        shot(page, "03_product_detail.png", full=False)

        # 4) wallet
        page.goto(f"{BASE}/wallet")
        page.wait_for_load_state("networkidle")
        shot(page, "04_wallet.png")

        # 5) chat (wait for socket + history render)
        page.goto(f"{BASE}/chat")
        page.wait_for_timeout(1200)
        shot(page, "05_chat.png", full=False)

        # 6) admin (separate context / login)
        actx = browser.new_context(viewport={"width": 1200, "height": 860},
                                   device_scale_factor=2)
        apage = actx.new_page()
        login(apage, "admin", "Admin12345")
        apage.goto(f"{BASE}/admin/")
        apage.wait_for_load_state("networkidle")
        shot(apage, "06_admin.png")

        browser.close()


if __name__ == "__main__":
    main()
