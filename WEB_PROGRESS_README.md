# Web Progress Tracker - Theo dõi tiến trình quét trademark

Công cụ web đơn giản để theo dõi tiến trình quét trademark real-time.

## 🚀 Cách sử dụng

### 1. Khởi động Web Server

```bash
python start_web.py
```

Sau khi chạy, mở trình duyệt và truy cập: http://localhost:5000

### 2. Chạy quét trademark (trong terminal khác)

```bash
python main.py
```

### 3. Theo dõi tiến trình

Trên web interface bạn sẽ thấy:

- **Trạng thái hiện tại**: Đang chạy hay đã dừng
- **Thanh tiến trình**: Phần trăm hoàn thành
- **Thống kê realtime**:
  - Files đã hoàn thành / tổng files
  - Trang hiện tại / tổng trang
  - Số trademark tìm thấy
  - Số logo phát hiện
- **Thời gian còn lại ước tính**
- **Lịch sử hoạt động**: Log các sự kiện quan trọng

## 📱 Giao diện

- **Responsive design**: Hoạt động tốt trên máy tính và điện thoại
- **Real-time updates**: Cập nhật tự động mỗi giây qua WebSocket
- **Thiết kế đơn giản**: Dễ nhìn, dễ hiểu

## 🔧 Yêu cầu

Các package đã có sẵn trong requirements.txt:
- Flask
- Flask-SocketIO
- python-socketio
- eventlet

## ⚠️ Lưu ý

1. **Web server chỉ để theo dõi**: Không thể điều khiển quá trình quét từ web
2. **Chạy song song**: Web server và quét trademark phải chạy đồng thời
3. **Port 5000**: Đảm bảo port 5000 không bị chiếm dụng
4. **Local only**: Chỉ truy cập được từ máy local (localhost)

## 🎯 Tính năng

✅ Theo dõi tiến trình real-time  
✅ Thống kê chi tiết  
✅ Ước tính thời gian còn lại  
✅ Lịch sử hoạt động  
✅ Responsive design  
✅ Cập nhật tự động  

---

**Đơn giản và hiệu quả - chỉ cần chạy và theo dõi!** 🎉
