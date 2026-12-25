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
            assert client.get(url, follow_redirects=True).status_code == 200
    assert login('admin').get('/admin').status_code == 200


def test_local_static_files_exist():
    css = open(os.path.join(clinic.app.static_folder, 'css', 'style.css'), encoding='utf-8').read()
    for path in re.findall(r"url\('\.\./([^']+)'\)", css):
        assert os.path.exists(os.path.join(clinic.app.static_folder, path)), path


# ----------------- Hủy lịch -----------------
def set_appointment(ap_id, **values):
    with clinic.app.app_context():
        ap = db.session.get(Appointment, ap_id)
        for key, value in values.items():
            setattr(ap, key, value)
        db.session.commit()


@pytest.mark.parametrize('status', ['pending', 'accepted'])
def test_patient_can_cancel_and_slot_is_released(status):
    patient = login('patient1')
    book(patient)
    ap_id = appointments()[0][0]
    set_appointment(ap_id, status=status)
    assert 'Hủy lịch' in patient.get('/my_appointments').text
    assert 'Đã hủy lịch hẹn' in post(patient, f'/appointment/{ap_id}/cancel').text
    assert appointments()[0][2] == 'cancelled'
    assert 'Đặt lịch thành công' in book(patient).text


@pytest.mark.parametrize('values', [
    {'status': 'completed'}, {'status': 'rejected'}, {'time': '2020-01-01 09:00'},
])
def test_patient_cannot_cancel_finished_or_past(values):
    patient = login('patient1')
    book(patient)
    ap_id = appointments()[0][0]
    set_appointment(ap_id, **values)
    before = appointments()
    assert 'không thể hủy' in post(patient, f'/appointment/{ap_id}/cancel').text
    assert appointments() == before


def test_cancel_is_limited_to_owner_and_admin():
    patient = login('patient1')
    book(patient)
    url = f'/appointment/{appointments()[0][0]}/cancel'
    post(patient, '/register', username='other', password='123', full_name='Người khác')
    assert patient.get(url).status_code == 405
    for client in (clinic.app.test_client(), login('other'), login('dr_vanhung')):
        post(client, url)
    assert appointments()[0][2] == 'pending'
    post(login('admin'), url)
    assert appointments()[0][2] == 'cancelled'


# ----------------- Tìm bác sĩ -----------------
@pytest.mark.parametrize('query, found, missing', [
    ('q=hung', 'Nguyễn Văn Hùng', 'Đỗ Minh Đức'),
    ('q=ĐỨC', 'Đỗ Minh Đức', 'Nguyễn Văn Hùng'),
    ('q=da lieu', 'Lê Ngọc Kiều Trâm', 'Đỗ Minh Đức'),
    ('specialty=Mắt', 'Nguyễn Mai Chi', 'Lê Tuấn Anh'),
])
def test_doctor_search(query, found, missing):
    page = login('patient1').get(f'/doctors?{query}').text
    assert found in page
    assert missing not in page


def test_doctor_search_without_result():
    assert 'Không tìm thấy' in login('patient1').get('/doctors?q=zzz').text


def test_login_returns_to_the_page_the_visitor_wanted():
    client = clinic.app.test_client()
    client.get('/doctors?specialty=Mắt')
    page = post(client, '/login', username='patient1', password='123').text
    assert 'Nguyễn Mai Chi' in page and 'Lê Tuấn Anh' not in page


# ----------------- Admin quản lý lịch hẹn -----------------
def test_admin_filters_appointments():
    patient, admin = login('patient1'), login('admin')
    book(patient, note='ghi-chu-sang')
    book(patient, slot='14:00', note='ghi-chu-chieu')
    set_appointment(appointments()[1][0], status='accepted')

    def shown(query):
        page = admin.get(f'/admin/appointments?{query}').text
        return ('ghi-chu-sang' in page, 'ghi-chu-chieu' in page)

    assert shown('') == (True, True)
    assert shown('status=pending') == (True, False)
    assert shown('status=accepted') == (False, True)
    assert shown(f'date={TOMORROW}') == (True, True)
    assert shown('date=2020-01-01') == (False, False)
    assert shown(f'doctor_id={doctor_id()}') == (True, True)
    assert shown(f'doctor_id={doctor_id("dr_maichi")}') == (False, False)
    assert shown('q=ngo nhat') == (True, True)
    assert shown('q=khongco') == (False, False)
    assert shown('doctor_id=abc&page=999') == (False, False)


def test_admin_list_is_paginated_and_private():
    with clinic.app.app_context():
        patient_id = User.query.filter_by(username='patient1').first().id
        for day in range(1, 26):
            db.session.add(Appointment(patient_id=patient_id, doctor_id=doctor_id(), time=f'2030-01-{day:02d} 09:00'))
        db.session.commit()
    admin = login('admin')
    assert admin.get('/admin/appointments?status=pending').text.count('<strong>09:00') == 20
    assert admin.get('/admin/appointments?status=pending&page=2').text.count('<strong>09:00') == 5
    for username in ('patient1', 'dr_vanhung'):
        assert login(username).get('/admin/appointments').location == '/'


def test_admin_action_keeps_filter_and_ignores_foreign_next():
    patient, admin = login('patient1'), login('admin')
    book(patient)
    book(patient, slot='10:00')
    first, second = (a[0] for a in appointments())
    data = {'csrf_token': token(admin)}
    ok = admin.post(f'/appointment/{first}/action/accept', data={**data, 'next': '/admin/appointments?status=pending'})
    assert ok.location == '/admin/appointments?status=pending'
    bad = admin.post(f'/appointment/{second}/cancel', data={**data, 'next': 'https://evil.example/'})
    assert bad.location == '/admin/appointments'
