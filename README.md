# VELTRIA — Universal Digital Handover System

A Flask-based prototype for capturing and transferring organizational knowledge.

## Features included
- User registration, login and logout
- Organization type and role selection
- Dashboard with handover and task summaries
- Create and track handovers
- Successor assignment by email
- Responsibilities, projects, pending work, notes, dependencies, contacts and procedures
- Task list with deadlines and priorities
- Resource links and document uploads
- Successor review, feedback, change requests and acceptance
- Knowledge library
- Activity history
- Handover completeness checklist
- Optional Gemini-powered analysis (rule-based fallback if no API key)
- PDF handover report
- CSRF protection and access checks

## Run on Windows (PowerShell)

1. Install Python 3.11 or newer.
2. Open this folder in VS Code.
3. In the terminal:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

4. Open `.env` and replace `SECRET_KEY` with a long random value.
5. Optional: add your Gemini API key to `GEMINI_API_KEY`.
6. Start the app:

```powershell
python app.py
```

7. Open http://127.0.0.1:5000

## Demo flow
1. Register a first account with one email.
2. Register a second account using a different email (use a second browser profile or sign out/in).
3. From the first account, create a handover addressed to the second account.
4. Fill in required sections, add at least one task and optionally add resource links/files.
5. Submit the handover.
6. Sign in as the successor, open Received handovers, review it, then accept or request changes.

## Gemini analysis
Add a valid Gemini API key to `.env`:

```env
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-2.5-flash
```

If no key is configured or the AI service is unavailable, the analysis page displays a basic rule-based completeness review instead.

## Important prototype notes
- This is a hackathon/learning prototype, not a production enterprise deployment.
- Configure HTTPS, secure cookies, rate limiting, backups, database migrations, malware scanning for uploads, organization-level permissions and audit retention before real deployment.
- Never store passwords, API keys or private credentials in handover notes.
- SQLite is used locally. Set `DATABASE_URL` to a managed PostgreSQL connection string for deployment.
- The first user account is not automatically an administrator. This prototype uses role labels for context, not a full admin permission system.
