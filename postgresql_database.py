#!/usr/bin/env python3
"""
PostgreSQL Database Handler for Trademark Scanner
"""

import psycopg2
from psycopg2.extras import RealDictCursor
from datetime import datetime
import os
from typing import Dict, List, Optional, Any
from config import DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD

class PostgreSQLTrademarkDatabase:
    def __init__(self, host=None, port=None, database=None, user=None, password=None):
        """
        Initialize PostgreSQL database connection
        
        Args:
            host: Database host (EC2 IP or RDS endpoint)
            port: Database port (default: 5432)
            database: Database name
            user: Database username
            password: Database password
        """
        # Sử dụng thông tin từ config.py nếu không được cung cấp
        self.connection_params = {
            'host': host or DB_HOST,
            'port': port or DB_PORT,
            'database': database or DB_NAME,
            'user': user or DB_USER,
            'password': password or DB_PASSWORD
        }
        self.init_database()
    
    def get_connection(self):
        """Get database connection"""
        try:
            conn = psycopg2.connect(**self.connection_params)
            return conn
        except Exception as e:
            print(f"❌ Database connection failed: {e}")
            return None
    
    def init_database(self):
        """Initialize PostgreSQL database with trademark tables"""
        conn = self.get_connection()
        if not conn:
            return
        
        cursor = conn.cursor()
        
        try:
            # Create trademarks table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS trademarks (
                    id SERIAL PRIMARY KEY,
                    
                    -- Certificate and Registration Numbers
                    field_111 TEXT,
                    field_116 TEXT,
                    field_210 TEXT,
                    
                    -- Dates
                    field_141 TEXT,
                    field_151 TEXT,
                    field_156 TEXT,
                    field_171 TEXT,
                    field_176 TEXT,
                    field_181 TEXT,
                    field_220 TEXT,
                    field_230 TEXT,
                    field_300 TEXT,
                    field_441 TEXT,
                    field_450 TEXT,
                    
                    -- Classification and Services
                    field_510 TEXT,
                    field_511 TEXT,
                    field_531 TEXT,
                    field_551 TEXT,
                    
                    -- Colors and Design
                    field_591 TEXT,
                    
                    -- Parties Information
                    field_731 TEXT,
                    field_732 TEXT,
                    field_740 TEXT,
                    field_822 TEXT,
                    field_831 TEXT,
                    
                    -- Metadata
                    region_class TEXT,
                    confidence_score REAL,
                    extraction_date TIMESTAMP,
                    source_file TEXT,
                    logos_detected INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'complete',  -- Status: 'complete', 'incomplete'
                    incomplete_type TEXT,   -- Type of incompleteness
                    indicators TEXT,        -- Trademark indicators
                    raw_text TEXT,          -- Raw text for cross-page analysis
                    field_data TEXT,        -- JSON string for field data
                    
                    -- Timestamps
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Create logos table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS logos (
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
            
            # Create scan_progress table for checkpoint
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS scan_progress (
                    id SERIAL PRIMARY KEY,
                    source_file TEXT NOT NULL,
                    current_page INTEGER DEFAULT 0,
                    total_pages INTEGER DEFAULT 0,
                    completed_pages TEXT DEFAULT '[]', -- JSON array of completed page numbers
                    status TEXT DEFAULT 'in_progress',
                    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(source_file)
                )
            ''')
            
            # Create indexes for better performance
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_trademarks_source_file ON trademarks(source_file)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_logos_source_file ON logos(source_file)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_scan_progress_source_file ON scan_progress(source_file)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_scan_progress_status ON scan_progress(status)')
            
            conn.commit()
            print("✅ Database tables initialized successfully")
            
        except Exception as e:
            print(f"❌ Error initializing database: {e}")
            conn.rollback()
        finally:
            cursor.close()
            conn.close()
    
    def insert_trademark(self, trademark_data: Dict[str, Any]) -> Optional[int]:
        """Insert trademark data into PostgreSQL database"""
        conn = self.get_connection()
        if not conn:
            return None
        
        cursor = conn.cursor()
        
        try:
            # Prepare data for insertion
            fields = []
            values = []
            placeholders = []
            
            for key, value in trademark_data.items():
                if value is not None:  # Only insert non-None values
                    fields.append(key)
                    values.append(value)
                    placeholders.append('%s')
            
            if not fields:
                return None
            
            # Build query
            query = f"""
                INSERT INTO trademarks ({', '.join(fields)})
                VALUES ({', '.join(placeholders)})
                RETURNING id
            """
            
            cursor.execute(query, values)
            trademark_id = cursor.fetchone()[0]
            conn.commit()
            
            return trademark_id
            
        except Exception as e:
            print(f"❌ Error inserting trademark: {e}")
            conn.rollback()
            return None
        finally:
            cursor.close()
            conn.close()
    
    def insert_logo(self, logo_data: Dict[str, Any]) -> Optional[int]:
        """Insert logo data into PostgreSQL database"""
        conn = self.get_connection()
        if not conn:
            return None
        
        cursor = conn.cursor()
        
        try:
            # Prepare data for insertion
            fields = []
            values = []
            placeholders = []
            
            for key, value in logo_data.items():
                if value is not None:
                    fields.append(key)
                    values.append(value)
                    placeholders.append('%s')
            
            if not fields:
                return None
            
            # Build query
            query = f"""
                INSERT INTO logos ({', '.join(fields)})
                VALUES ({', '.join(placeholders)})
                RETURNING id
            """
            
            cursor.execute(query, values)
            logo_id = cursor.fetchone()[0]
            conn.commit()
            
            return logo_id
            
        except Exception as e:
            print(f"❌ Error inserting logo: {e}")
            conn.rollback()
            return None
        finally:
            cursor.close()
            conn.close()
    
    def get_trademarks_by_file(self, source_file: str) -> List[Dict]:
        """Get all trademarks from a specific source file"""
        conn = self.get_connection()
        if not conn:
            return []
        
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        try:
            cursor.execute('''
                SELECT * FROM trademarks 
                WHERE source_file = %s 
                ORDER BY extraction_date DESC
            ''', (source_file,))
            
            return cursor.fetchall()
            
        except Exception as e:
            print(f"❌ Error fetching trademarks: {e}")
            return []
        finally:
            cursor.close()
            conn.close()
    
    def get_trademarks_summary(self) -> Dict:
        """Get summary statistics of trademarks"""
        conn = self.get_connection()
        if not conn:
            return {}
        
        cursor = conn.cursor()
        
        try:
            # Total trademarks
            cursor.execute('SELECT COUNT(*) FROM trademarks')
            total_trademarks = cursor.fetchone()[0]
            
            # Trademarks by source file
            cursor.execute('''
                SELECT source_file, COUNT(*) as count 
                FROM trademarks 
                GROUP BY source_file 
                ORDER BY count DESC
            ''')
            by_file = dict(cursor.fetchall())
            
            # Recent trademarks
            cursor.execute('''
                SELECT COUNT(*) FROM trademarks 
                WHERE extraction_date >= CURRENT_DATE - INTERVAL '7 days'
            ''')
            recent_trademarks = cursor.fetchone()[0]
            
            # Total logos
            cursor.execute('SELECT COUNT(*) FROM logos')
            total_logos = cursor.fetchone()[0]
            
            return {
                'total_trademarks': total_trademarks,
                'trademarks_by_file': by_file,
                'recent_trademarks': recent_trademarks,
                'total_logos': total_logos
            }
            
        except Exception as e:
            print(f"❌ Error getting summary: {e}")
            return {}
        finally:
            cursor.close()
            conn.close()
    
    def search_trademarks(self, search_term: str) -> List[Dict]:
        """Search trademarks by text content"""
        conn = self.get_connection()
        if not conn:
            return []
        
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        try:
            cursor.execute('''
                SELECT * FROM trademarks 
                WHERE 
                    field_111 ILIKE %s OR
                    field_210 ILIKE %s OR
                    field_731 ILIKE %s OR
                    field_511 ILIKE %s
                ORDER BY extraction_date DESC
            ''', (f'%{search_term}%', f'%{search_term}%', f'%{search_term}%', f'%{search_term}%'))
            
            return cursor.fetchall()
            
        except Exception as e:
            print(f"❌ Error searching trademarks: {e}")
            return []
        finally:
            cursor.close()
            conn.close()
    
    def export_to_csv(self, filename: str = 'trademarks_export.csv'):
        """Export trademarks data to CSV file"""
        conn = self.get_connection()
        if not conn:
            return False
        
        cursor = conn.cursor()
        
        try:
            # Get all trademarks
            cursor.execute('''
                SELECT * FROM trademarks
                ORDER BY created_at DESC
            ''')
            
            results = cursor.fetchall()
            
            if not results:
                print("❌ No data to export")
                return False
            
            # Write to CSV
            import csv
            with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = [desc[0] for desc in cursor.description]
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                
                writer.writeheader()
                for row in results:
                    writer.writerow(dict(zip(fieldnames, row)))
            
            print(f"✅ Data exported to {filename}")
            return True
            
        except Exception as e:
            print(f"❌ Export failed: {e}")
            return False
        finally:
            cursor.close()
            conn.close()

    # Checkpoint Management Methods
    def get_scan_progress(self, source_file: str) -> Optional[Dict]:
        """Get scan progress for a specific file"""
        conn = self.get_connection()
        if not conn:
            return None
        
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        try:
            cursor.execute('''
                SELECT * FROM scan_progress 
                WHERE source_file = %s
            ''', (source_file,))
            
            result = cursor.fetchone()
            if result:
                # Parse completed_pages JSON
                import json
                result = dict(result)
                result['completed_pages'] = json.loads(result['completed_pages'])
                return result
            return None
            
        except Exception as e:
            print(f"❌ Error getting scan progress: {e}")
            return None
        finally:
            cursor.close()
            conn.close()

    def update_scan_progress(self, source_file: str, current_page: int, total_pages: int, 
                           completed_pages: List[int], status: str = 'in_progress') -> bool:
        """Update scan progress for a file"""
        conn = self.get_connection()
        if not conn:
            return False
        
        cursor = conn.cursor()
        
        try:
            import json
            completed_pages_json = json.dumps(completed_pages)
            
            cursor.execute('''
                INSERT INTO scan_progress (source_file, current_page, total_pages, completed_pages, status, last_updated)
                VALUES (%s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
                ON CONFLICT (source_file) 
                DO UPDATE SET 
                    current_page = EXCLUDED.current_page,
                    total_pages = EXCLUDED.total_pages,
                    completed_pages = EXCLUDED.completed_pages,
                    status = EXCLUDED.status,
                    last_updated = CURRENT_TIMESTAMP
            ''', (source_file, current_page, total_pages, completed_pages_json, status))
            
            conn.commit()
            return True
            
        except Exception as e:
            print(f"❌ Error updating scan progress: {e}")
            conn.rollback()
            return False
        finally:
            cursor.close()
            conn.close()

    def mark_page_completed(self, source_file: str, page_number: int) -> bool:
        """Mark a specific page as completed"""
        conn = self.get_connection()
        if not conn:
            return False
        
        cursor = conn.cursor()
        
        try:
            # Get current progress
            cursor.execute('''
                SELECT completed_pages, total_pages FROM scan_progress 
                WHERE source_file = %s
            ''', (source_file,))
            
            result = cursor.fetchone()
            if result:
                import json
                completed_pages = json.loads(result[0])
                total_pages = result[1]
                
                # Add page to completed list if not already there
                if page_number not in completed_pages:
                    completed_pages.append(page_number)
                    completed_pages.sort()
                
                # Update progress
                completed_pages_json = json.dumps(completed_pages)
                cursor.execute('''
                    UPDATE scan_progress 
                    SET completed_pages = %s, current_page = %s, last_updated = CURRENT_TIMESTAMP
                    WHERE source_file = %s
                ''', (completed_pages_json, page_number, source_file))
                
                conn.commit()
                return True
            return False
            
        except Exception as e:
            print(f"❌ Error marking page completed: {e}")
            conn.rollback()
            return False
        finally:
            cursor.close()
            conn.close()

    def get_last_scan_position(self) -> Optional[Dict]:
        """Get the last scan position (file and page)"""
        conn = self.get_connection()
        if not conn:
            return None
        
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        try:
            cursor.execute('''
                SELECT * FROM scan_progress 
                WHERE status = 'in_progress'
                ORDER BY last_updated DESC
                LIMIT 1
            ''')
            
            result = cursor.fetchone()
            if result:
                import json
                result = dict(result)
                result['completed_pages'] = json.loads(result['completed_pages'])
                return result
            return None
            
        except Exception as e:
            print(f"❌ Error getting last scan position: {e}")
            return None
        finally:
            cursor.close()
            conn.close()

    def get_all_scan_progress(self) -> List[Dict]:
        """Get all scan progress records"""
        conn = self.get_connection()
        if not conn:
            return []
        
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        try:
            cursor.execute('''
                SELECT * FROM scan_progress 
                ORDER BY last_updated DESC
            ''')
            
            results = cursor.fetchall()
            import json
            
            for result in results:
                result['completed_pages'] = json.loads(result['completed_pages'])
            
            return [dict(result) for result in results]
            
        except Exception as e:
            print(f"❌ Error getting all scan progress: {e}")
            return []
        finally:
            cursor.close()
            conn.close()

    def clear_scan_progress(self, source_file: str = None) -> bool:
        """Clear scan progress for a file or all files"""
        conn = self.get_connection()
        if not conn:
            return False
        
        cursor = conn.cursor()
        
        try:
            if source_file:
                cursor.execute('DELETE FROM scan_progress WHERE source_file = %s', (source_file,))
                print(f"🗑️ Cleared scan progress for: {source_file}")
            else:
                cursor.execute('DELETE FROM scan_progress')
                print("🗑️ Cleared all scan progress")
            
            conn.commit()
            return True
            
        except Exception as e:
            print(f"❌ Error clearing scan progress: {e}")
            conn.rollback()
            return False
        finally:
            cursor.close()
            conn.close()

# Configuration helper
def get_database_config():
    """Get database configuration from environment variables or defaults"""
    return {
        'host': os.getenv('DB_HOST', 'localhost'),
        'port': int(os.getenv('DB_PORT', 5432)),
        'database': os.getenv('DB_NAME', 'trademarks_db'),
        'user': os.getenv('DB_USER', 'trademark_user'),
        'password': os.getenv('DB_PASSWORD', 'your_password')
    }

# Example usage
if __name__ == "__main__":
    # Test database connection
    config = get_database_config()
    db = PostgreSQLTrademarkDatabase(**config)
    
    # Test summary
    summary = db.get_trademarks_summary()
    print("Database Summary:", summary) 