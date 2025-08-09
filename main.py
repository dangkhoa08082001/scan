import os
import cv2
import numpy as np
from pdf2image import convert_from_path
import pytesseract
from PIL import Image, ImageEnhance, ImageDraw
import re
import torch
from datetime import datetime
import warnings
import fitz  # PyMuPDF for image extraction
import io
from typing import List, Dict, Tuple, Optional
import psycopg2
from psycopg2.extras import RealDictCursor
import json

# Import config
from config import DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD

# Import checkpoint manager
from checkpoint_manager import CheckpointManager

# Import shared progress tracker  
from shared_progress import shared_progress

def safe_input(prompt, default=""):
    """Safely get user input with fallback to default value"""
    try:
        return input(prompt).strip()
    except EOFError:
        print(f"{prompt}{default} (tự động)")
        return default

# Suppress warnings
warnings.filterwarnings('ignore', category=DeprecationWarning)
warnings.filterwarnings('ignore', category=UserWarning)

# GPU availability check
def check_gpu():
    gpu_info = {'pytorch': False, 'paddle_gpu': False, 'opencv_gpu': False}
    
    if torch.cuda.is_available():
        gpu_info['pytorch'] = True
    
    try:
        import paddle
        if paddle.is_compiled_with_cuda():
            gpu_info['paddle_gpu'] = True
    except ImportError:
        pass
    
    try:
        if cv2.cuda.getCudaEnabledDeviceCount() > 0:
            gpu_info['opencv_gpu'] = True
    except:
        pass
    
    return gpu_info

# Import libraries
try:
    from paddleocr import PaddleOCR
    PADDLE_AVAILABLE = True
except ImportError:
    PADDLE_AVAILABLE = False

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False

class PostgreSQLTrademarkDatabase:
    def __init__(self):
        """Initialize PostgreSQL database connection using config"""
        self.connection_params = {
            'host': DB_HOST,
            'port': DB_PORT,
            'database': DB_NAME,
            'user': DB_USER,
            'password': DB_PASSWORD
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
            
            # Create indexes for better performance
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_trademarks_registration_certificate ON trademarks(registration_certificate_number);
                CREATE INDEX IF NOT EXISTS idx_trademarks_application_number ON trademarks(application_number);
                CREATE INDEX IF NOT EXISTS idx_trademarks_source_file ON trademarks(source_file);
                CREATE INDEX IF NOT EXISTS idx_trademarks_extraction_date ON trademarks(extraction_date);
                CREATE INDEX IF NOT EXISTS idx_trademarks_status ON trademarks(status);
                CREATE INDEX IF NOT EXISTS idx_logos_page_num ON logos(page_num);
                CREATE INDEX IF NOT EXISTS idx_logos_source_file ON logos(source_file);
            ''')
            
            conn.commit()
            print(f"✅ PostgreSQL database initialized: {self.connection_params['database']}")
            
        except Exception as e:
            print(f"❌ Error initializing database: {e}")
        finally:
            cursor.close()
            conn.close()
    
    def insert_trademark(self, trademark_data):
        """Insert trademark data into PostgreSQL database"""
        conn = self.get_connection()
        if not conn:
            return None
        
        cursor = conn.cursor()
        
        try:
            # Prepare data for insertion
            fields = list(trademark_data.keys())
            placeholders = ', '.join([f'%s' for _ in fields])
            field_names = ', '.join(fields)
            
            query = f"INSERT INTO trademarks ({field_names}) VALUES ({placeholders}) RETURNING id"
            values = list(trademark_data.values())
            
            cursor.execute(query, values)
            trademark_id = cursor.fetchone()[0]
            conn.commit()
            
            return trademark_id
                
        except Exception as e:
            print(f"   ⚠️ Error inserting trademark: {e}")
            conn.rollback()
            return None
        finally:
            cursor.close()
            conn.close()
    
    def insert_logo(self, logo_data):
        """Insert logo data into PostgreSQL database"""
        conn = self.get_connection()
        if not conn:
            return None
        
        cursor = conn.cursor()
        
        try:
            # Prepare data for insertion
            fields = list(logo_data.keys())
            placeholders = ', '.join([f'%s' for _ in fields])
            field_names = ', '.join(fields)
            
            query = f"INSERT INTO logos ({field_names}) VALUES ({placeholders}) RETURNING id"
            values = list(logo_data.values())
            
            cursor.execute(query, values)
            logo_id = cursor.fetchone()[0]
            conn.commit()
            
            return logo_id
                
        except Exception as e:
            print(f"   ⚠️ Error inserting logo: {e}")
            conn.rollback()
            return None
        finally:
            cursor.close()
            conn.close()

    def update_trademark_complete(self, trademark_id, complete_data, combined_text):
        """Update incomplete trademark to complete status"""
        conn = self.get_connection()
        if not conn:
            return False
        
        cursor = conn.cursor()
        
        try:
            # Define field mapping values directly
            field_mapping_values = {
                'registration_certificate_number', 'madrid_international_number', 'expiry_date',
                'registration_date', 'madrid_renewal_date', 'validity_period', 'madrid_extended_validity',
                'certificate_expiry_date', 'application_number', 'filing_date', 'exhibition_info',
                'priority_info', 'publication_date', 'certificate_publication_info', 'goods_services_description',
                'nice_classification', 'vienna_classification', 'trademark_name', 'collective_trademark_indication',
                'claimed_colors', 'applicant_info', 'owner_info', 'representative_info', 'origin_info',
                'madrid_extension_info'
            }
            
            # Convert dict fields to JSON strings for database storage
            indicators = complete_data.get('indicators', '')
            if isinstance(indicators, list):
                indicators = ', '.join(indicators)
            
            # Extract field data for backup
            field_data = {}
            for key, value in complete_data.items():
                if key in field_mapping_values:
                    field_data[key] = str(value) if value is not None else ''
            
            # Convert field_data to JSON
            import json
            field_data_json = json.dumps(field_data) if field_data else '{}'
            
            # Build dynamic update query with individual field columns
            update_parts = ["status = 'complete'", "incomplete_type = NULL", "indicators = %s", "raw_text = %s", "field_data = %s"]
            values = [indicators, combined_text, field_data_json]
            
            # Add individual field updates
            for field_key, field_value in complete_data.items():
                if field_key in field_mapping_values:
                    update_parts.append(f"{field_key} = %s")
                    values.append(str(field_value) if field_value is not None else '')
            
            values.append(trademark_id)  # WHERE clause parameter
            
            # Update the trademark
            update_query = f"UPDATE trademarks SET {', '.join(update_parts)} WHERE id = %s"
            cursor.execute(update_query, values)
            
            conn.commit()
            return True
            
        except Exception as e:
            print(f"   ⚠️ Error updating trademark: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()

    def delete_trademark(self, trademark_id):
        """Delete a trademark from database"""
        conn = self.get_connection()
        if not conn:
            return False
        
        cursor = conn.cursor()
        
        try:
            cursor.execute('DELETE FROM trademarks WHERE id = %s', (trademark_id,))
            conn.commit()
            return True
            
        except Exception as e:
            print(f"   ⚠️ Error deleting trademark: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()

class OptimizedTrademarkScanner:
    # Mapping từ field pattern sang tên cột database mới
    FIELD_TO_COLUMN_MAPPING = {
        '111': 'registration_certificate_number',
        '116': 'madrid_international_number',
        '141': 'expiry_date',
        '151': 'registration_date',
        '156': 'madrid_renewal_date',
        '171': 'validity_period',
        '176': 'madrid_extended_validity',
        '181': 'certificate_expiry_date',
        '210': 'application_number',
        '220': 'filing_date',
        '230': 'exhibition_info',
        '300': 'priority_info',
        '441': 'publication_date',
        '450': 'certificate_publication_info',
        '510': 'goods_services_description',
        '511': 'nice_classification',
        '531': 'vienna_classification',
        '540': 'trademark_name',
        '551': 'collective_trademark_indication',
        '591': 'claimed_colors',
        '731': 'applicant_info',
        '732': 'owner_info',
        '740': 'representative_info',
        '822': 'origin_info',
        '831': 'madrid_extension_info'
    }
    
    def __init__(self):
        self.gpu_info = check_gpu()
        self.db = PostgreSQLTrademarkDatabase()
        self.logo_output_dir = "extracted_logos"
        
        # Bộ nhớ tạm để lưu trademark start
        self.temp_trademark_start = None
        
        # Create logo output directory
        if not os.path.exists(self.logo_output_dir):
            os.makedirs(self.logo_output_dir)
        
        # Initialize YOLO - KEEP ORIGINAL LOGIC
        if YOLO_AVAILABLE and self.gpu_info['pytorch']:
            try:
                self.yolo_model = YOLO('yolov8n.pt')
                self.yolo_model.to('cuda')
                print("   🚀 YOLO model loaded on GPU")
            except Exception as e:
                print(f"   ⚠️ YOLO GPU error: {e}")
                try:
                    self.yolo_model = YOLO('yolov8n.pt')
                    print("   🚀 YOLO model loaded on CPU")
                except Exception as e2:
                    print(f"   ❌ YOLO load failed: {e2}")
                    self.yolo_model = None
        elif YOLO_AVAILABLE:
            try:
                self.yolo_model = YOLO('yolov8n.pt')
                print("   🚀 YOLO model loaded on CPU")
            except Exception as e:
                print(f"   ❌ YOLO load failed: {e}")
                self.yolo_model = None
        else:
            print("   ⚠️ YOLO not available")
            self.yolo_model = None
        
        # Initialize PaddleOCR
        if PADDLE_AVAILABLE:
            try:
                self.paddle_ocr = PaddleOCR(use_angle_cls=True, lang='vi')
                print("   🚀 PaddleOCR initialized")
            except Exception as e:
                try:
                    self.paddle_ocr = PaddleOCR(use_angle_cls=True, lang='en')
                    print("   🚀 PaddleOCR initialized (English)")
                except Exception as e2:
                    try:
                        self.paddle_ocr = PaddleOCR()
                        print("   🚀 PaddleOCR initialized (default)")
                    except Exception as e3:
                        print(f"   ❌ PaddleOCR failed: {e3}")
                        self.paddle_ocr = None
        else:
            print("   ⚠️ PaddleOCR not available")
            self.paddle_ocr = None
        
        # Initialize Tesseract
        try:
            pytesseract.get_tesseract_version()
            print("   🚀 Tesseract initialized")
        except Exception as e:
            print(f"   ❌ Tesseract error: {e}")
        
        print(f"   🔧 GPU: {'Yes' if any(self.gpu_info.values()) else 'No'}")
        print(f"   🎯 YOLO: {'Yes' if self.yolo_model else 'No'}")
        print(f"   📝 PaddleOCR: {'Yes' if self.paddle_ocr else 'No'}")
        print(f"   🔍 Tesseract: {'Yes' if 'get_tesseract_version' in dir(pytesseract) else 'No'}")
        
        # Trademark field patterns
        self.trademark_patterns = {
            '111': r'\(111\)\s*([^\(\n]+)',
            '116': r'\(116\)\s*([^\(\n]+)', 
            '141': r'\(141\)\s*([^\(\n]+)',
            '151': r'\(151\)\s*([^\(\n]+)',
            '156': r'\(156\)\s*([^\(\n]+)',
            '171': r'\(171\)\s*([^\(\n]+)',
            '176': r'\(176\)\s*([^\(\n]+)',
            '181': r'\(181\)\s*([^\(\n]+)',
            '210': r'\(210\)\s*([^\(\n]+)',
            '220': r'\(220\)\s*([^\(\n]+)',
            '230': r'\(230\)\s*([^\(\n]+)',
            '300': r'\(300\)\s*([^\(\n]+)',
            '441': r'\(441\)\s*([^\(\n]+)',
            '450': r'\(450\)\s*([^\(\n]+)',
            '510': r'\(510\)\s*([^\(\n]+)',
            '511': r'\(511\)\s*(.*?)(?=\(\d{3}\)|$)',  # Multi-line support
            '531': r'\(531\)\s*([^\(\n]+)',
            '551': r'\(551\)\s*([^\(\n]+)',
            '591': r'\(591\)\s*([^\(\n]+)',
            '731': r'\(731\)\s*([^\(\n]+)',
            '732': r'\(732\)\s*([^\(\n]+)',
            '740': r'\(740\)\s*([^\(\n]+)',
            '822': r'\(822\)\s*([^\(\n]+)',
            '831': r'\(831\)\s*([^\(\n]+)'
        }

    def extract_images_from_pdf(self, pdf_path: str, page_num: int) -> List[Dict]:
        """
        STEP 1: Extract embedded images (logos) from PDF page - BASED ON WORKING TEST CODE
        """
        try:
            print(f"🖼️ Extracting images from page {page_num + 1}...")
            
            doc = fitz.open(pdf_path)
            page = doc.load_page(page_num)
            
            # Get page dimensions
            page_rect = page.rect
            page_width = page_rect.width
            page_height = page_rect.height
            
            images_info = []
            image_list = page.get_images()
            
            print(f"   📸 Found {len(image_list)} embedded images")
            
            for img_index, img in enumerate(image_list):
                try:
                    # Get image reference
                    xref = img[0]
                    pix = fitz.Pixmap(doc, xref)
                    
                    # Skip if too small
                    if pix.width < 10 or pix.height < 10:
                        pix = None
                        continue
                    
                    # Get image locations on page
                    try:
                        img_rects = page.get_image_rects(xref)
                        
                        if img_rects:
                            for rect_idx, rect in enumerate(img_rects):
                                # Convert to coordinates
                                x = int(rect.x0)
                                y = int(rect.y0) 
                                width = int(rect.width)
                                height = int(rect.height)
                                
                                # Calculate relative size
                                rel_width = rect.width / page_width * 100
                                rel_height = rect.height / page_height * 100
                                
                                # Check if it's a reasonable logo size
                                is_logo_candidate = (20 < rect.width < page_width * 0.8 and 
                                                   20 < rect.height < page_height * 0.8 and
                                                   rect.width * rect.height > 900)
                                
                                if is_logo_candidate:
                                    # Save image
                                    if pix.n - pix.alpha < 4:  # GRAY or RGB
                                        img_format = "png"
                                        img_data = pix.tobytes("png")
                                    else:
                                        img_format = "png" 
                                        img_data = pix.tobytes("png")
                                    
                                    # Create filename
                                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
                                    filename = f"logo_p{page_num+1}_{img_index}_{rect_idx}_{timestamp}.{img_format}"
                                    logo_path = os.path.join(self.logo_output_dir, filename)
                                    
                                    # Save to file
                                    with open(logo_path, "wb") as f:
                                        f.write(img_data)
                                    
                                    # Create complete image info
                                    image_info = {
                                        'page_num': page_num,
                                        'x': x,
                                        'y': y, 
                                        'width': width,
                                        'height': height,
                                        'format': img_format,
                                        'size_bytes': len(img_data),
                                        'extraction_date': datetime.now(),
                                        'source_file': os.path.basename(pdf_path),
                                        'logo_file_path': logo_path,
                                        'pdf_page_width': page_width,
                                        'pdf_page_height': page_height,
                                        'pixel_width': pix.width,
                                        'pixel_height': pix.height,
                                        'relative_width_percent': rel_width,
                                        'relative_height_percent': rel_height,
                                        'is_logo_candidate': is_logo_candidate
                                    }
                                    
                                    images_info.append(image_info)
                                    
                                    # Save to database with error handling
                                    try:
                                        logo_id = self.db.insert_logo(image_info)
                                        if logo_id:
                                            print(f"   💾 Saved logo {img_index + 1}.{rect_idx + 1}: {filename} (ID: {logo_id})")
                                        else:
                                            print(f"   💾 Saved logo {img_index + 1}.{rect_idx + 1}: {filename} (file only)")
                                        print(f"      📍 Position: ({x}, {y}) Size: {width}x{height} ({rel_width:.1f}%x{rel_height:.1f}%)")
                                    except Exception as e:
                                        print(f"   ⚠️ Warning: Could not save logo to database: {e}")
                                        print(f"   💾 Saved logo {img_index + 1}.{rect_idx + 1}: {filename} (file only)")
                                        print(f"      📍 Position: ({x}, {y}) Size: {width}x{height} ({rel_width:.1f}%x{rel_height:.1f}%)")
                                else:
                                    print(f"   ❌ Image {img_index + 1}.{rect_idx + 1} not suitable for logo (size: {width}x{height}, {rel_width:.1f}%x{rel_height:.1f}%)")
                    
                    except Exception as e:
                        print(f"   ⚠️ Error getting rectangles for image {img_index}: {e}")
                    
                    if pix:
                        pix = None
                        
                except Exception as e:
                    print(f"   ⚠️ Error processing image {img_index}: {e}")
                    continue
            
            doc.close()
            print(f"   ✅ Extracted {len(images_info)} logos from page {page_num + 1}")
            return images_info
            
        except Exception as e:
            print(f"   ❌ Error extracting images: {e}")
            return []
    
    def scale_logo_coordinates(self, logo_info: Dict, image_size: Tuple[int, int]) -> Dict:
        """Scale logo coordinates from PDF space to image space"""
        pdf_width = logo_info['pdf_page_width']
        pdf_height = logo_info['pdf_page_height']
        
        img_width, img_height = image_size
        
        # Scale factors
        scale_x = img_width / pdf_width
        scale_y = img_height / pdf_height
        
        # Scale coordinates
        scaled_info = {
            'x': int(logo_info['x'] * scale_x),
            'y': int(logo_info['y'] * scale_y),
            'width': int(logo_info['width'] * scale_x),
            'height': int(logo_info['height'] * scale_y),
            'logo_file_path': logo_info['logo_file_path']
        }
        
        return scaled_info
    
    def create_logo_mask(self, image: Image.Image, logo_regions: List[Dict]) -> Image.Image:
        """STEP 2: Create mask to exclude logo regions from OCR"""
        if not logo_regions:
            return image
        
        print(f"   🎭 Creating mask for {len(logo_regions)} logo regions...")
        
        # Create a copy of the image
        masked_image = image.copy()
        draw = ImageDraw.Draw(masked_image)
        
        # Fill logo regions with white (to remove them from OCR)
        for i, logo in enumerate(logo_regions):
            x, y, width, height = logo['x'], logo['y'], logo['width'], logo['height']
            
            # Add padding to ensure complete removal
            padding = 10
            x1 = max(0, x - padding)
            y1 = max(0, y - padding)
            x2 = min(image.width, x + width + padding)
            y2 = min(image.height, y + height + padding)
            
            # Fill with white
            draw.rectangle([x1, y1, x2, y2], fill='white')
            
            print(f"      🔲 Masked logo {i+1}: ({x1}, {y1}) to ({x2}, {y2})")
        
        return masked_image
    
    def detect_horizontal_lines(self, image):
        """KEEP ORIGINAL - Detect horizontal lines using Hough transform"""
        img_array = np.array(image)
        if len(img_array.shape) == 3:
            img_array = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
            gray = cv2.cvtColor(img_array, cv2.COLOR_BGR2GRAY)
        else:
            gray = img_array
        
        h, w = gray.shape
        
        # GPU-accelerated edge detection if available
        if self.gpu_info['opencv_gpu']:
            try:
                gpu_gray = cv2.cuda_GpuMat()
                gpu_gray.upload(gray)
                gpu_edges = cv2.cuda.Canny(gpu_gray, 50, 150)
                edges = gpu_edges.download()
            except:
                edges = cv2.Canny(gray, 50, 150, apertureSize=3)
        else:
            edges = cv2.Canny(gray, 50, 150, apertureSize=3)
        
        # Hough lines detection
        lines = cv2.HoughLinesP(
            edges, 
            rho=1,              
            theta=np.pi/180,    
            threshold=int(w*0.3),  
            minLineLength=int(w*0.4),  
            maxLineGap=50       
        )
        
        horizontal_lines = []
        if lines is not None:
            for line in lines:
                x1, y1, x2, y2 = line[0]
                if abs(y2 - y1) <= 10:  # Horizontal check
                    line_length = abs(x2 - x1)
                    line_y = (y1 + y2) // 2
                    if line_length >= w * 0.4 and 10 < line_y < h - 10:
                        horizontal_lines.append({
                            'y': line_y,
                            'length': line_length,
                            'strength': line_length / w
                        })
        
        # Remove duplicates
        if horizontal_lines:
            horizontal_lines.sort(key=lambda x: x['y'])
            merged_lines = []
            for line in horizontal_lines:
                merged = False
                for existing in merged_lines:
                    if abs(line['y'] - existing['y']) <= 20:
                        if line['strength'] > existing['strength']:
                            merged_lines.remove(existing)
                            merged_lines.append(line)
                        merged = True
                        break
                if not merged:
                    merged_lines.append(line)
            horizontal_lines = merged_lines
        
        return [line['y'] for line in horizontal_lines]
    
    def create_regions(self, image):
        """KEEP ORIGINAL - Create regions based on horizontal lines"""
        w, h = image.size
        horizontal_lines = self.detect_horizontal_lines(image)
        
        regions = []
        if horizontal_lines and len(horizontal_lines) <= 6:
            boundaries = [0] + horizontal_lines + [h]
            boundaries = sorted(list(set(boundaries)))
            
            for i in range(len(boundaries) - 1):
                y1 = boundaries[i]
                y2 = boundaries[i + 1]
                
                region_height = y2 - y1
                padding = min(40, region_height // 20)
                
                y1_padded = max(y1 - padding, 0)
                y2_padded = min(y2 + padding, h)
                
                if y2_padded - y1_padded >= 300:
                    regions.append({
                        'bbox': [0, y1_padded, w, y2_padded],
                        'class': f'hough_line_section_{len(regions)+1}'
                    })
        
        # Fallback to adaptive regions
        if not regions:
            num_regions = 4 if h > 12000 else 3 if h > 8000 else 3
            region_height = h // num_regions
            overlap = min(60, region_height // 15)
            
            for i in range(num_regions):
                y1 = max(0, i * region_height - overlap//2)
                y2 = min(h, (i + 1) * region_height + overlap//2)
                regions.append({
                    'bbox': [0, y1, w, y2],
                    'class': f'adaptive_section_{i+1}'
                })
        
        return regions
    
    def preprocess_region(self, image, bbox, logo_regions=None):
        """Enhanced preprocess region for OCR with logo masking"""
        x1, y1, x2, y2 = bbox
        img_w, img_h = image.size
        
        # Add padding
        padding = 40
        x1 = max(0, x1 - padding)
        y1 = max(0, y1 - padding)  
        x2 = min(img_w, x2 + padding)
        y2 = min(img_h, y2 + padding)
        
        cropped = image.crop((x1, y1, x2, y2))
        
        # Apply logo masking if regions provided
        if logo_regions:
            # Adjust logo coordinates relative to cropped region
            adjusted_logos = []
            for logo in logo_regions:
                logo_x1 = logo['x']
                logo_y1 = logo['y']
                logo_x2 = logo['x'] + logo['width']
                logo_y2 = logo['y'] + logo['height']
                
                # Check if logo intersects with this region
                if (logo_x1 < x2 and logo_x2 > x1 and logo_y1 < y2 and logo_y2 > y1):
                    # Adjust coordinates relative to cropped region
                    adjusted_logo = {
                        'x': max(0, logo_x1 - x1),
                        'y': max(0, logo_y1 - y1),
                        'width': min(logo['width'], x2 - max(x1, logo_x1)),
                        'height': min(logo['height'], y2 - max(y1, logo_y1))
                    }
                    adjusted_logos.append(adjusted_logo)
            
            if adjusted_logos:
                cropped = self.create_logo_mask(cropped, adjusted_logos)
                print(f"      🎭 Applied logo mask to region ({len(adjusted_logos)} logos)")
        
        if cropped.mode != 'L':
            cropped = cropped.convert('L')
        
        # Enhanced resize logic (KEEP ORIGINAL)
        w, h = cropped.size
        min_dimension = 500
        max_dimension = 3500
        
        if min(w, h) < min_dimension:
            scale = min_dimension / min(w, h)
            new_w, new_h = int(w * scale), int(h * scale)
            
            # GPU resize if available
            if self.gpu_info['opencv_gpu']:
                try:
                    cv_img = cv2.cvtColor(np.array(cropped), cv2.COLOR_RGB2BGR)
                    gpu_img = cv2.cuda_GpuMat()
                    gpu_img.upload(cv_img)
                    gpu_resized = cv2.cuda.resize(gpu_img, (new_w, new_h))
                    cpu_result = gpu_resized.download()
                    cropped = Image.fromarray(cv2.cvtColor(cpu_result, cv2.COLOR_BGR2RGB))
                except:
                    cropped = cropped.resize((new_w, new_h), Image.Resampling.LANCZOS)
            else:
                cropped = cropped.resize((new_w, new_h), Image.Resampling.LANCZOS)
                
        elif max(w, h) > max_dimension:
            scale = max_dimension / max(w, h)
            new_w, new_h = int(w * scale), int(h * scale)
            cropped = cropped.resize((new_w, new_h), Image.Resampling.LANCZOS)
        
        # Enhanced image enhancement (KEEP ORIGINAL)
        enhancer = ImageEnhance.Contrast(cropped)
        processed = enhancer.enhance(1.6)
        enhancer = ImageEnhance.Sharpness(processed)
        processed = enhancer.enhance(1.5)
        enhancer = ImageEnhance.Brightness(processed)
        processed = enhancer.enhance(1.08)
        
        return processed
    
    def is_garbage_text(self, text):
        """KEEP ORIGINAL - Check if text is garbage"""
        if not text or len(text.strip()) < 5:
            return True
        
        text = text.strip()
        total_chars = len(text)
        
        # Valid characters pattern
        valid_pattern = r'[a-zA-Zàáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ0-9\s\.,\(\)\-\/\:\;\']'
        valid_chars = sum(1 for char in text if re.match(valid_pattern, char))
        valid_ratio = valid_chars / total_chars if total_chars > 0 else 0
        
        # Check for excessive special characters
        special_chars = sum(1 for char in text if not char.isalnum() and char not in ' .,():-/')
        special_ratio = special_chars / total_chars if total_chars > 0 else 0
        
        # Check for nonsense patterns
        nonsense_patterns = ['ỄỄ', 'ĨĨ', 'ỉị', 'ẳẳ', '111', ')))']
        nonsense_count = sum(text.count(pattern) for pattern in nonsense_patterns)
        
        return (valid_ratio < 0.6 or special_ratio > 0.4 or nonsense_count > 3)
    
    def apply_vietnamese_corrections(self, text):
        """KEEP ORIGINAL - Apply Vietnamese text corrections"""
        if not text:
            return text
        
        corrections = {
            'CONG ': 'CÔNG ', 'NGHIEP': 'NGHIỆP', 'NHAN': 'NHÃN', 'HIEU': 'HIỆU',
            'HOA': 'HÓA', 'DUOC': 'ĐƯỢC', 'CHUNG': 'CHỨNG', 'DANG': 'ĐĂNG',
            'KY': 'KÝ', 'Cong ty': 'Công ty', 'Co phan': 'Cổ phần',
            'quan': 'quận', 'pho': 'phố', 'thanh pho': 'thành phố',
            'duong': 'đường', 'phuong': 'phường', 'Ho Chi Minh': 'Hồ Chí Minh',
            'Ha Noi': 'Hà Nội', 'TRACH NHIỆM': 'TRÁCH NHIỆM', 'HUU HAN': 'HỮU HẠN',
            'SAN XUAT': 'SẢN XUẤT', 'THUONG MAI': 'THƯƠNG MẠI', 'CHIENG MAI': 'CHIÊNG MAI',
            'Pon #20 7': 'Phòng 207', 'tinh': 'tỉnh', 'Ve Wong': 'Vệ Sinh'
        }
        
        corrected = text
        for wrong, correct in corrections.items():
            corrected = corrected.replace(wrong, correct)
        
        return ' '.join(corrected.split())
    
    def extract_text(self, image, bbox, logo_regions=None):
        """Extract text from region using multiple OCR methods with logo masking"""
        processed_image = self.preprocess_region(image, bbox, logo_regions)
        results = []
        
        # PaddleOCR
        if self.paddle_ocr:
            try:
                img_array = np.array(processed_image)
                ocr_results = self.paddle_ocr.ocr(img_array, cls=True)
                
                if ocr_results and ocr_results[0]:
                    texts = [line[1][0] for line in ocr_results[0]]
                    confidences = [line[1][1] for line in ocr_results[0]]
                    full_text = ' '.join(texts)
                    avg_conf = np.mean(confidences) if confidences else 0.0
                    
                    if not self.is_garbage_text(full_text):
                        method = "PaddleOCR"
                        results.append((full_text, avg_conf, method))
            except Exception as e:
                pass
        
        # Tesseract methods with multiple attempts (KEEP ORIGINAL)
        tesseract_configs = [
            ('--oem 1 --psm 6 -l vie+eng', 'Tesseract_LSTM'),
            ('--oem 3 --psm 6 -l vie+eng', 'Tesseract_PSM6'),
            ('--oem 3 --psm 8 -l vie+eng', 'Tesseract_PSM8'),
            ('--oem 3 --psm 3 -l vie+eng', 'Tesseract_PSM3')
        ]
        
        for config, method_name in tesseract_configs:
            try:
                img_array = np.array(processed_image)
                gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY) if len(img_array.shape) == 3 else img_array
                
                best_text = ""
                best_conf = 0.0
                
                # Try multiple thresholding methods
                threshold_methods = [
                    cv2.THRESH_BINARY + cv2.THRESH_OTSU,
                    cv2.THRESH_BINARY + cv2.THRESH_TRIANGLE,
                    cv2.THRESH_BINARY
                ]
                
                for thresh_method in threshold_methods:
                    try:
                        if thresh_method == cv2.THRESH_BINARY:
                            _, thresh = cv2.threshold(gray, 127, 255, thresh_method)
                        else:
                            _, thresh = cv2.threshold(gray, 0, 255, thresh_method)
                        
                        thresh_image = Image.fromarray(thresh)
                        text = pytesseract.image_to_string(thresh_image, config=config)
                        
                        if not self.is_garbage_text(text) and len(text.strip()) > 10:
                            # Enhanced confidence calculation
                            text_len = len(text.strip())
                            if text_len > 50:
                                confidence = 0.85
                            elif text_len > 30:
                                confidence = 0.75
                            elif text_len > 15:
                                confidence = 0.65
                            else:
                                confidence = 0.5
                            
                            # Vietnamese content bonus
                            viet_chars = 'àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ'
                            viet_count = sum(1 for c in text.lower() if c in viet_chars)
                            if viet_count > 0:
                                confidence += min(viet_count * 0.01, 0.15)
                            
                            if confidence > best_conf:
                                best_text = text.strip()
                                best_conf = confidence
                    except:
                        continue
                
                if best_text:
                    results.append((best_text, best_conf, method_name))
            except:
                pass
        
        # Enhanced result selection (KEEP ORIGINAL)
        if not results:
            return "", 0.0, "None"
        
        valid_results = [(text, conf, method) for text, conf, method in results if text.strip() and conf > 0]
        if not valid_results:
            return "", 0.0, "None"
        
        best_score = 0
        best_result = ("", 0.0, "None")
        
        for text, conf, method in valid_results:
            score = min(conf, 1.0)
            
            # Enhanced scoring
            text_len = len(text.strip())
            if text_len > 100:
                score += 0.25
            elif text_len > 50:
                score += 0.2
            elif text_len > 25:
                score += 0.15
            elif text_len > 10:
                score += 0.1
            
            # Method preferences
            if "PaddleOCR" in method:
                score += 0.15
            elif "LSTM" in method:
                score += 0.1
            elif "PSM6" in method:
                score += 0.05
            
            # Heavy penalty for error patterns
            error_patterns = ['|||', '\\\\', '???', 'xxx', 'ỄỄ', 'ĨĨ', 'ẳẳ']
            error_count = sum(text.count(pattern) for pattern in error_patterns)
            if error_count > 0:
                score -= error_count * 0.3
            
            if score > best_score and score > 0.25:
                best_score = score
                best_result = (text, min(conf, 1.0), method)
        
        return best_result
    
    def is_trademark_start(self, text, has_logo=False):
        """Đơn giản: Kiểm tra nếu text bắt đầu từ (111) hoặc (210) và có logo"""
        if not text:
            return False
        
        # Kiểm tra bắt đầu từ (111) hoặc (210)
        has_start = bool(re.search(r'\(111\)', text) or re.search(r'\(210\)', text))
        
        # Nếu có bắt đầu và có logo thì đây là trademark start
        return has_start and has_logo
    
    def is_trademark_continuation(self, text):
        """Đơn giản: Kiểm tra nếu text có thể là phần tiếp theo của trademark"""
        if not text:
            return False
        
        # Kiểm tra có các field khác của trademark
        field_count = 0
        found_fields = []
        for field_code in self.trademark_patterns.keys():
            if re.search(f'\\({field_code}\\)', text):
                field_count += 1
                found_fields.append(field_code)
        
        # Nếu có ít nhất 1 field thì có thể là phần tiếp theo
        # (Giảm từ 2 xuống 1 để dễ tìm thấy continuation)
        return field_count >= 1
    
    def get_trademark_number(self, text):
        """Trích xuất số trademark từ text"""
        # Tìm pattern (111) hoặc (210) + số
        patterns = [
            r'\(111\)\s*([^\s\(\)]+)',  # (111) 4-0092043
            r'\(210\)\s*([^\s\(\)]+)'   # (210) 4-2006-04041
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1).strip()
        
        return None
    
    def can_combine_trademarks(self, start_text, continuation_text):
        """Kiểm tra xem 2 text có thể ghép thành 1 trademark không"""
        start_number = self.get_trademark_number(start_text)
        continuation_number = self.get_trademark_number(continuation_text)
        
        # Nếu cả 2 đều có số trademark và giống nhau
        if start_number and continuation_number:
            return start_number == continuation_number
        
        # Nếu start có số trademark nhưng continuation không có (chỉ có field 511)
        if start_number and not continuation_number:
            # Kiểm tra xem continuation có field 511 không
            has_511 = bool(re.search(r'\(511\)', continuation_text))
            if has_511:
                return True
        
        # Các trường hợp khác không ghép
        return False
    
    def combine_trademark_parts(self, start_part, continuation_part):
        """Ghép 2 phần trademark thành 1 trademark hoàn chỉnh"""
        # Ghép text
        combined_text = start_part['raw_text'] + ' ' + continuation_part['raw_text']
        
        # Ghép data
        combined_data = start_part['data'].copy()
        for key, value in continuation_part['data'].items():
            if key in self.FIELD_TO_COLUMN_MAPPING.values():
                if key in combined_data:
                    # Nếu field đã có, ghép thêm
                    combined_data[key] = combined_data[key] + ' ' + value
                else:
                    combined_data[key] = value
        
        # Thêm metadata
        combined_data.update({
            'region_class': start_part['region_class'],
            'confidence_score': (start_part['confidence'] + continuation_part['confidence']) / 2,
            'extraction_date': datetime.now(),
            'source_file': start_part['source_file'],
            'logos_detected': start_part['logos_detected'],
            'status': 'complete',
            'raw_text': combined_text
        })
        
        return combined_data, combined_text
    
    def reset_temp_memory(self):
        """Reset bộ nhớ tạm khi chuyển file"""
        if self.temp_trademark_start:
            print(f"   🗑️ Clearing temporary trademark memory (unused start part)")
            self.temp_trademark_start = None
    

    
    def extract_trademark_fields(self, text, all_regions_text=None, current_region_index=None):
        """Extract trademark fields from text with support for cross-region data"""
        if not text:
            return {}
        
        trademark_data = {}
        
        # Apply Vietnamese corrections first
        corrected_text = self.apply_vietnamese_corrections(text)
        
        # Extract each field using patterns
        for field_code, pattern in self.trademark_patterns.items():
            try:
                # Get the corresponding column name
                column_name = self.FIELD_TO_COLUMN_MAPPING.get(field_code)
                if not column_name:
                    continue
                
                if field_code == '511':
                    # Special handling for field 511 - can be multi-line
                    match = re.search(pattern, corrected_text, re.DOTALL)
                    if match:
                        content = match.group(1).strip()
                        # Clean up the content, remove extra whitespace
                        content = re.sub(r'\s+', ' ', content)
                        # Remove (540) logo references if they appear in the same line
                        content = re.sub(r'\(540\)[^(]*(?=\(|$)', '', content).strip()
                        if content and len(content) > 3:
                            trademark_data[column_name] = content
                    
                    # If (511) not found or incomplete, search in subsequent regions
                    if column_name not in trademark_data and all_regions_text and current_region_index is not None:
                        for i in range(current_region_index + 1, len(all_regions_text)):
                            next_region_text = all_regions_text[i]
                            if next_region_text:
                                next_match = re.search(pattern, next_region_text, re.DOTALL)
                                if next_match:
                                    content = next_match.group(1).strip()
                                    content = re.sub(r'\s+', ' ', content)
                                    content = re.sub(r'\(540\)[^(]*(?=\(|$)', '', content).strip()
                                    if content and len(content) > 3:
                                        trademark_data[column_name] = content
                                        print(f"      🔍 Found (511) in region {i+1}: {content[:50]}...")
                                        break
                else:
                    match = re.search(pattern, corrected_text)
                    if match:
                        content = match.group(1).strip()
                        # Remove (540) logo references for any field
                        content = re.sub(r'\(540\)[^(]*(?=\(|$)', '', content).strip()
                        if content and len(content) > 1:
                            trademark_data[column_name] = content
            except Exception as e:
                continue
        
        return trademark_data
    
    def scan_pdf_for_trademarks(self, pdf_path, page_num=0, dpi=1000):
        """Main scanning function for trademarks with logo detection and exclusion"""
        try:
            print(f"🔄 Processing page {page_num+1}...")
            
            # STEP 1: Extract logos from PDF
            logos_info = self.extract_images_from_pdf(pdf_path, page_num)
            
            # Convert PDF to image
            print(f"🔄 Converting PDF page {page_num+1} to image...")
            from PIL import Image
            original_limit = Image.MAX_IMAGE_PIXELS
            Image.MAX_IMAGE_PIXELS = 300_000_000
            
            pages = convert_from_path(pdf_path, dpi=dpi, first_page=page_num+1, last_page=page_num+1, fmt='png')
            Image.MAX_IMAGE_PIXELS = original_limit
            
            if not pages:
                return None, "PDF conversion failed"
            
            original_image = pages[0]
            w, h = original_image.size
            
            # STEP 2: Scale logo coordinates to match image resolution
            scaled_logos = []
            for logo_info in logos_info:
                scaled_logo = self.scale_logo_coordinates(logo_info, (w, h))
                scaled_logos.append(scaled_logo)
            
            print(f"📐 Scaled {len(scaled_logos)} logo coordinates for {w}x{h} image")
            
            # Auto resize if too large
            max_pixels = 100_000_000
            if w * h > max_pixels:
                scale = (max_pixels / (w * h)) ** 0.5
                new_w, new_h = int(w * scale), int(h * scale)
                original_image = original_image.resize((new_w, new_h), Image.Resampling.LANCZOS)
                
                # Scale logo coordinates again
                scale_factor_x = new_w / w
                scale_factor_y = new_h / h
                for logo in scaled_logos:
                    logo['x'] = int(logo['x'] * scale_factor_x)
                    logo['y'] = int(logo['y'] * scale_factor_y)
                    logo['width'] = int(logo['width'] * scale_factor_x)
                    logo['height'] = int(logo['height'] * scale_factor_y)
                
                print(f"🔄 Resized image to {new_w}x{new_h} and adjusted logo coordinates")
            
            print("🔍 Detecting text regions...")
            # Create regions
            text_regions = self.create_regions(original_image)
            
            print(f"📋 Found {len(text_regions)} regions, analyzing for trademarks...")
            print(f"🖼️ Will exclude {len(scaled_logos)} logo regions from OCR")
            
            # ENHANCED: First extract all text from regions for cross-region analysis
            all_regions_text = []
            all_regions_data = []
            total_regions = len(text_regions)
            processed_regions = 0
            
            for i, region in enumerate(text_regions):
                print(f"   📝 Processing region {i+1}/{total_regions}...")
                
                # Extract text with logo masking
                text, confidence, method = self.extract_text(original_image, region['bbox'], scaled_logos)
                processed_regions += 1
                
                # DEBUG: Check for trademark 4-0092043 in extracted text
                if '4-0092043' in text:
                    print(f"   🔍 DEBUG: Found trademark 4-0092043 in region {i+1}!")
                    print(f"      📄 Text preview: {text[:500]}...")
                    print(f"      🎯 Confidence: {confidence}")
                    print(f"      🔧 Method: {method}")
                
                all_regions_text.append(text if text.strip() and confidence > 0.15 else "")
                all_regions_data.append({
                    'text': text,
                    'confidence': confidence,
                    'method': method,
                    'region': i+1,
                    'bbox': region['bbox'],
                    'class': region['class']
                })
            
            # Đơn giản: Xử lý từng region
            trademarks_found = []
            has_logo = len(scaled_logos) > 0
            
            # Kiểm tra nếu có trademark start từ trang trước
            if self.temp_trademark_start:
                print(f"   🔍 Checking for continuation of trademark from previous page...")
                print(f"      📄 Looking for continuation of: {self.get_trademark_number(self.temp_trademark_start['raw_text'])}")
            
            # Theo dõi các region đã được sử dụng
            used_regions = set()
            
            for i, region_data in enumerate(all_regions_data):
                # Bỏ qua region đã được sử dụng
                if i in used_regions:
                    continue
                    
                text = region_data['text']
                confidence = region_data['confidence']
                method = region_data['method']
                
                if text.strip() and confidence > 0.15:
                    # Kiểm tra nếu đây là trademark start (có (111) hoặc (210) và có logo)
                    if self.is_trademark_start(text, has_logo):
                        # Kiểm tra xem trademark này có hoàn chỉnh không (có đủ các field quan trọng)
                        trademark_fields = self.extract_trademark_fields(text)
                        has_511 = bool(re.search(r'\(511\)', text)) or 'nice_classification' in trademark_fields
                        has_731 = bool(re.search(r'\(731\)', text)) or 'applicant_info' in trademark_fields
                        
                        # Nếu có đủ field quan trọng, lưu ngay
                        if has_511 and has_731 and len(trademark_fields) >= 5:
                            print(f"   🏷️ Complete trademark detected in region {i+1}!")
                            
                            # Thêm metadata
                            trademark_fields.update({
                                'region_class': region_data['class'],
                                'confidence_score': confidence,
                                'extraction_date': datetime.now(),
                                'source_file': os.path.basename(pdf_path),
                                'logos_detected': len(scaled_logos),
                                'status': 'complete',
                                'raw_text': text
                            })
                            
                            # Lưu vào database
                            trademark_id = self.db.insert_trademark(trademark_fields)
                            if trademark_id:
                                print(f"      ✅ Complete trademark saved to database with ID: {trademark_id}")
                                
                                trademarks_found.append({
                                    'id': trademark_id,
                                    'region': i+1,
                                    'fields_found': len([k for k in trademark_fields.keys() if k in self.FIELD_TO_COLUMN_MAPPING.values()]),
                                    'confidence': confidence,
                                    'method': method,
                                    'data': trademark_fields,
                                    'raw_text': text,
                                    'logos_excluded': len(scaled_logos)
                                })
                            
                            # Đánh dấu region đã được sử dụng
                            used_regions.add(i)
                        else:
                            # Trademark không hoàn chỉnh, lưu vào bộ nhớ tạm
                            print(f"   🏷️ Incomplete trademark start detected in region {i+1}!")
                            
                            start_part = {
                                'raw_text': text,
                                'confidence': confidence,
                                'method': method,
                                'region_class': region_data['class'],
                                'source_file': os.path.basename(pdf_path),
                                'logos_detected': len(scaled_logos),
                                'data': trademark_fields
                            }
                            
                            self.temp_trademark_start = start_part
                            print(f"      💾 Trademark start saved to memory")
                            print(f"      📄 Text preview: {text[:200]}...")
                            print(f"      📄 Missing fields: 511={has_511}, 731={has_731}, total={len(trademark_fields)}")
                        
                        # Đánh dấu region đã được sử dụng
                        used_regions.add(i)
                    
                    # Kiểm tra nếu đây có thể là phần tiếp theo của trademark (từ trang trước)
                    elif self.is_trademark_continuation(text) and self.temp_trademark_start:
                        print(f"   🔍 Found potential continuation in region {i+1}!")
                        print(f"      📄 Current text preview: {text[:100]}...")
                        
                        # Kiểm tra xem có thể ghép không (cùng số trademark)
                        if self.can_combine_trademarks(self.temp_trademark_start['raw_text'], text):
                            print(f"   🔗 Trademark continuation confirmed in region {i+1}!")
                            print(f"      📄 Same trademark number detected from previous page")
                            
                            # Ghép 2 phần thành trademark hoàn chỉnh
                            continuation_part = {
                                'raw_text': text,
                                'confidence': confidence,
                                'method': method,
                                'data': self.extract_trademark_fields(text)
                            }
                            
                            combined_data, combined_text = self.combine_trademark_parts(
                                self.temp_trademark_start, continuation_part
                            )
                            
                            # Lưu vào database
                            trademark_id = self.db.insert_trademark(combined_data)
                            if trademark_id:
                                print(f"      ✅ Complete trademark saved to database with ID: {trademark_id}")
                                print(f"      📄 Combined text preview: {combined_text[:300]}...")
                                
                                trademarks_found.append({
                                    'id': trademark_id,
                                    'region': i+1,
                                    'fields_found': len([k for k in combined_data.keys() if k in self.FIELD_TO_COLUMN_MAPPING.values()]),
                                    'confidence': combined_data['confidence_score'],
                                    'method': method,
                                    'data': combined_data,
                                    'raw_text': combined_text,
                                    'logos_excluded': len(scaled_logos)
                                })
                            else:
                                print(f"      ⚠️ Failed to save complete trademark to database")
                            
                            # Đánh dấu region đã được sử dụng
                            used_regions.add(i)
                            
                            # Xóa bộ nhớ tạm
                            self.temp_trademark_start = None
                            print(f"      🗑️ Cleared temporary memory")
                        else:
                            print(f"   ⚠️ Found different trademark in region {i+1}, cannot combine with previous")
                            print(f"      📄 Previous: {self.get_trademark_number(self.temp_trademark_start['raw_text'])}")
                            print(f"      📄 Current: {self.get_trademark_number(text)}")
                            print(f"      📄 Not the same trademark, continuing search...")
                            # Không ghép, để trademark start trong bộ nhớ tạm
                    
                    # Kiểm tra nếu có trademark start mới trong khi đang có trademark start cũ
                    elif self.is_trademark_start(text, has_logo) and self.temp_trademark_start:
                        print(f"   ⚠️ Found new trademark start in region {i+1} while previous is still in memory")
                        print(f"      📄 Previous: {self.get_trademark_number(self.temp_trademark_start['raw_text'])}")
                        print(f"      📄 New: {self.get_trademark_number(text)}")
                        print(f"      🗑️ Clearing previous trademark from memory")
                        
                        # Xóa trademark cũ khỏi bộ nhớ
                        self.temp_trademark_start = None
                        
                        # Xử lý trademark mới
                        trademark_fields = self.extract_trademark_fields(text)
                        has_511 = bool(re.search(r'\(511\)', text)) or 'nice_classification' in trademark_fields
                        has_731 = bool(re.search(r'\(731\)', text)) or 'applicant_info' in trademark_fields
                        
                        # Nếu có đủ field quan trọng, lưu ngay
                        if has_511 and has_731 and len(trademark_fields) >= 5:
                            print(f"   🏷️ Complete trademark detected in region {i+1}!")
                            
                            # Thêm metadata
                            trademark_fields.update({
                                'region_class': region_data['class'],
                                'confidence_score': confidence,
                                'extraction_date': datetime.now(),
                                'source_file': os.path.basename(pdf_path),
                                'logos_detected': len(scaled_logos),
                                'status': 'complete',
                                'raw_text': text
                            })
                            
                            # Lưu vào database
                            trademark_id = self.db.insert_trademark(trademark_fields)
                            if trademark_id:
                                print(f"      ✅ Complete trademark saved to database with ID: {trademark_id}")
                                
                                trademarks_found.append({
                                    'id': trademark_id,
                                    'region': i+1,
                                    'fields_found': len([k for k in trademark_fields.keys() if k in self.FIELD_TO_COLUMN_MAPPING.values()]),
                                    'confidence': confidence,
                                    'method': method,
                                    'data': trademark_fields,
                                    'raw_text': text,
                                    'logos_excluded': len(scaled_logos)
                                })
                            
                            # Đánh dấu region đã được sử dụng
                            used_regions.add(i)
                        else:
                            # Trademark không hoàn chỉnh, lưu vào bộ nhớ tạm
                            print(f"   🏷️ Incomplete trademark start detected in region {i+1}!")
                            
                            start_part = {
                                'raw_text': text,
                                'confidence': confidence,
                                'method': method,
                                'region_class': region_data['class'],
                                'source_file': os.path.basename(pdf_path),
                                'logos_detected': len(scaled_logos),
                                'data': trademark_fields
                            }
                            
                            self.temp_trademark_start = start_part
                            print(f"      💾 New trademark start saved to memory")
                            print(f"      📄 Text preview: {text[:200]}...")
                            print(f"      📄 Missing fields: 511={has_511}, 731={has_731}, total={len(trademark_fields)}")
                            
                            # Đánh dấu region đã được sử dụng
                            used_regions.add(i)
                    
                    else:
                        print(f"   ❌ No trademark pattern in region {i+1}")
                else:
                    print(f"   ⚠️ Low quality text in region {i+1} (conf: {confidence:.2f})")
            
            # Kiểm tra xem có trademark start trong bộ nhớ tạm mà không tìm thấy continuation
            if self.temp_trademark_start:
                print(f"   ⚠️ Trademark {self.get_trademark_number(self.temp_trademark_start['raw_text'])} still in memory - no continuation found on this page")
                print(f"      📄 Will continue searching on next page...")
            
            return trademarks_found, {
                'total_regions': total_regions,
                'processed_regions': processed_regions,
                'trademarks_found': len(trademarks_found),
                'incomplete_trademarks': 1 if self.temp_trademark_start else 0,
                'logos_detected': len(scaled_logos),
                'logos_extracted': len(logos_info),
                'gpu_used': any(self.gpu_info.values())
            }
            
        except Exception as e:
            return None, f"Error: {str(e)}"

def main():
    try:
        print("🚀 Initializing Optimized Trademark Scanner with PostgreSQL Database...")
        print(f"📊 Database: {DB_HOST}:{DB_PORT}/{DB_NAME}")
        
        scanner = OptimizedTrademarkScanner()
        print("✅ Scanner ready!")
        print(f"📁 Logo output directory: {scanner.logo_output_dir}")
        
        # Khởi tạo checkpoint manager
        checkpoint_manager = CheckpointManager()
        
        # Kiểm tra có tiến độ trước đó không
        last_position = checkpoint_manager.check_for_resume()
        
        if last_position:
            print(f"\n🔧 CHỌN CHẾ ĐỘ:")
            print(f"   1. Tiếp tục từ tiến độ trước")
            print(f"   2. Bắt đầu quét mới (xóa tiến độ)")
            print(f"   3. Xem tổng quan tiến độ")
            
            choice = safe_input("   Chọn (1/2/3, default=1): ", "1")
            
            if choice == '2':
                print("🗑️ Xóa tiến độ cũ...")
                checkpoint_manager.clear_progress()
                last_position = None
                resume_from_checkpoint = False
                resume_file = None
                resume_folder = None
            elif choice == '3':
                checkpoint_manager.show_all_progress()
                return
            else:
                # Tiếp tục từ tiến độ trước
                print("🔄 Tiếp tục từ tiến độ trước...")
                resume_from_checkpoint = True
                resume_file = last_position['source_file']
                resume_folder = os.path.dirname(resume_file)
        else:
            resume_from_checkpoint = False
            resume_file = None
            resume_folder = None
        
        # Nhập folder path
        if not resume_from_checkpoint:
            while True:
                folder_path = safe_input("\n📁 Folder path: ").strip().strip('"').strip("'")
                
                if not folder_path:
                    print("❌ Please provide a folder path!")
                    continue
                    
                if not os.path.exists(folder_path):
                    print(f"❌ Folder not found: {folder_path}")
                    continue
                
                if not os.path.isdir(folder_path):
                    print(f"❌ Please provide a folder path, not a file!")
                    continue
                
                # Find all PDF files in folder
                pdf_files = []
                for file in os.listdir(folder_path):
                    if file.lower().endswith('.pdf'):
                        pdf_files.append(os.path.join(folder_path, file))
                
                if not pdf_files:
                    print(f"❌ No PDF files found in folder: {folder_path}")
                    continue
                
                print(f"\n📚 Found {len(pdf_files)} PDF files:")
                for i, pdf_file in enumerate(pdf_files, 1):
                    print(f"   {i}. {os.path.basename(pdf_file)}")
                
                break
        else:
            # Resume from previous position
            folder_path = resume_folder
            pdf_files = checkpoint_manager.resume_from_position(resume_file, folder_path)
            print(f"\n🔄 Tiếp tục từ file: {os.path.basename(resume_file)}")
            print(f"📁 Files còn lại: {len(pdf_files)}")
        
        # Global stats for all files
        all_trademarks = []
        total_stats = {
            'total_regions': 0,
            'processed_regions': 0,
            'trademarks_found': 0,
            'incomplete_trademarks': 0,
            'pages_processed': 0,
            'total_logos_detected': 0,
            'total_logos_extracted': 0,
            'files_processed': 0
        }
        
        # Bắt đầu quét - cập nhật shared progress
        shared_progress.start_scan(len(pdf_files))
        
        # Process each PDF file
        for file_idx, pdf_path in enumerate(pdf_files, 1):
            print(f"\n{'='*60}")
            print(f"📁 Processing file {file_idx}/{len(pdf_files)}: {os.path.basename(pdf_path)}")
            print(f"{'='*60}")
            
            # Determine pages to process for this file
            from pdf2image import convert_from_path
            pages = convert_from_path(pdf_path, dpi=100)  # Low DPI for page count
            total_pages = len(pages)
            
            # Start file scan with checkpoint
            checkpoint_manager.start_file_scan(pdf_path, total_pages)
            
            # Cập nhật shared progress cho file mới
            shared_progress.start_file(os.path.basename(pdf_path), total_pages)
            
            # Get pages that need to be processed
            pages_to_process = checkpoint_manager.get_pages_to_process(total_pages)
            
            if not pages_to_process:
                print(f"⏭️ Tất cả trang của file {os.path.basename(pdf_path)} đã được xử lý, bỏ qua...")
                continue
            
            print(f"📚 File có {total_pages} trang, {len(pages_to_process)} trang cần xử lý")
            print(f"📋 Trang cần xử lý: {', '.join(str(p + 1) for p in pages_to_process)}")
            
            # File-specific stats
            file_trademarks = []
            page_results = []
            file_stats = {
                'total_regions': 0,
                'processed_regions': 0,
                'trademarks_found': 0,
                'incomplete_trademarks': 0,
                'pages_processed': 0,
                'total_logos_detected': 0,
                'total_logos_extracted': 0
            }
            
            # Process each page
            for page_num in pages_to_process:
                print(f"\n🔄 Processing page {page_num}/{total_pages}...")
                
                # Process current page
                page_result = scanner.scan_pdf_for_trademarks(pdf_path, page_num)
                if page_result and page_result[0] is not None:
                    trademarks, stats = page_result
                    page_results.append({
                        'page_num': page_num,
                        'trademarks': trademarks,
                        'stats': stats
                    })
                    
                    # Đơn giản: Không cần cross-page analysis phức tạp
                    
                    # Update file stats
                    file_stats['total_regions'] += stats['total_regions']
                    file_stats['processed_regions'] += stats['processed_regions']
                    file_stats['trademarks_found'] += stats['trademarks_found']
                    file_stats['incomplete_trademarks'] += stats.get('incomplete_trademarks', 0)
                    file_stats['total_logos_detected'] += stats.get('logos_detected', 0)
                    file_stats['total_logos_extracted'] += stats.get('logos_extracted', 0)
                    file_stats['pages_processed'] += 1
                    
                    # Cập nhật shared progress cho trang
                    shared_progress.update_page(
                        page_num + 1, 
                        stats['trademarks_found'], 
                        stats.get('logos_detected', 0)
                    )
                    
                    print(f"✅ Page {page_num} completed!")
                    print(f"   📊 Regions: {stats['processed_regions']}/{stats['total_regions']}")
                    print(f"   🏷️ Complete trademarks: {stats['trademarks_found']}")
                    print(f"   🔗 Incomplete trademarks: {stats.get('incomplete_trademarks', 0)}")
                    print(f"   🖼️ Logos detected: {stats.get('logos_detected', 0)}")
                else:
                    print(f"❌ Failed to process page {page_num}")
                
                # Update checkpoint
                checkpoint_manager.mark_page_completed(page_num)
                
                # Show progress
                processed_pages = len([p for p in range(1, page_num + 1) if p in pages_to_process])
                print(f"📊 Progress: {processed_pages}/{len(pages_to_process)} pages ({processed_pages/len(pages_to_process)*100:.1f}%)")
            
            # Đơn giản: Không cần final cross-page analysis
            
            # Collect all trademarks from current file
            for page_data in page_results:
                file_trademarks.extend(page_data['trademarks'])
            
            # Add file trademarks to global list
            all_trademarks.extend(file_trademarks)
            
            # Mark file as completed
            checkpoint_manager.complete_file()
            
            # Cập nhật shared progress - hoàn thành file
            shared_progress.complete_file()
            
            # Reset temporary memory for next file
            scanner.reset_temp_memory()
            
            # Update global stats
            total_stats['total_regions'] += file_stats['total_regions']
            total_stats['processed_regions'] += file_stats['processed_regions']
            total_stats['trademarks_found'] += file_stats['trademarks_found']
            total_stats['incomplete_trademarks'] += file_stats['incomplete_trademarks']
            total_stats['total_logos_detected'] += file_stats['total_logos_detected']
            total_stats['total_logos_extracted'] += file_stats['total_logos_extracted']
            total_stats['pages_processed'] += file_stats['pages_processed']
            total_stats['files_processed'] += 1
            
            # File summary
            file_complete_trademarks = len(file_trademarks)
            file_incomplete_trademarks = 1 if scanner.temp_trademark_start else 0
            
            print(f"\n✅ File completed: {os.path.basename(pdf_path)}")
            print(f"   📊 Pages: {file_stats['pages_processed']}")
            print(f"   🏷️ Complete trademarks: {file_complete_trademarks}")
            print(f"   🔗 Incomplete trademarks: {file_incomplete_trademarks}")
            print(f"   🖼️ Logos extracted: {file_stats['total_logos_extracted']}")
            
            # Hiển thị tiến độ tổng thể
            progress_percentage = (file_idx / len(pdf_files)) * 100
            print(f"\n📈 Overall Progress: {file_idx}/{len(pdf_files)} files ({progress_percentage:.1f}%)")
        
        # Final stats for all files
        print(f"\n{'='*60}")
        print(f"🎉 SCANNING COMPLETED!")
        print(f"{'='*60}")
        
        complete_trademarks = len(all_trademarks)
        incomplete_trademarks = 1 if scanner.temp_trademark_start else 0
        
        print(f"📊 FINAL STATISTICS:")
        print(f"   📁 Files processed: {total_stats['files_processed']}")
        print(f"   📄 Pages processed: {total_stats['pages_processed']}")
        print(f"   🏷️ Complete trademarks: {complete_trademarks}")
        print(f"   🔗 Incomplete trademarks: {incomplete_trademarks}")
        print(f"   🖼️ Logos detected: {total_stats['total_logos_detected']}")
        print(f"   🖼️ Logos extracted: {total_stats['total_logos_extracted']}")
        
        if all_trademarks:
            print(f"\n📋 TRADEMARKS FOUND:")
            for i, trademark in enumerate(all_trademarks, 1):
                print(f"   {i}. {trademark['id']} - {trademark.get('data', {}).get('registration_certificate_number', 'N/A')}")
        
        print(f"\n✅ Scanning completed successfully!")
        
        # Hoàn thành quét - cập nhật shared progress
        shared_progress.complete_scan()
        
        # Hiển thị tổng quan tiến độ cuối cùng
        print(f"\n📊 TỔNG QUAN TIẾN ĐỘ:")
        checkpoint_manager.show_all_progress()
        
    except KeyboardInterrupt:
        print("\n❌ Cancelled by user")
        print("💾 Tiến độ đã được lưu trong database")
        shared_progress.set_error("Quá trình quét bị hủy bởi người dùng")
    except Exception as e:
        print(f"❌ Error: {e}")
        shared_progress.set_error(str(e))
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()