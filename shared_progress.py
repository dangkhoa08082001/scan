"""
Shared progress tracker sử dụng file để chia sẻ giữa các process
"""
import json
import time
import threading
from datetime import datetime
from typing import Dict, Optional, List
import os

class SharedProgressTracker:
    """Progress tracker chia sẻ giữa các process qua file"""
    
    def __init__(self, progress_file="progress_status.json"):
        self.progress_file = progress_file
        self.lock = threading.Lock()
        
        # Khởi tạo file nếu chưa có
        self._init_progress_file()
    
    def _init_progress_file(self):
        """Khởi tạo file progress"""
        if not os.path.exists(self.progress_file):
            initial_status = {
                'is_running': False,
                'current_file': '',
                'total_files': 0,
                'completed_files': 0,
                'current_page': 0,
                'total_pages': 0,
                'pages_processed': 0,
                'trademarks_found': 0,
                'logos_detected': 0,
                'start_time': None,
                'current_task': 'Đang chờ...',
                'error_message': '',
                'completion_percentage': 0.0,
                'estimated_time_remaining': 'Không xác định',
                'activity_log': []
            }
            self._write_status(initial_status)
    
    def _read_status(self) -> Dict:
        """Đọc status từ file"""
        try:
            with open(self.progress_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            self._init_progress_file()
            return self._read_status()
    
    def _write_status(self, status: Dict):
        """Ghi status vào file"""
        try:
            with open(self.progress_file, 'w', encoding='utf-8') as f:
                json.dump(status, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Error writing progress file: {e}")
    
    def _add_log(self, message: str, level: str = 'info'):
        """Thêm log vào lịch sử"""
        status = self._read_status()
        
        log_entry = {
            'timestamp': datetime.now().strftime('%H:%M:%S'),
            'message': message,
            'level': level
        }
        
        activity_log = status.get('activity_log', [])
        activity_log.append(log_entry)
        
        # Giới hạn 100 logs
        if len(activity_log) > 100:
            activity_log = activity_log[-100:]
        
        status['activity_log'] = activity_log
        self._write_status(status)
    
    def _update_completion(self, status: Dict):
        """Cập nhật phần trăm hoàn thành"""
        if status['total_files'] == 0:
            return status
        
        # Tính phần trăm dựa trên file và trang
        file_completion = status['completed_files'] / status['total_files']
        
        # Nếu đang xử lý file hiện tại
        if status['total_pages'] > 0:
            current_file_completion = status['pages_processed'] / status['total_pages']
            current_file_weight = 1 / status['total_files']
            file_completion += current_file_completion * current_file_weight
        
        status['completion_percentage'] = min(file_completion * 100, 100.0)
        
        # Tính thời gian còn lại
        if status['start_time'] and status['completion_percentage'] > 0:
            try:
                start_time = datetime.fromisoformat(status['start_time'])
                elapsed = (datetime.now() - start_time).total_seconds()
                if status['completion_percentage'] < 100:
                    estimated_total = elapsed / (status['completion_percentage'] / 100)
                    remaining = estimated_total - elapsed
                    
                    if remaining > 3600:
                        status['estimated_time_remaining'] = f"{int(remaining // 3600)}h {int((remaining % 3600) // 60)}m"
                    elif remaining > 60:
                        status['estimated_time_remaining'] = f"{int(remaining // 60)}m {int(remaining % 60)}s"
                    else:
                        status['estimated_time_remaining'] = f"{int(remaining)}s"
                else:
                    status['estimated_time_remaining'] = "0s"
            except:
                status['estimated_time_remaining'] = "Không xác định"
        
        return status
    
    def start_scan(self, total_files: int):
        """Bắt đầu quá trình quét"""
        with self.lock:
            status = self._read_status()
            status.update({
                'is_running': True,
                'total_files': total_files,
                'completed_files': 0,
                'start_time': datetime.now().isoformat(),
                'current_task': 'Khởi tạo quét...',
                'error_message': '',
                'completion_percentage': 0.0
            })
            self._write_status(status)
            self._add_log('🚀 Bắt đầu quét trademark', 'info')
    
    def start_file(self, filename: str, total_pages: int):
        """Bắt đầu xử lý một file"""
        with self.lock:
            status = self._read_status()
            status.update({
                'current_file': filename,
                'total_pages': total_pages,
                'current_page': 0,
                'pages_processed': 0,
                'current_task': f'Đang xử lý file: {filename}'
            })
            status = self._update_completion(status)
            self._write_status(status)
            self._add_log(f'📁 Bắt đầu xử lý file: {filename} ({total_pages} trang)', 'info')
    
    def update_page(self, page_num: int, trademarks_found: int = 0, logos_detected: int = 0):
        """Cập nhật tiến trình trang hiện tại"""
        with self.lock:
            status = self._read_status()
            status.update({
                'current_page': page_num,
                'pages_processed': status['pages_processed'] + 1,
                'current_task': f'Đang xử lý trang {page_num}/{status["total_pages"]}'
            })
            
            # Cập nhật tổng số trademark và logo
            if trademarks_found > 0:
                status['trademarks_found'] += trademarks_found
                self._add_log(f'🏷️ Tìm thấy {trademarks_found} trademark ở trang {page_num}', 'success')
            
            if logos_detected > 0:
                status['logos_detected'] += logos_detected
                self._add_log(f'🖼️ Phát hiện {logos_detected} logo ở trang {page_num}', 'info')
            
            status = self._update_completion(status)
            self._write_status(status)
    
    def complete_file(self):
        """Hoàn thành xử lý một file"""
        with self.lock:
            status = self._read_status()
            status['completed_files'] += 1
            filename = status['current_file']
            status = self._update_completion(status)
            self._write_status(status)
            self._add_log(f'✅ Hoàn thành file: {filename}', 'success')
    
    def complete_scan(self):
        """Hoàn thành toàn bộ quá trình quét"""
        with self.lock:
            status = self._read_status()
            status.update({
                'is_running': False,
                'current_task': 'Hoàn thành!',
                'completion_percentage': 100.0,
                'estimated_time_remaining': '0 giây'
            })
            self._write_status(status)
            self._add_log('🎉 Hoàn thành quét trademark!', 'success')
    
    def set_error(self, error_message: str):
        """Thiết lập thông báo lỗi"""
        with self.lock:
            status = self._read_status()
            status.update({
                'error_message': error_message,
                'current_task': 'Lỗi xảy ra!'
            })
            self._write_status(status)
            self._add_log(f'❌ Lỗi: {error_message}', 'error')
    
    def get_status(self) -> Dict:
        """Lấy trạng thái hiện tại"""
        return self._read_status()
    
    def get_activity_log(self) -> List[Dict]:
        """Lấy lịch sử hoạt động"""
        status = self._read_status()
        return status.get('activity_log', [])

# Global shared instance
shared_progress = SharedProgressTracker()
