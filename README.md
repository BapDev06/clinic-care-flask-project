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

    - **Bệnh nhân:** Đăng ký, đăng nhập, xem danh sách bác sĩ, đặt lịch hẹn.
    - **Bác sĩ:** Xem lịch hẹn của mình, **Xác nhận/Từ chối** lịch hẹn, **Tạo Hồ sơ Bệnh án**.
    - **Admin:** Xem tổng quan người dùng và lịch hẹn.

2.  **Quản lý Lịch hẹn:** Quản lý 4 trạng thái: `pending` (chờ), `accepted` (xác nhận), `rejected` (từ chối), và `completed` (hoàn thành sau khi tạo hồ sơ).

3.  **Hồ sơ Bệnh án (Medical Record):** Bác sĩ có thể nhập Chẩn đoán và Phương pháp điều trị cho lịch hẹn đã được xác nhận.

---

## 🛠 HƯỚNG DẪN CÀI ĐẶT VÀ CHẠY DỰ ÁN

Để chạy dự án này trên máy tính cục bộ, làm theo các bước sau:

### 1. Kích hoạt Môi trường Ảo (venv)

```bash
# Di chuyển đến thư mục dự án
cd D:\ClinicCare\ClinicCare

# Kích hoạt môi trường ảo (trên Windows)
.\venv\Scripts\activate
```
