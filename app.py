from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file, jsonify
import mysql.connector
import os
from werkzeug.utils import secure_filename
import functools
import io
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet

app = Flask(__name__)
app.secret_key = 'foss_cit_secret_key'

# Configuration for file uploads
UPLOAD_FOLDER = os.path.join('static', 'uploads', 'bills')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Database Connection Helper
def get_db_connection():
    try:
        conn = mysql.connector.connect(
            host='localhost',
            user='root',
            password='devasri123root', # Default XAMPP password, adjust as necessary
            database='foss_events'
        )
        return conn
    except mysql.connector.Error as err:
        print(f"Error: {err}")
        return None

# --- AUTHENTICATION DECORATORS ---
def login_required(f):
    @functools.wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def requires_3rd_year(f):
    @functools.wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get('year') != 3:
            return "Unauthorized Access"
        return f(*args, **kwargs)
    return decorated_function

# --- AUTH ROUTES ---
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        conn = get_db_connection()
        if not conn:
            flash('Database connection failed.', 'danger')
            return render_template('login.html')
            
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM board_members WHERE email = %s", (email,))
        user = cursor.fetchone()
        conn.close()
        
        if user:
            # Check year-based password
            is_valid = False
            if user['year'] == 2 and password == 'FOSS2ndyear':
                is_valid = True
            elif user['year'] >= 3 and password == 'FOSS3rdyear':
                is_valid = True
                
            if is_valid:
                session['user_id'] = user['id']
                session['name'] = user['name']
                session['year'] = user['year']
                flash(f"Welcome back, {user['name']}!", 'success')
                return redirect(url_for('dashboard'))
            else:
                flash('Invalid password for your role.', 'danger')
        else:
            flash('Email not found. Please verify with administrators.', 'danger')
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('login'))


# --- DASHBOARD ---
@app.route('/')
@login_required
def dashboard():
    conn = get_db_connection()
    if not conn:
        return "Database connection failed."
    
    cursor = conn.cursor(dictionary=True)
    
    # Get overall stats (Only APPROVED expenses count towards spent)
    cursor.execute("SELECT SUM(budget) as total_budget FROM events")
    total_budget = cursor.fetchone()['total_budget'] or 0
    
    cursor.execute("SELECT SUM(amount) as total_spent FROM expenses WHERE status = 'approved'")
    total_spent = cursor.fetchone()['total_spent'] or 0
    
    # Get pending tasks
    cursor.execute("""
        SELECT t.*, e.item_name, ev.name as event_name 
        FROM tasks t 
        JOIN expenses e ON t.expense_id = e.expense_id
        JOIN events ev ON e.event_id = ev.event_id
        WHERE t.status = 'pending'
    """)
    pending_tasks = cursor.fetchall()

    # Get unsettled reimbursements
    cursor.execute("""
        SELECT r.*, e.item_name, ev.name as event_name 
        FROM reimbursements r 
        JOIN expenses e ON r.expense_id = e.expense_id
        JOIN events ev ON e.event_id = ev.event_id
        WHERE r.status = 'unsettled'
    """)
    unsettled_reimbursements = cursor.fetchall()
    
    conn.close()
    return render_template('dashboard.html', 
                           total_budget=total_budget, 
                           total_spent=total_spent,
                           remaining_budget=float(total_budget) - float(total_spent),
                           pending_tasks=pending_tasks,
                           reimbursements=unsettled_reimbursements)

# --- BOARD MEMBERS ---
@app.route('/board_members')
@login_required
def board_members():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM board_members ORDER BY year DESC, name ASC")
    members = cursor.fetchall()
    conn.close()
    return render_template('board_members.html', members=members)

@app.route('/board_members/add', methods=['POST'])
@login_required
@requires_3rd_year
def add_board_member():
    name = request.form['name']
    email = request.form['email']
    year = request.form['year']
    role = request.form['role']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO board_members (name, email, year, role) VALUES (%s, %s, %s, %s)",
            (name, email, year, role)
        )
        conn.commit()
        flash('Board member added successfully!', 'success')
    except mysql.connector.Error as err:
        flash(f'Error adding board member: {err}', 'danger')
    finally:
        conn.close()
    return redirect(url_for('board_members'))

@app.route('/board_members/delete/<int:member_id>')
@login_required
@requires_3rd_year
def delete_board_member(member_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM board_members WHERE id = %s", (member_id,))
    conn.commit()
    conn.close()
    flash('Board member removed!', 'success')
    return redirect(url_for('board_members'))

# --- APPROVALS ---
@app.route('/approvals')
@login_required
@requires_3rd_year
def approvals():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT exp.*, ev.name as event_name, r.member_name 
        FROM expenses exp
        LEFT JOIN events ev ON exp.event_id = ev.event_id
        LEFT JOIN reimbursements r ON exp.expense_id = r.expense_id
        WHERE exp.status = 'pending'
        ORDER BY exp.date ASC
    """)
    pending_expenses = cursor.fetchall()
    conn.close()
    return render_template('approvals.html', pending_expenses=pending_expenses)

@app.route('/expenses/approve/<int:expense_id>')
@login_required
@requires_3rd_year
def approve_expense(expense_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE expenses SET status = 'approved' WHERE expense_id = %s", (expense_id,))
    conn.commit()
    conn.close()
    flash('Expense approved! It will now affect the budget.', 'success')
    return redirect(url_for('approvals'))

@app.route('/expenses/reject/<int:expense_id>')
@login_required
@requires_3rd_year
def reject_expense(expense_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE expenses SET status = 'rejected' WHERE expense_id = %s", (expense_id,))
    conn.commit()
    conn.close()
    flash('Expense rejected.', 'info')
    return redirect(url_for('approvals'))


# --- EVENTS ---
@app.route('/events')
@login_required
def events():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM events ORDER BY date DESC")
    all_events = cursor.fetchall()
    
    # Calculate spent vs remaining (Approved ONLY)
    for event in all_events:
        cursor.execute("SELECT SUM(amount) as spent FROM expenses WHERE event_id = %s AND status = 'approved'", (event['event_id'],))
        spent = cursor.fetchone()['spent'] or 0
        event['spent'] = float(spent)
        event['remaining'] = float(event['budget']) - float(spent)
        event['exceeded'] = event['remaining'] < 0

    conn.close()
    return render_template('events.html', events=all_events)

@app.route('/events/add', methods=['POST'])
@login_required
def add_event():
    name = request.form['name']
    date = request.form['date']
    description = request.form['description']
    budget = request.form['budget']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO events (name, date, description, budget) VALUES (%s, %s, %s, %s)",
        (name, date, description, budget)
    )
    conn.commit()
    conn.close()
    flash('Event added successfully!', 'success')
    return redirect(url_for('events'))

@app.route('/events/delete/<int:event_id>')
@login_required
@requires_3rd_year
def delete_event(event_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM events WHERE event_id = %s", (event_id,))
    conn.commit()
    conn.close()
    flash('Event deleted successfully!', 'success')
    return redirect(url_for('events'))


# --- EXPENSES ---
@app.route('/expenses')
@login_required
def expenses():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get all expenses with event names
    query = """
        SELECT exp.*, ev.name as event_name 
        FROM expenses exp
        LEFT JOIN events ev ON exp.event_id = ev.event_id
        ORDER BY exp.date DESC
    """
    cursor.execute(query)
    all_expenses = cursor.fetchall()
    
    # Get events for the dropdown
    cursor.execute("SELECT event_id, name FROM events")
    all_events = cursor.fetchall()
    
    conn.close()
    return render_template('expenses.html', expenses=all_expenses, events=all_events)

@app.route('/expenses/add', methods=['POST'])
@login_required
def add_expense():
    event_id = request.form['event_id']
    item_name = request.form['item_name']
    category = request.form['category']
    amount = request.form['amount']
    date = request.form['date']
    paid_by = request.form.get('paid_by', '').strip()
    qty_purchased = request.form.get('qty_purchased', type=int)
    qty_used = request.form.get('qty_used', type=int)
    
    # File upload handling
    bill_path = None
    if 'bill' in request.files:
        file = request.files['bill']
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(file_path)
            # Store relative path for serving
            bill_path = f"uploads/bills/{filename}"

    conn = get_db_connection()
    cursor = conn.cursor()
    # Status defaults to 'pending' via DB schema, but we ensure it
    cursor.execute(
        "INSERT INTO expenses (event_id, item_name, category, amount, date, bill_path, status) VALUES (%s, %s, %s, %s, %s, %s, 'pending')",
        (event_id, item_name, category, amount, date, bill_path)
    )
    expense_id = cursor.lastrowid
    
    if paid_by:
        cursor.execute(
            "INSERT INTO reimbursements (expense_id, member_name, amount, status) VALUES (%s, %s, %s, 'unsettled')",
            (expense_id, paid_by, amount)
        )
        
    # Smart Inventory Leftover Tracking
    if qty_purchased and qty_used and qty_purchased > qty_used:
        remaining = qty_purchased - qty_used
        cursor.execute(
            "INSERT INTO inventory (item_name, quantity, linked_event) VALUES (%s, %s, %s)",
            (item_name, remaining, event_id)
        )
        
    conn.commit()
    conn.close()
    flash('Expense submitted for approval! Leftover items securely cataloged into inventory.', 'success')
    return redirect(url_for('expenses'))

@app.route('/expenses/delete/<int:expense_id>')
@login_required
def delete_expense(expense_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM expenses WHERE expense_id = %s", (expense_id,))
    conn.commit()
    conn.close()
    flash('Expense deleted!', 'success')
    return redirect(url_for('expenses'))


# --- TASKS ---
@app.route('/tasks/add', methods=['POST'])
@login_required
def add_task():
    expense_id = request.form['expense_id']
    assigned_member = request.form['assigned_member']
    deadline = request.form['deadline']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO tasks (expense_id, assigned_member, deadline, status) VALUES (%s, %s, %s, 'pending')",
        (expense_id, assigned_member, deadline)
    )
    conn.commit()
    conn.close()
    flash('Task assigned successfully!', 'success')
    return redirect(request.referrer or url_for('dashboard'))

@app.route('/tasks/complete/<int:task_id>')
@login_required
def complete_task(task_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE tasks SET status = 'completed' WHERE task_id = %s", (task_id,))
    conn.commit()
    conn.close()
    flash('Task marked as completed!', 'success')
    return redirect(request.referrer or url_for('dashboard'))


# --- REIMBURSEMENTS ---
@app.route('/reimbursements/settle/<int:reimb_id>')
@login_required
def settle_reimbursement(reimb_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE reimbursements SET status = 'settled' WHERE reimb_id = %s", (reimb_id,))
    conn.commit()
    conn.close()
    flash('Reimbursement settled!', 'success')
    return redirect(request.referrer or url_for('dashboard'))

# --- INVENTORY ---
@app.route('/inventory')
@login_required
def inventory():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT i.*, e.name as event_name 
        FROM inventory i
        LEFT JOIN events e ON i.linked_event = e.event_id
    """)
    all_inventory = cursor.fetchall()
    cursor.execute("SELECT event_id, name FROM events")
    all_events = cursor.fetchall()
    conn.close()
    return render_template('inventory.html', inventory=all_inventory, events=all_events)

@app.route('/inventory/add', methods=['POST'])
@login_required
def add_inventory():
    item_name = request.form['item_name']
    quantity = request.form['quantity']
    linked_event = request.form['linked_event']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO inventory (item_name, quantity, linked_event) VALUES (%s, %s, %s)",
        (item_name, quantity, linked_event)
    )
    conn.commit()
    conn.close()
    flash('Inventory added!', 'success')
    return redirect(url_for('inventory'))

@app.route('/inventory/delete/<int:inventory_id>')
@login_required
def delete_inventory(inventory_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM inventory WHERE inventory_id = %s", (inventory_id,))
    conn.commit()
    conn.close()
    flash('Inventory item removed!', 'success')
    return redirect(url_for('inventory'))


# --- REPORT ---
@app.route('/report/<int:event_id>')
@login_required
def generate_report(event_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT * FROM events WHERE event_id = %s", (event_id,))
    event = cursor.fetchone()
    if not event:
        return "Event not found", 404
        
    cursor.execute("SELECT * FROM expenses WHERE event_id = %s AND status = 'approved'", (event_id,))
    expenses = cursor.fetchall()
    
    total_spent = sum(float(exp['amount']) for exp in expenses)
    remaining = float(event['budget']) - total_spent
    
    cursor.execute("""
        SELECT r.* FROM reimbursements r
        JOIN expenses e ON r.expense_id = e.expense_id
        WHERE e.event_id = %s AND e.status = 'approved'
    """, (event_id,))
    reimbursements = cursor.fetchall()
    
    cursor.execute("SELECT * FROM inventory WHERE linked_event = %s", (event_id,))
    inventory = cursor.fetchall()
    
    conn.close()
    return render_template('report.html', 
                           event=event, 
                           expenses=expenses, 
                           reimbursements=reimbursements,
                           inventory=inventory,
                           total_spent=total_spent,
                           remaining=remaining)

# --- PDF GENERATOR ---
@app.route('/generate_pdf/<int:event_id>')
@login_required
@requires_3rd_year
def generate_pdf(event_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT * FROM events WHERE event_id = %s", (event_id,))
    event = cursor.fetchone()
    
    if not event:
        return "Event not found", 404
        
    cursor.execute("SELECT * FROM expenses WHERE event_id = %s AND status = 'approved'", (event_id,))
    expenses = cursor.fetchall()
    
    total_spent = sum(float(exp['amount']) for exp in expenses)
    remaining = float(event['budget']) - total_spent
    
    cursor.execute("""
        SELECT r.*, e.item_name FROM reimbursements r
        JOIN expenses e ON r.expense_id = e.expense_id
        WHERE e.event_id = %s AND e.status = 'approved'
    """, (event_id,))
    reimbursements = cursor.fetchall()
    
    cursor.execute("SELECT * FROM inventory WHERE linked_event = %s", (event_id,))
    inventory = cursor.fetchall()
    
    cursor.execute("""
        SELECT t.*, e.item_name FROM tasks t
        JOIN expenses e ON t.expense_id = e.expense_id
        WHERE e.event_id = %s
    """, (event_id,))
    tasks = cursor.fetchall()
    
    conn.close()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    elements = []
    styles = getSampleStyleSheet()
    
    title_style = styles['Heading1']
    heading_style = styles['Heading2']
    normal_style = styles['Normal']

    # Title
    elements.append(Paragraph(f"Financial Report: {event['name']}", title_style))
    elements.append(Paragraph(f"Date: {event['date']} | Description: {event['description']}", normal_style))
    elements.append(Spacer(1, 12))

    # Budget
    elements.append(Paragraph("1. Budget Summary", heading_style))
    data = [
        ["Total Budget Allocation", f"INR {event['budget']}"],
        ["Total Spent (Approved)", f"INR {total_spent}"],
        ["Remaining Balance", f"INR {remaining}"]
    ]
    t = Table(data, colWidths=[200, 150])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.whitesmoke),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
        ('FONTNAME', (0,0), (-1,-1), 'Helvetica-Bold'),
    ]))
    elements.append(t)
    elements.append(Spacer(1, 20))

    # Expenses
    elements.append(Paragraph("2. Expense Table (Approved)", heading_style))
    data = [["Item", "Category", "Amount", "Status"]]
    for ex in expenses:
        data.append([ex['item_name'], ex['category'], f"INR {ex['amount']}", ex['status'].capitalize()])
    if len(data) == 1:
        data.append(["No expenses found", "", "", ""])
    
    t2 = Table(data, colWidths=[150, 100, 100, 100])
    t2.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#4F46E5')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    elements.append(t2)
    elements.append(Spacer(1, 20))

    # Reimbursements
    elements.append(Paragraph("3. Reimbursements", heading_style))
    data = [["Member", "Item Paid For", "Amount", "Status"]]
    for r in reimbursements:
        data.append([r['member_name'], r['item_name'], f"INR {r['amount']}", r['status'].capitalize()])
    if len(data) == 1:
        data.append(["No reimbursements", "", "", ""])
        
    t3 = Table(data, colWidths=[120, 150, 100, 80])
    t3.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#4F46E5')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    elements.append(t3)
    elements.append(Spacer(1, 20))

    # Inventory
    elements.append(Paragraph("4. Inventory Leftovers", heading_style))
    data = [["Item Name", "Quantity Left"]]
    for inv in inventory:
        data.append([inv['item_name'], inv['quantity']])
    if len(data) == 1:
        data.append(["No inventory", ""])
        
    t4 = Table(data, colWidths=[200, 100])
    t4.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#4F46E5')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    elements.append(t4)
    elements.append(Spacer(1, 20))
    
    # Tasks summary
    elements.append(Paragraph("5. Task Summary", heading_style))
    pending = sum(1 for t in tasks if t['status'] == 'pending')
    completed = sum(1 for t in tasks if t['status'] == 'completed')
    elements.append(Paragraph(f"Pending tasks: {pending}", normal_style))
    elements.append(Paragraph(f"Completed tasks: {completed}", normal_style))
    elements.append(Spacer(1, 20))

    # Bill Ref
    elements.append(Paragraph("6. Bill References", heading_style))
    ref_list = []
    for ex in expenses:
        if ex.get('bill_path'):
            fname = ex['bill_path'].split('/')[-1]
            ref_list.append(fname)
            
    if ref_list:
        for ref in ref_list:
            elements.append(Paragraph(f"- {ref} (Attached as proof)", normal_style))
    else:
        elements.append(Paragraph("No bills attached yet.", normal_style))
    
    doc.build(elements)
    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name=f"Report_{event['event_id']}_Budget.pdf", mimetype='application/pdf')

# --- SMART INVENTORY SYSTEM ---
@app.route('/api/check_inventory')
@login_required
def check_inventory():
    item_name = request.args.get('item_name', '')
    if len(item_name) < 2:
        return jsonify({"found": False})
        
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM inventory WHERE LOWER(item_name) LIKE LOWER(%s) AND quantity > 0", (f"%{item_name}%",))
    matches = cursor.fetchall()
    conn.close()
    
    if matches:
        return jsonify({"found": True, "items": matches})
    return jsonify({"found": False})

@app.route('/expenses/deduct_inventory', methods=['POST'])
@login_required
def deduct_inventory():
    inventory_id = request.form['inventory_id']
    use_quantity = int(request.form['use_quantity'])
    event_id = request.form['event_id']
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM inventory WHERE inventory_id = %s", (inventory_id,))
    item = cursor.fetchone()
    
    if not item or use_quantity > int(item['quantity']):
        flash("Not enough inventory or item not found.", "danger")
    else:
        new_qty = int(item['quantity']) - use_quantity
        if new_qty > 0:
            cursor.execute("UPDATE inventory SET quantity = %s WHERE inventory_id = %s", (new_qty, inventory_id))
        else:
            cursor.execute("DELETE FROM inventory WHERE inventory_id = %s", (inventory_id,))
            
        conn.commit()
        flash(f"Successfully drew {use_quantity} '{item['item_name']}' from inventory! No expense was generated.", "success")
    
    conn.close()
    return redirect(url_for('expenses'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)

