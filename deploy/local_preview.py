"""Run an isolated local UI against the *live* server database over SSH.

This never deploys code or runs migrations. Local writes affect production. The
separate preview cookie avoids sharing a login with other 127.0.0.1 previews.
Image reads, publication, and editing are proxied to the live service by the
Vite development server; reading the edit form uses local FastAPI.
If configured, SMTP sends real messages containing a local preview link.
"""
from __future__ import annotations

import argparse
import configparser
import json
import os
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import pymysql
from sqlalchemy.engine import URL

from check_server_connection import CONFIG_PATH, control_path, host_value, read_config

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / 'backend'
FRONTEND = ROOT / 'frontend'


def port_number(value):
    try:
        port = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError('端口必须为 1024 到 65535 的整数')
    if not 1024 <= port <= 65535:
        raise argparse.ArgumentTypeError('端口必须为 1024 到 65535 的整数')
    return port


def reserve_port(port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(('127.0.0.1', port))
        sock.listen(128)
    except OSError:
        sock.close()
        raise RuntimeError(f'本机端口 {port} 已被占用，请选择其他端口。') from None
    return sock


def stop_process(proc):
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def load_mail_settings():
    """Use the user's private SMTP settings without printing or persisting values."""
    path = ROOT / 'local-data' / 'smtp-settings.ini'
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            return None
        cfg = configparser.ConfigParser(interpolation=None)
        with path.open(encoding='utf-8') as stream:
            cfg.read_file(stream)
        mail = cfg['mail']
        host, port = mail['host'].strip(), int(mail['port'])
        username, password = mail.get('username', ''), mail.get('password', '')
        sender, security = mail['from_address'].strip(), mail['security'].strip().lower()
        if not host or not sender or not 1 <= port <= 65535 or security not in {'ssl', 'starttls'}:
            return None
        if bool(username) != bool(password) or '\n' in sender or '\r' in sender:
            return None
        return {'MAIL_HOST': host, 'MAIL_PORT': str(port), 'MAIL_USERNAME': username,
                'MAIL_PASSWORD': password, 'MAIL_FROM': sender, 'MAIL_SECURITY': security}
    except (OSError, configparser.Error, KeyError, TypeError, ValueError, UnicodeError):
        return None


def remote_privacy_settings(domain):
    """Enable privacy only when the live publisher confirms support.

    Once support has been observed, never assume a later missing endpoint is an
    old, privacy-free installation. Unexpected failures always enforce privacy.
    """
    marker = ROOT / 'local-data' / 'privacy-support-observed'
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open('https://' + domain + '/api/capabilities', timeout=5) as response:
            if response.status != 200:
                return True, False
            data = json.loads(response.read(65536))
        if not isinstance(data, dict) or type(data.get('private_posts')) is not bool:
            return True, False
        # No credentials or user data are stored here. This local latch prevents
        # a later rollback from being mistaken for a fresh legacy installation.
        marker.touch(mode=0o600, exist_ok=True)
        return True, data['private_posts']
    except urllib.error.HTTPError as exc:
        if exc.code == 404 and not marker.exists():
            return False, False
        return True, False
    except (urllib.error.URLError, OSError, ValueError, TypeError):
        return True, False


def remote_post_edit_enabled(domain):
    """Enable editing only when the live backend explicitly supports it."""
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open('https://' + domain + '/api/capabilities', timeout=5) as response:
            if response.status != 200:
                return False
            data = json.loads(response.read(65536))
        return isinstance(data, dict) and data.get('post_edit') is True
    except (urllib.error.URLError, OSError, ValueError, TypeError):
        return False


def wait_for_http(url, processes, *, expect_json=False):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        stopped = next((name for name, proc in zip(('本机后端', '前端预览'), processes) if proc.poll() is not None), None)
        if stopped:
            raise RuntimeError(f'{stopped}启动失败，请检查依赖、端口和 SSH 会话。')
        try:
            with opener.open(url, timeout=12) as response:
                content = response.read()
            if expect_json and not isinstance(json.loads(content), list):
                raise ValueError('invalid API response')
            return
        except (urllib.error.URLError, OSError, ValueError):
            time.sleep(.2)
    raise RuntimeError('预览服务未通过本机健康检查，请检查依赖和 SSH 会话。')

def main():
    parser = argparse.ArgumentParser(description='本机界面连接正式 MySQL；数据修改会立即影响正式网站。')
    parser.add_argument('--frontend-port', type=port_number, default=5204)
    parser.add_argument('--backend-port', type=port_number, default=8124)
    args = parser.parse_args()
    if args.frontend_port == args.backend_port:
        parser.error('前端和后端端口必须不同')

    host, port, user, _mysql_host, mysql_port, mysql_user, password, database, identity = read_config(CONFIG_PATH)
    master = control_path(host, port, user, identity)
    try:
        info = master.lstat()
        if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.geteuid():
            raise RuntimeError('SSH 共享会话无效，请重新登录并保持终端打开。')
    except FileNotFoundError:
        raise RuntimeError('找不到 SSH 共享会话，请运行 local-data/connect_ssh.py 并保持登录。') from None
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read(CONFIG_PATH, encoding='utf-8')
    domain = host_value(cfg['server']['domain'])
    if ':' in domain:
        raise RuntimeError('网站域名配置无效，请检查连接配置。')
    vite = FRONTEND / 'node_modules' / 'vite' / 'bin' / 'vite.js'
    if not vite.is_file():
        raise RuntimeError('前端依赖不存在，请先在 frontend 目录运行 npm ci。')

    backend_socket = None
    frontend_socket = None
    backend = frontend = None
    temporary = None
    forward_attempted = False
    forward_spec = None

    def ssh_control(operation, spec=None):
        command = ['ssh', '-S', str(master), '-o', 'ControlMaster=no',
                   '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                   '-o', 'ConnectTimeout=5', '-O', operation]
        if port:
            command += ['-p', str(port)]
        if user:
            command += ['-l', user]
        if identity:
            command += ['-i', identity]
        if spec is not None:
            command += ['-L', spec]
        command += ['--', host]
        try:
            return subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, timeout=10).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False
    try:
        backend_socket = reserve_port(args.backend_port)
        frontend_socket = reserve_port(args.frontend_port)
        temporary = tempfile.TemporaryDirectory(prefix='benote-preview-')
        directory = temporary.name
        # The directory has mode 0700, so no other user can reach this socket.
        socket_path = str(Path(directory) / 'mysql.sock')
        forward_spec = f'{socket_path}:127.0.0.1:{mysql_port}'
        if not ssh_control('check'):
            raise RuntimeError('SSH 共享会话不可用，请重新登录并保持终端打开。')
        # Even if the client is interrupted, try to cancel any forward it may
        # already have requested from the authenticated master.
        forward_attempted = True
        if not ssh_control('forward', forward_spec):
            raise RuntimeError('无法建立 SSH 数据库隧道，请确认共享会话仍然登录。')
        if not os.path.exists(socket_path):
            raise RuntimeError('SSH 数据库隧道未就绪。')
        # A read-only probe; do not initialize or migrate the live database.
        try:
            with pymysql.connect(unix_socket=socket_path, user=mysql_user, password=password,
                                 database=database, charset='utf8mb4', connect_timeout=8,
                                 read_timeout=8, write_timeout=8, autocommit=True) as db:
                with db.cursor() as cursor:
                    cursor.execute('SELECT DATABASE()')
                    selected = cursor.fetchone()
                    if not selected or selected[0] != database:
                        raise RuntimeError('数据库选择不匹配。')
        except pymysql.MySQLError:
            raise RuntimeError('无法连接服务器 MySQL，请检查账号权限和共享连接。') from None

        db_url = URL.create('mysql+pymysql', username=mysql_user, password=password,
                            database=database, query={'unix_socket': socket_path, 'charset': 'utf8mb4'})
        # Keep database and SMTP credentials out of the frontend process.
        clean_env = {key: value for key, value in os.environ.items()
                     if not key.startswith(('SMTP_', 'MAIL_')) and key not in {'DATABASE_URL', 'PUBLIC_BASE_URL'}}
        mail_settings = load_mail_settings()
        backend_env = dict(clean_env)
        if mail_settings:
            backend_env.update(mail_settings)
        # Multipart publication goes to the live backend; only advertise private
        # creation locally when that backend confirms it can enforce privacy.
        private_enforced, private_ready = remote_privacy_settings(domain)
        edit_ready = remote_post_edit_enabled(domain)
        backend_env.update(DATABASE_URL=db_url.render_as_string(hide_password=False), COOKIE_SECURE='false',
                           PRIVATE_POSTS_ENFORCED='true' if private_enforced else 'false',
                           PRIVATE_POSTS_ENABLED='true' if private_ready else 'false',
                           POST_EDIT_ENABLED='true' if edit_ready else 'false',
                           # Image writes are always handled by the production
                           # backend; this local process has no upload directory.
                           COMMENT_IMAGES_ENABLED='false',
                           COOKIE_NAME='benote_preview_session',
                           PUBLIC_BASE_URL=f'http://127.0.0.1:{args.frontend_port}/',
                           UPLOAD_DIR='/dev/null/benote-preview-uploads-disabled')
        backend = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app:app', '--fd', str(backend_socket.fileno())],
                                   cwd=BACKEND, env=backend_env, pass_fds=(backend_socket.fileno(),),
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        backend_socket.close()
        backend_socket = None
        frontend_env = dict(clean_env)
        frontend_env.update(BENOTE_API_PROXY=f'http://127.0.0.1:{args.backend_port}',
                            BENOTE_REMOTE_IMAGE_ORIGIN='https://' + domain, VITE_BASE_PATH='/',
                            VITE_PUBLIC_SHARE_BASE='https://' + domain + '/')
        frontend_socket.close()
        frontend_socket = None
        frontend = subprocess.Popen(['node', str(vite), '--host', '127.0.0.1', '--port', str(args.frontend_port), '--strictPort'],
                                    cwd=FRONTEND, env=frontend_env, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        processes = (backend, frontend)
        wait_for_http(f'http://127.0.0.1:{args.backend_port}/api/posts', processes, expect_json=True)
        wait_for_http(f'http://127.0.0.1:{args.frontend_port}/', processes)
        print(f'本机预览：http://127.0.0.1:{args.frontend_port}/', flush=True)
        print('正在使用正式 MySQL；发布、删除等操作会影响正式网站。', flush=True)
        print('图片读取及所有发布请求使用正式服务。', flush=True)
        if mail_settings:
            print('邮件功能已配置；用户主动操作会发送真实邮件，链接指向本机预览。', flush=True)
        else:
            print('未找到有效邮件配置；本机预览的注册验证和找回密码不可用。', flush=True)
        print('保持此进程运行；按 Ctrl+C 停止本机预览，不会部署代码。', flush=True)
        next_check = time.monotonic() + 5
        while True:
            for process in (backend, frontend):
                if process.poll() is not None:
                    raise RuntimeError('预览服务已退出；本机预览已停止。')
            if time.monotonic() >= next_check:
                if not ssh_control('check'):
                    raise RuntimeError('SSH 共享会话已关闭；本机预览已停止。')
                next_check = time.monotonic() + 5
            time.sleep(.5)
    finally:
        # Protect cleanup against a second Ctrl+C or termination signal.
        prior_handlers = {sig: signal.signal(sig, signal.SIG_IGN) for sig in (signal.SIGINT, signal.SIGTERM)}
        try:
            for process in (frontend, backend):
                stop_process(process)
        finally:
            # Cancel before deleting the private socket directory. The master
            # owns the forward even after the control command itself exits.
            if forward_attempted and forward_spec is not None:
                cancelled = ssh_control('cancel', forward_spec)
                if not cancelled and ssh_control('check'):
                    print('无法确认 SSH 数据库转发已关闭，请退出共享 SSH 会话。', file=sys.stderr)
            if backend_socket is not None:
                backend_socket.close()
            if frontend_socket is not None:
                frontend_socket.close()
            if temporary is not None:
                temporary.cleanup()
            for sig, handler in prior_handlers.items():
                signal.signal(sig, handler)


def handle_termination(_signum, _frame):
    raise KeyboardInterrupt


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, handle_termination)
    try:
        main()
    except KeyboardInterrupt:
        print('\n本机预览已停止。')
    except (RuntimeError, OSError, configparser.Error, KeyError) as exc:
        # Never print subprocess output, connection URLs, or configuration.
        if isinstance(exc, RuntimeError):
            print(str(exc), file=sys.stderr)
        else:
            print('无法启动本机预览，请检查依赖、配置和 SSH 会话。', file=sys.stderr)
        raise SystemExit(1)
