# Trademark Scanner - Portable Version

## 📁 Các File Trong Package

### 🔧 Core Files
- **`main.py`** - Chương trình chính để quét trademark từ PDF
- **`migrate_database.py`** - Setup database và tạo cấu trúc bảng
- **`config.py`** - Cấu hình kết nối database

### 🗄️ Database Support
- **`postgresql_database.py`** - Class quản lý PostgreSQL
- **`checkpoint_manager.py`** - Quản lý checkpoint khi quét

### 🤖 AI Model
- **`yolov8n.pt`** - YOLO model để detect logo

### 📦 Dependencies
- **`requirements.txt`** - Danh sách thư viện cần cài

## 🚀 Cách Sử Dụng

### Bước 1: Cài Dependencies
```bash
pip install -r requirements.txt
```

### Bước 2: Cấu Hình Database
Sửa file `config.py`:
```python
DB_HOST = 'your_host'           # Địa chỉ PostgreSQL server
DB_PORT = 5432                  # Port (thường là 5432)
DB_NAME = 'trademark_scanner_db' # Tên database
DB_USER = 'your_username'       # Username
DB_PASSWORD = 'your_password'   # Password
```

### Bước 3: Setup Database
```bash
python migrate_database.py
```
Script sẽ:
- Tạo database nếu chưa có
- Tạo tất cả bảng cần thiết
- Tạo indexes tối ưu

### Bước 4: Quét Trademark
```bash
python main.py
```
Nhập đường dẫn folder chứa PDF và chờ kết quả.

## 📊 Database Structure

### Bảng `trademarks`
Lưu thông tin nhãn hiệu với 25+ cột có tên rõ ràng:
- `registration_certificate_number` - Số giấy chứng nhận
- `application_number` - Số đơn
- `nice_classification` - Phân loại quốc tế
- `applicant_info` - Thông tin người nộp đơn
- ...và nhiều cột khác

### Bảng `logos`
Lưu thông tin logos đã extract:
- Tọa độ, kích thước
- Đường dẫn file
- Metadata

### Bảng `scan_progress`  
Lưu checkpoint để tiếp tục quét:
- File đang quét
- Trang đã hoàn thành
- Trạng thái

## 🔧 Dependencies Chính

- **PostgreSQL** - Database
- **OpenCV** - Xử lý ảnh
- **PaddleOCR/Tesseract** - OCR text
- **YOLO (Ultralytics)** - Detect logo
- **PyMuPDF** - Đọc PDF
- **Pillow** - Xử lý ảnh

## 📝 Lưu Ý

- **PostgreSQL** phải được cài và chạy trước
- **Tesseract OCR** cần được cài riêng (không qua pip)
- File PDF input càng rõ nét thì kết quả OCR càng tốt
- Máy có GPU sẽ chạy nhanh hơn (YOLO + OCR)

## 🎯 Output

Kết quả được lưu vào database PostgreSQL, có thể:
- Query SQL để phân tích
- Export ra Excel/CSV
- Tích hợp với hệ thống khác

## 📞 Support

Nếu có lỗi, kiểm tra:
1. PostgreSQL có chạy không
2. Config.py có đúng không  
3. Dependencies đã đủ chưa
4. Quyền ghi file/folder

Package này portable và có thể chạy trên bất kỳ máy nào có Python + PostgreSQL!

