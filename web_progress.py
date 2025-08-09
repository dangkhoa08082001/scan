from flask import Flask, render_template, jsonify
from flask_socketio import SocketIO, emit
import threading
import time
from shared_progress import shared_progress

# Tạo Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'trademark-scanner-secret-key'

# Tạo SocketIO instance
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

@app.route('/')
def index():
    """Trang chính hiển thị tiến trình"""
    return render_template('progress.html')

@app.route('/api/status')
def get_status():
    """API endpoint để lấy trạng thái hiện tại"""
    return jsonify(shared_progress.get_status())

@app.route('/api/logs')
def get_logs():
    """API endpoint để lấy lịch sử hoạt động"""
    return jsonify(shared_progress.get_activity_log())

@socketio.on('connect')
def handle_connect(auth):
    """Xử lý kết nối WebSocket"""
    print('Client đã kết nối')
    emit('status_update', shared_progress.get_status())

@socketio.on('disconnect')
def handle_disconnect():
    print('Client đã ngắt kết nối')

def broadcast_updates():
    """Background thread để broadcast cập nhật tiến trình"""
    while True:
        status = shared_progress.get_status()
        socketio.emit('status_update', status)
        time.sleep(1)  # Cập nhật mỗi giây

# Chạy background thread
broadcast_thread = threading.Thread(target=broadcast_updates, daemon=True)
broadcast_thread.start()

def run_web_server(host='localhost', port=5000, debug=False):
    """Chạy web server"""
    print(f"🌐 Web server đang chạy tại: http://{host}:{port}")
    socketio.run(app, host=host, port=port, debug=debug, allow_unsafe_werkzeug=True)

if __name__ == '__main__':
    run_web_server(debug=True)
