# Expense Tracker

A beginner-friendly full-stack web application designed for college club boards to efficiently manage events, track expenses, handle reimbursements, assign tasks, and keep an inventory of leftover items. Built with Python (Flask) and MySQL.

## Features

1. **Event Management:** Create, track, and manage all your club expenses, including their total allocated budget.
2. **Expense Management & Bill Uploads:** Keep a record of all expenses, mapped directly to an event and assigned a category. You can upload digital copies of bills (PDF, PNG, JPG) as proof of purchase.
3. **Budget Tracking:** Dashboard calculates total allocated budget vs. total spent. Remaining budgets are shown with color-coded warnings.
4. **Expense Split & Reimbursement Tracker:** Members who paid out of pocket are automatically tracked. The club owes this back to them. Easily mark them as "Settled" when reimbursed.
5. **Tasks & Reminder System:** Assign tasks directly linked to an expense (e.g., "Verify bill for Pizza"). Missed deadlines and task assignments are logged.
6. **Inventory Leftovers:** Store surplus items from events automatically into club inventory for future reuse.
7. **Automated Event Reports:** Generate standardized financial reports (with references to uploaded bills) suitable for submission to university administration.

## Tech Stack
- **Frontend:** HTML5, CSS3 
- **Backend:** Python (Flask)
- **Database:** MySQL

## Step-by-Step Setup Instructions

### Prerequisites
1. Ensure you have **Python 3.x** installed.
2. Ensure you have a local **MySQL Server** running (e.g., via XAMPP, WAMP, or standalone).

### 1. Database Configuration
1. Open your MySQL interface (e.g., phpMyAdmin or MySQL CLI).
2. Execute the commands found inside `schema.sql` to create the `foss_events` database and its tables.

### 2. Application Setup
1. Open a terminal and navigate to the project folder.
2. Create and activate a Virtual Environment (Recommended):
   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # macOS/Linux
   source venv/bin/activate
   ```
3. Install the required Python dependencies:
   ```bash
   pip install flask mysql-connector-python werkzeug
   ```
4. If your MySQL runs on a password other than blank `''` (e.g., default XAMPP is blank, but standalone installations may not be), open `app.py`, locate `def get_db_connection():`, and update the `password=''` field with your actual root password.

### 3. Run the App
```bash
python app.py
```
After the server starts, navigate to `http://127.0.0.1:5000` in your web browser. Uploaded bills will be stored locally inside `static/uploads/bills/`.
