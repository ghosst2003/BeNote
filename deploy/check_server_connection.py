"""Read-only MySQL check over an SSH tunnel; never prints configuration secrets.

Edit local-data/server-connection.ini privately before running. The tunnel uses
the SSH agent or a key file and requires the host key to be in known_hosts.
This program does not create, migrate, or change database objects.
"""

import argparse
import configparser
import hashlib
import ipaddress
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time

try:
    import pymysql
except ImportError:
    print('缺少 PyMySQL，请先在本机 Python 环境安装 backend/requirements.txt。', file=sys.stderr)
    raise SystemExit(1)

CONFIG_PATH = Path(__file__).resolve().parents[1] / 'local-data' / 'server-connection.ini'
CONTROL_DIR = CONFIG_PATH.parent / 'ssh-control'


def fail(message):
    print(message, file=sys.stderr)
    raise SystemExit(1)


def control_path(host, port, user, identity, *, create=False):
    """Return a private, deterministic socket specific to this SSH target."""
    if create:
        CONTROL_DIR.mkdir(mode=0o700, exist_ok=True)
    try:
        info = CONTROL_DIR.lstat()
    except FileNotFoundError:
        fail('找不到 SSH 共享会话。请在终端运行连接辅助文件，登录后保持窗口打开。')
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        fail('SSH 共享会话目录必须属于当前用户且权限为 700。')
    key = '\0'.join([host, str(port or ''), user, identity]).encode('utf-8')
    return CONTROL_DIR / (hashlib.sha256(key).hexdigest()[:20] + '.sock')


def host_value(value):
    value = value.strip()
    try:
        ipaddress.ip_address(value)
        return value
    except ValueError:
        pass
    # Avoid options, shell syntax, host:port ambiguity and invalid DNS labels.
    if len(value) > 253 or not value or value.startswith('-'):
        raise ValueError('host')
    labels = value.rstrip('.').split('.')
    if not all(re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?', label) for label in labels):
        raise ValueError('host')
    return value


def port_value(value):
    if not re.fullmatch(r'[0-9]{1,5}', value.strip()):
        raise ValueError('port')
    port = int(value)
    if not 1 <= port <= 65535:
        raise ValueError('port')
    return port


def read_config(path):
    try:
        # Refuse symlinks and permissions that permit other users to read secrets.
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            fail('连接配置必须是普通文件，权限需为 600；请检查 local-data/server-connection.ini。')
        config = configparser.ConfigParser(interpolation=None)
        with path.open(encoding='utf-8') as stream:
            config.read_file(stream)
        server = config['server']
        ssh_host = host_value(server['ssh_host'])
        raw_ssh_port = server.get('ssh_port', '').strip()
        ssh_port = port_value(raw_ssh_port) if raw_ssh_port else None
        ssh_user = server.get('ssh_user', '').strip()
        if ssh_user and not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.-]{0,63}', ssh_user):
            raise ValueError('ssh user')
        mysql_host = host_value(config['mysql'].get('host', '127.0.0.1'))
        mysql_port = port_value(config['mysql'].get('port', '3306'))
        mysql_user = config['mysql']['user'].strip()
        mysql_password = config['mysql']['password']
        mysql_database = config['mysql']['database'].strip()
        if not mysql_user or len(mysql_user) > 128 or not mysql_database or len(mysql_database) > 64:
            raise ValueError('mysql user or database')
        if any(ord(c) < 32 or ord(c) == 127 for c in mysql_user + mysql_database):
            raise ValueError('mysql user or database')
        identity = server.get('ssh_identity_file', '').strip()
        if identity:
            identity = str(Path(identity).expanduser().resolve(strict=True))
            if not Path(identity).is_file() or any(ord(c) < 32 or ord(c) == 127 for c in identity):
                raise ValueError('identity')
        return ssh_host, ssh_port, ssh_user, mysql_host, mysql_port, mysql_user, mysql_password, mysql_database, identity
    except FileNotFoundError:
        fail('连接配置或 SSH 密钥文件不存在；请检查 local-data/server-connection.ini。')
    except PermissionError:
        fail('无法读取连接配置或 SSH 密钥文件，请检查本机文件权限。')
    except (configparser.Error, KeyError, ValueError, UnicodeError, OSError):
        fail('连接配置格式无效；请检查 SSH、MySQL 地址、端口、用户和数据库名。')


def main():
    parser = argparse.ArgumentParser(description='通过已认证的 SSH 连接只读检查 MySQL。')
    parser.add_argument('--mysql-loopback', action='store_true',
                        help='本次检查通过服务器的 127.0.0.1 连接 MySQL，不修改配置文件')
    args = parser.parse_args()
    ssh_host, ssh_port, ssh_user, mysql_host, mysql_port, mysql_user, password, database, identity = read_config(CONFIG_PATH)
    if args.mysql_loopback:
        mysql_host = '127.0.0.1'
    master_path = control_path(ssh_host, ssh_port, ssh_user, identity)
    try:
        info = master_path.lstat()
        if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.geteuid():
            fail('SSH 共享会话文件无效；请检查本机连接。')
    except FileNotFoundError:
        fail('找不到 SSH 共享会话。请在终端重新运行连接辅助文件，登录后保持窗口打开。')
    with tempfile.TemporaryDirectory(prefix='benote-ssh-') as directory:
        socket_path = str(Path(directory) / 'mysql.sock')
        # OpenSSH uses brackets for IPv6 destination hosts in a forwarding spec.
        destination = f'[{mysql_host}]' if ':' in mysql_host else mysql_host
        forward = f'{socket_path}:{destination}:{mysql_port}'
        # Keep the user's SSH configuration so existing Host aliases and
        # IdentityFile settings work. Explicit security flags take precedence.
        command = ['ssh', '-N', '-T', '-S', str(master_path), '-o', 'ControlMaster=no',
                   '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                   '-o', 'ExitOnForwardFailure=yes', '-o', 'ConnectTimeout=10']
        if ssh_port:
            command += ['-p', str(ssh_port)]
        if ssh_user:
            command += ['-l', ssh_user]
        command += ['-L', forward]
        if identity:
            command += ['-i', identity]
        command += ['--', ssh_host]
        tunnel = None
        try:
            tunnel = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                      stderr=subprocess.PIPE, start_new_session=True)
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                if tunnel.poll() is not None:
                    fail('SSH 隧道未能建立；请确认终端中的共享登录会话仍然打开。')
                if os.path.exists(socket_path):
                    break
                time.sleep(0.1)
            else:
                fail('SSH 隧道连接超时；请检查服务器网络、SSH 端口和密钥认证。')
            try:
                with pymysql.connect(unix_socket=socket_path, user=mysql_user, password=password,
                                     database=database, charset='utf8mb4', connect_timeout=8,
                                     read_timeout=8, write_timeout=8, autocommit=True) as connection:
                    with connection.cursor() as cursor:
                        cursor.execute('SELECT VERSION(), DATABASE()')
                        version, selected_database = cursor.fetchone()
                        cursor.execute('SHOW TABLES')
                        tables = [row[0] for row in cursor.fetchall()]
                print('连接成功。')
                print(f'MySQL 版本：{version}')
                print(f'当前数据库：{selected_database}')
                print('数据库表：' + ('、'.join(tables) if tables else '（空）'))
                print('本次检查只读取了版本、当前库和表名，未修改数据库。')
            except pymysql.MySQLError as exc:
                code = exc.args[0] if exc.args and isinstance(exc.args[0], int) else None
                if code == 1045:
                    fail('MySQL 认证失败；请检查账号、密码和允许登录的来源。')
                if code == 1049:
                    fail('找不到指定数据库；请检查数据库名称及账号授权。')
                fail('MySQL 连接或只读查询失败；请检查数据库地址、端口、账号权限和服务状态。')
        except FileNotFoundError:
            fail('本机未找到 ssh 命令。')
        except OSError:
            fail('无法启动或连接 SSH 隧道；请检查本机 SSH 环境与临时目录。')
        finally:
            if tunnel is not None:
                if tunnel.poll() is None:
                    tunnel.terminate()
                    try:
                        tunnel.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        tunnel.kill()
                        tunnel.wait()
                if tunnel.stderr:
                    tunnel.stderr.close()


if __name__ == '__main__':
    main()
