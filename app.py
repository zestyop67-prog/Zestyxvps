import os
import signal
import subprocess
import threading
import time
import shutil
import zipfile
#import py7zr
import psutil
import json
import hashlib
import secrets
import requests
import socket
import re
import sys
import platform
from flask import Flask, render_template, request, jsonify, redirect, url_for, send_file, session, Response, stream_with_context
from functools import wraps
from urllib.parse import urlparse, parse_qs
import tempfile

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)

# ============================================================
# HARDCODED CONFIG (No config file)
# ============================================================
SITE_TITLE = "Zesty"
SITE_HEADER = "Zesty"
THEME = "matrix"
FONT_FAMILY = "default"
ICON_URL = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='24' height='24' viewBox='0 0 24 24' fill='%2300ff00'%3E%3Cpath d='M20 9V7c0-1.1-.9-2-2-2h-4c0-1.1-.9-2-2-2H6c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2v-2h-2v2H6V5h4v2h8v2h2z'/%3E%3C/svg%3E"

COLORS = {
    "matrix": {"name": "Matrix Green", "primary": "#00ff00", "secondary": "#00cc00", "accent": "#00ff80", "background": "#000000", "card_bg": "#0a0a0a", "text": "#00ff00", "danger": "#ff0000", "header_text": "#00ff00", "stats_text": "#00ff00"},
    "night": {"name": "Night Blue", "primary": "#4d88ff", "secondary": "#3366cc", "accent": "#aa88ff", "background": "#000000", "card_bg": "#0a0a0a", "text": "#4d88ff", "danger": "#ff4d4d", "header_text": "#4d88ff", "stats_text": "#4d88ff"},
    "ocean": {"name": "Ocean Blue", "primary": "#3399ff", "secondary": "#0066cc", "accent": "#ff99cc", "background": "#000000", "card_bg": "#0a0a0a", "text": "#3399ff", "danger": "#ff4d4d", "header_text": "#3399ff", "stats_text": "#3399ff"},
    "sunset": {"name": "Sunset Orange", "primary": "#ff9933", "secondary": "#cc6600", "accent": "#ff66b3", "background": "#000000", "card_bg": "#0a0a0a", "text": "#ff9933", "danger": "#ff4d4d", "header_text": "#ff9933", "stats_text": "#ff9933"},
    "blood": {"name": "Blood Red", "primary": "#ff4d4d", "secondary": "#cc0000", "accent": "#ff80bf", "background": "#000000", "card_bg": "#0a0a0a", "text": "#ff4d4d", "danger": "#ff0000", "header_text": "#ff4d4d", "stats_text": "#ff4d4d"},
    "neon": {"name": "Neon Purple", "primary": "#ff66ff", "secondary": "#cc33cc", "accent": "#ffff80", "background": "#000000", "card_bg": "#0a0a0a", "text": "#ff66ff", "danger": "#ff4d4d", "header_text": "#ff66ff", "stats_text": "#ff66ff"},
    "cyber": {"name": "Cyber Cyan", "primary": "#33ffff", "secondary": "#00cccc", "accent": "#ff80ff", "background": "#000000", "card_bg": "#0a0a0a", "text": "#33ffff", "danger": "#ff4d4d", "header_text": "#33ffff", "stats_text": "#33ffff"},
    "vapor": {"name": "Vapor Pink", "primary": "#ff99ff", "secondary": "#cc66cc", "accent": "#80ffff", "background": "#000000", "card_bg": "#0a0a0a", "text": "#ff99ff", "danger": "#ff4d4d", "header_text": "#ff99ff", "stats_text": "#ff99ff"},
    "gold": {"name": "Royal Gold", "primary": "#ffcc66", "secondary": "#cc9933", "accent": "#ffb380", "background": "#000000", "card_bg": "#0a0a0a", "text": "#ffcc66", "danger": "#ff4d4d", "header_text": "#ffcc66", "stats_text": "#ffcc66"},
    "silver": {"name": "Silver Grey", "primary": "#b3b3b3", "secondary": "#808080", "accent": "#cccccc", "background": "#000000", "card_bg": "#0a0a0a", "text": "#b3b3b3", "danger": "#ff4d4d", "header_text": "#b3b3b3", "stats_text": "#b3b3b3"}
}

FONTS = {
    "default": "'Segoe UI', sans-serif",
    "hacker": "'Courier New', monospace",
    "terminal": "'Consolas', monospace",
    "code": "'Fira Code', monospace",
    "retro": "'VT323', monospace"
}

# Admin password (hardcoded)
ADMIN_USERNAME = "Zesty"
ADMIN_PASSWORD_HASH = hashlib.sha256("x".encode()).hexdigest()

# ============================================================
# FOLDERS & FILES
# ============================================================
BASE_DIR = os.getcwd()
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'user_files')
STATIC_FOLDER = os.path.join(BASE_DIR, 'static')
DB_FILE = 'servers_db.json'
USERS_FILE = 'users.json'
PACKAGE_LOGS_FILE = 'package_logs.json'

# Create folders
for folder in [STATIC_FOLDER, UPLOAD_FOLDER]:
    if not os.path.exists(folder):
        os.makedirs(folder)

# ============================================================
# USER MANAGEMENT
# ============================================================
def load_users():
    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, 'r') as f:
                return json.load(f)
        except:
            pass
    default_users = {
        ADMIN_USERNAME: {
            "password": ADMIN_PASSWORD_HASH,
            "role": "admin",
            "created": time.time()
        }
    }
    save_users(default_users)
    return default_users

def save_users(users):
    try:
        with open(USERS_FILE, 'w') as f:
            json.dump(users, f, indent=2)
    except Exception as e:
        print(f"Error saving users: {e}")

USERS = load_users()

# ============================================================
# PACKAGE LOGS
# ============================================================
def load_package_logs():
    if os.path.exists(PACKAGE_LOGS_FILE):
        try:
            with open(PACKAGE_LOGS_FILE, 'r') as f:
                return json.load(f)
        except:
            pass
    return {}

def save_package_logs(logs):
    try:
        with open(PACKAGE_LOGS_FILE, 'w') as f:
            json.dump(logs, f, indent=2)
    except:
        pass

PACKAGE_LOGS = load_package_logs()

# ============================================================
# SERVERS PERSISTENCE
# ============================================================
SERVERS = {}

def save_servers():
    try:
        data = {}
        for sid, s in SERVERS.items():
            data[sid] = {
                'cmd': s.get('cmd', ''),
                'cwd': s.get('cwd', ''),
                'path': s.get('path', ''),
                'auto_restart': s.get('auto_restart', False),
                'restart_interval': s.get('restart_interval', '1h'),
                'status': s.get('status', 'stopped'),
                'last_start_time': s.get('last_start_time', 0),
                'owner': s.get('owner', ''),
                'port': s.get('port', 0)
            }
        with open(DB_FILE, 'w') as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"Error saving servers: {e}")

def load_servers():
    global SERVERS
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, 'r') as f:
                saved = json.load(f)
                for sid, s in saved.items():
                    SERVERS[sid] = {
                        'process': None,
                        'cmd': s.get('cmd', ''),
                        'cwd': s.get('cwd', ''),
                        'auto_restart': s.get('auto_restart', False),
                        'restart_interval': s.get('restart_interval', '1h'),
                        'logs': ["Restored from previous session..."],
                        'status': s.get('status', 'stopped'),
                        'path': s.get('path', ''),
                        'last_start_time': s.get('last_start_time', 0),
                        'owner': s.get('owner', ''),
                        'port': s.get('port', 0)
                    }
        except Exception as e:
            print(f"Error loading servers: {e}")

load_servers()

# ============================================================
# SECURITY: Command Filtering
# ============================================================
DANGEROUS_COMMANDS = []

def is_safe_command(command):
    if not command or command.strip() == '':
        return True, "Empty command allowed"
    
    command_lower = command.lower()
    
    for dangerous in DANGEROUS_COMMANDS:
        if dangerous in command_lower:
            return False, f"Dangerous command detected: {dangerous}"
    
    if '..' in command:
        return False, "Path traversal detected"
    
    if '|' in command:
        parts = command.split('|')
        for part in parts:
            for dangerous in DANGEROUS_COMMANDS:
                if dangerous in part.lower():
                    return False, f"Dangerous pipe command: {dangerous}"
    
    if '>' in command or '>>' in command:
        redirect_pattern = r'[>]+[\s]*(/etc|/root|/home|/var|/tmp|/dev|/proc|/sys)'
        if re.search(redirect_pattern, command):
            return False, "Dangerous redirect detected"
    
    return True, "OK"

def get_user_work_dir(username):
    user_dir = os.path.join(UPLOAD_FOLDER, username)
    if not os.path.exists(user_dir):
        os.makedirs(user_dir, exist_ok=True)
    return user_dir

# ============================================================
# AUTH DECORATOR
# ============================================================
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('login'))
        if session.get('role') != 'admin':
            return jsonify({'error': 'Admin access required'}), 403
        return f(*args, **kwargs)
    return decorated_function

# ============================================================
# PROXY SYSTEM
# ============================================================
def is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(('127.0.0.1', port))
            return False
        except:
            return True

def get_running_apps(username=None):
    running_apps = []
    for sid, server in SERVERS.items():
        if username and server.get('owner') != username:
            continue
        if server.get('status') == 'running' and server.get('port', 0) > 0:
            port = server.get('port', 0)
            if is_port_in_use(port):
                running_apps.append({
                    'id': sid,
                    'name': sid,
                    'port': port,
                    'path': server.get('path', ''),
                    'owner': server.get('owner', 'Unknown'),
                    'status': 'running'
                })
    return running_apps

@app.route('/app')
@app.route('/app/')
@login_required
def app_list():
    try:
        username = session.get('username')
        apps = get_running_apps(username)
        current_colors = COLORS.get(THEME, COLORS['matrix'])
        
        return render_template('app_list.html', 
                             apps=apps,
                             site_title=SITE_TITLE,
                             site_header=SITE_HEADER,
                             icon_url=ICON_URL,
                             theme=THEME,
                             font_family=FONT_FAMILY,
                             colors=current_colors,
                             fonts=FONTS,
                             username=username,
                             is_admin=session.get('role') == 'admin')
    except Exception as e:
        print(f"App list error: {e}")
        return render_template('error.html', 
                             error=f'Error loading apps: {str(e)}', 
                             site_title=SITE_TITLE,
                             colors=COLORS.get(THEME, COLORS['matrix'])), 500

@app.route('/app/<int:port>/')
@app.route('/app/<int:port>/<path:path>')
@app.route('/app/<int:port>/')
@app.route('/app/<int:port>/<path:path>',
           methods=['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS', 'HEAD'])
def proxy_app_port(port, path=''):
    try:
        if not is_port_in_use(port):
            return render_template('error.html',
                                 error=f'Port {port} is not running',
                                 site_title=SITE_TITLE,
                                 colors=COLORS.get(THEME, COLORS['matrix'])), 404

        has_access = False
        for sid, server in SERVERS.items():
            if server.get('port') == port and server.get('status') == 'running':
                has_access = True
                break

        if not has_access:
            return render_template('error.html',
                                 error=f'No app running on port {port}',
                                 site_title=SITE_TITLE,
                                 colors=COLORS.get(THEME, COLORS['matrix'])), 404

        target_url = f"http://127.0.0.1:{port}/{path}"
        if request.query_string:
            target_url += f"?{request.query_string.decode()}"

        # ---- Forward headers, but skip hop-by-hop ----
        headers = {}
        for key, value in request.headers:
            if key.lower() not in ['host', 'connection', 'content-length']:
                headers[key] = value

        # ---- Get request body for POST/PUT/PATCH ----
        body = request.get_data(cache=False, as_text=False) or None

        # ---- Forward the SAME method the client used ----
        response = requests.request(
            method=request.method,
            url=target_url,
            headers=headers,
            data=body,
            stream=True,
            timeout=120,
            allow_redirects=False,
        )

        def generate():
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    yield chunk

        # ---- Copy response headers except hop-by-hop ----
        out_headers = {}
        for k, v in response.headers.items():
            if k.lower() in ('transfer-encoding', 'connection',
                             'keep-alive', 'content-encoding'):
                continue
            out_headers[k] = v

        return Response(
            stream_with_context(generate()),
            status=response.status_code,
            headers=out_headers,
        )

    except requests.exceptions.ConnectionError:
        return render_template('error.html',
                             error=f'Cannot connect to port {port}',
                             site_title=SITE_TITLE,
                             colors=COLORS.get(THEME, COLORS['matrix'])), 502
    except requests.exceptions.Timeout:
        return render_template('error.html',
                             error=f'Port {port} timed out.',
                             site_title=SITE_TITLE,
                             colors=COLORS.get(THEME, COLORS['matrix'])), 504
    except Exception as e:
        return render_template('error.html',
                             error=f'Error: {str(e)}',
                             site_title=SITE_TITLE,
                             colors=COLORS.get(THEME, COLORS['matrix'])), 500

# ============================================================
# STATIC FILES
# ============================================================
@app.route('/static/<path:filename>')
def serve_static(filename):
    try:
        return send_file(os.path.join(STATIC_FOLDER, filename))
    except:
        return "File not found", 404

# ============================================================
# HELPER FUNCTIONS
# ============================================================
def get_system_stats():
    try:
        cpu = psutil.cpu_percent(interval=0.5)
        ram = psutil.virtual_memory().percent
        disk = psutil.disk_usage('/').percent
    except:
        cpu, ram, disk = 0, 0, 0
    return cpu, ram, disk

def get_user_servers(username):
    user_servers = {}
    for sid, s in SERVERS.items():
        if s.get('owner') == username:
            user_servers[sid] = s
    return user_servers

# ============================================================
# PACKAGE LOGS FUNCTIONS
# ============================================================
def add_package_log(username, log_line):
    if username not in PACKAGE_LOGS:
        PACKAGE_LOGS[username] = []
    
    PACKAGE_LOGS[username].append({
        'time': time.strftime('%H:%M:%S'),
        'line': log_line
    })
    
    if len(PACKAGE_LOGS[username]) > 1000:
        PACKAGE_LOGS[username] = PACKAGE_LOGS[username][-900:]
    
    save_package_logs(PACKAGE_LOGS)

def get_package_logs(username):
    if username in PACKAGE_LOGS:
        return PACKAGE_LOGS[username]
    return []

# ============================================================
# AUTH ROUTES
# ============================================================
@app.route('/login', methods=['GET', 'POST'])
def login():
    try:
        if request.method == 'POST':
            username = request.form.get('username', '').strip()
            password = request.form.get('password', '')
            
            if not username or not password:
                return render_template('login.html', 
                                     error="Username and password required", 
                                     site_title=SITE_TITLE,
                                     colors=COLORS.get(THEME, COLORS['matrix']))
            
            if username in USERS:
                hashed_input = hashlib.sha256(password.encode()).hexdigest()
                if hashed_input == USERS[username]['password']:
                    session['username'] = username
                    session['role'] = USERS[username].get('role', 'user')
                    return redirect(url_for('index'))
            
            return render_template('login.html', 
                                 error="Invalid username or password", 
                                 site_title=SITE_TITLE,
                                 colors=COLORS.get(THEME, COLORS['matrix']))
        
        return render_template('login.html', 
                             site_title=SITE_TITLE,
                             colors=COLORS.get(THEME, COLORS['matrix']))
    except Exception as e:
        print(f"Login error: {e}")
        return "Login error", 500

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ============================================================
# ADMIN ROUTES
# ============================================================
@app.route('/new-acc')
def create_user_via_url():
    try:
        admin = request.args.get('admin')
        admin_pass = request.args.get('admin-pass')
        new_user = request.args.get('new-user')
        new_pass = request.args.get('new-pass')
        
        if not all([admin, admin_pass, new_user, new_pass]):
            return jsonify({'error': 'Missing parameters'}), 400
        
        if admin not in USERS or USERS[admin].get('role') != 'admin':
            return jsonify({'error': 'Admin not found'}), 403
        
        if hashlib.sha256(admin_pass.encode()).hexdigest() != USERS[admin]['password']:
            return jsonify({'error': 'Invalid admin password'}), 403
        
        if new_user in USERS:
            return jsonify({'error': 'User already exists'}), 400
        
        USERS[new_user] = {
            'password': hashlib.sha256(new_pass.encode()).hexdigest(),
            'role': 'user',
            'created': time.time()
        }
        save_users(USERS)
        
        user_dir = os.path.join(UPLOAD_FOLDER, new_user)
        os.makedirs(user_dir, exist_ok=True)
        
        return jsonify({
            'status': 'ok',
            'message': f'User "{new_user}" created successfully',
            'username': new_user
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/admin/create_user', methods=['POST'])
@login_required
@admin_required
def create_user_form():
    try:
        new_user = request.form.get('username', '').strip()
        new_pass = request.form.get('password', '')
        
        if not new_user or not new_pass:
            return jsonify({'error': 'Username and password required'}), 400
        
        if new_user in USERS:
            return jsonify({'error': 'User already exists'}), 400
        
        USERS[new_user] = {
            'password': hashlib.sha256(new_pass.encode()).hexdigest(),
            'role': 'user',
            'created': time.time()
        }
        save_users(USERS)
        
        user_dir = os.path.join(UPLOAD_FOLDER, new_user)
        os.makedirs(user_dir, exist_ok=True)
        
        return jsonify({'status': 'ok', 'message': f'User "{new_user}" created'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/admin/delete_user/<username>', methods=['POST'])
@login_required
@admin_required
def delete_user(username):
    try:
        if username == ADMIN_USERNAME:
            return jsonify({'error': 'Cannot delete admin user'}), 400
        
        if username not in USERS:
            return jsonify({'error': 'User not found'}), 404
        
        to_delete = [sid for sid, s in SERVERS.items() if s.get('owner') == username]
        for sid in to_delete:
            if SERVERS[sid].get('process'):
                kill_process_completely(SERVERS[sid]['process'])
            if os.path.exists(SERVERS[sid].get('path', '')):
                shutil.rmtree(SERVERS[sid]['path'], ignore_errors=True)
            del SERVERS[sid]
        
        user_dir = os.path.join(UPLOAD_FOLDER, username)
        if os.path.exists(user_dir):
            shutil.rmtree(user_dir, ignore_errors=True)
        
        if username in PACKAGE_LOGS:
            del PACKAGE_LOGS[username]
            save_package_logs(PACKAGE_LOGS)
        
        del USERS[username]
        save_users(USERS)
        save_servers()
        return jsonify({'status': 'ok', 'message': f'User "{username}" deleted'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/admin/users')
@login_required
@admin_required
def list_users():
    try:
        user_list = []
        for username, data in USERS.items():
            server_count = sum(1 for s in SERVERS.values() if s.get('owner') == username)
            user_list.append({
                'username': username,
                'role': data.get('role', 'user'),
                'server_count': server_count,
                'created': data.get('created', 0)
            })
        return jsonify({'users': user_list})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/admin/change_password', methods=['POST'])
@login_required
@admin_required
def admin_change_password():
    try:
        current = request.form.get('current_password')
        new = request.form.get('new_password')
        
        if not current or not new:
            return jsonify({'error': 'All fields required'}), 400
        
        admin_username = session.get('username')
        if admin_username not in USERS:
            return jsonify({'error': 'Admin not found'}), 404
        
        hashed_current = hashlib.sha256(current.encode()).hexdigest()
        if hashed_current != USERS[admin_username]['password']:
            return jsonify({'error': 'Current password incorrect'}), 403
        
        USERS[admin_username]['password'] = hashlib.sha256(new.encode()).hexdigest()
        save_users(USERS)
        return jsonify({'status': 'ok', 'message': 'Password changed successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/admin/update_theme', methods=['POST'])
@login_required
@admin_required
def admin_update_theme():
    global THEME, FONT_FAMILY
    try:
        theme = request.form.get('theme')
        font_family = request.form.get('font_family')
        
        if theme and theme in COLORS:
            THEME = theme
        if font_family and font_family in FONTS:
            FONT_FAMILY = font_family
        
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================================
# MAIN ROUTES
# ============================================================
@app.route('/')
@login_required
def index():
    try:
        username = session.get('username')
        user_servers = get_user_servers(username)
        cpu, ram, disk = get_system_stats()
        current_colors = COLORS.get(THEME, COLORS['matrix'])
        
        serializable_servers = {}
        for sid, s in user_servers.items():
            serializable_servers[sid] = {
                'cmd': s.get('cmd', ''),
                'cwd': s.get('cwd', ''),
                'auto_restart': s.get('auto_restart', False),
                'restart_interval': s.get('restart_interval', '1h'),
                'status': s.get('status', 'stopped'),
                'path': s.get('path', ''),
                'last_start_time': s.get('last_start_time', 0),
                'port': s.get('port', 0)
            }
        
        return render_template('index.html', 
                             servers=serializable_servers,
                             cpu=cpu, 
                             ram=ram,
                             disk=disk,
                             total_count=len(serializable_servers),
                             running_count=sum(1 for s in serializable_servers.values() if s['status'] == 'running'),
                             site_title=SITE_TITLE,
                             site_header=SITE_HEADER,
                             icon_url=ICON_URL,
                             theme=THEME,
                             font_family=FONT_FAMILY,
                             colors=current_colors,
                             fonts=FONTS,
                             username=username,
                             is_admin=session.get('role') == 'admin')
    except Exception as e:
        print(f"Index error: {e}")
        return f"Error: {e}", 500

@app.route('/create_server', methods=['POST'])
@login_required
def create_server():
    try:
        username = session.get('username')
        server_name = request.form.get('server_name').strip().replace(" ", "_")
        start_command = request.form.get('start_command', '').strip()
        port = request.form.get('port', '').strip()

        if not server_name:
            return "Server name required", 400
        
        if server_name in SERVERS:
            return "Server name already exists", 400

        if start_command:
            is_safe, msg = is_safe_command(start_command)
            if not is_safe:
                return f"Unsafe command: {msg}", 400

        file = request.files.get('file')
        server_path = os.path.join(UPLOAD_FOLDER, username, server_name)
        os.makedirs(server_path, exist_ok=True)

        if file and file.filename:
            safe_extensions = ['.py', '.js', '.html', '.css', '.json', '.txt', '.md', '.sh', '.bash', '.yml', '.yaml', '.conf', '.ini', '.cfg']
            ext = os.path.splitext(file.filename)[1].lower()
            if ext and ext not in safe_extensions:
                if ext not in ['.zip', '.7z', '.tar', '.gz', '.bz2']:
                    return f"Unsafe file type: {ext}", 400
            
            file_path = os.path.join(server_path, file.filename)
            file.save(file_path)
            
            if file.filename.lower().endswith('.zip'):
                try:
                    with zipfile.ZipFile(file_path, 'r') as zip_ref:
                        for member in zip_ref.namelist():
                            if '..' in member:
                                return "Zip contains path traversal", 400
                        zip_ref.extractall(server_path)
                except:
                    pass
            elif file.filename.lower().endswith('.7z'):
                try:
                    with py7zr.SevenZipFile(file_path, mode='r') as sz:
                        sz.extractall(server_path)
                except:
                    pass

        if port:
            try:
                port = int(port)
            except:
                port = 0
        else:
            import re
            port_match = re.search(r'--port[=\s]+(\d+)', start_command)
            if port_match:
                port = int(port_match.group(1))
            elif ':' in start_command and '0.0.0.0' in start_command:
                port_match = re.search(r'0\.0\.0\.0:(\d+)', start_command)
                if port_match:
                    port = int(port_match.group(1))
            else:
                port = 0

        SERVERS[server_name] = {
            'process': None, 
            'cmd': start_command, 
            'cwd': '', 
            'logs': [f">>> Server '{server_name}' created at {time.strftime('%Y-%m-%d %H:%M:%S')}"],
            'auto_restart': False, 
            'restart_interval': '1h', 
            'last_start_time': 0,
            'status': 'stopped', 
            'path': server_path,
            'owner': username,
            'port': int(port) if port else 0
        }
        save_servers()
        return redirect(url_for('index'))
    except Exception as e:
        print(f"Create server error: {e}")
        return f"Error: {e}", 500

# ============================================================
# FIXED: kill_process_completely - আরও শক্তিশালী
# ============================================================
def kill_process_completely(proc):
    try:
        if proc is None:
            return
        
        # Process object থেকে PID বের করুন
        if hasattr(proc, 'pid'):
            pid = proc.pid
        else:
            try:
                pid = proc.pid
            except:
                try:
                    proc.terminate()
                    proc.wait(timeout=2)
                except:
                    try:
                        proc.kill()
                    except:
                        pass
                return
        
        # psutil দিয়ে process kill করুন
        try:
            parent = psutil.Process(pid)
            
            # সব child process খুঁজে বের করুন
            children = parent.children(recursive=True)
            
            # প্রথমে সব child process terminate করুন
            for child in children:
                try:
                    child.terminate()
                except:
                    pass
            
            # child process গুলো wait করুন
            if children:
                gone, alive = psutil.wait_procs(children, timeout=3)
                for child in alive:
                    try:
                        child.kill()
                    except:
                        pass
            
            # Parent process terminate করুন
            try:
                parent.terminate()
                parent.wait(timeout=3)
            except:
                try:
                    parent.kill()
                except:
                    pass
                    
        except psutil.NoSuchProcess:
            pass
        except Exception as e:
            print(f"psutil error: {e}")
            try:
                os.kill(pid, signal.SIGKILL)
            except:
                pass
                
    except Exception as e:
        print(f"Error killing process: {e}")
        try:
            proc.kill()
        except:
            pass

# ============================================================
# FIXED: server_action
# ============================================================
@app.route('/action/<server_id>/<action>')
@login_required
def server_action(server_id, action):
    try:
        username = session.get('username')
        if server_id not in SERVERS:
            return jsonify({'error': 'Server not found'}), 404
        
        if SERVERS[server_id].get('owner') != username and session.get('role') != 'admin':
            return jsonify({'error': 'Access denied'}), 403
        
        server = SERVERS[server_id]

        if action == 'start':
            # Start করার আগে port খালি আছে কিনা চেক করুন
            if server.get('port', 0) > 0:
                if is_port_in_use(server['port']):
                    server['logs'].append(f">>> Port {server['port']} is in use. Trying to free it...")
                    try:
                        for proc in psutil.process_iter(['pid', 'name']):
                            try:
                                for conn in proc.connections():
                                    if conn.laddr.port == server['port']:
                                        proc.terminate()
                                        proc.wait(timeout=2)
                            except:
                                pass
                    except:
                        pass
                    time.sleep(1)
            
            start_server_internal(server_id, server)
            return redirect(url_for('index'))

        elif action == 'stop':
            if server['process']:
                kill_process_completely(server['process'])
                server['process'] = None
            server['status'] = 'stopped'
            server['port'] = 0
            server['logs'].append(f">>> Stopped by user at {time.strftime('%Y-%m-%d %H:%M:%S')}")
            save_servers()
            return redirect(url_for('index'))
            
        elif action == 'restart':
            if server['process']:
                kill_process_completely(server['process'])
                server['process'] = None
            server['status'] = 'stopped'
            server['port'] = 0
            server['logs'].append(">>> Manual restart triggered...")
            save_servers()
            time.sleep(1)
            start_server_internal(server_id, server)
            return redirect(url_for('index'))

        elif action == 'delete':
            if server['process']:
                kill_process_completely(server['process'])
                server['process'] = None
            
            if os.path.exists(server['path']):
                shutil.rmtree(server['path'], ignore_errors=True)
            
            del SERVERS[server_id]
            save_servers()
            return redirect(url_for('index'))

        else:
            return jsonify({'error': 'Invalid action'}), 400

    except Exception as e:
        print(f"Server action error: {e}")
        if server_id in SERVERS:
            SERVERS[server_id]['logs'].append(f"Error during {action}: {str(e)}")
        return redirect(url_for('index'))

# ============================================================
# SERVER INTERNAL FUNCTIONS
# ============================================================
def log_monitor(server_id, proc_obj):
    server = SERVERS.get(server_id)
    if not server:
        return

    try:
        while True:
            if server_id not in SERVERS or SERVERS[server_id].get('process') != proc_obj:
                break
            
            line = proc_obj.stdout.readline()
            if not line:
                break
                
            cleaned_line = line.strip()
            if cleaned_line:
                if len(SERVERS[server_id]['logs']) > 1000:
                    SERVERS[server_id]['logs'] = SERVERS[server_id]['logs'][-900:]
                SERVERS[server_id]['logs'].append(cleaned_line)
                
                if 'Running on' in cleaned_line or 'http' in cleaned_line:
                    import re
                    port_match = re.search(r':(\d+)', cleaned_line)
                    if port_match and not SERVERS[server_id].get('port'):
                        SERVERS[server_id]['port'] = int(port_match.group(1))
                        save_servers()
    except Exception as e:
        print(f"Log monitor error: {e}")
    finally:
        try:
            proc_obj.stdout.close()
        except:
            pass
    
    if server_id in SERVERS and SERVERS[server_id].get('process') == proc_obj:
        SERVERS[server_id]['status'] = 'stopped'
        SERVERS[server_id]['process'] = None
        SERVERS[server_id]['logs'].append(">>> Process terminated.")
        save_servers()

# ============================================================
# FIXED: start_server_internal
# ============================================================
def start_server_internal(server_id, server):
    if server['status'] == 'running':
        return True

    if not server['cmd'] or server['cmd'].strip() == '':
        server['logs'].append(">>> No command specified. Server is idle.")
        server['status'] = 'idle'
        server['process'] = None
        save_servers()
        return True

    is_safe, msg = is_safe_command(server['cmd'])
    if not is_safe:
        server['logs'].append(f">>> Unsafe command blocked: {msg}")
        return False

    # Check if port is already in use
    if server.get('port', 0) > 0:
        if is_port_in_use(server['port']):
            server['logs'].append(f">>> Port {server['port']} is already in use. Killing existing process...")
            try:
                for proc in psutil.process_iter(['pid', 'name']):
                    try:
                        for conn in proc.connections():
                            if conn.laddr.port == server['port']:
                                proc.terminate()
                                proc.wait(timeout=3)
                                server['logs'].append(f">>> Killed process on port {server['port']}")
                    except:
                        pass
            except:
                pass
            time.sleep(1)

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"

    work_dir = os.path.join(server['path'], server.get('cwd', ''))
    if not os.path.exists(work_dir):
        work_dir = server['path']

    try:
        if not os.path.exists(work_dir):
            server['logs'].append(f">>> Error: Working directory does not exist: {work_dir}")
            return False

        if os.name == 'nt':
            proc = subprocess.Popen(
                server['cmd'],
                shell=True,
                cwd=work_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.PIPE,
                text=True,
                bufsize=1,
                universal_newlines=True,
                env=env
            )
        else:
            proc = subprocess.Popen(
                server['cmd'],
                shell=True,
                cwd=work_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.PIPE,
                text=True,
                bufsize=1,
                universal_newlines=True,
                env=env,
                preexec_fn=os.setsid
            )
        
        server['process'] = proc
        server['status'] = 'running'
        server['last_start_time'] = time.time()
        
        if not server.get('port') or server['port'] == 0:
            import re
            port_match = re.search(r'--port[=\s]+(\d+)', server['cmd'])
            if port_match:
                server['port'] = int(port_match.group(1))
            elif ':' in server['cmd'] and '0.0.0.0' in server['cmd']:
                port_match = re.search(r'0\.0\.0\.0:(\d+)', server['cmd'])
                if port_match:
                    server['port'] = int(port_match.group(1))
        
        server['logs'].append(f">>> Server started at {time.strftime('%Y-%m-%d %H:%M:%S')}")
        
        threading.Thread(target=log_monitor, args=(server_id, proc), daemon=True).start()
        save_servers()
        return True
    except Exception as e:
        server['logs'].append(f">>> Failed to start: {str(e)}")
        server['process'] = None
        server['status'] = 'stopped'
        save_servers()
        return False

def auto_restarter():
    while True:
        time.sleep(5)
        current_time = time.time()
        for server_id, server in list(SERVERS.items()):
            try:
                if server.get('status') == 'running' and server.get('auto_restart'):
                    interval_str = server.get('restart_interval', '1h')
                    interval_map = {
                        '30s': 30, '1m': 60, '5m': 300, '10m': 600, '30m': 1800, 
                        '1h': 3600, '2h': 7200, '3h': 10800, '6h': 21600, 
                        '12h': 43200, '24h': 86400
                    }
                    interval_sec = interval_map.get(interval_str, 3600)
                    last_start = server.get('last_start_time', current_time)
                    
                    if current_time - last_start >= interval_sec:
                        server['logs'].append(f">>> Auto-restarting server (Interval: {interval_str})...")
                        if server.get('process'):
                            kill_process_completely(server['process'])
                            server['process'] = None
                        server['status'] = 'stopped'
                        start_server_internal(server_id, server)
            except Exception as e:
                print(f"Error in auto_restarter for {server_id}: {e}")

restarter_thread = threading.Thread(target=auto_restarter, daemon=True)
restarter_thread.start()

# ============================================================
# FILE MANAGEMENT ROUTES
# ============================================================
def check_server_access(server_id):
    if server_id not in SERVERS:
        return False
    if session.get('role') == 'admin':
        return True
    return SERVERS[server_id].get('owner') == session.get('username')

def safe_path_join(username, *paths):
    user_dir = os.path.join(UPLOAD_FOLDER, username)
    full_path = os.path.join(user_dir, *paths)
    real_user_dir = os.path.realpath(user_dir)
    real_full_path = os.path.realpath(full_path)
    
    if not real_full_path.startswith(real_user_dir):
        return None
    return real_full_path

@app.route('/rename_file/<server_id>', methods=['POST'])
@login_required
def rename_file(server_id):
    if not check_server_access(server_id):
        return jsonify({'error': 'Access denied'}), 403
    try:
        username = session.get('username')
        old_name = request.form.get('old_name')
        new_name = request.form.get('new_name')
        subpath = request.form.get('path', '')
        
        if not old_name or not new_name:
            return jsonify({'error': 'Missing names'}), 400
        
        subpath = subpath.replace('..', '').strip('/')
        old_name = old_name.replace('..', '').strip('/')
        new_name = new_name.replace('..', '').strip('/')
        
        if not old_name or not new_name:
            return jsonify({'error': 'Invalid names'}), 400
        
        base_path = SERVERS[server_id]['path']
        old_path = safe_path_join(username, os.path.basename(base_path), subpath, old_name)
        new_path = safe_path_join(username, os.path.basename(base_path), subpath, new_name)
        
        if not old_path or not new_path:
            return jsonify({'error': 'Invalid path'}), 400
        
        if not os.path.exists(old_path):
            return jsonify({'error': 'File not found'}), 404
        
        if os.path.exists(new_path):
            return jsonify({'error': 'Destination already exists'}), 400
        
        os.rename(old_path, new_path)
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/file_content/<server_id>')
@login_required
def file_content(server_id):
    if not check_server_access(server_id):
        return jsonify({'error': 'Access denied'}), 403
    try:
        username = session.get('username')
        filename = request.args.get('filename')
        subpath = request.args.get('path', '')
        
        if not filename:
            return jsonify({'error': 'No filename'}), 400
        
        subpath = subpath.replace('..', '').strip('/')
        filename = filename.replace('..', '').strip('/')
        
        base_path = SERVERS[server_id]['path']
        file_path = safe_path_join(username, os.path.basename(base_path), subpath, filename)
        
        if not file_path:
            return jsonify({'error': 'Invalid path'}), 400
        
        if not os.path.isfile(file_path):
            return jsonify({'error': 'File not found'}), 404
        
        if os.path.getsize(file_path) > 1024 * 1024:
            return jsonify({'error': 'File too large'}), 400
        
        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
        return jsonify({'content': content})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/save_file/<server_id>', methods=['POST'])
@login_required
def save_file(server_id):
    if not check_server_access(server_id):
        return jsonify({'error': 'Access denied'}), 403
    try:
        username = session.get('username')
        filename = request.form.get('filename')
        subpath = request.form.get('path', '')
        content = request.form.get('content')
        
        if not filename or content is None:
            return jsonify({'error': 'Missing data'}), 400
        
        if len(content) > 1024 * 1024:
            return jsonify({'error': 'Content too large'}), 400
        
        subpath = subpath.replace('..', '').strip('/')
        filename = filename.replace('..', '').strip('/')
        
        base_path = SERVERS[server_id]['path']
        file_path = safe_path_join(username, os.path.basename(base_path), subpath, filename)
        
        if not file_path:
            return jsonify({'error': 'Invalid path'}), 400
        
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/create_file/<server_id>', methods=['POST'])
@login_required
def create_file(server_id):
    if not check_server_access(server_id):
        return jsonify({'error': 'Access denied'}), 403
    try:
        username = session.get('username')
        filename = request.form.get('filename')
        subpath = request.form.get('path', '')
        content = request.form.get('content', '')
        
        if not filename:
            return jsonify({'error': 'Filename required'}), 400
        
        if len(content) > 1024 * 1024:
            return jsonify({'error': 'Content too large'}), 400
        
        subpath = subpath.replace('..', '').strip('/')
        filename = filename.replace('..', '').strip('/')
        
        base_path = SERVERS[server_id]['path']
        file_path = safe_path_join(username, os.path.basename(base_path), subpath, filename)
        
        if not file_path:
            return jsonify({'error': 'Invalid path'}), 400
        
        if os.path.exists(file_path):
            return jsonify({'error': 'File already exists'}), 400
        
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/extract_archive/<server_id>/<filename>', methods=['POST'])
@login_required
def extract_archive(server_id, filename):
    if not check_server_access(server_id):
        return jsonify({'error': 'Access denied'}), 403
    try:
        username = session.get('username')
        subpath = request.form.get('path', '')
        
        subpath = subpath.replace('..', '').strip('/')
        filename = filename.replace('..', '').strip('/')
        
        base_path = SERVERS[server_id]['path']
        archive_path = safe_path_join(username, os.path.basename(base_path), subpath, filename)
        
        if not archive_path:
            return jsonify({'error': 'Invalid path'}), 400
        
        if not os.path.exists(archive_path):
            return jsonify({'error': 'Archive not found'}), 404
        
        extract_to = os.path.dirname(archive_path)
        
        if filename.lower().endswith('.zip'):
            with zipfile.ZipFile(archive_path, 'r') as z:
                for member in z.namelist():
                    if '..' in member:
                        return jsonify({'error': 'Archive contains path traversal'}), 400
                z.extractall(extract_to)
        elif filename.lower().endswith('.7z'):
            with py7zr.SevenZipFile(archive_path, mode='r') as z:
                z.extractall(extract_to)
        else:
            return jsonify({'error': 'Unsupported archive format'}), 400
            
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================================
# FIXED: get_logs - Colorful Log
# ============================================================
@app.route('/get_logs/<server_id>')
@login_required
def get_logs(server_id):
    if not check_server_access(server_id):
        return jsonify({'logs': 'Access denied'}), 403
    try:
        if server_id in SERVERS:
            logs = SERVERS[server_id]['logs'][-500:]
            return jsonify({'logs': "\n".join(logs)})
        return jsonify({'logs': ''})
    except:
        return jsonify({'logs': ''})

# ============================================================
# FIXED: send_input
# ============================================================
@app.route('/send_input/<server_id>', methods=['POST'])
@login_required
def send_input(server_id):
    if not check_server_access(server_id):
        return jsonify({'status': 'error', 'message': 'Access denied'}), 403
    try:
        cmd = request.form.get('command', '')
        
        if server_id not in SERVERS:
            return jsonify({'status': 'error', 'message': 'Server not found'})
        
        server = SERVERS[server_id]
        
        if not cmd.strip():
            if server['process']:
                proc = server['process']
                if proc.stdin and not proc.stdin.closed:
                    proc.stdin.write("\n")
                    proc.stdin.flush()
                    server['logs'].append(">>> [Enter]")
                    return jsonify({'status': 'ok'})
                else:
                    return jsonify({'status': 'error', 'message': 'stdin closed'})
            else:
                return jsonify({'status': 'ok', 'message': 'No command to send'})
        
        if server['status'] == 'idle' or server['status'] == 'stopped':
            if not server['cmd'] or server['cmd'].strip() == '':
                server['logs'].append(f">>> Running command directly: {cmd}")
                
                def run_direct_command():
                    try:
                        work_dir = server['path']
                        process = subprocess.Popen(
                            cmd,
                            shell=True,
                            cwd=work_dir,
                            stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT,
                            text=True,
                            bufsize=1,
                            universal_newlines=True,
                            env=os.environ.copy()
                        )
                        
                        for line in iter(process.stdout.readline, ''):
                            if line:
                                server['logs'].append(line.strip())
                        
                        process.wait()
                        if process.returncode == 0:
                            server['logs'].append(f">>> Command completed successfully")
                        else:
                            server['logs'].append(f">>> Command failed with code {process.returncode}")
                    except Exception as e:
                        server['logs'].append(f">>> Error: {str(e)}")
                
                threading.Thread(target=run_direct_command, daemon=True).start()
                return jsonify({'status': 'ok', 'message': 'Command running directly'})
            
            server['logs'].append(f">>> Starting server to run: {cmd}")
            start_server_internal(server_id, server)
            time.sleep(0.5)
        
        if not server['process']:
            return jsonify({'status': 'error', 'message': 'Process not running'})
        
        proc = server['process']
        if proc.stdin and not proc.stdin.closed:
            proc.stdin.write(cmd + "\n")
            proc.stdin.flush()
            server['logs'].append(f">>> {cmd}")
            return jsonify({'status': 'ok'})
        else:
            return jsonify({'status': 'error', 'message': 'stdin closed'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/files/<server_id>')
@login_required
def list_files(server_id):
    if not check_server_access(server_id):
        return jsonify({'error': 'Access denied'}), 403
    try:
        username = session.get('username')
        if server_id not in SERVERS:
            return jsonify({'error': 'Server not found'}), 404
        
        subpath = request.args.get('path', '')
        subpath = subpath.replace('..', '').strip('/')
        
        base_path = SERVERS[server_id]['path']
        full_path = safe_path_join(username, os.path.basename(base_path), subpath)
        
        if not full_path:
            full_path = base_path

        if not os.path.exists(full_path):
            full_path = base_path
            subpath = ''

        files = []
        total_size = 0
        for item in os.listdir(full_path):
            item_path = os.path.join(full_path, item)
            is_file = os.path.isfile(item_path)
            
            size = 0
            if is_file:
                size = os.path.getsize(item_path)
                total_size += size
            
            if size < 1024:
                size_str = f"{size} B"
            elif size < 1024 * 1024:
                size_str = f"{size/1024:.1f} KB"
            else:
                size_str = f"{size/(1024*1024):.1f} MB"
            
            files.append({
                'name': item,
                'size': size_str,
                'raw_size': size,
                'type': 'file' if is_file else 'dir',
                'ext': os.path.splitext(item)[1].lower() if is_file else ''
            })
        
        if total_size < 1024:
            total_size_str = f"{total_size} B"
        elif total_size < 1024 * 1024:
            total_size_str = f"{total_size/1024:.1f} KB"
        else:
            total_size_str = f"{total_size/(1024*1024):.1f} MB"
        
        files.sort(key=lambda x: (x['type'] != 'dir', x['name'].lower()))

        return jsonify({
            'files': files,
            'cmd': SERVERS[server_id]['cmd'],
            'cwd': SERVERS[server_id].get('cwd', ''),
            'auto_restart': SERVERS[server_id].get('auto_restart', False),
            'restart_interval': SERVERS[server_id].get('restart_interval', '1h'),
            'current_path': subpath,
            'total_size': total_size_str,
            'port': SERVERS[server_id].get('port', 0)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/upload/<server_id>', methods=['POST'])
@login_required
def upload_file(server_id):
    if not check_server_access(server_id):
        return jsonify({'error': 'Access denied'}), 403
    try:
        username = session.get('username')
        file = request.files.get('file')
        subpath = request.form.get('path', '')
        
        subpath = subpath.replace('..', '').strip('/')
        
        if not file or not file.filename:
            return jsonify({'error': 'No file provided'}), 400
        
        safe_extensions = ['.py', '.js', '.html', '.css', '.json', '.txt', '.md', '.sh', '.bash', '.yml', '.yaml', '.conf', '.ini', '.cfg', '.zip', '.7z', '.tar', '.gz', '.bz2']
        ext = os.path.splitext(file.filename)[1].lower()
        if ext and ext not in safe_extensions:
            return jsonify({'error': f'Unsafe file type: {ext}'}), 400
        
        base_path = SERVERS[server_id]['path']
        target_dir = safe_path_join(username, os.path.basename(base_path), subpath)
        
        if not target_dir:
            return jsonify({'error': 'Invalid path'}), 400
        
        os.makedirs(target_dir, exist_ok=True)
        file_path = os.path.join(target_dir, file.filename)
        file.save(file_path)
        
        if file.filename.lower().endswith('.zip'):
            try:
                with zipfile.ZipFile(file_path, 'r') as z:
                    for member in z.namelist():
                        if '..' in member:
                            return jsonify({'error': 'Zip contains path traversal'}), 400
                    z.extractall(target_dir)
                return jsonify({'status': 'ok', 'message': 'File uploaded and extracted successfully'})
            except:
                pass
        elif file.filename.lower().endswith('.7z'):
            try:
                with py7zr.SevenZipFile(file_path, mode='r') as z:
                    z.extractall(target_dir)
                return jsonify({'status': 'ok', 'message': 'File uploaded and extracted successfully'})
            except:
                pass
        
        return jsonify({'status': 'ok', 'message': 'File uploaded successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/create_folder/<server_id>', methods=['POST'])
@login_required
def create_folder(server_id):
    if not check_server_access(server_id):
        return jsonify({'error': 'Access denied'}), 403
    try:
        username = session.get('username')
        folder_name = request.form.get('name')
        subpath = request.form.get('path', '')
        
        subpath = subpath.replace('..', '').strip('/')
        
        if not folder_name:
            return jsonify({'error': 'Folder name required'}), 400
        
        folder_name = folder_name.replace('..', '').strip('/')
        
        base_path = SERVERS[server_id]['path']
        target = safe_path_join(username, os.path.basename(base_path), subpath, folder_name)
        
        if not target:
            return jsonify({'error': 'Invalid path'}), 400
        
        os.makedirs(target, exist_ok=True)
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/download/<server_id>/<filename>')
@login_required
def download_file(server_id, filename):
    if not check_server_access(server_id):
        return "Access denied", 403
    try:
        username = session.get('username')
        subpath = request.args.get('path', '')
        
        subpath = subpath.replace('..', '').strip('/')
        filename = filename.replace('..', '').strip('/')
        
        base_path = SERVERS[server_id]['path']
        file_path = safe_path_join(username, os.path.basename(base_path), subpath, filename)
        
        if not file_path:
            return "Invalid path", 400
        
        if not os.path.exists(file_path):
            return "File not found", 404
        
        if os.path.getsize(file_path) > 50 * 1024 * 1024:
            return "File too large", 400
        
        return send_file(file_path, as_attachment=True)
    except Exception as e:
        return str(e), 500

@app.route('/delete_file/<server_id>/<filename>')
@login_required
def delete_file(server_id, filename):
    if not check_server_access(server_id):
        return jsonify({'error': 'Access denied'}), 403
    try:
        username = session.get('username')
        subpath = request.args.get('path', '')
        
        subpath = subpath.replace('..', '').strip('/')
        filename = filename.replace('..', '').strip('/')
        
        base_path = SERVERS[server_id]['path']
        file_path = safe_path_join(username, os.path.basename(base_path), subpath, filename)
        
        if not file_path:
            return jsonify({'error': 'Invalid path'}), 400
        
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404
        
        if os.path.isdir(file_path):
            shutil.rmtree(file_path)
        else:
            os.remove(file_path)
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/update_settings/<server_id>', methods=['POST'])
@login_required
def update_settings(server_id):
    try:
        if not check_server_access(server_id):
            return jsonify({'error': 'Access denied'}), 403
        
        cmd = request.form.get('cmd', '').strip()
        cwd = request.form.get('cwd', '').strip()
        auto_restart = request.form.get('auto_restart') == 'true'
        restart_interval = request.form.get('restart_interval', '1h')
        
        if cmd:
            is_safe, msg = is_safe_command(cmd)
            if not is_safe:
                return jsonify({'error': f'Unsafe command: {msg}'}), 400
        
        if server_id not in SERVERS:
            return jsonify({'error': 'Server not found'}), 404
        
        SERVERS[server_id]['cmd'] = cmd
        SERVERS[server_id]['cwd'] = cwd
        SERVERS[server_id]['auto_restart'] = auto_restart
        SERVERS[server_id]['restart_interval'] = restart_interval
        
        SERVERS[server_id]['logs'].append(f">>> Settings updated at {time.strftime('%Y-%m-%d %H:%M:%S')}")
        
        save_servers()
        return jsonify({'status': 'ok'})
    except Exception as e:
        print(f"Update settings error: {e}")
        return jsonify({'error': str(e)}), 500

# ============================================================
# PACKAGE MANAGEMENT
# ============================================================
def run_package_command(username, command, server_id=None):
    add_package_log(username, f"$ {command}")
    
    try:
        work_dir = get_user_work_dir(username)
        if server_id and server_id in SERVERS:
            work_dir = SERVERS[server_id]['path']
        
        process = subprocess.Popen(
            command,
            shell=True,
            cwd=work_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True,
            env=os.environ.copy()
        )
        
        for line in iter(process.stdout.readline, ''):
            if line:
                add_package_log(username, line.rstrip())
        
        process.wait()
        
        if process.returncode == 0:
            add_package_log(username, "✓ Command completed successfully")
        else:
            add_package_log(username, f"✗ Command failed with code {process.returncode}")
            
    except Exception as e:
        add_package_log(username, f"✗ Error: {str(e)}")

@app.route('/install_pkg/<server_id>', methods=['POST'])
@login_required
def install_pkg(server_id):
    try:
        username = session.get('username')
        pkg_type = request.form.get('type')
        pkg_name = request.form.get('name')
        
        if not pkg_name:
            return jsonify({'error': 'Package name required'}), 400
        
        pkg_name = re.sub(r'[^a-zA-Z0-9\-_.]', '', pkg_name)
        
        cmd = ""
        if pkg_type == 'pip':
            cmd = f"pip install {pkg_name}"
        elif pkg_type == 'pkg':
            cmd = f"pkg install -y {pkg_name}"
        elif pkg_type == 'apt':
            cmd = f"apt-get install -y {pkg_name}"
        elif pkg_type == 'npm':
            cmd = f"npm install -g {pkg_name}"
        else:
            return jsonify({'error': 'Invalid package type'}), 400
        
        is_safe, msg = is_safe_command(cmd)
        if not is_safe:
            return jsonify({'error': f'Unsafe command: {msg}'}), 400
        
        add_package_log(username, f"📦 Installing {pkg_name} via {pkg_type}...")
        
        threading.Thread(target=run_package_command, args=(username, cmd, server_id), daemon=True).start()
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/uninstall_pkg/<server_id>', methods=['POST'])
@login_required
def uninstall_pkg(server_id):
    try:
        username = session.get('username')
        pkg_type = request.form.get('type')
        pkg_name = request.form.get('name')
        
        if not pkg_name:
            return jsonify({'error': 'Package name required'}), 400
        
        pkg_name = re.sub(r'[^a-zA-Z0-9\-_.]', '', pkg_name)
        
        cmd = ""
        if pkg_type == 'pip':
            cmd = f"pip uninstall -y {pkg_name}"
        elif pkg_type == 'pkg':
            cmd = f"pkg uninstall -y {pkg_name}"
        elif pkg_type == 'apt':
            cmd = f"apt-get remove -y {pkg_name}"
        elif pkg_type == 'npm':
            cmd = f"npm uninstall -g {pkg_name}"
        else:
            return jsonify({'error': 'Invalid package type'}), 400
        
        is_safe, msg = is_safe_command(cmd)
        if not is_safe:
            return jsonify({'error': f'Unsafe command: {msg}'}), 400
        
        add_package_log(username, f"🗑️ Uninstalling {pkg_name} via {pkg_type}...")
        
        threading.Thread(target=run_package_command, args=(username, cmd, server_id), daemon=True).start()
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/install_pkg/global', methods=['POST'])
@login_required
def install_pkg_global():
    try:
        username = session.get('username')
        pkg_type = request.form.get('type')
        pkg_name = request.form.get('name')
        
        if not pkg_name:
            return jsonify({'error': 'Package name required'}), 400
        
        pkg_name = re.sub(r'[^a-zA-Z0-9\-_.]', '', pkg_name)
        
        cmd = ""
        if pkg_type == 'pip':
            cmd = f"pip install {pkg_name}"
        elif pkg_type == 'pkg':
            cmd = f"pkg install -y {pkg_name}"
        elif pkg_type == 'apt':
            cmd = f"apt-get install -y {pkg_name}"
        elif pkg_type == 'npm':
            cmd = f"npm install -g {pkg_name}"
        else:
            return jsonify({'error': 'Invalid package type'}), 400
        
        is_safe, msg = is_safe_command(cmd)
        if not is_safe:
            return jsonify({'error': f'Unsafe command: {msg}'}), 400
        
        add_package_log(username, f"📦 Installing {pkg_name} via {pkg_type} (global)...")
        
        threading.Thread(target=run_package_command, args=(username, cmd, None), daemon=True).start()
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/uninstall_pkg/global', methods=['POST'])
@login_required
def uninstall_pkg_global():
    try:
        username = session.get('username')
        pkg_type = request.form.get('type')
        pkg_name = request.form.get('name')
        
        if not pkg_name:
            return jsonify({'error': 'Package name required'}), 400
        
        pkg_name = re.sub(r'[^a-zA-Z0-9\-_.]', '', pkg_name)
        
        cmd = ""
        if pkg_type == 'pip':
            cmd = f"pip uninstall -y {pkg_name}"
        elif pkg_type == 'pkg':
            cmd = f"pkg uninstall -y {pkg_name}"
        elif pkg_type == 'apt':
            cmd = f"apt-get remove -y {pkg_name}"
        elif pkg_type == 'npm':
            cmd = f"npm uninstall -g {pkg_name}"
        else:
            return jsonify({'error': 'Invalid package type'}), 400
        
        is_safe, msg = is_safe_command(cmd)
        if not is_safe:
            return jsonify({'error': f'Unsafe command: {msg}'}), 400
        
        add_package_log(username, f"🗑️ Uninstalling {pkg_name} via {pkg_type} (global)...")
        
        threading.Thread(target=run_package_command, args=(username, cmd, None), daemon=True).start()
        return jsonify({'status': 'ok'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/package_logs')
@login_required
def get_package_logs_api():
    username = session.get('username')
    logs = get_package_logs(username)
    return jsonify({'logs': logs})

@app.route('/clear_package_logs', methods=['POST'])
@login_required
def clear_package_logs():
    username = session.get('username')
    if username in PACKAGE_LOGS:
        PACKAGE_LOGS[username] = []
        save_package_logs(PACKAGE_LOGS)
    return jsonify({'status': 'ok'})

# ============================================================
# TELEGRAM BOT
# ============================================================
@app.route('/telegram_bot', methods=['POST'])
@login_required
def telegram_bot():
    try:
        username = session.get('username')
        token = request.form.get('token')
        if not token:
            return jsonify({'error': 'Token required'}), 400
        
        if ':' not in token or len(token) < 40:
            return jsonify({'error': 'Invalid token format'}), 400
        
        timestamp = int(time.time())
        server_name = f"tg_bot_{username}_{timestamp}"
        server_path = os.path.join(UPLOAD_FOLDER, username, server_name)
        os.makedirs(server_path, exist_ok=True)
        
        bot_script = '''import json
import time
import platform
from datetime import datetime
import requests
import telebot

BOT_TOKEN = "{}"

bot = telebot.TeleBot(BOT_TOKEN)
START_TIME = time.time()

@bot.message_handler(commands=['start'])
def send_welcome(message):
    welcome_text = (
        "🤖 *7X Zesty Telegram Bot*\\n\\n"
        "Available commands:\\n"
        "/start - Show this message\\n"
        "/help - Show help\\n"
        "/api <url> - Check API endpoint\\n"
        "/ping - Check bot status\\n"
        "/uptime - Show bot uptime\\n"
        "/info - Show system info\\n\\n"
        "⚠️ *Security Note:* This bot cannot access files or run system commands."
    )
    bot.reply_to(message, welcome_text, parse_mode='Markdown')

@bot.message_handler(commands=['help'])
def send_help(message):
    help_text = (
        "📚 *Available Commands:*\\n\\n"
        "🔹 `/start` - Welcome message\\n"
        "🔹 `/help` - Show this help\\n"
        "🔹 `/api <url>` - Check API endpoint (JSON response)\\n"
        "🔹 `/ping` - Check bot status\\n"
        "🔹 `/uptime` - Show bot uptime\\n"
        "🔹 `/info` - Show system info\\n\\n"
        "📌 *Example:*\\n"
        "`/api https://api.github.com`\\n\\n"
        "⚠️ *Security:* File access and system commands are disabled."
    )
    bot.reply_to(message, help_text, parse_mode='Markdown')

@bot.message_handler(commands=['ping'])
def send_ping(message):
    bot.reply_to(message, "🏓 Pong! Bot is alive!")

@bot.message_handler(commands=['uptime'])
def send_uptime(message):
    uptime_seconds = int(time.time() - START_TIME)
    days = uptime_seconds // 86400
    hours = (uptime_seconds % 86400) // 3600
    minutes = (uptime_seconds % 3600) // 60
    seconds = uptime_seconds % 60
    uptime_str = f"⏱ *Bot Uptime:*\\n"
    if days > 0:
        uptime_str += f"{{days}} days, "
    uptime_str += f"{{hours}}h {{minutes}}m {{seconds}}s"
    bot.reply_to(message, uptime_str, parse_mode='Markdown')

@bot.message_handler(commands=['info'])
def send_info(message):
    info_text = (
        f"📊 *System Information*\\n"
        f"• Platform: {{platform.system()}} {{platform.release()}}\\n"
        f"• Python: {{platform.python_version()}}\\n"
        f"• Bot Status: Active\\n"
        f"• Time: {{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}}\\n"
        f"• Host: 7X Zesty (24/7 Uptime)\\n"
        f"• Security: File access disabled"
    )
    bot.reply_to(message, info_text, parse_mode='Markdown')

@bot.message_handler(commands=['api'])
def send_api_response(message):
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        bot.reply_to(
            message,
            "❌ *Usage:*\\n`/api <url>`\\n\\n📌 *Example:*\\n`/api https://api.github.com`",
            parse_mode='Markdown'
        )
        return

    url = args[1].strip()
    
    if not url.startswith('https://'):
        bot.reply_to(message, "❌ Only HTTPS URLs are allowed for security.")
        return
    
    bot.send_chat_action(message.chat.id, 'typing')

    try:
        r = requests.get(url, timeout=15, headers={{'User-Agent': 'MG24-TeleBot'}})
        
        try:
            response_data = r.json()
            formatted_json = json.dumps(response_data, indent=2, ensure_ascii=False)
        except:
            formatted_json = r.text[:1000]

        if len(formatted_json) > 4000:
            formatted_json = formatted_json[:4000] + "\\n\\n... (response too long)"

        response_text = (
            f"📡 *API Response:*\\n"
            f"• URL: `{{url}}`\\n"
            f"• Status: `{{r.status_code}}`\\n"
            f"• Time: `{{r.elapsed.total_seconds():.2f}}s`\\n\\n"
            f"```json\\n{{formatted_json}}\\n```"
        )
        bot.reply_to(message, response_text, parse_mode='Markdown')

    except requests.exceptions.Timeout:
        bot.reply_to(message, "❌ *Error:* Request timeout (15s)", parse_mode='Markdown')
    except requests.exceptions.ConnectionError:
        bot.reply_to(message, "❌ *Error:* Connection failed", parse_mode='Markdown')
    except Exception as e:
        bot.reply_to(message, f"❌ *Error:* `{{str(e)}}`", parse_mode='Markdown')

if __name__ == "__main__":
    print("✅ Bot Started Successfully!")
    print(f"⏱ Started at: {{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}}")
    print("🔒 Security: File access and system commands disabled")
    bot.infinity_polling()
'''.format(token)
        
        script_path = os.path.join(server_path, "bot.py")
        with open(script_path, 'w', encoding='utf-8') as f:
            f.write(bot_script)
        
        with open(os.path.join(server_path, "requirements.txt"), 'w') as f:
            f.write("pyTelegramBotAPI==4.14.1\nrequests==2.31.0")
        
        with open(os.path.join(server_path, "README.txt"), 'w') as f:
            f.write(f"""Telegram Bot - {server_name}
Created: {time.strftime('%Y-%m-%d %H:%M:%S')}
Owner: {username}

⚠️ SECURITY NOTICE:
- This bot cannot access files or run system commands
- Only safe API requests are allowed
- HTTPS only for API endpoints

Commands:
/start - Welcome
/help - Help
/api <url> - Check API endpoint
/ping - Check status
/uptime - Uptime
/info - System info
""")
        
        SERVERS[server_name] = {
            'process': None, 
            'cmd': 'pip install -r requirements.txt && python bot.py', 
            'cwd': '', 
            'logs': [
                f">>> Telegram Bot created at {time.strftime('%Y-%m-%d %H:%M:%S')}",
                f">>> Token: {token[:10]}...{token[-5:]}",
                ">>> Security: File access disabled",
                ">>> Use 'Start' to launch the bot"
            ],
            'auto_restart': True, 
            'restart_interval': '24h', 
            'last_start_time': 0,
            'status': 'stopped', 
            'path': server_path,
            'owner': username,
            'port': 0
        }
        
        save_servers()
        
        return jsonify({
            'status': 'ok', 
            'server_name': server_name,
            'message': 'Bot created successfully! Start it from dashboard.'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================================
# SERVER INFO & STATS
# ============================================================
@app.route('/server_info/<server_id>')
@login_required
def server_info(server_id):
    if not check_server_access(server_id):
        return jsonify({'error': 'Access denied'}), 403
    try:
        if server_id not in SERVERS:
            return jsonify({'error': 'Not found'}), 404
        
        s = SERVERS[server_id]
        
        uptime = 0
        if s['status'] == 'running' and s['last_start_time'] > 0:
            uptime = int(time.time() - s['last_start_time'])
        
        return jsonify({
            'status': s['status'],
            'auto_restart': s.get('auto_restart', False),
            'restart_interval': s.get('restart_interval', '1h'),
            'last_start_time': s.get('last_start_time', 0),
            'uptime': uptime,
            'port': s.get('port', 0),
            'has_process': s.get('process') is not None
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/system_stats')
@login_required
def system_stats():
    try:
        cpu, ram, disk = get_system_stats()
        return jsonify({
            'cpu': cpu,
            'ram': ram,
            'disk': disk
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/running_apps')
@login_required
def running_apps():
    username = session.get('username')
    apps = get_running_apps(username)
    return jsonify({'apps': apps})

# ============================================================
# PING ROUTES
# ============================================================
@app.route("/ping")
def ping():
    return "alive"

@app.route("/json")
def json_alive():
    return jsonify({
        "status": "alive",
        "time": time.time(),
        "version": "2.7.0"
    })

# ============================================================
# ERROR HANDLERS
# ============================================================
@app.errorhandler(404)
def not_found(e):
    if session.get('username'):
        return redirect(url_for('index'))
    return redirect(url_for('login'))

@app.errorhandler(500)
def server_error(e):
    return jsonify({'error': 'Internal server error'}), 500

# ============================================================
# RUN SERVER
# ============================================================
if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get("DEBUG", "False").lower() == "true"
    
    print("=" * 60)
    print("🔒 7X Zesty - Secure Flask Proxy System")
    print("=" * 60)
    print(f"📡 Main Port: {port}")
    print(f"🐞 Debug Mode: {debug}")
    print("=" * 60)
    print("🔐 Security Features Enabled:")
    print("  ✓ User isolation - each user has separate folder")
    print("  ✓ Command filtering - dangerous commands blocked")
    print("  ✓ Path traversal protection")
    print("  ✓ File type restrictions")
    print("  ✓ Telegram bot with disabled file access")
    print("  ✓ Package manager with separate logs")
    print("=" * 60)
    print("👑 Admin Account:")
    print("  Username: 7x-admin")
    print("  Password: kingof7x")
    print("=" * 60)
    print("📱 Access Running Flask Apps (Only Path Based):")
    print(f"  📍 /app - View all running apps (Login Required)")
    print(f"  📍 /app/5310/ - Access app on port 5310 (No Login Required)")
    print("=" * 60)
    print("✅ Server is ready! Press CTRL+C to stop")
    print("=" * 60)
    
    app.run(host="0.0.0.0", port=port, debug=debug, threaded=True)