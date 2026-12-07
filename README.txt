CASHAUDIT PRO — FULL-STACK WEB APP

RUN:
1) Install Python 3.10+.
2) Windows: open Command Prompt in this folder and run:
   py -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   python app.py
   (or use the included run_windows.bat)
3) Open http://127.0.0.1:5000

INITIAL LOGIN:
Username: admin
Password: ChangeMe123!
Change this password immediately from the Password menu.

FEATURES:
- Login and password hashing
- Admin can create auditor accounts
- Multiple company workspaces
- SQLite database
- CSV import for bank and cash ledger
- Automatic date/amount transaction matching
- Bank reconciliation
- Audit procedures checklist saved per company
- Cash-equivalent preliminary screening
- Print / Save as PDF report
- CSV transaction export

CSV FORMAT:
date,description,reference,debit,credit
Credits are treated as positive and debits as negative. Alternatively use an amount column
where receipts are positive and payments negative. Save Excel as CSV before import.

IMPORTANT:
This is a deployable starter application that runs on your computer/local network.
It is NOT yet hosted publicly on the internet. Public deployment requires HTTPS, a strong
SECRET_KEY, production WSGI server, managed database/backups, CSRF protection, rate limiting,
access-control review and security testing. Do not enter confidential client data until
security hardening is completed. Matching is only an aid; verify all results independently.
