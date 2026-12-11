# Cyber Dec 365 — ISO/IEC 27001:2022 Audit & Gap Assessment Platform

**Live Deployment (Vercel):** https://cyber-dec-365-matcom1.vercel.app

**Cyber Dec 365** is a Django-powered ISO/IEC 27001:2022 audit & gap assessment demo platform featuring:
- A dedicated **Home Hub** (`/`) with two clear operational entry points: **Audit Dashboard** and **Audit Database**.
- **Audit Dashboard & Workspace** (`/dashboard/`, `/audits/`): live compliance score, domain radar chart, status doughnut breakdown, Major NC certification-readiness alert, inline HTMX autosave, control detail drawer with multi-file evidence upload, corrective actions (CAPA), and PDF report export.
- **Audit Database & Lookup Bot** (`/database/`): Excel-synced 3-sheet repository (`CyberDec365_Audit_Database.xlsx`) plus a built-in Lookup Bot that searches controls, domains, organizations, findings, and CAPAs and outputs a concise outlook summary.

---

## Setup Steps (Local SQLite)

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open **[http://127.0.0.1:8000/](http://127.0.0.1:8000/)** in your browser.

---

## Demo Logins

Available via 1-click fill buttons on `/accounts/login/` and quick-role access on the Home Page (`/`):

| Role | Username | Password | Scope |
|---|---|---|---|
| **Admin** | `admin` | `admin123` | System-wide + Django Admin (`/admin/`) for users, orgs, and standards |
| **Auditor** | `auditor` | `auditor123` | Cross-org audit execution, inline status editing, CAPA creation, PDF & Excel export |
| **Client** | `client` | `client123` | Isolated to *Vanguard Cloud Systems* audits; evidence upload and CAPA closure notes |

---

## 5-Minute Client Demo Script

1. **Home Hub (`/`)**: Show the **Cyber Dec 365** Home Page with the two primary choices — **Audit Dashboard** and **Audit Database & Lookup Bot**. Click **Enter as Auditor** (or **Open Dashboard**).
2. **Compliance Dashboard (`/dashboard/`)**: Switch between *Zenith Finance* (shows the red **"Not certification-ready"** banner due to `A.8.2` Major NC) and *Vanguard Cloud Systems* (**Audit-ready**), highlighting the Radar Chart, Doughnut Chart, and `(No Finding + OFI) / Applicable * 100` scoring rule.
3. **Audit Working Space (`/audits/`)**: Open *Zenith Finance*, filter by domain or keyword, update a control status inline via HTMX, watch the sticky progress bar update live, and open the **Details** slide-over drawer to upload evidence or raise a CAPA.
4. **Audit Database & Lookup Bot (`/database/`)**: Switch to **Audit Database**, inspect the Excel-synced sheets (`Control Responses`, `Audits Summary`, `Corrective Actions`), query the Lookup Bot for `A.8.2`, `A.5 Organizational`, or `Major NC` to view its outlook summary, and click **Download Excel Workbook (.xlsx)**.
5. **Report Preview & PDF (`/reports/<id>/preview/`)**: Preview the Cover Page, Executive Summary, Findings Table, and Statement of Applicability (SoA) appendix, and click **Download PDF Report**.

---

## Unit Tests

```bash
python manage.py test audits
```

> *Only an accredited certification body can issue ISO 27001 certification.*
