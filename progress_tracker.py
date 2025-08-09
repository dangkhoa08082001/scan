import threading
import time
from datetime import datetime
from typing import Dict, Optional, List
import json

class ProgressTracker:
    """Class đơn giản để theo dõi tiến trình quét trademark"""
    
    def __init__(self):
        self.lock = threading.Lock()
        self.current_status = {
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
            'estimated_time_remaining': 'Không xác định'
        }
        
        # Lịch sử hoạt động
        self.activity_log = []
        self.max_log_entries = 100
        
    def start_scan(self, total_files: int):
        """Bắt đầu quá trình quét"""
        with self.lock:
            self.current_status.update({
                'is_running': True,
                'total_files': total_files,
                'completed_files': 0,
                'start_time': datetime.now(),
                'current_task': 'Khởi tạo quét...',
                'error_message': '',
                'completion_percentage': 0.0
            })
            self._add_log('🚀 Bắt đầu quét trademark', 'info')
    
    def start_file(self, filename: str, total_pages: int):
        """Bắt đầu xử lý một file"""
        with self.lock:
            self.current_status.update({
                'current_file': filename,
                'total_pages': total_pages,
                'current_page': 0,
                'pages_processed': 0,
                'current_task': f'Đang xử lý file: {filename}'
            })
            self._add_log(f'📁 Bắt đầu xử lý file: {filename} ({total_pages} trang)', 'info')
            self._update_completion()
    
    def update_page(self, page_num: int, trademarks_found: int = 0, logos_detected: int = 0):
        """Cập nhật tiến trình trang hiện tại"""
        with self.lock:
            self.current_status.update({
                'current_page': page_num,
                'pages_processed': self.current_status['pages_processed'] + 1,
                'current_task': f'Đang xử lý trang {page_num}/{self.current_status["total_pages"]}'
            })
            
            # Cập nhật tổng số trademark và logo
            if trademarks_found > 0:
                self.current_status['trademarks_found'] += trademarks_found
                self._add_log(f'🏷️ Tìm thấy {trademarks_found} trademark ở trang {page_num}', 'success')
            
            if logos_detected > 0:
                self.current_status['logos_detected'] += logos_detected
                self._add_log(f'🖼️ Phát hiện {logos_detected} logo ở trang {page_num}', 'info')
            
            self._update_completion()
    
    def complete_file(self):
        """Hoàn thành xử lý một file"""
        with self.lock:
            self.current_status['completed_files'] += 1
            filename = self.current_status['current_file']
            self._add_log(f'✅ Hoàn thành file: {filename}', 'success')
            self._update_completion()
    
    def complete_scan(self):
        """Hoàn thành toàn bộ quá trình quét"""
        with self.lock:
            self.current_status.update({
                'is_running': False,
                'current_task': 'Hoàn thành!',
                'completion_percentage': 100.0,
                'estimated_time_remaining': '0 giây'
            })
            self._add_log('🎉 Hoàn thành quét trademark!', 'success')
    
    def set_error(self, error_message: str):
        """Thiết lập thông báo lỗi"""
        with self.lock:
            self.current_status.update({
                'error_message': error_message,
                'current_task': 'Lỗi xảy ra!'
            })
            self._add_log(f'❌ Lỗi: {error_message}', 'error')
    
    def get_status(self) -> Dict:
        """Lấy trạng thái hiện tại"""
        with self.lock:
            status = self.current_status.copy()
            # Convert datetime to string for JSON serialization
            if status.get('start_time'):
                status['start_time'] = status['start_time'].isoformat()
            return status
    
    def get_activity_log(self) -> List[Dict]:
        """Lấy lịch sử hoạt động"""
        with self.lock:
            return self.activity_log.copy()
    
    def _add_log(self, message: str, level: str = 'info'):
        """Thêm log vào lịch sử"""
        log_entry = {
            'timestamp': datetime.now().strftime('%H:%M:%S'),
            'message': message,
            'level': level
        }
        
        self.activity_log.append(log_entry)
        
        # Giới hạn số lượng log
        if len(self.activity_log) > self.max_log_entries:
            self.activity_log = self.activity_log[-self.max_log_entries:]
    
    def _update_completion(self):
        """Cập nhật phần trăm hoàn thành và thời gian còn lại"""
        if self.current_status['total_files'] == 0:
            return
        
        # Tính phần trăm dựa trên file và trang
        file_completion = self.current_status['completed_files'] / self.current_status['total_files']
        
        # Nếu đang xử lý file hiện tại
        if self.current_status['total_pages'] > 0:
            current_file_completion = self.current_status['pages_processed'] / self.current_status['total_pages']
            current_file_weight = 1 / self.current_status['total_files']
            file_completion += current_file_completion * current_file_weight
        
        self.current_status['completion_percentage'] = min(file_completion * 100, 100.0)
        
        # Tính thời gian còn lại
        if self.current_status['start_time'] and self.current_status['completion_percentage'] > 0:
            elapsed = (datetime.now() - self.current_status['start_time']).total_seconds()
            if self.current_status['completion_percentage'] < 100:
                estimated_total = elapsed / (self.current_status['completion_percentage'] / 100)
                remaining = estimated_total - elapsed
                
                if remaining > 3600:
                    self.current_status['estimated_time_remaining'] = f"{int(remaining // 3600)}h {int((remaining % 3600) // 60)}m"
                elif remaining > 60:
                    self.current_status['estimated_time_remaining'] = f"{int(remaining // 60)}m {int(remaining % 60)}s"
                else:
                    self.current_status['estimated_time_remaining'] = f"{int(remaining)}s"
            else:
                self.current_status['estimated_time_remaining'] = "0s"

# Global instance
progress_tracker = ProgressTracker()
