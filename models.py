from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

STATUS_LABELS = {
    'pending': 'Chờ xác nhận',
    'accepted': 'Đã xác nhận',
    'completed': 'Đã khám',
    'rejected': 'Bị từ chối',
    'cancelled': 'Đã hủy',
}
# Lịch còn hiệu lực, đang giữ khung giờ của bác sĩ
ACTIVE_STATUSES = ('pending', 'accepted')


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
    time = db.Column(db.String(120), nullable=False)  # Định dạng 'YYYY-MM-DD HH:MM'
    note = db.Column(db.String(255))
    status = db.Column(db.String(20), default='pending')

    patient = db.relationship('User', backref='appointments', lazy=True, foreign_keys=[patient_id])
    doctor = db.relationship('Doctor', backref='appointments', lazy=True, foreign_keys=[doctor_id])

    @property
    def starts_at(self):
        return datetime.strptime(self.time, '%Y-%m-%d %H:%M')

    @property
    def is_active(self):
        return self.status in ACTIVE_STATUSES

    @property
    def is_past(self):
        return self.starts_at <= datetime.now()


# Chặn đặt trùng ở mức database: mỗi khung giờ của một bác sĩ chỉ có 1 lịch còn hiệu lực
db.Index(
    'uq_active_appointment_slot',
    Appointment.doctor_id,
    Appointment.time,
    unique=True,
    sqlite_where=Appointment.status.in_(ACTIVE_STATUSES),
)


class MedicalRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey('appointment.id'), unique=True, nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id'), nullable=False)
    diagnosis = db.Column(db.Text, nullable=False)
    treatment = db.Column(db.Text)
    date_created = db.Column(db.DateTime, default=datetime.now)  # Giờ địa phương

    appointment = db.relationship('Appointment', backref=db.backref('record', uselist=False))
    patient = db.relationship('User', backref='medical_records', lazy=True, foreign_keys=[patient_id])
    doctor = db.relationship('Doctor', backref='records_created', lazy=True, foreign_keys=[doctor_id])
