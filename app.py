from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_wtf.csrf import CSRFProtect, CSRFError
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash
import os
import secrets
from datetime import datetime, timedelta, date

from models import db, User, Doctor, Appointment, MedicalRecord


# ======================= KHỞI TẠO APP VÀ DB =======================
def load_secret_key(instance_path):
    """Lấy khóa từ biến môi trường CLINICCARE_SECRET_KEY, nếu không có thì tự sinh và lưu vào instance/."""
    key = os.environ.get('CLINICCARE_SECRET_KEY')
    if key:
        return key

    path = os.path.join(instance_path, 'secret_key')
    if not os.path.exists(path):
        os.makedirs(instance_path, exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(secrets.token_hex(32))
    with open(path, encoding='utf-8') as f:
        return f.read().strip()


app = Flask(__name__)
app.config['SECRET_KEY'] = load_secret_key(app.instance_path)
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('CLINICCARE_DATABASE_URL', 'sqlite:///database.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)
csrf = CSRFProtect(app)


@app.errorhandler(CSRFError)
def handle_csrf_error(e):
    flash('Phiên làm việc đã hết hạn, vui lòng thử lại.', 'warning')
    return redirect(url_for('home'))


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
    print("Database initialized! Users and Doctors are ready.")

# ======================= UTILS =======================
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

def get_available_slots(doctor_id, day):
    """Các khung giờ còn trống của bác sĩ trong ngày `day` (bỏ giờ đã qua và giờ đã đặt)."""
    slots = get_time_slots()

    if day < date.today():
        return []

    if day == date.today():
        # Làm tròn giờ hiện tại lên mốc 30 phút, chỉ giữ các khung giờ sau mốc đó
        now = datetime.now()
        hour, minute = now.hour, now.minute
        if minute > 30:
            hour, minute = hour + 1, 0
        elif minute > 0:
            minute = 30
        cutoff = f"{hour:02d}:{minute:02d}"
        slots = [slot for slot in slots if slot > cutoff]

    booked = Appointment.query.filter(
        Appointment.doctor_id == doctor_id,
        Appointment.status.in_(['pending', 'accepted']),
        Appointment.time.like(f'{day.isoformat()}%')
    ).all()
    booked_slots = {ap.time.split()[-1] for ap in booked}
    return [slot for slot in slots if slot not in booked_slots]

def current_user():
    uid = session.get('user_id')
    if uid:
        return db.session.get(User, uid)
    return None

# ======================= ROUTES =======================
@app.route('/')
def home():
    user = current_user()
    return render_template('home.html', user=user)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        fullname = request.form['full_name'].strip()
        if not username or not password or not fullname:
            flash('Vui lòng nhập đầy đủ họ tên, tên đăng nhập và mật khẩu.', 'danger')
            return redirect(url_for('register'))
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
        username = request.form['username'].strip()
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

@app.route('/booking/<int:doctor_id>', methods=['GET', 'POST'])
def booking(doctor_id):
    user = current_user()
    if not user:
        flash('Bạn cần đăng nhập để đặt lịch', 'warning')
        return redirect(url_for('login'))
    if user.role != 'patient':
        flash('Chỉ tài khoản bệnh nhân mới đặt được lịch khám.', 'warning')
        return redirect(url_for('doctors'))

    doctor = db.get_or_404(Doctor, doctor_id)

    # request.values gồm cả query string (?date=...) và dữ liệu form
    date_str = request.values.get('date')
    try:
        selected_date = datetime.strptime(date_str, '%Y-%m-%d').date() if date_str else date.today()
    except ValueError:
        flash('Ngày khám không hợp lệ.', 'danger')
        return redirect(url_for('booking', doctor_id=doctor.id))
    if selected_date < date.today():
        flash('Không thể đặt lịch cho ngày trong quá khứ.', 'danger')
        return redirect(url_for('booking', doctor_id=doctor.id))

    available_slots = get_available_slots(doctor.id, selected_date)

    if request.method == 'POST':
        slot = request.form.get('time', '')
        slot_taken = slot not in available_slots

        if not slot_taken:
            db.session.add(Appointment(
                patient_id=user.id,
                doctor_id=doctor.id,
                time=f'{selected_date.isoformat()} {slot}',
                note=request.form.get('note', '').strip()[:255],
                status='pending'
            ))
            try:
                db.session.commit()
            except IntegrityError:
                # Có người khác vừa đặt đúng khung giờ này
                db.session.rollback()
                slot_taken = True

        if slot_taken:
            flash('Khung giờ này không còn trống, vui lòng chọn giờ khác.', 'danger')
            return redirect(url_for('booking', doctor_id=doctor_id, date=selected_date.isoformat()))

        flash('Đặt lịch thành công, vui lòng chờ bác sĩ xác nhận.', 'success')
        return redirect(url_for('my_appointments'))

    return render_template('booking.html',
                           doctor=doctor,
                           user=user,
                           available_slots=available_slots,
                           selected_date=selected_date.isoformat(),
                           today=date.today().isoformat())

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
            ap.patient_info = db.session.get(User, ap.patient_id)
        else: # patient
            ap.doctor_profile = db.session.get(Doctor, ap.doctor_id)
            ap.doctor_user = db.session.get(User, ap.doctor_id)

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
        username = request.form['username'].strip()
        password = request.form['password']
        full_name = request.form['full_name'].strip()
        specialty = request.form['specialty'].strip()

        if not username or not password or not full_name or not specialty:
            flash('Vui lòng nhập đầy đủ thông tin bác sĩ.', 'danger')
            return redirect(url_for('admin_page'))
        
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

@app.route('/appointment/<int:ap_id>/action/<string:act>', methods=['POST'])
def appointment_action(ap_id, act):
    user = current_user()
    
    if not user or user.role == 'patient':
        flash('Không có quyền thực hiện', 'danger')
        return redirect(url_for('my_appointments')) 
    
    ap = db.get_or_404(Appointment, ap_id)
    if user.role == 'doctor' and ap.doctor_id != user.id:
        flash('Bạn không có quyền quản lý lịch hẹn này.', 'danger')
        return redirect(url_for('my_appointments'))
    
    if ap.status != 'pending':
        flash('Lịch hẹn này đã được xử lý, không thể thay đổi.', 'warning')
        return redirect(url_for('admin_page' if user.role == 'admin' else 'my_appointments'))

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
    ap = db.get_or_404(Appointment, ap_id)
    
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

    patient = db.session.get(User, ap.patient_id)
    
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

    record = db.get_or_404(MedicalRecord, record_id)
    doctor_info = db.session.get(User, record.doctor_id)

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
