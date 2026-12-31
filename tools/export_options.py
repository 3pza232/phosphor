"""所有导出入口共用的尺寸、构建模式和签名参数。不加载图像或打包依赖。"""

import argparse
import os
from pathlib import Path


def validate_cell(cell):
    if type(cell) is not int or not 4 <= cell <= 32:
        raise ValueError("每格像素须为 4 到 32 的整数")
    return cell


def resolution(value):
    w, _, h = value.lower().replace("×", "x").partition("x")
    if w.strip().isdigit() and h.strip().isdigit() and int(w) % 80 == 0 and int(h) == int(w) // 80 * 45:
        return validate_cell(int(w) // 80)
    raise argparse.ArgumentTypeError("分辨率应为 80×45 的整数倍，例如 1280x720")


def add_resolution(parser, default=None):
    size = parser.add_mutually_exclusive_group()
    size.add_argument("--cell", type=int, default=default, help="每格像素数 4..32")
    size.add_argument("--resolution", dest="cell", type=resolution, help="游戏分辨率，例如 1280x720")


def add_build_mode(parser):
    parser.add_argument("--mode", choices=("release", "debug"), default="release")
    parser.add_argument("--keystore", type=Path, help="APK 用 JKS/PKCS12，Windows 可选代码签名 PFX")


def signing_options(args, android=False):
    options = dict(mode=args.mode, keystore=args.keystore)
    if android:
        options.update(alias=args.alias, app_id=args.package_id, version_code=args.version_code,
                       version_name=args.version_name)
    if args.keystore:
        # 自动化从进程环境取密码，向签名子进程只走 stdin，不拼进命令行。
        password = os.environ.pop("PHOS_STORE_PASS", None)
        if password is None:
            import sys
            if not sys.stdin or not sys.stdin.isatty():
                raise ValueError("请用 PHOS_STORE_PASS 提供签名密码")
            from getpass import getpass
            password = getpass("Keystore password: ")
        options["password"] = password
        if android:
            options["key_password"] = os.environ.pop("PHOS_KEY_PASS", "")
    return options


def check_key(source, keystore, suffixes):
    key = Path(keystore).resolve(strict=True)
    if not key.is_file() or key.suffix.lower() not in suffixes:
        raise ValueError("请选择签名文件 " + " / ".join(suffixes))
    if source.is_dir() and source in key.parents:
        raise ValueError("请将签名文件保存在游戏项目外")
    return key


def add_android_options(parser):
    parser.add_argument("--alias", default="", help="Android 签名密钥别名")
    parser.add_argument("--package-id", default="", help="Android 应用 ID")
    parser.add_argument("--version-code", type=int, default=1)
    parser.add_argument("--version-name", default="1.0")
