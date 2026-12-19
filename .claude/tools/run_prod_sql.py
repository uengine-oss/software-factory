"""Runs ONE reviewed SQL file in the production database console (Supabase SQL Editor) through a person's own,
already-logged-in Chrome.

Rules this tool exists to keep (see .claude/skills/service-deploy/references/prod-sql.md):
  1. Only a reviewed SQL file from the repository - never text pasted into a chat.
  2. The file was run twice on a throwaway database first (service-deploy/scripts/test-prod-sql.sh).
  3. Dry run first (--dry): fill the editor, do not run, save a screenshot, show it to the person.
  4. A person approves every run, each time, for this file. Without --approved the tool refuses to execute.
  5. The person's own logged-in browser: the agent never holds the database password or a service key.
     The person starts Chrome with remote debugging on <CHROME_DEBUG_PORT> and logs in to the console.
     If other sessions share that Chrome, tell them first. This tool opens its own tab and closes only that tab.
  6. Optional board route (change-board/docs/CONTRACT.md, deploy section): when deploy is turned on, the change board
     collector calls this tool with --approved for a file listed in a change's deploy.json, after a person pressed Accept
     on that change in the dashboard (the Accept dialog lists the file). That Accept is the approval for that run.
     Keep the output lines (title:, editor chars: N file chars: N, [Success]/[ERROR]..., screenshot:) - the collector reads them.

    CHROME_DEBUG_PORT=<port> python3 run_prod_sql.py <sql file> <project ref> --dry
    CHROME_DEBUG_PORT=<port> python3 run_prod_sql.py <sql file> <project ref> --approved

<project ref> is <YOUR_DB_PROJECT_REF> (the Supabase project ref). For another database console, change
CONSOLE_URL and the editor/button selectors below; keep the rules above as they are.
Prints the result text and the page title, and saves a screenshot next to the SQL file (prod-sql-run.png).
"""
import os
import sys
import time

from playwright.sync_api import sync_playwright

CONSOLE_URL = "https://supabase.com/dashboard/project/{ref}/sql/new"


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        print(__doc__)
        return 2
    path, ref = args
    dry = "--dry" in sys.argv
    approved = "--approved" in sys.argv
    if not dry and not approved:
        print("refused: run with --dry first, show the screenshot to the person, and run with --approved only after "
              "they approved this file for this run.")
        return 2
    port = os.environ.get("CHROME_DEBUG_PORT", "").strip()
    if not port.isdigit():
        print("set CHROME_DEBUG_PORT to the remote-debugging port of the person's logged-in Chrome (<CHROME_DEBUG_PORT>)")
        return 2
    sql = open(path, encoding="utf-8").read()
    shot = os.path.join(os.path.dirname(os.path.abspath(path)), "prod-sql-run.png")

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
        ctx = browser.contexts[0]
        page = ctx.new_page()  # our own tab - the person's other tabs are never touched
        try:
            page.goto(CONSOLE_URL.format(ref=ref), wait_until="domcontentloaded", timeout=60000)
            page.wait_for_selector(".monaco-editor", timeout=60000)
            time.sleep(2)
            print("title:", page.title())
            ok = page.evaluate("""(sql) => {
                const m = window.monaco && window.monaco.editor && window.monaco.editor.getModels();
                if (!m || !m.length) return false;
                m[m.length - 1].setValue(sql);
                return true;
            }""", sql)
            if not ok:
                page.click(".monaco-editor .view-lines")
                page.keyboard.press("Meta+A")
                page.keyboard.press("Backspace")
                page.keyboard.insert_text(sql)
            time.sleep(1)
            got = page.evaluate("""() => { const m = window.monaco?.editor?.getModels(); return m && m.length ? m[m.length - 1].getValue().length : -1 }""")
            print("editor chars:", got, "file chars:", len(sql))
            if dry:
                page.screenshot(path=shot)
                print("dry run: not executed")
            else:
                page.get_by_role("button", name="Run", exact=False).first.click()
                # The console may ask to confirm queries it calls destructive. The SQL was reviewed and approved
                # as it is, so confirm and report which dialog was confirmed.
                try:
                    page.get_by_role("button", name="Run this query", exact=False).click(timeout=4000)
                    print("confirmed the Run dialog")
                except Exception:
                    try:
                        page.locator("[role=dialog] button, [role=alertdialog] button").filter(has_text="Run query").last.click(timeout=3000)
                        print("confirmed the destructive-query dialog (Run query)")
                    except Exception:
                        pass
                # 「Potential issue detected」 (a new table without RLS): the reviewed SQL must itself set the access
                # policy (e.g. `enable row level security`); run it exactly as reviewed and check relrowsecurity after.
                try:
                    page.get_by_role("button", name="Run without RLS", exact=False).click(timeout=4000)
                    print("confirmed: Run without RLS (the reviewed SQL as it is - check relrowsecurity now)")
                except Exception:
                    pass
                time.sleep(8)
                text = page.inner_text("body")
                for key in ("Success", "No rows returned", "ERROR", "error:", "Failed"):
                    i = text.find(key)
                    if i >= 0:
                        print(f"[{key}]", text[max(0, i - 120): i + 300].replace("\n", " | "))
                page.screenshot(path=shot)
            print("screenshot:", shot)
        finally:
            page.close()  # close only our own tab
    return 0


if __name__ == "__main__":
    sys.exit(main())
