from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file, jsonify
from flask_cors import CORS
from supabase import create_client
import os
import uuid
from werkzeug.utils import secure_filename
import functools
import io
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('FLASK_SECRET_KEY', 'foss_cit_secret_key')

# Enable CORS
CORS(app)

# Configuration for file uploads
UPLOAD_FOLDER = os.path.join('static', 'uploads', 'bills')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ========== SUPABASE CONNECTION ==========
def get_supabase_client():
    """Initialize Supabase client"""
    try:
        url = os.getenv("SUPABASE_URL")
        key = (
            os.getenv("SUPABASE_SERVICE_ROLE_KEY")
            or os.getenv("SUPABASE_KEY")
            or os.getenv("SUPABASE_ANON_KEY")
        )
        
        if not url or not key:
            raise ValueError("SUPABASE_URL and a valid Supabase key are required")
        
        return create_client(url, key)
    except Exception as err:
        print(f"Supabase connection error: {err}")
        return None

# ========== FILE UPLOAD TO SUPABASE STORAGE ==========
def upload_bill_to_supabase(file, filename, supabase):
    """Upload bill to Supabase Storage bucket"""
    try:
        if not file or not filename:
            return None

        file_content = file.read()
        if not file_content:
            return None

        unique_filename = f"{uuid.uuid4().hex}_{filename}"
        storage_path = f"bills/{unique_filename}"
        
        supabase.storage.from_('bills').upload(
            storage_path,
            file_content,
            {
                "content-type": file.content_type or "application/octet-stream",
                "upsert": "true"
            }
        )

        file_url = supabase.storage.from_('bills').get_public_url(storage_path)
        if isinstance(file_url, dict):
            file_url = file_url.get('publicURL') or file_url.get('publicUrl')

        return file_url
    except Exception as err:
        print(f"File upload error: {err}")
        return None

def get_related_name(row, relation_key='events', name_key='name'):
    relation_data = row.get(relation_key)
    if isinstance(relation_data, dict):
        return relation_data.get(name_key)
    if isinstance(relation_data, list) and relation_data:
        first_item = relation_data[0]
        if isinstance(first_item, dict):
            return first_item.get(name_key)
    return None

# ========== AUTHENTICATION DECORATORS ==========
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

# ========== AUTH ROUTES ==========
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        supabase = get_supabase_client()
        if not supabase:
            flash('Database connection failed.', 'danger')
            return render_template('login.html')
        
        try:
            # Query board_members table
            response = supabase.table('board_members').select('*').eq('email', email).execute()
            
            if response.data and len(response.data) > 0:
                user = response.data[0]
                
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
        except Exception as err:
            flash(f'Login error: {err}', 'danger')
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('login'))

# ========== DASHBOARD ==========
@app.route('/')
@login_required
def dashboard():
    supabase = get_supabase_client()
    if not supabase:
        return "Database connection failed."
    
    try:
        # Get overall stats (Only APPROVED expenses count towards spent)
        total_budget_response = supabase.table('events').select('budget').execute()
        total_budget = sum(event['budget'] for event in total_budget_response.data) if total_budget_response.data else 0
        
        total_spent_response = supabase.table('expenses').select('amount').eq('status', 'approved').execute()
        total_spent = sum(expense['amount'] for expense in total_spent_response.data) if total_spent_response.data else 0
        
        # Get pending tasks with joins
        pending_tasks_response = supabase.rpc('get_pending_tasks').execute()
        pending_tasks = pending_tasks_response.data if pending_tasks_response.data else []
        
        # Get unsettled reimbursements with joins
        unsettled_reimbursements_response = supabase.rpc('get_unsettled_reimbursements').execute()
        unsettled_reimbursements = unsettled_reimbursements_response.data if unsettled_reimbursements_response.data else []
        
        return render_template('dashboard.html', 
                               total_budget=total_budget, 
                               total_spent=total_spent,
                               remaining_budget=float(total_budget) - float(total_spent),
                               pending_tasks=pending_tasks,
                               reimbursements=unsettled_reimbursements)
    except Exception as err:
        flash(f'Dashboard error: {err}', 'danger')
        return render_template('dashboard.html', total_budget=0, total_spent=0, 
                               remaining_budget=0, pending_tasks=[], reimbursements=[])

# ========== BOARD MEMBERS ==========
@app.route('/board_members')
@login_required
def board_members():
    supabase = get_supabase_client()
    
    try:
        response = supabase.table('board_members').select('*').order('year', desc=True).order('name').execute()
        members = response.data if response.data else []
        return render_template('board_members.html', members=members)
    except Exception as err:
        flash(f'Error fetching board members: {err}', 'danger')
        return render_template('board_members.html', members=[])

@app.route('/board_members/add', methods=['POST'])
@login_required
@requires_3rd_year
def add_board_member():
    name = request.form['name']
    email = request.form['email']
    year = request.form['year']
    role = request.form['role']
    
    supabase = get_supabase_client()
    try:
        supabase.table('board_members').insert({
            'name': name,
            'email': email,
            'year': int(year),
            'role': role
        }).execute()
        flash('Board member added successfully!', 'success')
    except Exception as err:
        flash(f'Error adding board member: {err}', 'danger')
    
    return redirect(url_for('board_members'))

@app.route('/board_members/delete/<int:member_id>')
@login_required
@requires_3rd_year
def delete_board_member(member_id):
    supabase = get_supabase_client()
    
    try:
        supabase.table('board_members').delete().eq('id', member_id).execute()
        flash('Board member removed!', 'success')
    except Exception as err:
        flash(f'Error deleting board member: {err}', 'danger')
    
    return redirect(url_for('board_members'))

# ========== APPROVALS ==========
@app.route('/approvals')
@login_required
@requires_3rd_year
def approvals():
    supabase = get_supabase_client()
    
    try:
        # Query pending expenses with event name
        response = supabase.table('expenses').select(
            '*, events(name)'
        ).eq('status', 'pending').order('date').execute()
        
        pending_expenses = response.data if response.data else []

        # Fetch payer info from reimbursements for pending expenses
        expense_ids = [expense.get('expense_id') for expense in pending_expenses if expense.get('expense_id') is not None]
        reimbursement_by_expense_id = {}
        if expense_ids:
            reimbursement_response = (
                supabase
                .table('reimbursements')
                .select('expense_id, member_name')
                .in_('expense_id', expense_ids)
                .execute()
            )
            reimbursements = reimbursement_response.data if reimbursement_response.data else []
            for reimbursement in reimbursements:
                expense_id = reimbursement.get('expense_id')
                member_name = reimbursement.get('member_name')
                if expense_id is not None and member_name:
                    reimbursement_by_expense_id[expense_id] = member_name

        for expense in pending_expenses:
            expense['event_name'] = get_related_name(expense) or 'Unknown Event'
            expense['member_name'] = reimbursement_by_expense_id.get(expense.get('expense_id'))

        return render_template('approvals.html', pending_expenses=pending_expenses)
    except Exception as err:
        flash(f'Error fetching approvals: {err}', 'danger')
        return render_template('approvals.html', pending_expenses=[])

@app.route('/expenses/approve/<int:expense_id>')
@login_required
@requires_3rd_year
def approve_expense(expense_id):
    supabase = get_supabase_client()
    
    try:
        supabase.table('expenses').update({'status': 'approved'}).eq('expense_id', expense_id).execute()
        flash('Expense approved! It will now affect the budget.', 'success')
    except Exception as err:
        flash(f'Error approving expense: {err}', 'danger')
    
    return redirect(url_for('approvals'))

@app.route('/expenses/reject/<int:expense_id>')
@login_required
@requires_3rd_year
def reject_expense(expense_id):
    supabase = get_supabase_client()
    
    try:
        supabase.table('expenses').update({'status': 'rejected'}).eq('expense_id', expense_id).execute()
        flash('Expense rejected.', 'info')
    except Exception as err:
        flash(f'Error rejecting expense: {err}', 'danger')
    
    return redirect(url_for('approvals'))

# ========== EVENTS ==========
@app.route('/events')
@login_required
def events():
    supabase = get_supabase_client()
    
    try:
        # Get all events
        response = supabase.table('events').select('*').order('date', desc=True).execute()
        all_events = response.data if response.data else []
        
        # Calculate spent vs remaining for each event
        for event in all_events:
            spent_response = supabase.table('expenses').select('amount').eq('event_id', event['event_id']).eq('status', 'approved').execute()
            spent = sum(exp['amount'] for exp in spent_response.data) if spent_response.data else 0
            event['spent'] = float(spent)
            event['remaining'] = float(event['budget']) - float(spent)
            event['exceeded'] = event['remaining'] < 0
        
        return render_template('events.html', events=all_events)
    except Exception as err:
        flash(f'Error fetching events: {err}', 'danger')
        return render_template('events.html', events=[])

@app.route('/events/add', methods=['POST'])
@login_required
def add_event():
    name = request.form['name']
    date = request.form['date']
    description = request.form['description']
    budget = request.form['budget']
    
    supabase = get_supabase_client()
    try:
        supabase.table('events').insert({
            'name': name,
            'date': date,
            'description': description,
            'budget': float(budget)
        }).execute()
        flash('Event added successfully!', 'success')
    except Exception as err:
        flash(f'Error adding event: {err}', 'danger')
    
    return redirect(url_for('events'))

@app.route('/events/delete/<int:event_id>')
@login_required
@requires_3rd_year
def delete_event(event_id):
    supabase = get_supabase_client()
    
    try:
        supabase.table('events').delete().eq('event_id', event_id).execute()
        flash('Event deleted successfully!', 'success')
    except Exception as err:
        flash(f'Error deleting event: {err}', 'danger')
    
    return redirect(url_for('events'))

# ========== EXPENSES ==========
@app.route('/expenses')
@login_required
def expenses():
    supabase = get_supabase_client()
    
    try:
        # Get all expenses with event names
        response = supabase.table('expenses').select('*, events(name)').order('date', desc=True).execute()
        all_expenses = response.data if response.data else []
        for expense in all_expenses:
            expense['event_name'] = get_related_name(expense) or 'Unknown Event'
        
        # Get events for dropdown
        events_response = supabase.table('events').select('event_id, name').execute()
        all_events = events_response.data if events_response.data else []
        
        return render_template('expenses.html', expenses=all_expenses, events=all_events)
    except Exception as err:
        flash(f'Error fetching expenses: {err}', 'danger')
        return render_template('expenses.html', expenses=[], events=[])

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
    
    supabase = get_supabase_client()
    
    # File upload handling
    bill_path = None
    if 'bill' in request.files:
        file = request.files['bill']
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            # Upload to Supabase Storage
            bill_path = upload_bill_to_supabase(file, filename, supabase)
            if not bill_path:
                flash('Bill upload failed. Expense will be saved without bill.', 'warning')
    
    try:
        # Insert expense
        expense_response = supabase.table('expenses').insert({
            'event_id': int(event_id),
            'item_name': item_name,
            'category': category,
            'amount': float(amount),
            'date': date,
            'bill_path': bill_path,
            'status': 'pending'
        }).execute()
        
        expense_id = expense_response.data[0]['expense_id']
        
        # Add reimbursement if paid_by is specified
        if paid_by:
            supabase.table('reimbursements').insert({
                'expense_id': expense_id,
                'member_name': paid_by,
                'amount': float(amount),
                'status': 'unsettled'
            }).execute()
        
        # Track leftover inventory
        if qty_purchased and qty_used and qty_purchased > qty_used:
            remaining = qty_purchased - qty_used
            supabase.table('inventory').insert({
                'item_name': item_name,
                'quantity': remaining,
                'linked_event': int(event_id)
            }).execute()
        
        flash('Expense submitted for approval! Leftover items securely cataloged into inventory.', 'success')
    except Exception as err:
        flash(f'Error adding expense: {err}', 'danger')
    
    return redirect(url_for('expenses'))

@app.route('/expenses/delete/<int:expense_id>')
@login_required
def delete_expense(expense_id):
    supabase = get_supabase_client()
    
    try:
        supabase.table('expenses').delete().eq('expense_id', expense_id).execute()
        flash('Expense deleted!', 'success')
    except Exception as err:
        flash(f'Error deleting expense: {err}', 'danger')
    
    return redirect(url_for('expenses'))

# ========== TASKS ==========
@app.route('/tasks/add', methods=['POST'])
@login_required
def add_task():
    expense_id = request.form['expense_id']
    assigned_member = request.form['assigned_member']
    deadline = request.form['deadline']
    
    supabase = get_supabase_client()
    
    try:
        supabase.table('tasks').insert({
            'expense_id': int(expense_id),
            'assigned_member': assigned_member,
            'deadline': deadline,
            'status': 'pending'
        }).execute()
        flash('Task assigned successfully!', 'success')
    except Exception as err:
        flash(f'Error adding task: {err}', 'danger')
    
    return redirect(request.referrer or url_for('dashboard'))

@app.route('/tasks/complete/<int:task_id>')
@login_required
def complete_task(task_id):
    supabase = get_supabase_client()
    
    try:
        supabase.table('tasks').update({'status': 'completed'}).eq('task_id', task_id).execute()
        flash('Task marked as completed!', 'success')
    except Exception as err:
        flash(f'Error completing task: {err}', 'danger')
    
    return redirect(request.referrer or url_for('dashboard'))

# ========== REIMBURSEMENTS ==========
@app.route('/reimbursements/settle/<int:reimb_id>')
@login_required
def settle_reimbursement(reimb_id):
    supabase = get_supabase_client()
    
    try:
        supabase.table('reimbursements').update({'status': 'settled'}).eq('reimb_id', reimb_id).execute()
        flash('Reimbursement settled!', 'success')
    except Exception as err:
        flash(f'Error settling reimbursement: {err}', 'danger')
    
    return redirect(request.referrer or url_for('dashboard'))

# ========== INVENTORY ==========
@app.route('/inventory')
@login_required
def inventory():
    supabase = get_supabase_client()
    
    try:
        # Get all inventory with event names
        response = supabase.table('inventory').select('*, events(name)').execute()
        all_inventory = response.data if response.data else []
        for item in all_inventory:
            item['event_name'] = get_related_name(item) or 'No linked event'
        
        # Get events for dropdown
        events_response = supabase.table('events').select('event_id, name').execute()
        all_events = events_response.data if events_response.data else []
        
        return render_template('inventory.html', inventory=all_inventory, events=all_events)
    except Exception as err:
        flash(f'Error fetching inventory: {err}', 'danger')
        return render_template('inventory.html', inventory=[], events=[])

@app.route('/inventory/add', methods=['POST'])
@login_required
def add_inventory():
    item_name = request.form['item_name']
    quantity = request.form['quantity']
    linked_event = request.form['linked_event']
    
    supabase = get_supabase_client()
    
    try:
        supabase.table('inventory').insert({
            'item_name': item_name,
            'quantity': int(quantity),
            'linked_event': int(linked_event) if linked_event else None
        }).execute()
        flash('Inventory added!', 'success')
    except Exception as err:
        flash(f'Error adding inventory: {err}', 'danger')
    
    return redirect(url_for('inventory'))

@app.route('/inventory/delete/<int:inventory_id>')
@login_required
def delete_inventory(inventory_id):
    supabase = get_supabase_client()
    
    try:
        supabase.table('inventory').delete().eq('inventory_id', inventory_id).execute()
        flash('Inventory item removed!', 'success')
    except Exception as err:
        flash(f'Error deleting inventory: {err}', 'danger')
    
    return redirect(url_for('inventory'))

# ========== SMART INVENTORY SYSTEM ==========
@app.route('/api/check_inventory')
@login_required
def check_inventory():
    item_name = request.args.get('item_name', '').strip()
    if len(item_name) < 2:
        return jsonify({"found": False, "items": []})

    supabase = get_supabase_client()
    if not supabase:
        return jsonify({"found": False, "items": []})

    try:
        response = (
            supabase
            .table('inventory')
            .select('*')
            .ilike('item_name', f"%{item_name}%")
            .gt('quantity', 0)
            .order('quantity', desc=True)
            .execute()
        )
        items = response.data if response.data else []
        return jsonify({"found": len(items) > 0, "items": items})
    except Exception:
        return jsonify({"found": False, "items": []})

@app.route('/expenses/deduct_inventory', methods=['POST'])
@login_required
def deduct_inventory():
    inventory_id = request.form['inventory_id']
    use_quantity = int(request.form['use_quantity'])

    supabase = get_supabase_client()
    if not supabase:
        flash('Database connection failed.', 'danger')
        return redirect(url_for('expenses'))

    try:
        item_response = supabase.table('inventory').select('*').eq('inventory_id', int(inventory_id)).execute()
        if not item_response.data:
            flash('Inventory item not found.', 'danger')
            return redirect(url_for('expenses'))

        item = item_response.data[0]
        current_qty = int(item.get('quantity', 0))

        if use_quantity <= 0 or use_quantity > current_qty:
            flash('Not enough inventory or invalid quantity.', 'danger')
            return redirect(url_for('expenses'))

        new_qty = current_qty - use_quantity
        if new_qty > 0:
            supabase.table('inventory').update({'quantity': new_qty}).eq('inventory_id', int(inventory_id)).execute()
        else:
            supabase.table('inventory').delete().eq('inventory_id', int(inventory_id)).execute()

        flash(f"Successfully drew {use_quantity} '{item.get('item_name', 'item')}' from inventory! No expense was generated.", 'success')
    except Exception as err:
        flash(f'Error deducting inventory: {err}', 'danger')

    return redirect(url_for('expenses'))

# ========== REPORT ==========
@app.route('/report/<int:event_id>')
@login_required
def generate_report(event_id):
    supabase = get_supabase_client()
    
    try:
        # Get event
        event_response = supabase.table('events').select('*').eq('event_id', event_id).execute()
        if not event_response.data:
            return "Event not found", 404
        event = event_response.data[0]
        
        # Get approved expenses
        expenses_response = supabase.table('expenses').select('*').eq('event_id', event_id).eq('status', 'approved').execute()
        expenses = expenses_response.data if expenses_response.data else []
        
        total_spent = sum(float(exp['amount']) for exp in expenses)
        remaining = float(event['budget']) - total_spent
        
        # Get reimbursements
        reimbursements_response = supabase.table('reimbursements').select('*').eq('expense_id', event_id).execute()
        reimbursements = reimbursements_response.data if reimbursements_response.data else []
        
        # Get inventory
        inventory_response = supabase.table('inventory').select('*').eq('linked_event', event_id).execute()
        inventory = inventory_response.data if inventory_response.data else []
        
        return render_template('report.html', 
                               event=event, 
                               expenses=expenses, 
                               reimbursements=reimbursements,
                               inventory=inventory,
                               total_spent=total_spent,
                               remaining=remaining)
    except Exception as err:
        flash(f'Error generating report: {err}', 'danger')
        return redirect(url_for('events'))

# ========== PDF GENERATOR ==========
@app.route('/generate_pdf/<int:event_id>')
@login_required
@requires_3rd_year
def generate_pdf(event_id):
    supabase = get_supabase_client()
    
    try:
        # Get event
        event_response = supabase.table('events').select('*').eq('event_id', event_id).execute()
        if not event_response.data:
            return "Event not found", 404
        event = event_response.data[0]
        
        # Get approved expenses
        expenses_response = supabase.table('expenses').select('*').eq('event_id', event_id).eq('status', 'approved').execute()
        expenses = expenses_response.data if expenses_response.data else []
        
        total_spent = sum(float(exp['amount']) for exp in expenses)
        remaining = float(event['budget']) - total_spent
        
        # Get reimbursements
        reimbursements_response = supabase.table('reimbursements').select('*').execute()
        reimbursements = reimbursements_response.data if reimbursements_response.data else []
        
        # Get inventory
        inventory_response = supabase.table('inventory').select('*').eq('linked_event', event_id).execute()
        inventory = inventory_response.data if inventory_response.data else []
        
        # Get tasks
        tasks_response = supabase.table('tasks').select('*').execute()
        tasks = tasks_response.data if tasks_response.data else []

        # Generate PDF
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

        # Budget Summary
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
        data = [["Member", "Amount", "Status"]]
        for r in reimbursements:
            data.append([r['member_name'], f"INR {r['amount']}", r['status'].capitalize()])
        if len(data) == 1:
            data.append(["No reimbursements", "", ""])
            
        t3 = Table(data, colWidths=[120, 150, 100])
        t3.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#4F46E5')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
            ('GRID', (0,0), (-1,-1), 1, colors.black),
        ]))
        elements.append(t3)
        elements.append(Spacer(1, 20))

        # Inventory Leftover
        elements.append(Paragraph("4. Inventory Leftover", heading_style))
        data = [["Item", "Quantity"]]
        for inv in inventory:
            data.append([inv['item_name'], str(inv['quantity'])])
        if len(data) == 1:
            data.append(["No inventory", ""])

        t4 = Table(data, colWidths=[200, 100])
        t4.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#4F46E5')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
            ('GRID', (0,0), (-1,-1), 1, colors.black),
        ]))
        elements.append(t4)

        # Build PDF
        doc.build(elements)
        buffer.seek(0)
        
        return send_file(
            buffer,
            mimetype='application/pdf',
            as_attachment=True,
            download_name=f"report_{event['name']}_{event_id}.pdf"
        )
    except Exception as err:
        flash(f'Error generating PDF: {err}', 'danger')
        return redirect(url_for('events'))

if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    debug = os.getenv('FLASK_ENV') == 'development'
    app.run(host='0.0.0.0', port=port, debug=debug)
