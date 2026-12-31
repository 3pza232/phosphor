"""Setup 独有命令。SDK 探测只读取配置和元数据，不执行项目启动脚本。"""

import configparser
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

from product_paths import BIN, DATA, ROOT, SDK, TEMPLATE, native_version, player_path
from project_sdk import project_root, required_version


def selected(project):
    pin = required_version(project)
    if os.getenv("PHOSPHOR_SDK"):
        return Path(os.environ["PHOSPHOR_SDK"]), "PHOSPHOR_SDK"
    if pin and os.getenv("PHOSPHOR_SDKS"):
        return Path(os.environ["PHOSPHOR_SDKS"]) / pin, "PHOSPHOR_SDKS"
    local = project / "dev/sdk.local"
    if os.path.lexists(local):
        if local.resolve() != local or not local.is_file() or local.stat().st_size > 4096:
            raise ValueError("无效的 dev/sdk.local")
        return Path(local.read_text(encoding="utf-8-sig").strip()), "dev/sdk.local"
    return SDK, "Setup"


def resolve_sdk(project):
    path, source = selected(project)
    if not path.is_absolute():
        raise ValueError(f"{source} 需要 SDK 绝对路径")
    if path == ROOT or ((path / "version.json").is_file() and (path / "sdk").is_dir()):
        path = path / "sdk"
    home = path.parent
    if path.name.lower() == "sdk" and (home / "version.json").is_file():
        binary = home / "cli"
        entry = path / "runtime/phosphor-tools.exe"
        if not entry.is_file():
            raise ValueError(f"{source} 缺少 {entry}，请运行 Setup 修复")
    else:
        binary = path / "build"
    for file in (binary / "phosphor-cli.exe", player_path(binary),
                 (path if binary.name == "cli" else binary) / "devkit/phos.lua"):
        if not file.is_file():
            raise ValueError(f"{source} 缺少 {file}，检查环境变量或运行 project repair")
    return binary


def versions(project):
    def read(home):
        return json.loads((home / "version.json").read_text(encoding="utf8"))["version"]

    pin = required_version(project)
    binary = resolve_sdk(project)
    cli = native_version(binary / "phosphor-cli.exe")
    player = native_version(player_path(binary))
    preview = native_version(BIN / "phosphor-player.exe") if binary != BIN else player
    sdk = read(binary.parent) if binary.name == "cli" else cli
    label = (f"要求 {pin or '不限'}    SDK {sdk or '未知'}    CLI {cli or '未知'}"
             f"    Player {player or '未知'}    预览 {preview or '未知'}")
    return label, binary != BIN or not sdk or sdk != cli or cli != player or bool(pin and pin != sdk)


def mcp_config(project):
    stable = DATA / "bin"
    ini = configparser.ConfigParser(interpolation=None)
    try:
        ini.read(stable / "install.ini", encoding="utf-16")
    except (UnicodeError, configparser.Error) as error:
        raise ValueError("安装登记损坏，请重新运行 Setup 修复") from error
    if Path(ini.get("PHOSPHOR", "Home", fallback="")) != ROOT or not (stable / "phosphor-mcp.exe").is_file():
        stable = BIN
    exe = stable / "phosphor-mcp.exe"
    if not exe.is_file():
        raise ValueError(f"启动命令不存在 {exe}，请重新运行 Setup")
    return {"command": str(exe), "args": ["--project", str(project)]}


def repair(project, apply):
    dev = project / "dev"
    if dev.resolve() != dev or not dev.is_dir():
        raise ValueError("请检查项目 dev 目录")
    for name in ("phos.py", "sdk.local"):
        file = dev / name
        if file.resolve() != file:
            raise ValueError(f"拒绝重定向 {file}")
        original = file.read_bytes() if file.exists() else None
        desired = (TEMPLATE / "dev/phos.py").read_bytes() if name == "phos.py" else None
        if original == desired:
            continue
        print("更新启动器" if desired else "移除本机覆盖，改用 Setup 登记", file)
        if apply:
            if original is not None:
                with tempfile.NamedTemporaryFile(dir=dev, prefix=name + ".", suffix=".bak", delete=False) as f:
                    f.write(original)
                    print("保留原件", f.name)
            if (file.read_bytes() if file.exists() else None) != original:
                raise ValueError("文件正在变化，停止修复")
            if desired:
                with tempfile.NamedTemporaryFile(dir=dev, delete=False) as f:
                    f.write(desired)
                os.replace(f.name, file)
            else:
                file.unlink()


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def migration_files(source):
    # 仅用旧清单查询摘要，不使用清单中的路径打开文件。修改过的卡带或主题按整包复制。
    manifest = source / "MANIFEST.txt"
    original = {}
    if manifest.is_file() and manifest.resolve() == manifest and manifest.stat().st_size < 8 * 1024**2:
        for line in manifest.read_text(encoding="utf-8-sig").splitlines():
            parts = line.split(maxsplit=2)
            if len(parts) == 3 and len(parts[0]) == 64 and parts[1].isdigit():
                original[Path(parts[2])] = parts[0]
    packs = {}
    for name in ("saves", "screenshots", "config.json", "recent.txt", "mods", "theme", "carts"):
        base = source / name
        if not base.exists() or base.resolve() != base:
            continue
        for file in base.rglob("*") if base.is_dir() else [base]:
            if file.resolve() != file or not file.is_file():
                continue
            rel = file.relative_to(source)
            if name not in ("mods", "theme", "carts"):
                yield rel
                continue
            key = rel.parts[:3 if name == "theme" else 2]
            packs.setdefault(key, []).append(rel)
    for group in packs.values():
        for rel in group:
            factory = ROOT / "shell" / rel
            expected = original.get(rel)
            if not original and factory.is_file():
                expected = digest(factory)
            if expected is None or expected != digest(source / rel):
                yield from group
                break


def migrate(source, apply):
    source = source.absolute()
    dest = DATA / "shell"
    if source.resolve(strict=True) != source or not source.is_dir() or dest.resolve() != dest:
        raise ValueError("请选择未重定向的旧目录和用户目录")
    if source == dest or source in dest.parents or dest in source.parents:
        raise ValueError("旧目录与个人数据目录不能重叠")
    for rel in migration_files(source):
        file, target = source / rel, dest / rel
        if os.path.lexists(target) or target.resolve() != target:
            print("跳过已有文件或重定向", rel)
            continue
        print("复制", rel)
        if apply:
            target.parent.mkdir(parents=True, exist_ok=True)
            if file.resolve(strict=True) != file or target.resolve() != target:
                raise ValueError("迁移路径发生变化")
            with file.open("rb") as src, target.open("xb") as out:
                shutil.copyfileobj(src, out)


def add_arguments(parser):
    parser.add_argument("--apply", action="store_true", help="确认执行 repair 或 migrate，默认只预览")
    parser.add_argument("--format", choices=["claude", "codex"], default="claude")
    parser.add_argument("--target", choices=["exe", "zip", "web", "google", "applovin", "android",
                                             "wechat", "douyin"], default="exe")
    parser.add_argument("--appid", default="", help="微信或抖音小游戏 AppID，可在导入时选择")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--store-url", default="", help="仅 AppLovin 可选，留空隐藏下载按钮")
    from export_options import add_android_options, add_build_mode, add_resolution
    add_resolution(parser)
    add_build_mode(parser)
    add_android_options(parser)
    parser.add_argument("--title", default="")
    parser.add_argument("--icon", type=Path)
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument("--full-font", action="store_true")


def handle(args):
    if args.action == "new":
        return False
    if args.action == "migrate":
        migrate(args.project, args.apply)
        return True
    project = project_root(args.project)
    if args.action == "repair":
        repair(project, args.apply)
        return True
    if args.action == "config":
        spec = mcp_config(project)
        if args.format == "codex":
            print("[mcp_servers.phosphor]")
            for key, value in spec.items():
                print(key, "=", json.dumps(value, ensure_ascii=False))
        else:
            print(json.dumps({"mcpServers": {"phosphor": spec}}, ensure_ascii=False, indent=2))
        return True
    args.runtime = resolve_sdk(project)
    if args.action == "export":
        from export_game import export_game
        from export_options import signing_options
        from export_mini import export_mini
        from export_android import export_android
        from export_web import export_web
        versions_text, mismatch = versions(project)
        if mismatch:
            raise ValueError(f"请使用与项目匹配的安装版导出。{versions_text}")
        windows = args.target in ("exe", "zip")
        mini = args.target in ("wechat", "douyin")
        android = args.target == "android"
        if (args.store_url and args.target != "applovin" or args.appid and not mini
                or args.fullscreen and not windows or args.full_font and (windows or mini)
                or (args.alias or args.package_id or args.version_code != 1 or args.version_name != "1.0") and not android
                or (args.keystore or args.mode != "release" or args.icon) and not (windows or android)
                or args.title and mini):
            raise ValueError("导出选项与目标不匹配，请检查 --target 和平台专用参数")
        common = dict(lang=args.lang, cell=args.cell if args.cell is not None else (12 if windows else 8))
        if mini:
            result = export_mini(project, args.out, target=args.target, appid=args.appid, **common)
        elif windows:
            result = export_game(project, args.out, single=args.target == "exe", title=args.title,
                                 icon=args.icon, fullscreen=args.fullscreen, **common, **signing_options(args))
        elif android:
            result = export_android(project, args.out, title=args.title, icon=args.icon, full_font=args.full_font,
                                    **common, **signing_options(args, android=True))
        else:
            result = export_web(project, args.out, target=args.target, store_url=args.store_url,
                                title=args.title, full_font=args.full_font, **common)
        print(result)
        return True
    return False


def main():
    import project_sdk
    mode = sys.argv.pop(1)
    if mode == "editor":
        import editor
        return editor.main()
    if mode == "mcp":
        if len(sys.argv) != 3 or sys.argv[1] != "--project":
            raise ValueError("phosphor-mcp --project <项目根目录>")
        sys.argv.append("mcp")
    elif mode != "project":
        raise ValueError("请使用 phosphor-cli project --help")
    project_sdk.main()
