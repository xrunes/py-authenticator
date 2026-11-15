import argparse
import base64
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from urllib.parse import parse_qs, unquote, urlsplit


class ChineseArgumentParser(argparse.ArgumentParser):

    def format_usage(self):
        return super().format_usage().replace('usage: ', '用法：', 1)

    def format_help(self):
        return super().format_help().replace('usage: ', '用法：', 1)

    def error(self, message):
        message = re.sub(
            r'argument ([^:]+): invalid choice: (.+?) \(choose from (.+)\)',
            lambda match: f'参数 {match.group(1)} 无效：{match.group(2)}（可选：{match.group(3)}）',
            message,
        )
        message = message.replace('参数 command ', '命令')
        message = message.replace('unrecognized arguments:', '无法识别的参数：')
        self.print_usage(sys.stderr)
        self.exit(2, f'错误：{message}\n')


def data_path():
    root = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent
    return root / 'accounts.json'


# 在建
def load_accounts():
    path = data_path()
    if not path.exists():
        return []
    with path.open('r', encoding='utf-8') as f:
        data = json.load(f)
    if not isinstance(data, dict) or not isinstance(data.get('accounts'), list):
        raise ValueError('accounts.json 格式无效')
    return data['accounts']


def save_accounts(accounts):
    path = data_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix='.accounts-', suffix='.tmp', dir=path.parent)
    try:
        if os.name != 'nt':
            os.fchmod(fd, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump({'accounts': accounts}, f, ensure_ascii=False, indent=2)
            f.write('\n')
        os.replace(temp_name, path)
        if os.name != 'nt':
            os.chmod(path, 0o600)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def normalize_secret(secret):
    value = ''.join(secret.split()).upper().rstrip('=')
    if not value or any(c not in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567' for c in value):
        raise ValueError('密钥必须是有效的 Base32 字符串')
    try:
        raw = base64.b32decode(value + '=' * (-len(value) % 8), casefold=True)
    except (ValueError, base64.binascii.Error) as exc:
        raise ValueError('无效的 Base32 密钥') from exc
    if not raw:
        raise ValueError('密钥不能为空')
    return value


def parse_input(value):
    if not value.lower().startswith('otpauth://'):
        return {'secret': normalize_secret(value), 'period': 30, 'algorithm': 'SHA1'}, None
    uri = urlsplit(value)
    if uri.scheme.lower() != 'otpauth' or uri.netloc.lower() != 'totp':
        raise ValueError('仅支持 otpauth://totp/ 链接')
    query = parse_qs(uri.query)
    secret = normalize_secret(query.get('secret', [''])[0])
    algorithm = query.get('algorithm', ['SHA1'])[0].upper().replace('-', '')
    if algorithm not in ('SHA1', 'SHA256', 'SHA512'):
        raise ValueError('不支持的算法')
    try:
        period = int(query.get('period', ['30'])[0])
        digits = int(query.get('digits', ['6'])[0])
    except ValueError as exc:
        raise ValueError('period 或 digits 参数无效') from exc
    if not 1 <= period <= 3600:
        raise ValueError('周期必须在 1 到 3600 秒之间')
    if digits != 6:
        raise ValueError('目前仅支持 6 位验证码的 TOTP 账号')
    label = unquote(uri.path.lstrip('/'))
    issuer = query.get('issuer', [''])[0]
    name = label or issuer or None
    return {'secret': secret, 'period': period, 'algorithm': algorithm}, name


def build_parser():
    parser = ChineseArgumentParser(
        description='管理离线 TOTP 账号',
        add_help=False,
    )
    parser._optionals.title = '选项'
    parser.add_argument('-h', '--help', action='help', help='显示帮助信息并退出')
    sub = parser.add_subparsers(dest='command', title='命令')

    add = sub.add_parser('add', add_help=False, help='交互式添加账号')
    add._optionals.title = '选项'
    add.add_argument('-h', '--help', action='help', help='显示帮助信息并退出')

    list_cmd = sub.add_parser('list', add_help=False, help='列出账号名称（不会显示密钥）')
    list_cmd._optionals.title = '选项'
    list_cmd.add_argument('-h', '--help', action='help', help='显示帮助信息并退出')

    delete = sub.add_parser('delete', add_help=False, help='按名称删除账号')
    delete._optionals.title = '选项'
    delete._positionals.title = '参数'
    delete.add_argument('-h', '--help', action='help', help='显示帮助信息并退出')
    delete.add_argument('name', nargs='?', help='要删除的账号名称')
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        print('\n请指定命令：add（添加）、list（列表）、delete（删除）')
        return
    try:
        accounts = load_accounts()
        if args.command == 'list':
            if not accounts:
                print('暂无账号。')
            for account in accounts:
                print(account['name'])
        elif args.command == 'add':
            raw = input('请输入 Base32 密钥或 otpauth:// 链接：').strip()
            config, suggested = parse_input(raw)
            name = input(f'账号名称 [{suggested or ""}]：').strip() or suggested
            if not name:
                raise ValueError('账号名称不能为空')
            if any(item['name'].casefold() == name.casefold() for item in accounts):
                raise ValueError('已存在同名账号')
            accounts.append({'name': name, **config})
            save_accounts(accounts)
            print(f'已添加：{name}')
        elif args.command == 'delete':
            name = args.name or input('请输入要删除的账号名称：').strip()
            matches = [item for item in accounts if item['name'] == name]
            if not matches:
                raise ValueError('未找到该账号（删除时名称区分大小写）')
            confirm = input(f'确定要删除 {name!r} 吗？输入 YES 确认：')
            if confirm == 'YES':
                save_accounts([item for item in accounts if item['name'] != name])
                print(f'已删除：{name}')
            else:
                print('已取消。')
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f'错误：{exc}', file=sys.stderr)
        sys.exit(1)
    except (KeyboardInterrupt, EOFError):
        print('\n已取消。')
        sys.exit(1)


if __name__ == '__main__':
    main()
