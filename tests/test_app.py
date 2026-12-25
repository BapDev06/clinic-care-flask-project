import os
import re
import sys
import tempfile
from datetime import date, timedelta

import pytest

# Dùng database tạm, phải đặt trước khi import app để không đụng vào dữ liệu thật
_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ['CLINICCARE_DATABASE_URL'] = 'sqlite:///' + os.path.join(_tmp.name, 'test.db').replace('\\', '/')
os.environ['CLINICCARE_SECRET_KEY'] = 'test-key'
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as clinic  # noqa: E402
from models import Appointment, Doctor, MedicalRecord, User, db  # noqa: E402

TOMORROW = (date.today() + timedelta(days=1)).isoformat()


@pytest.fixture(autouse=True)
def fresh_db(monkeypatch):
    # Băm mật khẩu nhẹ để test chạy nhanh
    original = clinic.generate_password_hash
    monkeypatch.setattr(clinic, 'generate_password_hash', lambda p: original(p, method='pbkdf2:sha256:1'))
    with clinic.app.app_context():
        db.drop_all()
        clinic.init_db()
    yield
    with clinic.app.app_context():
        db.session.remove()
        db.engine.dispose()


def token(client):
    """Lấy CSRF token thật từ form đăng nhập."""
    return re.search(r'name="csrf_token" value="([^"]+)"', client.get('/login').text).group(1)


def post(client, url, **data):
    return client.post(url, data={'csrf_token': token(client), **data}, follow_redirects=True)


def login(username):
    client = clinic.app.test_client()
    assert 'Đăng nhập thành công' in post(client, '/login', username=username, password='123').text
    return client


def doctor_id(username='dr_vanhung'):
    with clinic.app.app_context():
        return User.query.filter_by(username=username).first().id


def appointments():
    with clinic.app.app_context():
        return [(a.id, a.time, a.status, a.note) for a in Appointment.query.order_by(Appointment.id)]


def book(client, day=TOMORROW, slot='09:00', note=''):
    return post(client, f'/booking/{doctor_id()}', date=day, time=slot, note=note)


def test_booking_is_saved_and_slot_disappears():
    patient = login('patient1')
    assert 'Đặt lịch thành công' in book(patient, note='Đau đầu').text
    assert [a[1:] for a in appointments()] == [(f'{TOMORROW} 09:00', 'pending', 'Đau đầu')]
    page = patient.get(f'/booking/{doctor_id()}?date={TOMORROW}').text
    assert 'value="09:00"' not in page
    assert 'value="09:30"' in page


def test_same_slot_cannot_be_booked_twice():
    patient = login('patient1')
    book(patient)
    assert 'không còn trống' in book(patient).text
    assert len(appointments()) == 1


def test_database_blocks_race_on_same_slot(monkeypatch):
    patient = login('patient1')
    book(patient)
    # Giả lập hai người cùng thấy khung giờ còn trống
    monkeypatch.setattr(clinic, 'get_available_slots', lambda *a: ['09:00'])
    clinic_page = patient.post(f'/booking/{doctor_id()}',
                               data={'csrf_token': token(patient), 'date': TOMORROW, 'time': '09:00'})
    assert clinic_page.status_code == 302
    assert len(appointments()) == 1


def test_rejected_slot_can_be_booked_again():
    patient, doctor = login('patient1'), login('dr_vanhung')
    book(patient)
    post(doctor, f'/appointment/{appointments()[0][0]}/action/reject')
    assert 'Đặt lịch thành công' in book(patient).text


@pytest.mark.parametrize('day', ['2020-01-01', 'abc', '2026-13-45'])
def test_invalid_dates_are_refused(day):
    patient = login('patient1')
    assert patient.get(f'/booking/{doctor_id()}?date={day}').status_code == 302
    book(patient, day=day)
    assert appointments() == []


@pytest.mark.parametrize('slot', ['', '03:00', '09:15'])
def test_invalid_slots_are_refused(slot):
    book(login('patient1'), slot=slot)
    assert appointments() == []


def test_only_patients_can_book():
    anonymous = clinic.app.test_client()
    assert anonymous.get(f'/booking/{doctor_id()}').location == '/login'
    for client in (anonymous, login('dr_maichi'), login('admin')):
        book(client)
    assert appointments() == []


def test_full_flow_and_completed_appointment_is_locked():
    patient, doctor = login('patient1'), login('dr_vanhung')
    book(patient)
    ap_id = appointments()[0][0]
    assert 'Đã xác nhận' in post(doctor, f'/appointment/{ap_id}/action/accept').text
    post(doctor, f'/record/create/{ap_id}', diagnosis='Cảm cúm', treatment='Nghỉ ngơi')
    assert appointments()[0][2] == 'completed'

    assert 'không thể thay đổi' in post(doctor, f'/appointment/{ap_id}/action/reject').text
    assert appointments()[0][2] == 'completed'

    with clinic.app.app_context():
        record_id = MedicalRecord.query.one().id
    assert 'Cảm cúm' in patient.get(f'/record/view/{record_id}').text
    assert 'Cảm cúm' in login('admin').get(f'/record/view/{record_id}').text
    assert 'Cảm cúm' not in login('dr_maichi').get(f'/record/view/{record_id}', follow_redirects=True).text


def test_status_change_needs_post_csrf_and_the_right_doctor():
    patient, doctor = login('patient1'), login('dr_vanhung')
    book(patient)
    url = f'/appointment/{appointments()[0][0]}/action/accept'
    assert doctor.get(url).status_code == 405
    doctor.post(url)  # thiếu CSRF token
    post(patient, url)
    post(login('dr_maichi'), url)
    assert appointments()[0][2] == 'pending'


def test_register_requires_real_values():
    client = clinic.app.test_client()
    for username, password, name in [('   ', '1', 'A'), ('a', '', 'A'), ('a', '1', '  ')]:
        assert 'nhập đầy đủ' in post(client, '/register', username=username, password=password, full_name=name).text
    assert 'Đăng ký thành công' in post(client, '/register', username=' moi ', password='123', full_name='Mới').text
    login('moi')


def test_admin_can_add_doctor():
    admin = login('admin')
    post(admin, '/admin/doctors/add', username='dr_new', password='123', full_name='Bác sĩ Mới', specialty='Tim mạch')
    with clinic.app.app_context():
        assert db.session.get(Doctor, doctor_id('dr_new')).specialty == 'Tim mạch'


def test_every_page_renders_for_every_role():
    for username in ('admin', 'patient1', 'dr_vanhung'):
        client = login(username)
        for url in ('/', '/doctors', '/my_appointments'):
            assert client.get(url).status_code == 200
    assert login('admin').get('/admin').status_code == 200


def test_local_static_files_exist():
    css = open(os.path.join(clinic.app.static_folder, 'css', 'style.css'), encoding='utf-8').read()
    for path in re.findall(r"url\('\.\./([^']+)'\)", css):
        assert os.path.exists(os.path.join(clinic.app.static_folder, path)), path
