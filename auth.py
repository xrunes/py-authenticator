import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import sys
import time


def data_path():
    root = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent
    return root / 'accounts.json'


def load_accounts():
    path = data_path()
    if not path.exists():
        return []
    with path.open('r', encoding='utf-8') as f:
        data = json.load(f)
    if not isinstance(data, dict) or not isinstance(data.get('accounts'), list):
        raise ValueError('accounts.json 格式无效')
    return data['accounts']


def totp(secret, period=30, digits=6, algorithm='SHA1', now=None):
    normalized = ''.join(secret.split()).upper().rstrip('=')
    key = base64.b32decode(normalized + '=' * (-len(normalized) % 8), casefold=True)
    counter = int(time.time() if now is None else now) // period
    digest = hmac.new(key, counter.to_bytes(8, 'big'), getattr(hashlib, algorithm.lower())).digest()
    offset = digest[-1] & 15
    value = int.from_bytes(digest[offset:offset + 4], 'big') & 0x7fffffff
    return f'{value % (10 ** digits):0{digits}d}'


def main():
    try:
        while True:
            accounts = load_accounts()
            now = time.time()
            os.system('cls' if os.name == 'nt' else 'clear')
            print('TOTP 验证器  |  按 Ctrl+C 退出')
            print('=' * 64)
            if not accounts:
                print('暂无账号。请先运行 manage.py add（或 manage.exe add）添加账号。')
            for account in accounts:
                try:
                    period = account.get('period', 30)
                    code = totp(account['secret'], period=period, algorithm=account.get('algorithm', 'SHA1'), now=now)
                    remaining = period - (int(now) % period)
                    print(f"{account['name'][:32]:32}  {code[:3]} {code[3:]}  {remaining:2}秒")
                except (KeyError, ValueError, TypeError) as exc:
                    print(f"{account.get('name', '?')}：错误（{exc}）")
            time.sleep(max(0.05, 1 - time.time() % 1))
    except KeyboardInterrupt:
        print('\n再见。')
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f'错误：{exc}', file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
