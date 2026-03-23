# Expense Tracker (Supabase Edition)

A full-stack web application for college club boards to manage events, expenses, approvals, reimbursements, tasks, and leftover inventory. Built with Flask and Supabase (PostgreSQL + Storage).

## Features

1. Event creation and budget allocation.
2. Expense submission with bill upload and approval workflow.
3. Dashboard with budget utilization, pending tasks, and reimbursements.
4. Reimbursement tracking (settled/unsettled).
5. Task assignment and completion tracking.
6. Inventory leftovers with source event linkage.
7. Smart inventory lookup and deduction from the Expenses page.
8. Event report and PDF generation.

## Tech Stack

- Frontend: HTML, CSS, Jinja templates
- Backend: Flask (Python)
- Database: Supabase PostgreSQL
- Storage: Supabase Storage (`bills` bucket)

## Project Files

- `app_supabase.py`: Main application (use this to run).
- `schema_supabase.sql`: PostgreSQL schema for Supabase.
- `.env.example`: Environment variable template.
- `app.py` and `schema.sql`: Legacy MySQL version (reference only).

## Prerequisites

1. Python 3.9+
2. A Supabase project

## Setup

1. Create and activate virtual environment:

   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Create `.env` from `.env.example` and fill credentials:

   - `SUPABASE_URL`
   - `SUPABASE_KEY` (service role key)
   - `SUPABASE_ANON_KEY`
   - `FLASK_SECRET_KEY`

4. In Supabase SQL Editor, run the SQL from `schema_supabase.sql`.

5. In Supabase Storage, create a public bucket named `bills`.

## Run

```bash
python app_supabase.py
```

Open `http://127.0.0.1:5000`.

## Default Login

- Senior: `senior@foss.cit` / `FOSS3rdyear`
- Junior: `junior@foss.cit` / `FOSS2ndyear`

## Notes

- Keep `.env` out of version control.
- If bills are stored as full Supabase URLs, templates now open them directly.
- Inventory "Source Event" is resolved from linked event relation in Supabase.
