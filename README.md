# 🏥 HỆ THỐNG QUẢN LÝ KHÁM BỆNH CLINICCARE

Hệ thống được phát triển như một Bài tập lớn môn Mã nguồn mở, nhằm mục đích mô phỏng quy trình quản lý lịch hẹn, bệnh nhân, bác sĩ và lưu trữ hồ sơ bệnh án điện tử cơ bản.

---

## 💻 CÔNG NGHỆ MÃ NGUỒN MỞ SỬ DỤNG

Dự án được xây dựng hoàn toàn trên các công nghệ Mã nguồn mở (Open Source):

- **Ngôn ngữ:** Python 3.x
- **Framework Web:** Flask
- **Database:** SQLite (quản lý qua Flask-SQLAlchemy)
- **Template Engine:** Jinja2
- **Bảo mật:** Werkzeug Security (cho mã hóa mật khẩu)
- **Giao diện:** Bootstrap (cho styling CSS/JS)

---

## ✨ TÍNH NĂNG CHÍNH

1.  **Hệ thống Phân quyền (Role-Based Access Control):**

    - **Bệnh nhân:** Đăng ký, đăng nhập, tìm bác sĩ theo tên hoặc chuyên khoa, đặt lịch, **hủy lịch** trước giờ khám, xem hồ sơ bệnh án.
    - **Bác sĩ:** Xem lịch hẹn của mình, **Xác nhận/Từ chối** lịch hẹn, **Tạo Hồ sơ Bệnh án**.
    - **Admin:** Xem số liệu tổng quan, thêm bác sĩ, **quản lý toàn bộ lịch hẹn** (lọc theo trạng thái, bác sĩ, ngày, bệnh nhân; xác nhận, từ chối, hủy).

2.  **Quản lý Lịch hẹn:** 5 trạng thái: `pending` (chờ), `accepted` (xác nhận), `rejected` (từ chối), `completed` (hoàn thành sau khi tạo hồ sơ) và `cancelled` (đã hủy). Mỗi khung giờ của bác sĩ chỉ nhận một lịch còn hiệu lực.

3.  **Hồ sơ Bệnh án (Medical Record):** Bác sĩ có thể nhập Chẩn đoán và Phương pháp điều trị cho lịch hẹn đã được xác nhận.

---

## 🛠 HƯỚNG DẪN CÀI ĐẶT VÀ CHẠY DỰ ÁN

Để chạy dự án này trên máy tính cục bộ, làm theo các bước sau:

### 1. Tạo và kích hoạt Môi trường Ảo (venv)

```bash
# Chạy trong thư mục dự án (thư mục chứa app.py)
python -m venv venv

# Kích hoạt môi trường ảo (trên Windows)
.\venv\Scripts\activate
```

> Nếu đổi tên hoặc di chuyển thư mục dự án, hãy xóa `venv` và tạo lại.

### 2. Cài thư viện và chạy

```bash
pip install -r requirements.txt
python app.py
```

Mở http://127.0.0.1:5000. Lần chạy đầu tự tạo `instance/database.db` kèm dữ liệu mẫu.
Tài khoản mẫu (mật khẩu `123`): `admin`, `patient1`, `dr_vanhung`.

Có thể đặt biến môi trường `CLINICCARE_SECRET_KEY`; nếu không, ứng dụng tự sinh khóa và lưu ở `instance/secret_key`.

### 3. Chạy kiểm thử

```bash
python -m pytest
```
