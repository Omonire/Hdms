import sqlite3
import os
from flask import Flask, request, session, redirect, url_for, g
from functools import wraps
from datetime import datetime

# --- CONFIGURATION & SETUP ---
app = Flask(__name__)
# A strong, non-guessable secret key is vital for session security
app.secret_key = 'dfgvbhnjkmlm.k[ohgvjhnomll,;pmjhgvgcfdgfgdxcvhfgjnmh,jmom,ilk,muyftdhngjmuhn'
DATABASE = 'hospital.db'

# Hardcoded credentials (Used for initial DB population only)
LOGIN_CREDENTIALS = {
    'OMONIRE': {'password': 'password', 'role': 'admin', 'name': 'System Admin'},
    'doctor_a': {'password': 'doc', 'role': 'doctor', 'name': 'Dr. Smith'},
    'nurse_a': {'password': 'nurse', 'role': 'nurse', 'name': 'Nurse Jane'},
    'pharm_a': {'password': 'pharm', 'role': 'pharmacy', 'name': 'Pharmacist Kim'},
    'acct_a': {'password': 'acct', 'role': 'accounts', 'name': 'Accountant Ben'},
}

# --- DATABASE HELPERS ---

def get_db():
    """Connects to the specific database."""
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row  # This allows accessing columns by name
    return db

@app.teardown_appcontext
def close_connection(exception):
    """Closes the database connection at the end of the request."""
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def execute_db(query, args=()):
    """Execute an SQL query and commit the changes."""
    db = get_db()
    db.execute(query, args)
    db.commit()

def query_db(query, args=(), one=False):
    """Query the database and get results."""
    cur = get_db().execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv

def init_db():
    """Initializes the database schema."""
    with app.app_context():
        db = get_db()
        # Create Tables
        db.executescript("""
            DROP TABLE IF EXISTS users;
            DROP TABLE IF EXISTS patients;
            DROP TABLE IF EXISTS appointments;
            DROP TABLE IF EXISTS drugs;
            DROP TABLE IF EXISTS transactions;

            CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT, role TEXT, name TEXT);
            CREATE TABLE patients (id INTEGER PRIMARY KEY, name TEXT, dob TEXT, gender TEXT, contact TEXT, history TEXT);
            CREATE TABLE appointments (id INTEGER PRIMARY KEY, patient_id INTEGER, reason TEXT, date TEXT, time TEXT, status TEXT, vitals TEXT, doctor TEXT, prescription TEXT);
            CREATE TABLE drugs (id INTEGER PRIMARY KEY, name TEXT UNIQUE, quantity INTEGER, price REAL, expiry_date TEXT);
            CREATE TABLE transactions (id INTEGER PRIMARY KEY, patient_id INTEGER, amount REAL, date TEXT, status TEXT, handled_by TEXT, details TEXT);
        """)
        # Insert Initial Data
        setup_initial_data(db)
        db.commit()

def setup_initial_data(db):
    """Inserts initial data into the tables."""
    # Insert Login Users (Using the LOGIN_CREDENTIALS map)
    user_data = [(u, d['password'], d['role'], d['name']) for u, d in LOGIN_CREDENTIALS.items()]
    db.executemany("INSERT INTO users (username, password, role, name) VALUES (?, ?, ?, ?)", user_data)

    # Insert Patients
    db.executescript("""
        INSERT INTO patients (name, dob, gender, contact, history) VALUES
        ('Alice Johnson', '1990-05-15', 'Female', '555-0101', 'Seasonal allergies'),
        ('Bob Williams', '1985-11-20', 'Male', '555-0102', 'Annual checkup required'),
        ('Charlie Davis', '2001-08-01', 'Male', '555-0103', 'Migraine history');
    """)

    # Insert Appointments
    db.executescript(f"""
        INSERT INTO appointments (patient_id, reason, date, time, status, vitals, doctor, prescription) VALUES
        (1, 'Fever and cough', '{datetime.now().strftime('%Y-%m-%d')}', '10:00', 'Scheduled', 'N/A', 'Dr. Smith', NULL),
        (2, 'Routine physical', '{datetime.now().strftime('%Y-%m-%d')}', '10:30', 'Scheduled', 'N/A', 'Dr. Smith', NULL),
        (3, 'Headache evaluation', '{datetime.now().strftime('%Y-%m-%d')}', '11:00', 'Scheduled', 'N/A', 'Dr. Smith', NULL);
    """)

    # Insert Drugs
    db.executescript("""
        INSERT INTO drugs (name, quantity, price, expiry_date) VALUES
        ('Paracetamol 500mg', 150, 2.50, '2026-10-01'),
        ('Amoxicillin 250mg', 5, 12.00, '2025-12-01'),
        ('Cough Syrup 100ml', 45, 8.50, '2027-01-01'),
        ('Ibuprofen 200mg', 200, 1.50, '2026-05-01');
    """)

    # Insert Transactions
    db.executescript("""
        INSERT INTO transactions (patient_id, amount, date, status, handled_by, details) VALUES
        (1, 50.00, '2025-01-10', 'Paid', 'Admin', 'Consultation Fee'),
        (2, 25.00, '2025-01-15', 'Pending', 'Admin', 'X-Ray Cost');
    """)

# Ensure DB is initialized when the app starts
with app.app_context():
    init_db()

# --- AUTHENTICATION AND DECORATORS ---

def role_required(role):
    """Decorator to restrict access to certain roles."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'role' not in session or session['role'] != role:
                return redirect(url_for('login', next=request.url))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def multi_role_required(roles):
    """Decorator to restrict access to multiple roles."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'role' not in session or session['role'] not in roles:
                return redirect(url_for('login', next=request.url))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# --- HTML WRAPPER ---

def _html_wrapper(title, content):
    """Generates the full HTML page with Tailwind CSS and navigation."""

    # Define navigation links based on role
    nav_links = {
        'admin': [
            ('Dashboard', '/dashboard/admin'),
            ('Manage Patients', '/manage/patients'),
            ('Manage Staff', '/manage/users'),
            ('Logout', '/logout')
        ],
        'doctor': [('Appointments', '/dashboard/doctor'), ('Logout', '/logout')],
        'nurse': [('Triage', '/dashboard/nurse'), ('Logout', '/logout')],
        'pharmacy': [('Pharmacy', '/dashboard/pharmacy'), ('Logout', '/logout')],
        'accounts': [('Accounts', '/dashboard/accounts'), ('Logout', '/logout')],
    }

    current_role = session.get('role', 'public')
    links = nav_links.get(current_role, [])

    nav_content = "".join([
        f'<a href="{url}" class="text-white hover:text-pink-200 transition duration-150 ease-in-out">{name}</a>'
        for name, url in links
    ])

    return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{title}</title>
        <script src="https://cdn.tailwindcss.com"></script>
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@100..900&display=swap" rel="stylesheet">
        <style>
            body {{ font-family: 'Inter', sans-serif; background-color: #f4f7f9; }}
            .card {{ background-color: white; border-radius: 0.75rem; padding: 1.5rem; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -2px rgba(0, 0, 0, 0.1); }}
            .input-field {{ border: 1px solid #d1d5db; padding: 0.75rem; border-radius: 0.5rem; width: 100%; transition: border-color 0.15s ease-in-out, box-shadow 0.15s ease-in-out; }}
            .input-field:focus {{ border-color: #ec4899; box-shadow: 0 0 0 1px #ec4899; outline: none; }}
            .btn-primary {{ padding: 0.75rem 1.5rem; border-radius: 0.5rem; color: white; font-weight: 600; transition: background-color 0.15s ease-in-out; }}
            .table-header {{ text-align: left; padding: 0.5rem 1rem; font-size: 0.75rem; font-weight: 600; color: #6b7280; text-transform: uppercase; letter-spacing: 0.05em; }}
        </style>
    </head>
    <body>
        <!-- Navigation -->
        <nav class="bg-pink-600 shadow-lg">
            <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
                <div class="flex justify-between items-center h-16">
                    <div class="flex-shrink-0 text-white text-xl font-bold">
                        <span class="hidden sm:inline">Hospital Management</span>
                        <span class="sm:hidden">HMS</span>
                    </div>
                    <div class="flex items-center space-x-4">
                        {nav_content}
                    </div>
                </div>
            </div>
        </nav>

        <main class="max-w-7xl mx-auto py-8 sm:px-6 lg:px-8">
            <h1 class="text-3xl font-extrabold text-gray-900 mb-6">{title}</h1>
            {content}
        </main>
    </body>
    </html>
    """

# --- CORE ROUTES ---

@app.route('/', methods=['GET'])
def index():
    """Redirects authenticated users to their dashboard, otherwise to login."""
    role = session.get('role')
    if role == 'admin':
        return redirect(url_for('admin_dashboard'))
    elif role == 'doctor':
        return redirect(url_for('doctor_dashboard'))
    elif role == 'nurse':
        return redirect(url_for('nurse_dashboard'))
    elif role == 'pharmacy':
        return redirect(url_for('pharmacy_dashboard'))
    elif role == 'accounts':
        return redirect(url_for('accounts_dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Handles user login. Checks against the persistent SQLite users table."""
    error = None
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        # CRITICAL FIX: Check the database for persistent users, including those added by Admin
        user_data = query_db("SELECT * FROM users WHERE username = ? AND password = ?", (username, password), one=True)

        if user_data:
            session['logged_in'] = True
            session['username'] = user_data['username']
            session['role'] = user_data['role']
            session['name'] = user_data['name']
            return redirect(url_for('index'))
        else:
            error = 'Invalid Credentials. Please try again.'

    login_content = f"""
        <div class="min-h-[70vh] flex items-center justify-center">
            <div class="w-full max-w-md">
                <div class="card border-t-4 border-pink-600">
                    <h2 class="text-3xl font-extrabold text-gray-900 text-center mb-6">Staff Login</h2>
                    {f'<div class="p-3 text-center rounded-lg text-sm font-semibold bg-red-100 text-red-700 mb-4">{error}</div>' if error else ''}

                    <form method="POST" class="space-y-4">
                        <div>
                            <label for="username" class="sr-only">Username</label>
                            <input type="text" name="username" id="username" placeholder="Username (e.g., OMONIRE)" required class="input-field" value="{request.form.get('username', '')}">
                        </div>
                        <div>
                            <label for="password" class="sr-only">Password</label>
                            <input type="password" name="password" id="password" placeholder="Password (e.g., password)" required class="input-field">
                        </div>
                        <button type="submit" class="btn-primary w-full bg-pink-600 hover:bg-pink-700">Sign In</button>
                    </form>
                    <p class="mt-4 text-center text-sm text-gray-500">
                        Test credentials: OMONIRE/password (Admin), doctor_a/doc, nurse_a/nurse, pharm_a/pharm, acct_a/acct.
                    </p>
                </div>
            </div>
        </div>
    """
    return _html_wrapper("Staff Login", login_content)


@app.route('/logout')
def logout():
    """Clears the session and redirects to login."""
    session.clear()
    return redirect(url_for('login'))


# --- DASHBOARDS ---

# --- ADMIN DASHBOARD ---
@app.route('/dashboard/admin')
@role_required('admin')
def admin_dashboard():
    """Admin Dashboard showing key stats and links to management features."""
    total_patients = query_db("SELECT COUNT(*) AS count FROM patients", one=True)['count']
    total_staff = query_db("SELECT COUNT(*) AS count FROM users", one=True)['count']
    pending_appts = query_db("SELECT COUNT(*) AS count FROM appointments WHERE status = 'Scheduled'", one=True)['count']
    low_stock = query_db("SELECT COUNT(*) AS count FROM drugs WHERE quantity < 10", one=True)['count']

    content = f"""
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
            <div class="card bg-purple-100 border-t-4 border-purple-500">
                <p class="text-lg font-medium text-purple-700">Total Patients</p>
                <p class="text-4xl font-bold text-gray-900 mt-2">{total_patients}</p>
            </div>
            <div class="card bg-blue-100 border-t-4 border-blue-500">
                <p class="text-lg font-medium text-blue-700">Total Staff</p>
                <p class="text-4xl font-bold text-gray-900 mt-2">{total_staff}</p>
            </div>
            <div class="card bg-yellow-100 border-t-4 border-yellow-500">
                <p class="text-lg font-medium text-yellow-700">Pending Appointments</p>
                <p class="text-4xl font-bold text-gray-900 mt-2">{pending_appts}</p>
            </div>
            <div class="card bg-red-100 border-t-4 border-red-500">
                <p class="text-lg font-medium text-red-700">Low Drug Stock</p>
                <p class="text-4xl font-bold text-gray-900 mt-2">{low_stock}</p>
            </div>
        </div>

        <h2 class="text-2xl font-bold text-gray-800 mb-4">Management Quick Links</h2>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
            <a href="{url_for('manage_patients')}" class="card hover:shadow-xl transition duration-300 border-l-4 border-pink-600">
                <h3 class="text-xl font-bold text-pink-600">Patient Records</h3>
                <p class="text-gray-600">View, register, edit, and delete patient demographic data.</p>
            </a>
            <a href="{url_for('manage_users')}" class="card hover:shadow-xl transition duration-300 border-l-4 border-indigo-600">
                <h3 class="text-xl font-bold text-indigo-600">Staff & Roles</h3>
                <p class="text-gray-600">Add new users and manage staff roles and credentials.</p>
            </a>
        </div>
    """
    return _html_wrapper(f"Admin Dashboard ({session['name']})", content)

# --- USER MANAGEMENT (ADMIN) ---

@app.route('/manage/users', methods=['GET', 'POST'])
@role_required('admin')
def manage_users():
    """Admin feature: Lists existing staff and allows adding new staff."""
    message = None

    if request.method == 'POST':
        action = request.form.get('action')
        username = request.form.get('username')

        if action == 'add_user':
            name = request.form['name']
            password = request.form['password']
            role = request.form['role']

            try:
                execute_db("INSERT INTO users (username, password, role, name) VALUES (?, ?, ?, ?)", (username, password, role, name))
                message = f"Successfully added new staff member **{name}** with role **{role}**."
            except sqlite3.IntegrityError:
                message = f"Error: Username **{username}** already exists."
            except Exception as e:
                message = f"An unexpected error occurred: {str(e)}"

        elif action == 'delete_user':
            execute_db("DELETE FROM users WHERE username = ?", (username,))
            message = f"User **{username}** deleted."

    all_users = query_db("SELECT id, username, role, name FROM users ORDER BY role, name")

    user_rows = "".join([f"""
        <tr class="hover:bg-gray-50">
            <td class="px-4 py-2 text-sm font-medium">{u['id']}</td>
            <td class="px-4 py-2 text-sm text-gray-800">{u['name']} ({u['username']})</td>
            <td class="px-4 py-2 text-sm text-pink-600 font-semibold">{u['role'].title()}</td>
            <td class="px-4 py-2 text-right">
                <form method="POST" class="inline-block" onsubmit="return confirm('Are you sure you want to delete this user?');">
                    <input type="hidden" name="action" value="delete_user">
                    <input type="hidden" name="username" value="{u['username']}">
                    <button type="submit" class="text-red-500 hover:text-red-700 text-xs font-semibold">Delete</button>
                </form>
            </td>
        </tr>
    """ for u in all_users])

    content = f"""
        {f'<div class="p-4 text-center rounded-lg text-sm font-semibold {"bg-red-100 text-red-700" if message and "Error" in message else "bg-green-100 text-green-700"} mb-6">{message}</div>' if message else ''}

        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <!-- Add New Staff Form -->
            <div class="card lg:col-span-1 border-t-4 border-indigo-500">
                <h2 class="text-2xl font-bold text-gray-800 mb-4">Add New Staff Member</h2>
                <form method="POST" class="space-y-3">
                    <input type="hidden" name="action" value="add_user">
                    <input type="text" name="name" placeholder="Full Name (e.g., Dr. Jane Doe)" required class="input-field">
                    <input type="text" name="username" placeholder="Username (Unique ID)" required class="input-field">
                    <input type="password" name="password" placeholder="Temporary Password" required class="input-field">
                    <select name="role" required class="input-field">
                        <option value="">Select Role</option>
                        <option value="doctor">Doctor</option>
                        <option value="nurse">Nurse</option>
                        <option value="pharmacy">Pharmacy</option>
                        <option value="accounts">Accounts</option>
                    </select>
                    <button type="submit" class="btn-primary w-full bg-indigo-600 hover:bg-indigo-700">Create Staff User</button>
                </form>
            </div>

            <!-- Existing Staff Table -->
            <div class="card lg:col-span-2 border-t-4 border-pink-500">
                <h3 class="text-xl font-bold text-gray-800 mb-4">Existing Staff List</h3>
                <div class="overflow-x-auto">
                    <table class="min-w-full divide-y divide-gray-200">
                        <thead>
                            <tr class="bg-gray-50">
                                <th class="table-header">ID</th>
                                <th class="table-header">Name/Username</th>
                                <th class="table-header">Role</th>
                                <th class="table-header text-right">Action</th>
                            </tr>
                        </thead>
                        <tbody class="bg-white divide-y divide-gray-200">
                            {user_rows if user_rows else '<tr><td colspan="4" class="text-center py-4 text-gray-500">No staff users found.</td></tr>'}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    """
    return _html_wrapper("Staff Management", content)


# --- PATIENT MANAGEMENT (ADMIN/NURSE) ---

@app.route('/manage/patients', methods=['GET', 'POST'])
@multi_role_required(['admin', 'nurse']) # Nurse can also register new patients
def manage_patients():
    """Manages patient records (Create, Read, Update, Delete)."""
    message = None

    if request.method == 'POST':
        action = request.form.get('action')
        name = request.form.get('name')
        dob = request.form.get('dob')
        gender = request.form.get('gender')
        contact = request.form.get('contact')
        history = request.form.get('history')
        patient_id = request.form.get('patient_id')

        if action == 'add_patient':
            execute_db("INSERT INTO patients (name, dob, gender, contact, history) VALUES (?, ?, ?, ?, ?)",
                       (name, dob, gender, contact, history))
            last_id = query_db("SELECT last_insert_rowid() as id", one=True)['id']
            message = f"Patient **{name}** registered successfully! Patient ID: **{last_id}**."

        elif action == 'edit_patient':
            if not patient_id:
                message = "Error: Patient ID is required for editing."
            else:
                execute_db("UPDATE patients SET name=?, dob=?, gender=?, contact=?, history=? WHERE id=?",
                           (name, dob, gender, contact, history, patient_id))
                message = f"Patient ID **{patient_id}** details updated."

        elif action == 'delete_patient':
            if session['role'] != 'admin':
                message = "Error: Only Administrators can delete patient records."
            elif not patient_id:
                message = "Error: Patient ID is required for deletion."
            else:
                execute_db("DELETE FROM patients WHERE id=?", (patient_id,))
                # Also delete related transactions and appointments for data integrity
                execute_db("DELETE FROM appointments WHERE patient_id=?", (patient_id,))
                execute_db("DELETE FROM transactions WHERE patient_id=?", (patient_id,))
                message = f"Patient ID **{patient_id}** and all related records deleted."

    all_patients = query_db("SELECT * FROM patients ORDER BY id DESC LIMIT 20")

    patient_rows = "".join([f"""
        <tr class="hover:bg-gray-50 cursor-pointer" onclick="editPatient({p['id']}, '{p['name']}', '{p['dob']}', '{p['gender']}', '{p['contact']}', '{p['history'].replace("'", "\\'")}')">
            <td class="px-4 py-2 whitespace-nowrap text-sm font-bold">{p['id']}</td>
            <td class="px-4 py-2 text-sm text-gray-800">{p['name']}</td>
            <td class="px-4 py-2 text-sm text-gray-500 hidden sm:table-cell">{p['dob']}</td>
            <td class="px-4 py-2 text-sm text-gray-500 hidden md:table-cell">{p['contact']}</td>
            <td class="px-4 py-2 text-right">
                <form method="POST" class="inline-block" onsubmit="return confirm('WARNING: Are you sure you want to PERMANENTLY delete Patient ID {p['id']}? This action is irreversible.');">
                    <input type="hidden" name="action" value="delete_patient">
                    <input type="hidden" name="patient_id" value="{p['id']}">
                    <button type="submit" class="text-red-500 hover:text-red-700 text-xs font-semibold">Delete</button>
                </form>
            </td>
        </tr>
    """ for p in all_patients])

    content = f"""
        {f'<div class="p-4 text-center rounded-lg text-sm font-semibold {"bg-red-100 text-red-700" if message and "Error" in message else "bg-green-100 text-green-700"} mb-6">{message}</div>' if message else ''}

        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <!-- Patient Registration/Edit Form -->
            <div class="card lg:col-span-1 border-t-4 border-pink-500">
                <h2 id="form-title" class="text-2xl font-bold text-gray-800 mb-4">Register New Patient</h2>
                <form method="POST" class="space-y-3" id="patient-form">
                    <input type="hidden" name="action" id="action-input" value="add_patient">
                    <input type="hidden" name="patient_id" id="patient-id-input">

                    <input type="text" name="name" id="name-input" placeholder="Patient Full Name" required class="input-field">
                    <input type="date" name="dob" id="dob-input" placeholder="Date of Birth" required class="input-field">
                    <select name="gender" id="gender-input" required class="input-field">
                        <option value="">Select Gender</option>
                        <option value="Male">Male</option>
                        <option value="Female">Female</option>
                        <option value="Other">Other</option>
                    </select>
                    <input type="text" name="contact" id="contact-input" placeholder="Contact/Phone Number" required class="input-field">
                    <textarea name="history" id="history-input" placeholder="Medical History / Notes" required class="input-field h-24"></textarea>

                    <button type="submit" id="form-button" class="btn-primary w-full bg-pink-600 hover:bg-pink-700">Register Patient</button>
                    <button type="button" id="reset-button" onclick="resetForm()" class="btn-primary w-full bg-gray-400 hover:bg-gray-500 hidden">Cancel Edit</button>
                </form>
            </div>

            <!-- Patient List Table -->
            <div class="card lg:col-span-2 border-t-4 border-indigo-500">
                <h3 class="text-xl font-bold text-gray-800 mb-4">Recent Patient Records (Click row to edit)</h3>
                <div class="overflow-x-auto">
                    <table class="min-w-full divide-y divide-gray-200">
                        <thead>
                            <tr class="bg-gray-50">
                                <th class="table-header">ID</th>
                                <th class="table-header">Name</th>
                                <th class="table-header hidden sm:table-cell">DOB</th>
                                <th class="table-header hidden md:table-cell">Contact</th>
                                <th class="table-header text-right">Delete (Admin)</th>
                            </tr>
                        </thead>
                        <tbody class="bg-white divide-y divide-gray-200">
                            {patient_rows if patient_rows else '<tr><td colspan="5" class="text-center py-4 text-gray-500">No patient records found.</td></tr>'}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>

        <!-- JavaScript for Edit Functionality -->
        <script>
            function editPatient(id, name, dob, gender, contact, history) {{
                document.getElementById('form-title').innerText = 'Edit Patient ID: ' + id;
                document.getElementById('action-input').value = 'edit_patient';
                document.getElementById('patient-id-input').value = id;
                document.getElementById('name-input').value = name;
                document.getElementById('dob-input').value = dob;
                document.getElementById('gender-input').value = gender;
                document.getElementById('contact-input').value = contact;
                document.getElementById('history-input').value = history;
                document.getElementById('form-button').innerText = 'Update Patient Record';
                document.getElementById('form-button').classList.remove('bg-pink-600');
                document.getElementById('form-button').classList.add('bg-indigo-600');
                document.getElementById('reset-button').classList.remove('hidden');
                window.scrollTo({{ top: 0, behavior: 'smooth' }}); // Scroll to form
            }}

            function resetForm() {{
                document.getElementById('form-title').innerText = 'Register New Patient';
                document.getElementById('action-input').value = 'add_patient';
                document.getElementById('patient-id-input').value = '';
                document.getElementById('patient-form').reset();
                document.getElementById('form-button').innerText = 'Register Patient';
                document.getElementById('form-button').classList.remove('bg-indigo-600');
                document.getElementById('form-button').classList.add('bg-pink-600');
                document.getElementById('reset-button').classList.add('hidden');
            }}
        </script>
    """
    return _html_wrapper("Patient Management", content)

# --- NURSE DASHBOARD (TRIAGE) ---
@app.route('/dashboard/nurse', methods=['GET', 'POST'])
@role_required('nurse')
def nurse_dashboard():
    """Dashboard for Nurse, handling triage and vital collection."""
    message = None

    # 1. Handle Vitals Update (POST)
    if request.method == 'POST' and 'action' in request.form and request.form['action'] == 'update_vitals':
        appt_id = request.form['appt_id']
        vitals = request.form['vitals'].strip()
        doctor_name = request.form['doctor_name']

        if not appt_id or not vitals or not doctor_name:
            message = "Error: All fields are required to complete triage."
        else:
            execute_db("UPDATE appointments SET vitals = ?, status = 'Ready for Doctor', doctor = ? WHERE id = ?",
                       (vitals, doctor_name, appt_id))
            message = f"Vitals recorded for Appointment **{appt_id}**. Patient is now **Ready for Doctor** ({doctor_name})."

    # 2. Fetch Data for Display
    # Get all scheduled appointments
    appointments = query_db("""
        SELECT a.id, p.name AS patient_name, a.reason, a.time, a.status, a.doctor
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        WHERE a.status = 'Scheduled'
        ORDER BY a.date, a.time LIMIT 10
    """)

    # Get all doctors for assignment
    doctors = query_db("SELECT name FROM users WHERE role = 'doctor'")
    doctor_options = "".join([f'<option value="{d["name"]}">{d["name"]}</option>' for d in doctors])


    appt_rows = "".join([f"""
        <tr class="hover:bg-gray-50 cursor-pointer" onclick="document.getElementById('appt_id_input').value='{a['id']}'">
            <td class="px-4 py-2 whitespace-nowrap text-sm font-medium">{a['id']}</td>
            <td class="px-4 py-2 text-sm text-gray-800">{a['patient_name']}</td>
            <td class="px-4 py-2 text-sm text-gray-500 hidden sm:table-cell">{a['reason']}</td>
            <td class="px-4 py-2 whitespace-nowrap text-sm text-blue-600 font-semibold">{a['doctor']}</td>
            <td class="px-4 py-2 whitespace-nowrap text-sm">
                <span class="px-2 inline-flex text-xs leading-5 font-semibold rounded-full bg-yellow-100 text-yellow-800">{a['status']}</span>
            </td>
        </tr>
    """ for a in appointments])

    content = f"""
        {f'<div class="p-4 text-center rounded-lg text-sm font-semibold {"bg-red-100 text-red-700" if message and "Error" in message else "bg-green-100 text-green-700"} mb-6">{message}</div>' if message else ''}

        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <!-- Triage Form -->
            <div class="card lg:col-span-1 border-t-4 border-pink-500">
                <h2 class="text-2xl font-bold text-gray-800 mb-4">Triage Patient & Record Vitals</h2>
                <form method="POST" class="space-y-3">
                    <input type="hidden" name="action" value="update_vitals">
                    <input type="number" name="appt_id" id="appt_id_input" placeholder="Appointment ID (from table)" required class="input-field">
                    <select name="doctor_name" required class="input-field">
                        <option value="">Assign Doctor</option>
                        {doctor_options}
                    </select>
                    <textarea name="vitals" placeholder="Vitals (e.g., BP: 120/80, Temp: 98.6F, HR: 70bpm)" required class="input-field h-32"></textarea>
                    <button type="submit" class="btn-primary w-full bg-pink-600 hover:bg-pink-700">Complete Triage & Ready for Doctor</button>
                </form>
            </div>

            <!-- Scheduled Appointments Table -->
            <div class="card lg:col-span-2 border-t-4 border-indigo-500">
                <h3 class="text-xl font-bold text-gray-800 mb-4">Scheduled Patients for Triage (Click row to auto-fill ID)</h3>
                <div class="overflow-x-auto">
                    <table class="min-w-full divide-y divide-gray-200">
                        <thead>
                            <tr class="bg-gray-50">
                                <th class="table-header">ID</th>
                                <th class="table-header">Patient</th>
                                <th class="table-header hidden sm:table-cell">Reason</th>
                                <th class="table-header">Doctor</th>
                                <th class="table-header">Status</th>
                            </tr>
                        </thead>
                        <tbody class="bg-white divide-y divide-gray-200">
                            {appt_rows if appt_rows else '<tr><td colspan="5" class="text-center py-4 text-gray-500">No patients currently scheduled.</td></tr>'}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    """
    return _html_wrapper(f"Nurse Dashboard (Triage) ({session['name']})", content)

# --- DOCTOR DASHBOARD (COMPLETED FROM ORIGINAL) ---
@app.route('/dashboard/doctor', methods=['GET', 'POST'])
@role_required('doctor')
def doctor_dashboard():
    """Dashboard for Doctor, managing appointments and prescribing."""

    message = None

    # 1. Handle Appointment Update (POST)
    if request.method == 'POST' and 'action' in request.form and request.form['action'] == 'update_appt':
        appt_id = request.form['appt_id']
        new_prescription = request.form['prescription'].strip()

        execute_db("UPDATE appointments SET prescription = ?, status = 'Pending Pharmacy' WHERE id = ?",
                   (new_prescription, appt_id))
        message = f"Prescription for Appointment **{appt_id}** recorded and sent to Pharmacy."

    # 2. Fetch Data for Display
    appointments = query_db("""
        SELECT a.id, p.name AS patient_name, a.reason, a.date, a.time, a.status, a.vitals, a.prescription
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        WHERE a.doctor = ? AND a.status != 'Complete'
        ORDER BY a.date, a.time LIMIT 10
    """, (session['name'],))

    appt_rows = "".join([f"""
        <tr class="hover:bg-gray-50 cursor-pointer" onclick="document.getElementById('appt_id_input').value='{a['id']}'">
            <td class="px-4 py-2 whitespace-nowrap text-sm font-medium">{a['id']}</td>
            <td class="px-4 py-2 text-sm text-gray-800">{a['patient_name']}</td>
            <td class="px-4 py-2 text-sm text-gray-500 hidden sm:table-cell">{a['reason']}</td>
            <td class="px-4 py-2 text-sm text-gray-500 hidden md:table-cell">{a['vitals'] if a['vitals'] else 'N/A'}</td>
            <td class="px-4 py-2 whitespace-nowrap text-sm">
                <span class="px-2 inline-flex text-xs leading-5 font-semibold rounded-full {'bg-yellow-100 text-yellow-800' if a['status'] == 'Scheduled' else ('bg-green-100 text-green-800' if a['status'] == 'Ready for Doctor' else 'bg-blue-100 text-blue-800')}">{a['status']}</span>
            </td>
        </tr>
    """ for a in appointments])

    content = f"""
        {f'<div class="p-4 text-center rounded-lg text-sm font-semibold bg-green-100 text-green-700 mb-6">{message}</div>' if message else ''}

        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <!-- Prescription Form -->
            <div class="card lg:col-span-1 border-t-4 border-indigo-500">
                <h2 class="text-2xl font-bold text-gray-800 mb-4">Prescribe Medication</h2>
                <form method="POST" class="space-y-3">
                    <input type="hidden" name="action" value="update_appt">
                    <input type="number" name="appt_id" id="appt_id_input" placeholder="Appointment ID (from table)" required class="input-field">
                    <textarea name="prescription" placeholder="Prescription (e.g., Paracetamol 500mg, 1x daily for 3 days)" required class="input-field h-32"></textarea>
                    <button type="submit" class="btn-primary w-full bg-indigo-600 hover:bg-indigo-700">Send Prescription to Pharmacy</button>
                </form>
            </div>

            <!-- Appointments Table -->
            <div class="card lg:col-span-2 border-t-4 border-pink-500">
                <h3 class="text-xl font-bold text-gray-800 mb-4">Today's Appointments (Click row to auto-fill ID)</h3>
                <div class="overflow-x-auto">
                    <table class="min-w-full divide-y divide-gray-200">
                        <thead>
                            <tr class="bg-gray-50">
                                <th class="table-header">ID</th>
                                <th class="table-header">Patient</th>
                                <th class="table-header hidden sm:table-cell">Reason</th>
                                <th class="table-header hidden md:table-cell">Vitals</th>
                                <th class="table-header">Status</th>
                            </tr>
                        </thead>
                        <tbody class="bg-white divide-y divide-gray-200">
                            {appt_rows if appt_rows else '<tr><td colspan="5" class="text-center py-4 text-gray-500">No scheduled appointments assigned to you.</td></tr>'}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    """
    return _html_wrapper(f"Doctor Dashboard ({session['name']})", content)

# --- PHARMACY DASHBOARD (INVENTORY & DISPENSING) ---
@app.route('/dashboard/pharmacy', methods=['GET', 'POST'])
@role_required('pharmacy')
def pharmacy_dashboard():
    """Dashboard for Pharmacy, managing inventory and dispensing drugs."""
    message = None

    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'add_drug':
            # Add New Drug to Inventory
            name = request.form['name']
            quantity = request.form['quantity']
            price = request.form['price']
            expiry_date = request.form['expiry_date']
            try:
                execute_db("INSERT INTO drugs (name, quantity, price, expiry_date) VALUES (?, ?, ?, ?)", (name, quantity, price, expiry_date))
                message = f"Drug **{name}** added to inventory."
            except sqlite3.IntegrityError:
                message = f"Error: Drug **{name}** already exists. Use the Update form to adjust quantity."

        elif action == 'update_quantity':
            # Update Existing Drug Quantity
            drug_id = request.form['drug_id']
            quantity_delta = int(request.form['quantity_delta']) # Amount to add/subtract

            current_drug = query_db("SELECT quantity, name FROM drugs WHERE id = ?", (drug_id,), one=True)
            if current_drug:
                new_quantity = current_drug['quantity'] + quantity_delta
                if new_quantity < 0:
                    message = f"Error: Cannot reduce stock below zero for **{current_drug['name']}**."
                else:
                    execute_db("UPDATE drugs SET quantity = ? WHERE id = ?", (new_quantity, drug_id))
                    message = f"Stock updated for **{current_drug['name']}**. New quantity: {new_quantity}."
            else:
                message = "Error: Drug not found."

        elif action == 'dispense':
            # Dispense Prescription
            appt_id = request.form['appt_id']
            # NOTE: This is a simplified process. In a real app, you'd parse the prescription text.
            # Here, we mark the appointment complete and create a flat transaction for the drugs.

            appt = query_db("SELECT patient_id, prescription FROM appointments WHERE id = ?", (appt_id,), one=True)
            if appt and appt['prescription']:
                # Arbitrary cost estimate for drugs
                drug_cost = 45.00

                # 1. Create a Transaction for the drug cost (for Accounts)
                execute_db("INSERT INTO transactions (patient_id, amount, date, status, handled_by, details) VALUES (?, ?, ?, ?, ?, ?)",
                           (appt['patient_id'], drug_cost, datetime.now().strftime('%Y-%m-%d'), 'Pending', session['name'], f"Prescription Dispensed for Appointment {appt_id}: {appt['prescription']}"))

                # 2. Update Appointment status
                execute_db("UPDATE appointments SET status = 'Complete' WHERE id = ?", (appt_id,))

                # 3. Simulate stock reduction (optional, but good practice)
                # execute_db("UPDATE drugs SET quantity = quantity - 1 WHERE name = 'Paracetamol 500mg'")

                message = f"Prescription for Appointment **{appt_id}** dispensed. **${drug_cost:.2f}** added to patient's bill (Pending Accounts)."
            else:
                message = f"Error: Appointment {appt_id} not found or no prescription available."

    # Fetch Data for Display
    inventory = query_db("SELECT * FROM drugs ORDER BY quantity ASC")
    low_stock = [d for d in inventory if d['quantity'] < 20]

    # Fetch appointments pending pharmacy
    prescriptions = query_db("""
        SELECT a.id, p.name AS patient_name, a.prescription
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        WHERE a.status = 'Pending Pharmacy'
        ORDER BY a.date, a.time LIMIT 10
    """)

    # Render Inventory Table
    inventory_rows = "".join([f"""
        <tr class="{'bg-red-100' if d['quantity'] < 10 else 'hover:bg-gray-50'}">
            <td class="px-4 py-2 text-sm font-medium">{d['id']}</td>
            <td class="px-4 py-2 text-sm text-gray-800">{d['name']}</td>
            <td class="px-4 py-2 text-sm text-center font-bold text-gray-800">{d['quantity']}</td>
            <td class="px-4 py-2 text-sm text-gray-500">${d['price']:.2f}</td>
            <td class="px-4 py-2 text-sm text-gray-500 hidden sm:table-cell">{d['expiry_date']}</td>
        </tr>
    """ for d in inventory])

    # Render Prescriptions Table
    prescription_rows = "".join([f"""
        <tr class="hover:bg-gray-50 cursor-pointer" onclick="document.getElementById('dispense_appt_id').value='{a['id']}'">
            <td class="px-4 py-2 whitespace-nowrap text-sm font-medium text-pink-600">{a['id']}</td>
            <td class="px-4 py-2 text-sm text-gray-800">{a['patient_name']}</td>
            <td class="px-4 py-2 text-sm text-gray-500">{a['prescription']}</td>
        </tr>
    """ for a in prescriptions])


    content = f"""
        {f'<div class="p-4 text-center rounded-lg text-sm font-semibold {"bg-red-100 text-red-700" if message and "Error" in message else "bg-green-100 text-green-700"} mb-6">{message}</div>' if message else ''}

        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
            <!-- Add/Update Drug Form -->
            <div class="card border-t-4 border-indigo-500">
                <h2 class="text-2xl font-bold text-gray-800 mb-4">Inventory Management</h2>
                <div class="space-y-4">
                    <p class="font-semibold text-indigo-600 border-b pb-2">Add New Drug</p>
                    <form method="POST" class="space-y-3">
                        <input type="hidden" name="action" value="add_drug">
                        <input type="text" name="name" placeholder="Drug Name (e.g., Aspirin)" required class="input-field">
                        <input type="number" name="quantity" placeholder="Initial Quantity" required class="input-field" min="1">
                        <input type="number" step="0.01" name="price" placeholder="Unit Price ($)" required class="input-field" min="0.01">
                        <input type="date" name="expiry_date" required class="input-field">
                        <button type="submit" class="btn-primary w-full bg-indigo-600 hover:bg-indigo-700">Add New Drug</button>
                    </form>

                    <p class="font-semibold text-pink-600 border-b pb-2 pt-4">Adjust Stock</p>
                    <form method="POST" class="space-y-3">
                        <input type="hidden" name="action" value="update_quantity">
                        <input type="number" name="drug_id" placeholder="Drug ID to Update" required class="input-field">
                        <input type="number" name="quantity_delta" placeholder="Change in Quantity (e.g., 50 or -10)" required class="input-field">
                        <button type="submit" class="btn-primary w-full bg-pink-600 hover:bg-pink-700">Update Stock</button>
                    </form>
                </div>
            </div>

            <!-- Dispense Prescription Form -->
            <div class="card border-t-4 border-green-500 lg:col-span-2">
                <h2 class="text-2xl font-bold text-gray-800 mb-4">Pending Prescriptions</h2>
                <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div class="md:col-span-1">
                        <h3 class="text-xl font-bold text-green-600 mb-2">Patients Waiting for Medication</h3>
                        <div class="overflow-x-auto max-h-64 overflow-y-auto">
                            <table class="min-w-full divide-y divide-gray-200">
                                <thead>
                                    <tr class="bg-gray-50">
                                        <th class="table-header">Appt ID</th>
                                        <th class="table-header">Patient</th>
                                        <th class="table-header">Prescription</th>
                                    </tr>
                                </thead>
                                <tbody class="bg-white divide-y divide-gray-200">
                                    {prescription_rows if prescription_rows else '<tr><td colspan="3" class="text-center py-4 text-gray-500">No prescriptions pending.</td></tr>'}
                                </tbody>
                            </table>
                        </div>
                    </div>

                    <div class="card bg-green-50 p-4">
                        <p class="font-semibold text-green-700 mb-2">Dispense Action (Creates Bill)</p>
                        <form method="POST" class="space-y-3">
                            <input type="hidden" name="action" value="dispense">
                            <input type="number" name="appt_id" id="dispense_appt_id" placeholder="Appt ID to Dispense" required class="input-field bg-white">
                            <p class="text-sm text-gray-600">Note: Dispensing automatically marks the appointment as complete and creates a **Pending** bill for $45.00 (simulated drug cost).</p>
                            <button type="submit" class="btn-primary w-full bg-green-600 hover:bg-green-700">Dispense Drugs & Bill Patient</button>
                        </form>
                    </div>
                </div>
            </div>
        </div>

        <!-- Inventory Table (Full View) -->
        <h2 class="text-2xl font-bold text-gray-800 mb-4 mt-8">Current Drug Inventory</h2>
        {f'<div class="p-4 rounded-lg text-sm font-semibold bg-red-100 text-red-700 mb-6">**LOW STOCK ALERT:** {len(low_stock)} items are critically low (below 20 units)!</div>' if low_stock else ''}
        <div class="card border-t-4 border-gray-400">
            <div class="overflow-x-auto">
                <table class="min-w-full divide-y divide-gray-200">
                    <thead>
                        <tr class="bg-gray-50">
                            <th class="table-header">ID</th>
                            <th class="table-header">Name</th>
                            <th class="table-header text-center">Quantity</th>
                            <th class="table-header">Unit Price</th>
                            <th class="table-header hidden sm:table-cell">Expiry Date</th>
                        </tr>
                    </thead>
                    <tbody class="bg-white divide-y divide-gray-200">
                        {inventory_rows if inventory_rows else '<tr><td colspan="5" class="text-center py-4 text-gray-500">No drugs in inventory.</td></tr>'}
                    </tbody>
                </table>
            </div>
        </div>
    """
    return _html_wrapper(f"Pharmacy Dashboard ({session['name']})", content)

# --- ACCOUNTS DASHBOARD (BILLING & TRANSACTIONS) ---
@app.route('/dashboard/accounts', methods=['GET', 'POST'])
@role_required('accounts')
def accounts_dashboard():
    """Dashboard for Accounts, managing patient billing and payments."""
    message = None

    # 1. Handle Payment Update (POST)
    if request.method == 'POST' and 'action' in request.form and request.form['action'] == 'record_payment':
        transaction_id = request.form['transaction_id']
        amount_paid = float(request.form.get('amount_paid', 0))

        transaction = query_db("SELECT amount FROM transactions WHERE id = ?", (transaction_id,), one=True)

        if transaction and amount_paid >= transaction['amount']:
            execute_db("UPDATE transactions SET status = 'Paid', handled_by = ? WHERE id = ?",
                       (session['name'], transaction_id))
            message = f"Transaction **{transaction_id}** recorded as **PAID** by {session['name']}."
        elif transaction:
             message = f"Error: Amount paid (${amount_paid:.2f}) is less than the required amount (${transaction['amount']:.2f})."
        else:
             message = f"Error: Transaction ID {transaction_id} not found."

    # 2. Fetch Data for Display
    transactions = query_db("""
        SELECT t.id, p.name AS patient_name, t.amount, t.date, t.status, t.details
        FROM transactions t
        JOIN patients p ON t.patient_id = p.id
        ORDER BY t.date DESC, t.status ASC LIMIT 20
    """)

    pending_transactions = [t for t in transactions if t['status'] == 'Pending']

    transaction_rows = "".join([f"""
        <tr class="hover:bg-gray-50 cursor-pointer" onclick="document.getElementById('pay_id_input').value='{t['id']}'; document.getElementById('pay_amount_input').value='{t['amount']:.2f}'">
            <td class="px-4 py-2 whitespace-nowrap text-sm font-medium">{t['id']}</td>
            <td class="px-4 py-2 text-sm text-gray-800">{t['patient_name']}</td>
            <td class="px-4 py-2 text-sm text-gray-500 hidden sm:table-cell">{t['details']}</td>
            <td class="px-4 py-2 text-sm text-red-600 font-bold">${t['amount']:.2f}</td>
            <td class="px-4 py-2 whitespace-nowrap text-sm">
                <span class="px-2 inline-flex text-xs leading-5 font-semibold rounded-full {'bg-red-100 text-red-800' if t['status'] == 'Pending' else 'bg-green-100 text-green-800'}">{t['status']}</span>
            </td>
        </tr>
    """ for t in transactions])

    content = f"""
        {f'<div class="p-4 text-center rounded-lg text-sm font-semibold {"bg-red-100 text-red-700" if message and "Error" in message else "bg-green-100 text-green-700"} mb-6">{message}</div>' if message else ''}

        <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <!-- Payment Form -->
            <div class="card lg:col-span-1 border-t-4 border-green-500">
                <h2 class="text-2xl font-bold text-gray-800 mb-4">Record Patient Payment</h2>
                <form method="POST" class="space-y-3">
                    <input type="hidden" name="action" value="record_payment">
                    <input type="number" name="transaction_id" id="pay_id_input" placeholder="Transaction ID (from table)" required class="input-field">
                    <input type="number" step="0.01" name="amount_paid" id="pay_amount_input" placeholder="Amount Received ($)" required class="input-field" min="0.01">
                    <button type="submit" class="btn-primary w-full bg-green-600 hover:bg-green-700">Mark Transaction as Paid</button>
                </form>

                <p class="mt-4 text-sm text-gray-600">
                    <span class="font-bold text-red-600">{len(pending_transactions)}</span> **Pending** payments currently require action.
                </p>
            </div>

            <!-- Transactions Table -->
            <div class="card lg:col-span-2 border-t-4 border-pink-500">
                <h3 class="text-xl font-bold text-gray-800 mb-4">Recent Patient Transactions (Click row to auto-fill payment form)</h3>
                <div class="overflow-x-auto">
                    <table class="min-w-full divide-y divide-gray-200">
                        <thead>
                            <tr class="bg-gray-50">
                                <th class="table-header">ID</th>
                                <th class="table-header">Patient</th>
                                <th class="table-header hidden sm:table-cell">Details</th>
                                <th class="table-header">Amount</th>
                                <th class="table-header">Status</th>
                            </tr>
                        </thead>
                        <tbody class="bg-white divide-y divide-gray-200">
                            {transaction_rows if transaction_rows else '<tr><td colspan="5" class="text-center py-4 text-gray-500">No transactions recorded.</td></tr>'}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    """
    return _html_wrapper(f"Accounts Dashboard ({session['name']})", content)


if __name__ == '__main__':
    # When running locally, ensure the database file is available and initialized.
    # In the Canvas environment, the database is initialized automatically via init_db().
    app.run(debug=True)
