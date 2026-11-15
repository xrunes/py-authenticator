# TOTP 验证器

一个本地离线运行的 TOTP（基于时间的一次性密码）命令行验证器，使用 Python 标准库，无第三方依赖。

数据全部保存在本地。

> ⚠️ 当前版本将 TOTP 密钥**明文**保存在 `accounts.json` 中，请务必阅读文末的[安全说明](#安全说明)。

---

## 功能特性

- 添加账号：支持直接输入 Base32 密钥，或粘贴完整的 `otpauth://totp/` 链接
- 实时显示所有账号的验证码和剩余有效秒数，每秒刷新
- 支持 `SHA1` / `SHA256` / `SHA512` 算法
- 支持自定义周期（1–3600 秒），默认 30 秒
- 删除账号前需要二次确认
- 原子写入数据文件，避免写一半损坏
- 无网络请求，无第三方依赖

## 环境要求

- Python 3.8 及以上（开发环境为 Python 3.12.10）
- Windows / Linux / macOS 均可运行
- 打包 exe 需要 [PyInstaller](https://pyinstaller.org/)

## 项目结构

```text
Authenticator/
├── auth.py           # 验证码显示程序
├── manage.py         # 账号管理程序（add / list / delete）
├── accounts.json     # 本地账号数据（首次 add 后生成，已在 .gitignore 中忽略）
├── .gitignore
└── README.md
```

打包后会额外生成 `build/` 和 `dist/`。

---

## 快速开始（源码运行）

在项目目录下打开终端：

### 添加账号

```powershell
py manage.py add
```

会依次询问：

```text
请输入 Base32 密钥或 otpauth:// 链接：
账号名称 [建议名称]：
```

两种输入方式都可以。

方式一：直接输入 Base32 密钥

```text
JBSWY3DPEHPK3PXP
```

此时周期固定为 30 秒，算法固定为 `SHA1`。

方式二：粘贴 otpauth 链接

```text
otpauth://totp/Example:alice@example.com?secret=JBSWY3DPEHPK3PXP&issuer=Example&algorithm=SHA256&period=60
```

支持从链接中读取：

| 参数 | 说明 |
| --- | --- |
| `secret` | Base32 密钥（必填） |
| `algorithm` | `SHA1` / `SHA256` / `SHA512`，默认 `SHA1` |
| `period` | 周期秒数，1–3600，默认 30 |
| `digits` | 仅支持 6 |
| `issuer` | 当链接中没有账号标签时用作名称 |

账号名称默认取链接中的 label（例如 `Example:alice@example.com`），回车即可采用。名称重复（不区分大小写）会被拒绝。

### 查看账号列表

```powershell
py manage.py list
```

只输出账号名称，不会显示密钥。

### 删除账号

```powershell
py manage.py delete
# 或直接把名称作为参数
py manage.py delete "GitHub:alice"
```

按提示输入名称后，还需输入 `YES` 才会真正删除。**删除时名称区分大小写**，请以 `list` 输出的名称为准。

### 显示验证码

```powershell
py auth.py
```

界面示例：

```text
TOTP 验证器  |  按 Ctrl+C 退出
================================================================
GitHub:alice                     123 456  18秒
Example:alice@example.com        789 012  18秒
```

- 每秒自动刷新，并按账号配置的周期倒计时
- 程序每秒重新读取 `accounts.json`，因此在另一个窗口增删账号后无需重启
- 按 `Ctrl+C` 退出

---

## 打包为 exe

安装 PyInstaller（如果尚未安装）：

```powershell
py -m pip install pyinstaller
```

在项目根目录执行：

```powershell
py -m PyInstaller --onefile --console --clean --noconfirm --name auth auth.py
py -m PyInstaller --onefile --console --clean --noconfirm --name manage manage.py
```

生成的产物：

```text
dist\
├── auth.exe
└── manage.exe
```

使用方式：

```powershell
.\dist\manage.exe add
.\dist\manage.exe list
.\dist\auth.exe
```

`--console` 必须保留，否则验证码界面不会出现。

> 不建议使用 `--upx` 压缩，虽然能减小体积，但容易触发 Windows Defender 误报。

打包会重新生成 `auth.spec` / `manage.spec`，它们属于构建产物，已加入 `.gitignore`。

---

## 数据文件

### 位置规则

`accounts.json` 始终位于**程序所在目录**：

| 运行方式 | 数据文件位置 |
| --- | --- |
| 源码运行 `py manage.py` | 项目根目录 `accounts.json` |
| 运行 exe | exe 同目录下的 `accounts.json` |

因此 **源码添加的账号，打包后的 exe 不会自动读取**。需要在 `dist\` 下重新添加，或手动把项目根目录的 `accounts.json` 复制到 `dist\`。

部署时把 `auth.exe`、`manage.exe`、`accounts.json` 放在同一个文件夹整体移动即可。不要把 exe 放到 `C:\Program Files` 等无写权限的目录，否则无法新增账号。

### 文件格式

```json
{
  "accounts": [
    {
      "name": "GitHub:alice",
      "secret": "JBSWY3DPEHPK3PXP",
      "period": 30,
      "algorithm": "SHA1"
    }
  ]
}
```

- `name`：显示名称
- `secret`：Base32 编码的 TOTP 密钥
- `period`：验证码有效周期（秒）
- `algorithm`：`SHA1` / `SHA256` / `SHA512`

> 上面示例中的密钥是公开的测试值，请勿用于真实账号。

写入时使用临时文件 + `os.replace` 原子替换，读取方不会看到写了一半的文件。Linux/macOS 下会自动设置为 `0600` 权限。

---

## 安全说明

**当前版本不加密存储密钥。** TOTP 密钥等价于「第二因素密码」，拿到密钥的人可以无限生成正确验证码。请注意：

- 不要提交 `accounts.json` 到 Git（`.gitignore` 已配置）
- 不要放在 OneDrive / 网盘等自动同步目录，桌面目录也可能被同步
- 不要通过聊天工具、邮件发送该文件
- Windows 下文件权限依赖当前用户目录的 ACL；建议开启 BitLocker 或 EFS
- 验证码会显示在终端中，录屏或共享屏幕时注意遮挡

加密存储（如 Windows DPAPI 或主密码 + AES-GCM）尚未实现，属于后续计划。

---

## 限制与已知问题

- 仅支持 6 位验证码，不支持 8 位
- 仅支持 `otpauth://totp/`，不支持 HOTP 或 Steam 令牌
- 密钥明文存储，无主密码保护
- 没有导入 / 导出 / 备份命令，迁移需手动复制 `accounts.json`
- 没有时钟偏移检测；本机时间不准会导致验证码一直错误
- 添加时判重不区分大小写，删除时区分大小写
- 验证码只能阅读，不能一键复制到剪贴板

---

## 实现说明

TOTP 算法按 [RFC 6238](https://datatracker.ietf.org/doc/html/rfc6238) 实现，使用 HMAC + 动态截断。已使用 RFC 官方测试向量验证（`secret=GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ`、`t=59` 时六位结果为 `287082`）。
