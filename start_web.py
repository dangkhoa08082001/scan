#!/usr/bin/env python3
"""
Script để chạy web server theo dõi tiến trình trademark scanner
"""

import threading
import time
import sys
import os
from web_progress import run_web_server

def main():
    """Chạy web server để theo dõi tiến trình"""
    print("🌐 Đang khởi động web server theo dõi tiến trình...")
    print("📋 Chức năng:")
    print("   - Theo dõi tiến trình quét trademark real-time")
    print("   - Hiển thị số lượng file, trang đã xử lý")
    print("   - Thống kê trademark và logo tìm thấy")
    print("   - Lịch sử hoạt động chi tiết")
    print()
    
    # Cấu hình server
    host = 'localhost'
    port = 5000
    
    print(f"🔧 Cấu hình server:")
    print(f"   Host: {host}")
    print(f"   Port: {port}")
    print(f"   URL: http://{host}:{port}")
    print()
    
    print("⚠️  LƯU Ý:")
    print("   - Web server này chỉ để theo dõi tiến trình")
    print("   - Để quét trademark, chạy main.py trong terminal khác")
    print("   - Bạn có thể mở http://localhost:5000 trong trình duyệt")
    print()
    
    try:
        print("🚀 Đang khởi động web server...")
        run_web_server(host=host, port=port, debug=False)
    except KeyboardInterrupt:
        print("\n✅ Web server đã dừng")
    except Exception as e:
        print(f"\n❌ Lỗi khởi động web server: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
