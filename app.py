import os
import json
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, or_
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.units import inch
from flask import send_file
import io

app = Flask(__name__)
app.config['SECRET_KEY'] = 'hclv_super_secret_key_2026'
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'data', 'hclv.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Helper function for safe float conversion
def tofloat(val, default=0.0):
    try:
        return float(val or default)
    except (TypeError, ValueError):
        return float(default)

# ==========================================
# MODELS
# ==========================================
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    title = db.Column(db.String(10))
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    other_names = db.Column(db.String(100))
    gender = db.Column(db.String(1))
    is_active = db.Column(db.Boolean, default=True)
    def set_password(self, pw): self.password_hash = generate_password_hash(pw)
    def check_password(self, pw): return check_password_hash(self.password_hash, pw)

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    other_names = db.Column(db.String(100))
    stream = db.Column(db.String(20), nullable=False)
    gender = db.Column(db.String(1), nullable=False)
    section = db.Column(db.String(10), default='Day')
    religion = db.Column(db.String(50))
    
    # Clearance Flags (Cleaned up - no duplicates)
    reg_done = db.Column(db.Boolean, default=False)
    med_done = db.Column(db.Boolean, default=False)
    proc_done = db.Column(db.Boolean, default=False)
    fin_done = db.Column(db.Boolean, default=False)
    hostel_done = db.Column(db.Boolean, default=False)
    faith_done = db.Column(db.Boolean, default=False)
    stat_done = db.Column(db.Boolean, default=False)
    clearance_status = db.Column(db.String(20), default='Pending')

    # Relationships
    health_records = db.relationship('HealthRecord', backref='student', lazy=True, cascade="all,delete")
    procurement_records = db.relationship('ProcurementRecord', backref='student', lazy=True, cascade="all,delete")
    finance_records = db.relationship('FinanceRecord', backref='student', lazy=True, cascade="all,delete")
    hostel_record = db.relationship('HostelRecord', backref='student', uselist=False, cascade="all,delete")
    registrar_record = db.relationship('RegistrarRecord', backref='student', uselist=False, cascade="all,delete")

class Hostel(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    gender_type = db.Column(db.String(1), nullable=False)

class MattressClass(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    class_level = db.Column(db.String(5), unique=True, nullable=False)

class UniformType(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    default_qty = db.Column(db.Integer, default=1)
    level = db.Column(db.String(5), default='All')
    gender = db.Column(db.String(5), default='All')
    is_new_student_default = db.Column(db.Boolean, default=False)

class TermRequirement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    class_level = db.Column(db.String(5), nullable=False)
    item_name = db.Column(db.String(100), nullable=False)
    cash_alternative = db.Column(db.Float, default=0.0)

class FeeStructure(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    class_level = db.Column(db.String(5), nullable=False)
    section = db.Column(db.String(10), nullable=False)
    tuition = db.Column(db.Float, default=0.0)
    development = db.Column(db.Float, default=0.0)
    foods_nutrition = db.Column(db.Float, default=50000.0)

class RegistrarRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'))
    signed_in_time = db.Column(db.DateTime, default=datetime.utcnow)

class HealthRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'))
    complaint = db.Column(db.Text, nullable=False)
    treatment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class ProcurementRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'))
    items_json = db.Column(db.Text)
    cash_paid = db.Column(db.Float, default=0.0)
    is_new_student = db.Column(db.Boolean, default=False)

class FinanceRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'))
    tuition_paid = db.Column(db.Float, default=0.0)
    development_paid = db.Column(db.Float, default=0.0)
    foods_nutrition_paid = db.Column(db.Float, default=0.0)
    proc_cash_received = db.Column(db.Float, default=0.0)
    existing_balance = db.Column(db.Float, default=0.0)

class HostelRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'))
    hostel_id = db.Column(db.Integer, db.ForeignKey('hostel.id'))
    hostel = db.relationship('Hostel', backref='records')
    room_name = db.Column(db.String(50), nullable=True) # Fixed from room_number
    bed_number = db.Column(db.String(20))
    mattress_number = db.Column(db.String(50))

def update_clearance(student_id):
    student = Student.query.get(student_id)
    if not student: return
    if all([student.reg_done, student.med_done, student.proc_done, student.fin_done, student.hostel_done, student.faith_done, student.stat_done]):
        student.clearance_status = 'Cleared'
    else:
        student.clearance_status = 'Pending'
    db.session.commit()

def create_pdf_report(title, headers, data):
    """Generates a PDF in memory and returns the byte buffer."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4))
    styles = getSampleStyleSheet()
    
    elements = []
    elements.append(Paragraph(title, styles['Title']))
    elements.append(Spacer(1, 0.2 * inch))

    # Ensure headers and data are strings for ReportLab
    formatted_data = [[str(cell) for cell in row] for row in data]
    table_data = [headers] + formatted_data

    table = Table(table_data, repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a2f5e')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f4f6fb')),
        ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#d1d5db'))
    ]))
    elements.append(table)
    
    doc.build(elements)
    buffer.seek(0)
    return buffer


def generate_pdf_response(title, headers, data, filename=None):
    buffer = create_pdf_report(title, headers, data)
    name = filename or f"{title.replace(' ', '_')}.pdf"
    return send_file(buffer, as_attachment=True, download_name=name, mimetype='application/pdf')


def login_required(f):
    @wraps(f)
    def wrap(*args, **kwargs):
        if 'user_id' not in session: flash("Please login first", "error"); return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrap

def role_required(roles):
    def decorator(f):
        @wraps(f)
        def wrap(*args, **kwargs):
            if session.get('role') not in roles: flash("Access Denied", "error"); return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return wrap
    return decorator

# ==========================================
# AUTH & PROFILE
# ==========================================
@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session: return redirect(url_for('dashboard'))
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form.get('username')).first()
        if user and user.check_password(request.form.get('password')) and user.is_active:
            session['user_id'] = user.id; session['role'] = user.role; session['name'] = f"{user.first_name} {user.last_name}"; session['gender'] = user.gender
            flash("Login Successful", "success"); return redirect(url_for('dashboard'))
        else: flash("Invalid username or password", "error")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear(); flash("Logged out", "info"); return redirect(url_for('login'))

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    user = User.query.get(session['user_id'])
    if request.method == 'POST':
        if not user.check_password(request.form.get('current_password')): flash("Incorrect current password", "error"); return redirect(url_for('profile'))
        new_username = request.form.get('new_username')
        if new_username != user.username:
            if User.query.filter_by(username=new_username).first(): flash("Username already taken", "error")
            else: user.username = new_username; flash("Username updated", "success")
        new_password = request.form.get('new_password')
        if new_password:
            if len(new_password) < 6: flash("Password must be at least 6 characters", "error")
            else: user.set_password(new_password); flash("Password updated", "success")
        db.session.commit(); return redirect(url_for('profile'))
    return render_template('profile.html', user=user)

@app.route('/')
@login_required
def dashboard():
    role = session.get('role')
    routes = {'super_admin':'su_dashboard', 'registrar':'registrar_dashboard', 'medical':'medical_dashboard', 
              'procurement':'proc_records', 'finance':'finance_dashboard', 'hostel':'hostel_dashboard', 'faith':'faith_dashboard', 'statistics':'statistics_dashboard'}
    return redirect(url_for(routes.get(role, 'login')))

# ==========================================
# SUPER ADMIN
# ==========================================
@app.route('/su/dashboard')
@login_required
@role_required(['super_admin'])
def su_dashboard():
    users = User.query.all(); hostels = Hostel.query.all(); students = Student.query.all()
    reg_data = db.session.query(func.date(RegistrarRecord.signed_in_time), func.count(RegistrarRecord.id))\
        .group_by(func.date(RegistrarRecord.signed_in_time)).order_by(func.date(RegistrarRecord.signed_in_time)).all()
    dates = [d[0] if d[0] else 'Unknown' for d in reg_data]; counts = [d[1] for d in reg_data]
    return render_template('su_dashboard.html', users=users, hostels=hostels, students=students, dates=dates, counts=counts)

@app.route('/su/users')
@login_required
@role_required(['super_admin'])
def su_users():
    return render_template('su_users.html', users=User.query.all())

@app.route('/su/hostels')
@login_required
@role_required(['super_admin'])
def su_hostels():
    return render_template('su_hostels.html', hostels=Hostel.query.all())

@app.route('/su/create_user', methods=['POST'])
@login_required
@role_required(['super_admin'])
def create_user():
    role=request.form.get('role'); temp_pw=f"{role}123"
    user=User(username=request.form.get('username'), role=role, title=request.form.get('title'), first_name=request.form.get('first_name'), last_name=request.form.get('last_name'), other_names=request.form.get('other_names'), gender=request.form.get('gender'))
    user.set_password(temp_pw); db.session.add(user); db.session.commit(); flash(f"User created! Default password: {temp_pw}", "success"); return redirect(url_for('su_users'))

@app.route('/su/edit_user/<int:uid>', methods=['POST'])
@login_required
@role_required(['super_admin'])
def edit_user(uid):
    user = User.query.get_or_404(uid)
    new_username = request.form.get('username')
    if new_username != user.username and User.query.filter_by(username=new_username).first(): flash("Username already taken!", "error"); return redirect(url_for('su_users'))
    user.username=new_username; user.role=request.form.get('role'); user.title=request.form.get('title'); user.first_name=request.form.get('first_name'); user.last_name=request.form.get('last_name'); user.other_names=request.form.get('other_names'); user.gender=request.form.get('gender'); user.is_active='is_active' in request.form
    db.session.commit(); flash("User updated successfully", "success"); return redirect(url_for('su_users'))

@app.route('/su/delete_user/<int:uid>')
@login_required
@role_required(['super_admin'])
def delete_user(uid):
    if uid == session.get('user_id'): flash("You cannot delete your own account!", "error"); return redirect(url_for('su_users'))
    User.query.filter_by(id=uid).delete(); db.session.commit(); flash("User deleted successfully", "success"); return redirect(url_for('su_users'))

@app.route('/su/create_hostel', methods=['POST'])
@login_required
@role_required(['super_admin'])
def create_hostel():
    db.session.add(Hostel(name=request.form.get('name'), gender_type=request.form.get('gender_type'))); db.session.commit(); flash("Hostel Added", "success"); return redirect(url_for('su_hostels'))

@app.route('/su/delete_hostel/<int:hid>')
@login_required
@role_required(['super_admin'])
def delete_hostel(hid):
    Hostel.query.filter_by(id=hid).delete(); db.session.commit(); flash("Hostel Deleted", "success"); return redirect(url_for('su_hostels'))

# ==========================================
# REGISTRAR (GATEWAY 1)
# ==========================================
@app.route('/registrar/dashboard')
@login_required
@role_required(['registrar'])
def registrar_dashboard():
    return render_template('registrar_dashboard.html', students=Student.query.order_by(Student.stream, Student.first_name).all())

@app.route('/api/suggest_names')
@login_required
@role_required(['registrar'])
def suggest_names():
    q=request.args.get('q',''); names=db.session.query(Student.first_name, Student.last_name).filter(Student.first_name.ilike(f'%{q}%')).limit(5).all()
    return jsonify({"suggestions": [f"{n[0]} {n[1]}" for n in names]})

@app.route('/registrar/register', methods=['POST'])
@login_required
@role_required(['registrar'])
def register_student():
    s=Student(first_name=request.form.get('first_name'), last_name=request.form.get('last_name'), other_names=request.form.get('other_names'), gender=request.form.get('gender'), stream=request.form.get('class_level')+request.form.get('stream_letter'), section=request.form.get('section'), reg_done=True)
    db.session.add(s); db.session.commit(); db.session.add(RegistrarRecord(student_id=s.id)); db.session.commit(); update_clearance(s.id); flash("Student Registered", "success"); return redirect(url_for('registrar_dashboard'))

# ==========================================
# FINANCE (GATEWAY 2)
# ==========================================
@app.route('/finance/dashboard')
@login_required
@role_required(['finance'])
def finance_dashboard():
    # Finance can see students cleared by Registrar
    students = Student.query.filter_by(reg_done=True).all()
    structures = FeeStructure.query.all()
    total_tuition = sum(f.tuition_paid for s in students for f in s.finance_records)
    total_proc_cash = sum(f.proc_cash_received for s in students for f in s.finance_records)
    total_balance = 0.0
    for s in students:
        fin = s.finance_records[-1] if s.finance_records else None
        structure = next((fs for fs in structures if fs.class_level == (s.stream or '')[:2] and fs.section == s.section), None)
        due = (structure.tuition + structure.foods_nutrition) if structure else 0.0
        paid = (fin.tuition_paid + fin.foods_nutrition_paid) if fin else 0.0
        existing = fin.existing_balance if fin else 0.0
        s.tuition_paid = fin.tuition_paid if fin else 0.0
        s.foods_paid = fin.foods_nutrition_paid if fin else 0.0
        s.proc_cash_received = fin.proc_cash_received if fin else 0.0
        balance = max(0.0, existing + due - paid)
        s.fee_balance = balance
        s.fee_due = due
        s.existing_balance = existing
        total_balance += balance
    return render_template('finance_dashboard.html', students=students, structures=structures, total_tuition=total_tuition, total_proc_cash=total_proc_cash, total_balance=total_balance)

@app.route('/finance/add_structure', methods=['POST'])
@login_required
@role_required(['finance'])
def add_fee_structure():
    db.session.add(FeeStructure(class_level=request.form.get('class_level'), section=request.form.get('section'), tuition=tofloat(request.form.get('tuition'),0), development=0.0, foods_nutrition=tofloat(request.form.get('foods_nutrition'),50000)))
    db.session.commit(); flash("Fee Structure Added", "success"); return redirect(url_for('finance_dashboard'))

@app.route('/finance/edit_structure/<int:fsid>', methods=['POST'])
@login_required
@role_required(['finance'])
def edit_fee_structure(fsid):
    fs = FeeStructure.query.get_or_404(fsid); fs.class_level=request.form.get('class_level'); fs.section=request.form.get('section'); fs.tuition=tofloat(request.form.get('tuition'),0); fs.development=0.0; fs.foods_nutrition=tofloat(request.form.get('foods_nutrition'),50000)
    db.session.commit(); flash("Fee Structure Updated", "success"); return redirect(url_for('finance_dashboard'))

@app.route('/finance/save/<int:sid>', methods=['POST'])
@login_required
@role_required(['finance'])
def save_finance(sid):
    student=Student.query.get_or_404(sid)
    if not student.reg_done: flash("Action Denied: Student must be registered by the Registrar first.", "error"); return redirect(url_for('finance_dashboard'))
    fin=FinanceRecord.query.filter_by(student_id=sid).order_by(FinanceRecord.id.desc()).first()
    if not fin: fin=FinanceRecord(student_id=sid); db.session.add(fin)
    fin.tuition_paid=tofloat(request.form.get('tuition'),0)
    fin.foods_nutrition_paid=tofloat(request.form.get('foods_nutrition'),0)
    fin.existing_balance=tofloat(request.form.get('existing_balance'),0)
    student.fin_done=True
    db.session.commit(); update_clearance(sid); flash("Finance Record Saved", "success"); return redirect(url_for('finance_dashboard'))

# ==========================================
# PROCUREMENT (REQUIRES REG + FIN)
# ==========================================
@app.route('/procurement/records')
@login_required
@role_required(['procurement'])
def proc_records():
    return render_template('proc_records.html', students=Student.query.filter_by(reg_done=True, fin_done=True).all())

@app.route('/procurement/uniforms')
@login_required
@role_required(['procurement'])
def proc_uniforms():
    return render_template('proc_uniforms.html', uniforms=UniformType.query.all())

@app.route('/procurement/requirements')
@login_required
@role_required(['procurement'])
def proc_requirements():
    return render_template('proc_requirements.html', requirements=TermRequirement.query.all())

@app.route('/procurement/add_uniform', methods=['POST'])
@login_required
@role_required(['procurement'])
def add_uniform():
    u = UniformType(name=request.form.get('name'), default_qty=int(request.form.get('qty', 1) or 1), level=request.form.get('level'), gender=request.form.get('gender'), is_new_student_default='is_new_default' in request.form)
    db.session.add(u); db.session.commit(); flash("Uniform Type Added", "success"); return redirect(url_for('proc_uniforms'))

@app.route('/procurement/edit_uniform/<int:uid>', methods=['POST'])
@login_required
@role_required(['procurement'])
def edit_uniform(uid):
    u = UniformType.query.get_or_404(uid); u.name=request.form.get('name'); u.default_qty=int(request.form.get('qty',1) or 1); u.level=request.form.get('level'); u.gender=request.form.get('gender'); u.is_new_student_default='is_new_default' in request.form
    db.session.commit(); flash("Uniform Updated", "success"); return redirect(url_for('proc_uniforms'))

@app.route('/procurement/delete_uniform/<int:uid>')
@login_required
@role_required(['procurement'])
def delete_uniform(uid):
    UniformType.query.filter_by(id=uid).delete(); db.session.commit(); flash("Uniform Deleted", "success"); return redirect(url_for('proc_uniforms'))

@app.route('/procurement/add_requirement', methods=['POST'])
@login_required
@role_required(['procurement'])
def add_requirement():
    db.session.add(TermRequirement(class_level=request.form.get('class_level'), item_name=request.form.get('item_name'), cash_alternative=tofloat(request.form.get('cash_alternative'),0))); db.session.commit(); flash("Requirement Added", "success"); return redirect(url_for('proc_requirements'))

@app.route('/procurement/edit_requirement/<int:rid>', methods=['POST'])
@login_required
@role_required(['procurement'])
def edit_requirement(rid):
    r = TermRequirement.query.get_or_404(rid); r.class_level=request.form.get('class_level'); r.item_name=request.form.get('item_name'); r.cash_alternative=tofloat(request.form.get('cash_alternative'),0)
    db.session.commit(); flash("Requirement Updated", "success"); return redirect(url_for('proc_requirements'))

@app.route('/procurement/delete_requirement/<int:rid>')
@login_required
@role_required(['procurement'])
def delete_requirement(rid):
    TermRequirement.query.filter_by(id=rid).delete(); db.session.commit(); flash("Requirement Deleted", "success"); return redirect(url_for('proc_requirements'))

@app.route('/api/uniforms')
@login_required
@role_required(['procurement'])
def get_uniforms():
    level = request.args.get('level', 'O'); gender = request.args.get('gender', 'All')
    uniforms = UniformType.query.filter(or_(UniformType.level == level, UniformType.level == 'All'), or_(UniformType.gender == gender, UniformType.gender == 'All')).all()
    return jsonify({"uniforms": [{"id": u.id, "name": u.name, "default_qty": u.default_qty, "is_new_default": u.is_new_student_default} for u in uniforms]})

@app.route('/api/requirements')
@login_required
@role_required(['procurement'])
def get_requirements():
    reqs = TermRequirement.query.filter_by(class_level=request.args.get('class_level')).all()
    return jsonify({"requirements": [{"id": r.id, "item_name": r.item_name, "cash_alternative": r.cash_alternative} for r in reqs]})

@app.route('/procurement/save/<int:sid>', methods=['POST'])
@login_required
@role_required(['procurement'])
def save_procurement(sid):
    student = Student.query.get_or_404(sid)
    if not (student.reg_done and student.fin_done): flash("Action Denied: Student must complete Registrar and Finance first.", "error"); return redirect(url_for('proc_records'))
    is_new = 'is_new_student' in request.form; class_level = student.stream[:2]; reqs = TermRequirement.query.filter_by(class_level=class_level).all()
    uniforms_data = []; checked_uniforms = request.form.getlist('uniform_id')
    for uid in checked_uniforms: uniforms_data.append({"id": int(uid), "qty": int(request.form.get(f'uniform_qty_{uid}', 1))})
    requirements_data = []; total_cash_for_finance = 0.0
    for req in reqs:
        item_given = f'item_{req.id}' in request.form; cash_paid = f'cash_{req.id}' in request.form
        requirements_data.append({"id": req.id, "name": req.item_name, "item_given": item_given, "cash_paid": cash_paid})
        if cash_paid: total_cash_for_finance += req.cash_alternative
    rec = ProcurementRecord(student_id=sid, items_json=json.dumps({"uniforms": uniforms_data, "requirements": requirements_data}), cash_paid=total_cash_for_finance, is_new_student=is_new)
    db.session.add(rec); student.proc_done = True
    fin = FinanceRecord.query.filter_by(student_id=sid).first()
    if not fin: fin = FinanceRecord(student_id=sid); db.session.add(fin)
    fin.proc_cash_received = total_cash_for_finance
    db.session.commit(); update_clearance(sid); flash(f"Saved! {total_cash_for_finance} UGX synced to Finance.", "success"); return redirect(url_for('proc_records'))

# ==========================================
# MEDICAL (REQUIRES REG + FIN)
# ==========================================
@app.route('/medical/dashboard')
@login_required
@role_required(['medical'])
def medical_dashboard():
    return render_template('medical_dashboard.html', students=Student.query.filter_by(reg_done=True, fin_done=True).all())

@app.route('/medical/save/<int:sid>', methods=['POST'])
@login_required
@role_required(['medical'])
def save_medical(sid):
    student = Student.query.get_or_404(sid)
    if not (student.reg_done and student.fin_done): flash("Action Denied: Student must complete Registrar and Finance first.", "error"); return redirect(url_for('medical_dashboard'))
    complaint = (request.form.get('complaint') or '').strip()
    if not complaint: complaint = f"{student.first_name} is fine with no complication."
    db.session.add(HealthRecord(student_id=sid, complaint=complaint, treatment=request.form.get('treatment'))); student.med_done=True
    db.session.commit(); update_clearance(sid); return redirect(url_for('medical_dashboard'))

# ==========================================
# HOSTEL (REQUIRES REG + FIN)
# ==========================================
@app.route('/hostel/dashboard')
@login_required
@role_required(['hostel'])
def hostel_dashboard():
    user_gender = session.get('gender')
    query = Student.query.filter_by(reg_done=True, fin_done=True)
    if user_gender == 'M': students = query.filter_by(gender='M').order_by(Student.first_name).all()
    elif user_gender == 'F': students = query.filter_by(gender='F').order_by(Student.first_name).all()
    else: students = query.all()
        
    if user_gender == 'M': hostels = Hostel.query.filter(or_(Hostel.gender_type == 'M', Hostel.gender_type == 'B')).all()
    elif user_gender == 'F': hostels = Hostel.query.filter(or_(Hostel.gender_type == 'F', Hostel.gender_type == 'B')).all()
    else: hostels = Hostel.query.all()
    return render_template('hostel_dashboard.html', students=students, hostels=hostels, mattress_classes=MattressClass.query.all(), user_gender=user_gender)

@app.route('/hostel/toggle_mattress_class', methods=['POST'])
@login_required
@role_required(['hostel'])
def toggle_mattress_class():
    class_lvl=request.form.get('class_level'); existing=MattressClass.query.filter_by(class_level=class_lvl).first()
    if existing: db.session.delete(existing)
    else: db.session.add(MattressClass(class_level=class_lvl))
    db.session.commit(); return redirect(url_for('hostel_dashboard'))

@app.route('/hostel/assign/<int:sid>', methods=['POST'])
@login_required
@role_required(['hostel'])
def assign_hostel(sid):
    student = Student.query.get_or_404(sid); user_gender = session.get('gender')
    if not (student.reg_done and student.fin_done): flash("Action Denied: Student must complete Registrar and Finance first.", "error"); return redirect(url_for('hostel_dashboard'))
    if user_gender in ['M', 'F'] and student.gender != user_gender: flash("Access Denied: Gender mismatch.", "error"); return redirect(url_for('hostel_dashboard'))

    student_class = student.stream[:2]; active_mattress_classes = [mc.class_level for mc in MattressClass.query.all()]; is_mattress_class = student_class in active_mattress_classes
    mattress_raw = request.form.get('mattress_number'); mattress_formatted = None
    if mattress_raw and mattress_raw.isdigit():
        mattress_formatted = f"{'HCLV-G' if student.gender=='F' else 'HCLV-B'} {int(mattress_raw):03d}"

    # Server-side validation: mattress classes must supply a numeric mattress number
    if is_mattress_class:
        if not mattress_raw or not mattress_raw.isdigit():
            flash("Mattress number is required and must be digits for this class.", "error")
            return redirect(url_for('hostel_dashboard'))
        
    rec = HostelRecord.query.filter_by(student_id=sid).first()
    if not rec: rec = HostelRecord(student_id=sid); db.session.add(rec)
    rec.hostel_id = request.form.get('hostel_id'); rec.room_name = request.form.get('room_name')
    if is_mattress_class:
        rec.mattress_number = mattress_formatted
        rec.bed_number = None
    else:
        # Non-mattress classes only record hostel and room; clear mattress/bed fields
        rec.bed_number = None
        rec.mattress_number = None
    student.hostel_done = True
    db.session.commit(); update_clearance(sid); flash("Hostel Assigned Successfully", "success"); return redirect(url_for('hostel_dashboard'))

# ==========================================
# FAITH (REQUIRES REG + FIN)
# ==========================================
@app.route('/faith/dashboard')
@login_required
@role_required(['faith'])
def faith_dashboard():
    return render_template('faith_dashboard.html', students=Student.query.filter_by(reg_done=True, fin_done=True).all())

@app.route('/faith/save/<int:sid>', methods=['POST'])
@login_required
@role_required(['faith'])
def save_faith(sid):
    student=Student.query.get_or_404(sid)
    if not (student.reg_done and student.fin_done): flash("Action Denied: Student must complete Registrar and Finance first.", "error"); return redirect(url_for('faith_dashboard'))
    student.religion=request.form.get('religion'); student.faith_done=True; db.session.commit(); update_clearance(sid); return redirect(url_for('faith_dashboard'))

# ==========================================
# STATISTICS (REQUIRES ALL 6 PREVIOUS)
# ==========================================
@app.route('/statistics/dashboard')
@login_required
@role_required(['statistics'])
def statistics_dashboard():
    # Only show students who have completed all 6 previous steps
    students = Student.query.filter(Student.reg_done==True, Student.fin_done==True, Student.med_done==True, Student.proc_done==True, Student.hostel_done==True, Student.faith_done==True).order_by(Student.stream, Student.first_name).all()
    return render_template('statistics_dashboard.html', students=students)

@app.route('/statistics/save/<int:sid>', methods=['POST'])
@login_required
@role_required(['statistics'])
def save_statistics(sid):
    student = Student.query.get_or_404(sid)
    if not all([student.reg_done, student.fin_done, student.med_done, student.proc_done, student.hostel_done, student.faith_done]):
        flash("Action Denied: Student must be cleared by all other offices first.", "error"); return redirect(url_for('statistics_dashboard'))
    student.stat_done = True; db.session.commit(); update_clearance(sid); flash(f"Meal card issued for {student.first_name}. Fully Cleared!", "success"); return redirect(url_for('statistics_dashboard'))

# ==========================================
# POLLING API FOR LIVE UPDATES
# ==========================================
@app.route('/api/poll_students', methods=['GET'])
@login_required
def poll_students():
    """Returns all students with their current status for live dashboard updates."""
    students = Student.query.all()
    data = {
        'timestamp': datetime.utcnow().isoformat(),
        'students': [
            { 'id': s.id, 'first_name': s.first_name, 'last_name': s.last_name, 'other_names': s.other_names, 'stream': s.stream, 'gender': s.gender, 'section': s.section, 'religion': s.religion, 'reg_done': s.reg_done, 'med_done': s.med_done, 'proc_done': s.proc_done, 'fin_done': s.fin_done, 'hostel_done': s.hostel_done, 'faith_done': s.faith_done, 'clearance_status': s.clearance_status }
            for s in students
        ]
    }
    return jsonify(data)

# ==========================================
# PDF EXPORT ROUTES
# ==========================================
@app.route('/registrar/report/pdf')
@login_required
@role_required(['registrar', 'super_admin'])
def registrar_pdf():
    students = Student.query.order_by(Student.stream, Student.first_name).all()
    headers = ['Name', 'Stream', 'Gender', 'Section', 'Reg Status', 'Sign-in Time']
    data = [[f"{s.first_name} {s.last_name}", s.stream, s.gender, s.section, 'Done' if s.reg_done else 'Pending', 
             s.registrar_record.signed_in_time.strftime('%Y-%m-%d %H:%M') if s.registrar_record else 'N/A'] for s in students]
    return generate_pdf_response("Registrar Report", headers, data)

@app.route('/medical/report/pdf')
@login_required
@role_required(['medical', 'super_admin'])
def medical_pdf():
    students = Student.query.filter_by(reg_done=True, fin_done=True).all()
    headers = ['Name', 'Stream', 'Last Complaint', 'Med Status']
    data = [[f"{s.first_name} {s.last_name}", s.stream, 
             (s.health_records[-1].complaint[:50] + '...') if s.health_records else 'No Record', 
             'Done' if s.med_done else 'Pending'] for s in students]
    return generate_pdf_response("Medical Report", headers, data)

@app.route('/procurement/report/pdf')
@login_required
@role_required(['procurement', 'super_admin'])
def procurement_pdf():
    students = Student.query.filter_by(reg_done=True, fin_done=True).all()
    headers = ['Name', 'Stream', 'Items Given', 'Cash Paid (UGX)', 'Proc Status']
    data = [[f"{s.first_name} {s.last_name}", s.stream, 
             ', '.join([u.get('name','') for u in json.loads(s.procurement_records[-1].items_json).get('uniforms',[]) if s.procurement_records]) if s.procurement_records else 'None',
             f"{s.procurement_records[-1].cash_paid:,.0f}" if s.procurement_records else '0',
             'Done' if s.proc_done else 'Pending'] for s in students]
    return generate_pdf_response("Procurement Report", headers, data)

@app.route('/finance/report/pdf')
@login_required
@role_required(['finance', 'super_admin'])
def finance_pdf():
    students = Student.query.filter_by(reg_done=True).all()
    headers = ['Name', 'Stream', 'Tuition Paid', 'Foods Paid', 'Proc Cash', 'Fin Status']
    data = [[f"{s.first_name} {s.last_name}", s.stream, 
             f"{s.finance_records[-1].tuition_paid:,.0f}" if s.finance_records else '0',
             f"{s.finance_records[-1].foods_nutrition_paid:,.0f}" if s.finance_records else '0',
             f"{s.finance_records[-1].proc_cash_received:,.0f}" if s.finance_records else '0',
             'Done' if s.fin_done else 'Pending'] for s in students]
    return generate_pdf_response("Finance Report", headers, data)

@app.route('/hostel/report/pdf')
@login_required
@role_required(['hostel', 'super_admin'])
def hostel_pdf():
    students = Student.query.filter_by(reg_done=True, fin_done=True).all()
    headers = ['Name', 'Stream', 'Hostel', 'Room', 'Bed/Mattress', 'Hostel Status']
    data = [[f"{s.first_name} {s.last_name}", s.stream, 
             s.hostel_record.hostel.name if s.hostel_record and s.hostel_record.hostel else 'None',
             s.hostel_record.room_name if s.hostel_record else 'None',
             s.hostel_record.mattress_number or s.hostel_record.bed_number if s.hostel_record else 'None',
             'Done' if s.hostel_done else 'Pending'] for s in students]
    return generate_pdf_response("Hostel Report", headers, data)

@app.route('/faith/report/pdf')
@login_required
@role_required(['faith', 'super_admin'])
def faith_pdf():
    students = Student.query.filter_by(reg_done=True, fin_done=True).all()
    headers = ['Name', 'Stream', 'Religion', 'Faith Status']
    data = [[f"{s.first_name} {s.last_name}", s.stream, s.religion or 'Not Recorded', 'Done' if s.faith_done else 'Pending'] for s in students]
    return generate_pdf_response("Faith Report", headers, data)

@app.route('/statistics/report/pdf')
@login_required
@role_required(['statistics', 'super_admin'])
def statistics_pdf():
    students = Student.query.filter(Student.reg_done==True, Student.fin_done==True, Student.med_done==True, Student.proc_done==True, Student.hostel_done==True, Student.faith_done==True).all()
    headers = ['Name', 'Stream', 'Meal Card Issued', 'Overall Clearance']
    data = [[f"{s.first_name} {s.last_name}", s.stream, 'Yes' if s.stat_done else 'No', s.clearance_status] for s in students]
    return generate_pdf_response("Statistics Report", headers, data)

# ==========================================
# SUPER ADMIN CUSTOM REPORT
# ==========================================
@app.route('/su/reports')
@login_required
@role_required(['super_admin'])
def su_reports():
    return render_template('su_reports.html')

@app.route('/su/generate_custom_pdf', methods=['POST'])
@login_required
@role_required(['super_admin'])
def generate_custom_pdf():
    students = Student.query.order_by(Student.stream, Student.first_name).all()
    selected_cols = request.form.getlist('cols')
    
    if not selected_cols:
        flash("Please select at least one column for the report.", "error")
        return redirect(url_for('su_reports'))

    headers = []
    if 'name' in selected_cols: headers.append('Name')
    if 'stream' in selected_cols: headers.append('Stream')
    if 'gender' in selected_cols: headers.append('Gender')
    if 'section' in selected_cols: headers.append('Section')
    if 'reg' in selected_cols: headers.append('Registrar')
    if 'fin' in selected_cols: headers.append('Finance')
    if 'med' in selected_cols: headers.append('Medical')
    if 'proc' in selected_cols: headers.append('Procurement')
    if 'hostel' in selected_cols: headers.append('Hostel')
    if 'faith' in selected_cols: headers.append('Faith')
    if 'stat' in selected_cols: headers.append('Statistics')
    if 'clearance' in selected_cols: headers.append('Clearance')

    data = []
    for s in students:
        row = []
        if 'name' in selected_cols: row.append(f"{s.first_name} {s.last_name}")
        if 'stream' in selected_cols: row.append(s.stream)
        if 'gender' in selected_cols: row.append(s.gender)
        if 'section' in selected_cols: row.append(s.section)
        if 'reg' in selected_cols: row.append('Done' if s.reg_done else 'Pending')
        if 'fin' in selected_cols: row.append('Done' if s.fin_done else 'Pending')
        if 'med' in selected_cols: row.append('Done' if s.med_done else 'Pending')
        if 'proc' in selected_cols: row.append('Done' if s.proc_done else 'Pending')
        if 'hostel' in selected_cols: row.append('Done' if s.hostel_done else 'Pending')
        if 'faith' in selected_cols: row.append('Done' if s.faith_done else 'Pending')
        if 'stat' in selected_cols: row.append('Done' if s.stat_done else 'Pending')
        if 'clearance' in selected_cols: row.append(s.clearance_status)
        data.append(row)

    return generate_pdf_response("Super Admin Custom Report", headers, data)

with app.app_context():
    os.makedirs(os.path.join(basedir, 'data'), exist_ok=True); db.create_all()
    if not User.query.filter_by(role='super_admin').first():
        su=User(username='superadmin', role='super_admin', first_name='Super', last_name='Admin', title='Mr.', gender='M'); su.set_password('superadmin123'); db.session.add(su); db.session.commit()

if __name__ == '__main__':
    app.run(debug=True, port=5000)