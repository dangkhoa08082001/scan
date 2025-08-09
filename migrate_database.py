#!/usr/bin/env python3
"""
Database Setup Script - Tạo toàn bộ cấu trúc database mới
Chỉ cần sửa config.py và chạy script này để có database đầy đủ
"""

import psycopg2
from config import DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD

def get_connection(database_name=None):
    """Kết nối đến database"""
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            database=database_name or DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD
        )
        return conn
    except Exception as e:
        print(f"❌ Lỗi kết nối database: {e}")
        print(f"📋 Kiểm tra config.py:")
        print(f"   Host: {DB_HOST}")
        print(f"   Port: {DB_PORT}")
        print(f"   Database: {database_name or DB_NAME}")
        print(f"   User: {DB_USER}")
        return None

def setup_database():
    """Tạo database mới nếu chưa có"""
    # Đề xuất tên database mới
    new_db_name = "trademark_scanner_db"
    
    print(f"🔍 Kiểm tra database '{DB_NAME}'...")
    
    # Thử kết nối đến database hiện tại
    conn = get_connection()
    if conn:
        print(f"✅ Database '{DB_NAME}' đã tồn tại")
        conn.close()
        return True
    
    # Nếu không kết nối được, thử tạo database mới
    print(f"⚠️ Database '{DB_NAME}' không tồn tại hoặc không kết nối được")
    print(f"🔧 Đề xuất tạo database mới: '{new_db_name}'")
    
    choice = input("❓ Bạn muốn:\n   1. Tiếp tục với database hiện tại\n   2. Tạo database mới với tên đề xuất\n   3. Nhập tên database khác\n   Chọn (1/2/3): ").strip()
    
    if choice == '2':
        return create_new_database(new_db_name)
    elif choice == '3':
        custom_name = input("📝 Nhập tên database mới: ").strip()
        if custom_name:
            return create_new_database(custom_name)
        else:
            print("❌ Tên database không hợp lệ")
            return False
    else:
        # Tiếp tục với database hiện tại
        return True

def create_new_database(new_db_name):
    """Tạo database mới"""
    try:
        print(f"🔧 Tạo database '{new_db_name}'...")
        
        # Kết nối đến postgres database để tạo database mới
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            database='postgres',  # Default PostgreSQL database
            user=DB_USER,
            password=DB_PASSWORD
        )
        conn.autocommit = True
        cursor = conn.cursor()
        
        # Kiểm tra database đã tồn tại chưa
        cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (new_db_name,))
        if cursor.fetchone():
            print(f"⚠️ Database '{new_db_name}' đã tồn tại")
        else:
            # Tạo database mới
            cursor.execute(f'CREATE DATABASE "{new_db_name}"')
            print(f"✅ Database '{new_db_name}' đã được tạo")
        
        cursor.close()
        conn.close()
        
        # Cập nhật config để sử dụng database mới
        print(f"📝 Vui lòng cập nhật config.py:")
        print(f"   DB_NAME = '{new_db_name}'")
        print("")
        
        # Hỏi có muốn tiếp tục không
        cont = input("❓ Tiếp tục tạo bảng trong database mới? (y/N): ").strip().lower()
        if cont == 'y':
            # Cập nhật tạm thời DB_NAME cho session này
            global DB_NAME
            DB_NAME = new_db_name
            return True
        else:
            print("⏸️ Vui lòng cập nhật config.py và chạy lại script")
            return False
            
    except Exception as e:
        print(f"❌ Lỗi tạo database: {e}")
        return False

def create_complete_database():
    """Tạo toàn bộ cấu trúc database"""
    conn = get_connection()
    if not conn:
        return False
    
    cursor = conn.cursor()
    
    try:
        print("🔄 Tạo toàn bộ cấu trúc database...")
        
        # Xóa tất cả bảng cũ nếu có
        print("🗑️ Xóa bảng cũ (nếu có)...")
        cursor.execute("DROP TABLE IF EXISTS scan_progress CASCADE")
        cursor.execute("DROP TABLE IF EXISTS logos CASCADE")
        cursor.execute("DROP TABLE IF EXISTS trademarks CASCADE")
        
        # 1. Tạo bảng TRADEMARKS với cấu trúc mới
        print("📋 Tạo bảng trademarks...")
        cursor.execute('''
            CREATE TABLE trademarks (
                id SERIAL PRIMARY KEY,
                
                -- Certificate and Registration Numbers
                registration_certificate_number TEXT,  -- Số giấy chứng nhận đăng ký nhãn hiệu
                madrid_international_number TEXT,      -- Số đăng bạ quốc tế theo Thỏa ước Madrid
                application_number TEXT,               -- Số đơn
                
                -- Dates
                expiry_date TEXT,                      -- Ngày hết hạn hiệu lực
                registration_date TEXT,                -- Ngày cấp giấy chứng nhận đăng ký nhãn hiệu
                madrid_renewal_date TEXT,              -- Ngày gia hạn đăng bạ quốc tế theo Thỏa ước Madrid
                validity_period TEXT,                  -- Thời hạn hiệu lực
                madrid_extended_validity TEXT,         -- Thời hạn hiệu lực của đăng bạ quốc tế
                certificate_expiry_date TEXT,          -- Ngày hết hạn hiệu lực của giấy chứng nhận
                filing_date TEXT,                      -- Ngày nộp đơn
                publication_date TEXT,                 -- Ngày công bố đơn
                certificate_publication_info TEXT,     -- Ngày công bố Giấy chứng nhận
                
                -- Location and Origin
                exhibition_info TEXT,                  -- Tên triển lãm, ngày và nơi triển lãm
                priority_info TEXT,                    -- Số đơn ưu tiên, ngày nộp đơn ưu tiên, nước xuất xứ
                origin_info TEXT,                      -- Nước xuất xứ, ngày nộp đơn, số đơn
                madrid_extension_info TEXT,            -- Ngày mở rộng lãnh thổ
                
                -- Classification and Services
                goods_services_description TEXT,       -- Danh mục sản phẩm hoặc dịch vụ
                nice_classification TEXT,              -- Phân loại quốc tế sản phẩm và dịch vụ
                vienna_classification TEXT,            -- Phân loại quốc tế các yếu tố hình
                trademark_name TEXT,                   -- Mẫu nhãn hiệu
                collective_trademark_indication TEXT,  -- Chi dẫn về hiệu lực của nhãn hiệu
                
                -- Colors and Design
                claimed_colors TEXT,                   -- Màu sắc bao hộ
                
                -- Parties Information
                applicant_info TEXT,                   -- Tên, địa chỉ của người nộp đơn
                owner_info TEXT,                       -- Tên, địa chỉ của chủ nhãn hiệu
                representative_info TEXT,              -- Tên, địa chỉ của người đại diện SHCN
                
                -- Metadata
                region_class TEXT,                     -- Which region this trademark was found in
                confidence_score REAL,                 -- OCR confidence score
                extraction_date TIMESTAMP,             -- When it was extracted
                source_file TEXT,                      -- Source PDF file
                logos_detected INTEGER DEFAULT 0,
                status TEXT DEFAULT 'complete',        -- Status: 'complete', 'incomplete'
                incomplete_type TEXT,                  -- Type of incompleteness
                indicators TEXT,                       -- Trademark indicators
                raw_text TEXT,                         -- Raw extracted text
                field_data JSONB,                      -- JSON field data backup
                
                -- Timestamps
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 2. Tạo bảng LOGOS
        print("📋 Tạo bảng logos...")
        cursor.execute('''
            CREATE TABLE logos (
                id SERIAL PRIMARY KEY,
                page_num INTEGER,
                x INTEGER,
                y INTEGER,
                width INTEGER,
                height INTEGER,
                format TEXT,
                size_bytes INTEGER,
                extraction_date TIMESTAMP,
                source_file TEXT,
                logo_file_path TEXT,
                pdf_page_width REAL,
                pdf_page_height REAL,
                pixel_width INTEGER,
                pixel_height INTEGER,
                relative_width_percent REAL,
                relative_height_percent REAL,
                is_logo_candidate BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 3. Tạo bảng SCAN_PROGRESS (cho checkpoint)
        print("📋 Tạo bảng scan_progress...")
        cursor.execute('''
            CREATE TABLE scan_progress (
                id SERIAL PRIMARY KEY,
                source_file TEXT NOT NULL UNIQUE,
                current_page INTEGER DEFAULT 0,
                total_pages INTEGER DEFAULT 0,
                completed_pages TEXT DEFAULT '[]', -- JSON array of completed page numbers
                status TEXT DEFAULT 'in_progress', -- 'in_progress', 'completed', 'failed'
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 4. Tạo tất cả INDEXES
        print("📋 Tạo indexes...")
        cursor.execute('''
            -- Indexes cho bảng trademarks
            CREATE INDEX idx_trademarks_registration_certificate ON trademarks(registration_certificate_number);
            CREATE INDEX idx_trademarks_application_number ON trademarks(application_number);
            CREATE INDEX idx_trademarks_source_file ON trademarks(source_file);
            CREATE INDEX idx_trademarks_extraction_date ON trademarks(extraction_date);
            CREATE INDEX idx_trademarks_status ON trademarks(status);
            
            -- Indexes cho bảng logos
            CREATE INDEX idx_logos_page_num ON logos(page_num);
            CREATE INDEX idx_logos_source_file ON logos(source_file);
            
            -- Indexes cho bảng scan_progress
            CREATE INDEX idx_scan_progress_source_file ON scan_progress(source_file);
            CREATE INDEX idx_scan_progress_status ON scan_progress(status);
        ''')
        
        conn.commit()
        print("✅ Tạo database hoàn thành!")
        return True
        
    except Exception as e:
        print(f"❌ Lỗi tạo database: {e}")
        conn.rollback()
        return False
    finally:
        cursor.close()
        conn.close()

def verify_database():
    """Kiểm tra database đã được tạo đúng chưa"""
    conn = get_connection()
    if not conn:
        return False
    
    cursor = conn.cursor()
    
    try:
        print("\n🔍 Kiểm tra database...")
        
        # Kiểm tra các bảng đã tồn tại
        tables_to_check = ['trademarks', 'logos', 'scan_progress']
        
        for table in tables_to_check:
            cursor.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_name = %s
                )
            """, (table,))
            
            exists = cursor.fetchone()[0]
            if exists:
                # Đếm số cột
                cursor.execute("""
                    SELECT COUNT(*) 
                    FROM information_schema.columns 
                    WHERE table_name = %s
                """, (table,))
                column_count = cursor.fetchone()[0]
                print(f"   ✅ Bảng '{table}': {column_count} cột")
            else:
                print(f"   ❌ Bảng '{table}': Không tồn tại")
                return False
        
        # Kiểm tra indexes
        cursor.execute("""
            SELECT COUNT(*) 
            FROM pg_indexes 
            WHERE tablename IN ('trademarks', 'logos', 'scan_progress')
        """)
        index_count = cursor.fetchone()[0]
        print(f"   📊 Tổng số indexes: {index_count}")
        
        return True
        
    except Exception as e:
        print(f"❌ Lỗi kiểm tra: {e}")
        return False
    finally:
        cursor.close()
        conn.close()

def main():
    """Main function"""
    print("🚀 SETUP DATABASE TRADEMARK SCANNER")
    print("=" * 50)
    print(f"📊 Host: {DB_HOST}:{DB_PORT}")
    print(f"👤 User: {DB_USER}")
    print(f"🗄️ Database hiện tại: {DB_NAME}")
    print("")
    
    # BƯỚC 1: Setup database
    print("📋 BƯỚC 1: SETUP DATABASE")
    if not setup_database():
        print("❌ Setup database thất bại")
        return
    
    print(f"\n📋 BƯỚC 2: TẠO CẤU TRÚC BẢNG")
    print(f"📊 Database đang sử dụng: {DB_NAME}")
    print("Cấu trúc sẽ tạo:")
    print("   1. Bảng 'trademarks' - Lưu thông tin nhãn hiệu (tên cột có ý nghĩa)")
    print("   2. Bảng 'logos' - Lưu logo đã extract")
    print("   3. Bảng 'scan_progress' - Lưu checkpoint quét file")
    print("   4. Tất cả indexes để tối ưu performance")
    print("")
    
    print("⚠️ CẢNH BÁO:")
    print("   - Tất cả bảng cũ (nếu có) sẽ bị XÓA")
    print("   - Tất cả dữ liệu cũ sẽ BỊ MẤT")
    print("")
    
    confirm = input("❓ Bạn có chắc chắn muốn tạo cấu trúc bảng? (y/N): ").strip().lower()
    if confirm != 'y':
        print("❌ Đã hủy")
        return
    
    # BƯỚC 2: Tạo cấu trúc bảng
    if create_complete_database():
        # Verify kết quả
        if verify_database():
            print("\n🎉 THÀNH CÔNG!")
            print("=" * 50)
            print("✅ Database đã sẵn sàng")
            print("✅ Có thể chạy main.py để quét trademark")
            print("✅ Có thể chạy checkpoint_cli.py để quản lý tiến độ")
            print("")
            print("📚 Tài liệu:")
            print("   - MIGRATION_GUIDE.md: Hướng dẫn chi tiết")
            print("   - CHECKPOINT_README.md: Hướng dẫn checkpoint")
        else:
            print("⚠️ Database được tạo nhưng có vấn đề khi verify")
    else:
        print("❌ Tạo database thất bại")

if __name__ == "__main__":
    main()