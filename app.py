from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import os
from datetime import datetime, timedelta, date 

# ======================= KHỞI TẠO APP VÀ DB =======================
app = Flask(__name__)
app.config['SECRET_KEY'] = 'cliniccare-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# ======================= MODELS =======================
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(120))
    role = db.Column(db.String(20), default='patient')

class Doctor(db.Model):
    id = db.Column(db.Integer, db.ForeignKey('user.id'), primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    specialty = db.Column(db.String(120))

class Appointment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id'), nullable=False)
    time = db.Column(db.String(120), nullable=False)
    note = db.Column(db.String(255))
    status = db.Column(db.String(20), default='pending')

    patient = db.relationship('User', backref='appointments', lazy=True, foreign_keys=[patient_id])
    doctor = db.relationship('Doctor', backref='appointments', lazy=True, foreign_keys=[doctor_id])

class MedicalRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey('appointment.id'), unique=True, nullable=False) 
    patient_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id'), nullable=False)
    diagnosis = db.Column(db.Text, nullable=False) 
    treatment = db.Column(db.Text)                
    date_created = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    patient = db.relationship('User', backref='medical_records', lazy=True, foreign_keys=[patient_id])
    doctor = db.relationship('Doctor', backref='records_created', lazy=True, foreign_keys=[doctor_id])


# ======================= INIT DATABASE =======================
def init_db():
    db.create_all()
    
    # 1. Khởi tạo User Admin và Patient
    if not User.query.filter_by(username="admin").first():
        admin = User(username="admin", password=generate_password_hash("123"), full_name="Quản trị viên", role="admin")
        db.session.add(admin)
        
    if not User.query.filter_by(username="patient1").first():
        patient = User(username="patient1", password=generate_password_hash("123"), full_name="Ngô Nhật Tuấn", role="patient")
        db.session.add(patient)

    # 2. KHỞI TẠO CÁC BÁC SĨ (USER VÀ DOCTOR)
    doctors_data = [
        ('dr_vanhung', 'Bác sĩ Nguyễn Văn Hùng', 'Nhi khoa'),
        ('dr_thaonguyen', 'Bác sĩ Nguyễn Thị Thu Thảo', 'Nội tổng quát'),
        ('dr_kiutram', 'Bác sĩ Lê Ngọc Kiều Trâm', 'Da liễu'),
        ('dr_tuananh', 'Bác sĩ Lê Tuấn Anh', 'Răng - Hàm - Mặt'),
        ('dr_nhuquynh', 'Bác sĩ Trần Như Quỳnh', 'Ngoại tổng quát'),
        ('dr_quanghai', 'Bác sĩ Trần Quang Hải', 'Tai Mũi Họng'),
        ('dr_maichi', 'Bác sĩ Nguyễn Mai Chi', 'Mắt'),
        ('dr_vanthanh', 'Bác sĩ Hoàng Văn Thanh', 'Cơ Xương Khớp'),
        ('dr_phuonglinh', 'Bác sĩ Phạm Phương Linh', 'Sản Phụ khoa'),
        ('dr_minhduc', 'Bác sĩ Đỗ Minh Đức', 'Tiêu Hóa')
    ]
    
    for username, full_name, specialty in doctors_data:
        if not User.query.filter_by(username=username).first():
            doctor_user = User(username=username, password=generate_password_hash('123'), full_name=full_name, role='doctor')
            db.session.add(doctor_user)
            db.session.flush() 
            db.session.add(Doctor(id=doctor_user.id, name=full_name, specialty=specialty))

    db.session.commit()
    print("✅ Database initialized! Users and Doctors are ready.")

# ======================= UTILS =======================
# KHỐI NÀY ĐÃ ĐƯỢC DI CHUYỂN LÊN TRƯỚC ROUTES ĐỂ KHẮC PHỤC LỖI NAMERROR

def get_time_slots():
    """Tạo danh sách các khung giờ có sẵn từ 08:00 đến 17:00 (cách nhau 30 phút)."""
    start_time = datetime.strptime("08:00", "%H:%M")
    end_time = datetime.strptime("17:00", "%H:%M")
    slots = []
    current = start_time
    while current <= end_time:
        slots.append(current.strftime("%H:%M"))
        current += timedelta(minutes=30)
    return slots

def current_user():
    uid = session.get('user_id')
    if uid:
        return User.query.get(uid)
    return None

# ======================= ROUTES =======================
@app.route('/')
def home():
    user = current_user()
    return render_template('home.html', user=user)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        fullname = request.form.get('full_name', '')
        if User.query.filter_by(username=username).first():
            flash('Tên đăng nhập đã tồn tại', 'danger')
            return redirect(url_for('register'))
        u = User(username=username, password=generate_password_hash(password),
                 full_name=fullname, role='patient')
        db.session.add(u)
        db.session.commit()
        flash('Đăng ký thành công. Vui lòng đăng nhập.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        u = User.query.filter_by(username=username).first()
        if u and check_password_hash(u.password, password):
            session['user_id'] = u.id
            flash('Đăng nhập thành công', 'success')
            return redirect(url_for('home'))
        flash('Sai tên đăng nhập hoặc mật khẩu', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    flash('Đã đăng xuất', 'info')
    return redirect(url_for('home'))

@app.route('/doctors')
def doctors():
    user = current_user()
    if not user:
        flash('Vui lòng đăng nhập để xem danh sách bác sĩ và đặt lịch.', 'warning')
        return redirect(url_for('login'))
        
    doctors = Doctor.query.all()
    return render_template('doctors.html', doctors=doctors, user=user)

# Trong app.py

@app.route('/booking/<int:doctor_id>', methods=['GET', 'POST'])
def booking(doctor_id):
    user = current_user()
    doctor = Doctor.query.get_or_404(doctor_id)
    
    selected_date_str = request.args.get('date') or request.form.get('date') 
    today_str = date.today().strftime('%Y-%m-%d')

    if not selected_date_str:
        selected_date_str = today_str
    
    all_slots = get_time_slots() 
    date_prefix = selected_date_str
    
    # 🌟 1. LỌC THỜI GIAN TRONG QUÁ KHỨ (NẾU LÀ NGÀY HÔM NAY)
    if selected_date_str == today_str:
        now = datetime.now()
        # Lấy thời gian hiện tại và làm tròn lên 30 phút gần nhất
        current_minute = now.minute
        current_hour = now.hour
        
        # Nếu phút > 30, làm tròn lên giờ tiếp theo (vd: 14:31 -> 15:00)
        if current_minute > 30:
            current_hour += 1
            current_minute = 0
        # Nếu phút <= 30, làm tròn lên 30 (vd: 14:01 -> 14:30)
        elif current_minute > 0:
            current_minute = 30
        
        current_time_str = f"{current_hour:02d}:{current_minute:02d}"

        # Loại bỏ tất cả slot nhỏ hơn hoặc bằng thời gian hiện tại đã làm tròn
        all_slots = [slot for slot in all_slots if slot > current_time_str]


    # 2. LỌC SLOT ĐÃ ĐẶT (Logic cũ, giữ nguyên)
    booked_appointments = Appointment.query.filter(
        Appointment.doctor_id == doctor_id,
        Appointment.status.in_(['pending', 'accepted']),
        Appointment.time.like(f'{date_prefix}%')
    ).all()
    
    booked_slots = [ap.time.split()[-1] for ap in booked_appointments]
    available_slots = [slot for slot in all_slots if slot not in booked_slots]

    # ... (Logic POST request và return render_template giữ nguyên)
    if request.method == 'POST':
        # ... (POST logic) ...
        return redirect(url_for('my_appointments'))
        
    return render_template('booking.html', 
                           doctor=doctor, 
                           user=user, 
                           available_slots=available_slots,
                           selected_date=selected_date_str,
                           today=today_str)

@app.route('/my_appointments')
def my_appointments():
    user = current_user()
    if not user:
        flash('Bạn cần đăng nhập', 'warning')
        return redirect(url_for('login'))
    
    if user.role == 'doctor':
        appts = Appointment.query.filter_by(doctor_id=user.id).order_by(Appointment.time.asc()).all()
    else:
        appts = Appointment.query.filter_by(patient_id=user.id).order_by(Appointment.time.asc()).all()

    for ap in appts:
        # Lấy hồ sơ gần nhất (chỉ cần 1 hồ sơ để xem nút Xem Hồ sơ)
        record = MedicalRecord.query.filter_by(appointment_id=ap.id).first()
        
        ap.has_record = bool(record)
        ap.record_id = record.id if record else None
        
        try:
            dt_obj = datetime.strptime(ap.time, '%Y-%m-%d %H:%M')
            ap.display_time = dt_obj.strftime('%H:%M %d/%m/%Y') 
        except ValueError:
            ap.display_time = ap.time
        
        if user.role == 'doctor':
            ap.patient_info = User.query.get(ap.patient_id)
        else: # patient
            ap.doctor_profile = Doctor.query.get(ap.doctor_id)
            ap.doctor_user = User.query.get(ap.doctor_id)

    return render_template('appointments.html', appts=appts, user=user)

# ================= ADMIN ROUTES =================
@app.route('/admin')
def admin_page():
    user = current_user()
    if not user or user.role != 'admin':
        flash('Không có quyền truy cập', 'danger')
        return redirect(url_for('home'))
        
    users = User.query.all()
    appts = Appointment.query.all()
    doctors = Doctor.query.all()
    user_map = {u.id: u.username for u in users}
    
    return render_template('admin.html', users=users, appts=appts, doctors=doctors, user_map=user_map, user=user)

@app.route('/admin/doctors/add', methods=['POST'])
def admin_add_doctor():
    user = current_user()
    if not user or user.role != 'admin':
        flash('Không có quyền truy cập', 'danger')
        return redirect(url_for('home'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        full_name = request.form['full_name']
        specialty = request.form['specialty']
        
        if User.query.filter_by(username=username).first():
            flash('Tên đăng nhập đã tồn tại', 'danger')
            return redirect(url_for('admin_page'))
        
        try:
            new_user = User(
                username=username,
                password=generate_password_hash(password),
                full_name=full_name,
                role='doctor'
            )
            db.session.add(new_user)
            db.session.flush() 
            user_id = new_user.id 

            new_doctor = Doctor(
                id=user_id,
                name=full_name,
                specialty=specialty
            )
            db.session.add(new_doctor)
            db.session.commit()
            
            flash(f'✅ Đã thêm Bác sĩ {full_name} ({specialty}) thành công!', 'success')
            return redirect(url_for('admin_page'))
        
        except Exception as e:
            db.session.rollback()
            flash(f'Lỗi hệ thống khi thêm bác sĩ: {e}', 'danger')
            return redirect(url_for('admin_page'))
            
    return redirect(url_for('admin_page')) 
# ================= END ADMIN ROUTES =================

@app.route('/appointment/<int:ap_id>/action/<string:act>')
def appointment_action(ap_id, act):
    user = current_user()
    
    if not user or user.role == 'patient':
        flash('Không có quyền thực hiện', 'danger')
        return redirect(url_for('my_appointments')) 
    
    ap = Appointment.query.get_or_404(ap_id)
    if user.role == 'doctor' and ap.doctor_id != user.id:
        flash('Bạn không có quyền quản lý lịch hẹn này.', 'danger')
        return redirect(url_for('my_appointments'))
    
    if act == 'accept':
        ap.status = 'accepted'
        flash('Đã xác nhận lịch hẹn', 'success')
    elif act == 'reject':
        ap.status = 'rejected'
        flash('Đã từ chối lịch hẹn', 'info')
    else:
        flash('Hành động không hợp lệ', 'danger')
        return redirect(url_for('my_appointments'))

    db.session.commit()
    
    if user.role == 'admin':
        return redirect(url_for('admin_page'))
    else:
        return redirect(url_for('my_appointments'))

# ================= MEDICAL RECORD ROUTES =================
@app.route('/record/create/<int:ap_id>', methods=['GET', 'POST'])
def create_medical_record(ap_id):
    user = current_user()
    ap = Appointment.query.get_or_404(ap_id)
    
    if not user or user.role != 'doctor' or ap.doctor_id != user.id:
        flash('Bạn không có quyền truy cập hoặc xử lý lịch hẹn này.', 'danger')
        return redirect(url_for('my_appointments'))
    
    if ap.status != 'accepted':
        flash('Chỉ có thể tạo hồ sơ khi lịch hẹn đã được xác nhận (Accepted).', 'warning')
        return redirect(url_for('my_appointments'))
        
    existing_record = MedicalRecord.query.filter_by(appointment_id=ap_id).first()
    if existing_record:
        flash('Hồ sơ bệnh án cho lịch hẹn này đã được tạo.', 'info')
        return redirect(url_for('view_medical_record', record_id=existing_record.id)) 

    patient = User.query.get(ap.patient_id)
    
    if request.method == 'POST':
        diagnosis = request.form.get('diagnosis')
        treatment = request.form.get('treatment')
        
        if not diagnosis:
            flash('Vui lòng nhập Chẩn đoán.', 'danger')
            # 🌟 KHẮC PHỤC LỖI BUILD ERROR: RENDER LẠI TEMPLATE KHI CÓ LỖI FORM
            return render_template('create_record.html', ap=ap, patient=patient, user=user)

        # KHẮC PHỤC LỖI IntegrityError: Cung cấp appointment_id
        record = MedicalRecord(
            appointment_id=ap_id, 
            patient_id=ap.patient_id,
            doctor_id=user.id,
            diagnosis=diagnosis,
            treatment=treatment
        )
        db.session.add(record)
        
        ap.status = 'completed'
        
        db.session.commit()
        flash('✅ Hồ sơ bệnh án đã được tạo thành công!', 'success')
        return redirect(url_for('my_appointments'))
        
    return render_template('create_record.html', ap=ap, patient=patient, user=user)

@app.route('/record/view/<int:record_id>')
def view_medical_record(record_id):
    user = current_user()
    if not user:
        flash('Bạn cần đăng nhập.', 'warning')
        return redirect(url_for('login'))

    record = MedicalRecord.query.get_or_404(record_id)
    doctor_info = User.query.get(record.doctor_id)

    is_patient = user.id == record.patient_id and user.role == 'patient'
    is_doctor = user.id == record.doctor_id and user.role == 'doctor'
    is_admin = user.role == 'admin'

    if not (is_patient or is_doctor or is_admin):
        flash('Không có quyền xem hồ sơ này.', 'danger')
        return redirect(url_for('home'))
        
    return render_template('view_record.html', record=record, doctor_info=doctor_info, user=user)

# ======================= RUN APP =======================
if __name__ == "__main__":
    with app.app_context():
        init_db()
    app.run(debug=True, use_reloader=False)