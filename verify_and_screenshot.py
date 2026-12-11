import os
import re
import subprocess
import requests

BASE_URL = "http://127.0.0.1:8000"
ARTIFACT_DIR = r"C:\Users\mates\.gemini\antigravity\brain\b566fe14-a573-4afc-8461-f380ff884c90"
SCREENSHOT_DIR = os.path.join(ARTIFACT_DIR, "screenshots")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
if not os.path.exists(CHROME_PATH):
    CHROME_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def take_screenshot(html_content, output_png_name):
    temp_html_path = os.path.join(SCREENSHOT_DIR, "temp.html")
    base_tag = f'<base href="{BASE_URL}/">'
    if "<head>" in html_content:
        html_content = html_content.replace("<head>", f"<head>{base_tag}")
    else:
        html_content = f"{base_tag}{html_content}"

    with open(temp_html_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    output_png_path = os.path.join(SCREENSHOT_DIR, output_png_name)
    cmd = [
        CHROME_PATH,
        "--headless",
        "--disable-gpu",
        "--window-size=1440,900",
        "--hide-scrollbars",
        f"--screenshot={output_png_path}",
        temp_html_path,
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if os.path.exists(output_png_path):
        print(f"  [Screenshot] {output_png_name} ({os.path.getsize(output_png_path)} bytes)")


def get_csrf(session, url):
    r = session.get(url)
    m = re.search(r'name="csrfmiddlewaretoken"\s+value="([^"]+)"', r.text)
    return (m.group(1) if m else session.cookies.get('csrftoken', '')), r.text


def login_as(username, password):
    s = requests.Session()
    login_url = f"{BASE_URL}/accounts/login/"
    csrf, _ = get_csrf(s, login_url)
    r = s.post(
        login_url,
        data={'username': username, 'password': password, 'csrfmiddlewaretoken': csrf},
        headers={'Referer': login_url},
        allow_redirects=True,
    )
    assert r.status_code == 200, f"Login failed for {username}: {r.status_code}"
    assert "Cyber Dec 365" in r.text
    print(f"Authenticated as {username}")
    return s, r.text


def run_verification():
    print("=== VERIFYING CYBER DEC 365 END-TO-END ===")

    # 1. Home Hub (/)
    anon = requests.Session()
    r_home = anon.get(f"{BASE_URL}/")
    assert r_home.status_code == 200
    assert "Cyber Dec 365" in r_home.text
    assert "Audit dashboard" in r_home.text
    assert "Audit database" in r_home.text
    take_screenshot(r_home.text, "01_home_hub.png")

    # 2. Login Page
    r_login = anon.get(f"{BASE_URL}/accounts/login/")
    assert r_login.status_code == 200
    take_screenshot(r_login.text, "02_login_page.png")

    # 3. Auditor Role
    auditor_s, _ = login_as("auditor", "auditor123")

    # Dashboard
    r_dash = auditor_s.get(f"{BASE_URL}/dashboard/")
    assert r_dash.status_code == 200
    assert "Not certification-ready" in r_dash.text
    take_screenshot(r_dash.text, "03_auditor_dashboard.png")

    # Database + Lookup Bot (Query: A.8.2)
    r_db = auditor_s.get(f"{BASE_URL}/database/?q=A.8.2")
    assert r_db.status_code == 200
    assert "Control A.8.2" in r_db.text
    assert "Privileged access rights" in r_db.text
    take_screenshot(r_db.text, "04_database_and_bot.png")

    # Bot HTMX query (Domain: A.5)
    r_bot = auditor_s.get(f"{BASE_URL}/database/bot/?q=A.5")
    assert r_bot.status_code == 200
    assert "Domain A.5" in r_bot.text
    print("Verified Lookup Bot HTMX endpoint for control & domain queries.")

    # Excel Export (.xlsx)
    r_xlsx = auditor_s.get(f"{BASE_URL}/database/export.xlsx")
    assert r_xlsx.status_code == 200
    assert "spreadsheetml.sheet" in r_xlsx.headers.get("Content-Type", "")
    assert len(r_xlsx.content) > 3000
    print(f"Verified Excel export: {len(r_xlsx.content)} bytes.")

    # Audits List
    r_audits = auditor_s.get(f"{BASE_URL}/audits/")
    assert r_audits.status_code == 200
    assert "Vanguard Cloud Systems" in r_audits.text
    assert "Zenith Finance" in r_audits.text
    take_screenshot(r_audits.text, "05_audits_list.png")

    # Audit Workspace (Zenith Finance)
    m_audit = re.search(r'/audits/(\d+)/', r_audits.text)
    zenith_id = m_audit.group(1) if m_audit else "2"
    r_ws = auditor_s.get(f"{BASE_URL}/audits/{zenith_id}/")
    assert r_ws.status_code == 200
    assert "Zenith Finance" in r_ws.text
    take_screenshot(r_ws.text, "06_audit_workspace.png")

    # Control Drawer
    m_drawer = re.search(rf'/audits/{zenith_id}/responses/(\d+)/drawer/', r_ws.text)
    assert m_drawer, "Drawer URL not found"
    r_drw = auditor_s.get(f"{BASE_URL}/audits/{zenith_id}/responses/{m_drawer.group(1)}/drawer/")
    assert r_drw.status_code == 200
    assert "Evaluation Status" in r_drw.text

    # Corrective Actions
    r_capa = auditor_s.get(f"{BASE_URL}/corrective-actions/")
    assert r_capa.status_code == 200
    take_screenshot(r_capa.text, "07_corrective_actions.png")

    # Report Preview & PDF Export
    m_rep = re.search(r'/reports/(\d+)/preview/', r_audits.text)
    rep_id = m_rep.group(1) if m_rep else "1"
    r_rep = auditor_s.get(f"{BASE_URL}/reports/{rep_id}/preview/")
    assert r_rep.status_code == 200
    assert "Statement of Applicability (SoA)" in r_rep.text
    take_screenshot(r_rep.text, "08_report_preview.png")

    r_pdf = auditor_s.get(f"{BASE_URL}/reports/{rep_id}/pdf/")
    assert r_pdf.status_code == 200
    assert r_pdf.headers.get("Content-Type") == "application/pdf"
    assert len(r_pdf.content) > 5000
    print(f"Verified PDF report export: {len(r_pdf.content)} bytes.")

    # 4. Client Isolation
    client_s, _ = login_as("client", "client123")
    r_cdash = client_s.get(f"{BASE_URL}/dashboard/")
    assert "Vanguard Cloud Systems" in r_cdash.text
    assert "Zenith Finance" not in r_cdash.text
    r_cdb = client_s.get(f"{BASE_URL}/database/?q=Zenith")
    assert "Zenith Finance" not in r_cdb.text
    assert client_s.get(f"{BASE_URL}/audits/{zenith_id}/").status_code == 404
    take_screenshot(r_cdash.text, "09_client_isolated_dashboard.png")
    print("Verified Client isolation across Dashboard, Workspace, and Database Bot.")

    # 5. Admin Verification
    admin_s, _ = login_as("admin", "admin123")
    r_adm = admin_s.get(f"{BASE_URL}/admin/")
    assert r_adm.status_code == 200
    assert "Django administration" in r_adm.text
    print("Verified Admin portal access.")

    print("=== ALL VERIFICATIONS PASSED ===")


if __name__ == "__main__":
    run_verification()
