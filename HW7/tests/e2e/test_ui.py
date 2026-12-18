import os
from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get("APP_URL", "http://127.0.0.1:3000")


def test_todo_ui_end_to_end():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(BASE_URL, wait_until="networkidle")

        # 新增待辦
        page.fill("#todo-input", "Playwright E2E 項目")
        page.click("#add-btn")
        page.wait_for_selector("text=Playwright E2E 項目")

        # 重新整理確認伺服器端狀態仍在
        page.reload(wait_until="networkidle")
        assert page.locator("text=Playwright E2E 項目").is_visible()

        # 刪除該筆待辦
        row = page.locator("li", has_text="Playwright E2E 項目")
        row.locator("button.delete-btn").click()
        page.wait_for_timeout(300)
        assert page.locator("text=Playwright E2E 項目").count() == 0

        browser.close()