#!/usr/bin/env python3
"""
Simple Checkpoint Manager using Database
Lưu thông tin file và page đã hoàn thành trong database
"""

import os
from typing import Dict, List, Optional
from postgresql_database import PostgreSQLTrademarkDatabase

class CheckpointManager:
    def __init__(self):
        """Initialize checkpoint manager with database connection"""
        self.db = PostgreSQLTrademarkDatabase()
        self.current_file = None
        self.current_page = 0
        self.completed_pages = []
    
    def check_for_resume(self) -> Optional[Dict]:
        """Check if there's a previous scan to resume from"""
        last_position = self.db.get_last_scan_position()
        
        if last_position:
            print(f"\n📂 PHÁT HIỆN TIẾN ĐỘ TRƯỚC:")
            print(f"   📁 File: {os.path.basename(last_position['source_file'])}")
            print(f"   📄 Page cuối: {last_position['current_page'] + 1}")
            print(f"   📊 Trang đã hoàn thành: {len(last_position['completed_pages'])}")
            
            return last_position
        return None
    
    def start_file_scan(self, source_file: str, total_pages: int) -> bool:
        """Start scanning a new file"""
        self.current_file = source_file
        self.current_page = 0
        self.completed_pages = []
        
        # Check if file already has progress
        existing_progress = self.db.get_scan_progress(source_file)
        if existing_progress:
            self.completed_pages = existing_progress['completed_pages']
            self.current_page = existing_progress['current_page']
            
            print(f"📂 Tiếp tục từ file: {os.path.basename(source_file)}")
            print(f"📄 Page cuối đã xử lý: {self.current_page + 1}")
            print(f"📊 Trang đã hoàn thành: {len(self.completed_pages)}")
        
        # Update database
        return self.db.update_scan_progress(
            source_file=source_file,
            current_page=self.current_page,
            total_pages=total_pages,
            completed_pages=self.completed_pages,
            status='in_progress'
        )
    
    def mark_page_completed(self, page_number: int) -> bool:
        """Mark a page as completed"""
        if self.current_file is None:
            return False
        
        # Add to completed pages if not already there
        if page_number not in self.completed_pages:
            self.completed_pages.append(page_number)
            self.completed_pages.sort()
        
        self.current_page = page_number
        
        # Update database
        return self.db.mark_page_completed(self.current_file, page_number)
    
    def get_next_page_to_process(self, total_pages: int) -> Optional[int]:
        """Get the next page to process"""
        if self.current_file is None:
            return 0
        
        # Find the first page that hasn't been completed
        for page in range(total_pages):
            if page not in self.completed_pages:
                return page
        
        return None  # All pages completed
    
    def is_page_completed(self, page_number: int) -> bool:
        """Check if a page has been completed"""
        return page_number in self.completed_pages
    
    def get_pages_to_process(self, total_pages: int) -> List[int]:
        """Get list of pages that need to be processed"""
        pages_to_process = []
        for page in range(total_pages):
            if page not in self.completed_pages:
                pages_to_process.append(page)
        return pages_to_process
    
    def complete_file(self) -> bool:
        """Mark current file as completed"""
        if self.current_file is None:
            return False
        
        return self.db.update_scan_progress(
            source_file=self.current_file,
            current_page=self.current_page,
            total_pages=len(self.completed_pages),
            completed_pages=self.completed_pages,
            status='completed'
        )
    
    def get_progress_summary(self) -> Dict:
        """Get summary of current progress"""
        if self.current_file is None:
            return {}
        
        progress = self.db.get_scan_progress(self.current_file)
        if progress:
            total_pages = progress['total_pages']
            completed_count = len(progress['completed_pages'])
            percentage = (completed_count / total_pages * 100) if total_pages > 0 else 0
            
            return {
                'file': os.path.basename(self.current_file),
                'current_page': progress['current_page'] + 1,
                'total_pages': total_pages,
                'completed_pages': completed_count,
                'percentage': percentage,
                'status': progress['status']
            }
        return {}
    
    def show_all_progress(self):
        """Show all scan progress"""
        all_progress = self.db.get_all_scan_progress()
        
        if not all_progress:
            print("📂 Không có tiến độ quét nào")
            return
        
        print(f"\n📊 TỔNG QUAN TIẾN ĐỘ QUÉT:")
        print("=" * 60)
        
        for progress in all_progress:
            file_name = os.path.basename(progress['source_file'])
            completed_count = len(progress['completed_pages'])
            total_pages = progress['total_pages']
            percentage = (completed_count / total_pages * 100) if total_pages > 0 else 0
            
            print(f"📁 {file_name}")
            print(f"   📄 Trang: {progress['current_page'] + 1}/{total_pages}")
            print(f"   ✅ Hoàn thành: {completed_count}/{total_pages} ({percentage:.1f}%)")
            print(f"   📊 Trạng thái: {progress['status']}")
            print(f"   ⏰ Cập nhật: {progress['last_updated']}")
            print()
    
    def clear_progress(self, source_file: str = None):
        """Clear progress for a file or all files"""
        if source_file:
            self.db.clear_scan_progress(source_file)
        else:
            self.db.clear_scan_progress()
    
    def resume_from_position(self, source_file: str, folder_path: str) -> List[str]:
        """Resume scanning from a specific position"""
        # Get all PDF files in folder
        pdf_files = []
        for file in os.listdir(folder_path):
            if file.lower().endswith('.pdf'):
                pdf_files.append(os.path.join(folder_path, file))
        
        # Find the position of the source file
        try:
            file_index = pdf_files.index(source_file)
            # Return files from this position onwards
            return pdf_files[file_index:]
        except ValueError:
            # File not found, return all files
            return pdf_files 