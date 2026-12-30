"""生成并实测可迁移的 Windows SDK，所有输出位于 build/tests-out/sdk/。"""

import argparse
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from export_game import notices
from package_release import manifest_text, sha256_of, source_version, verify_zip, write_zip
from project_sdk import BIN, PROJECT_FILES, SDK


def contents(work):
    version = source_version()
    cli = BIN / "phosphor-cli.exe"
    if (
        subprocess.check_output([cli, "--version"], cwd=work, timeout=10).strip()
        != f"PHOSPHOR CLI {version}".encode()
    ):
        raise ValueError("SDK 版本不匹配，请重新构建 phosphor-sdk")
    items = [
        (SDK / name, name)
        for name in (
            "LICENSE",
            "tools/project_sdk.py",
            "tools/project_api.py",
            "tools/project_scenario.py",
            "tools/project_mcp.py",
            "tools/product_paths.py",
            "build/phosphor-cli.exe",
            "build/phosphor-player.exe",
            *(f"tools/project/{name}" for name in PROJECT_FILES),
        )
    ]
    # 模板从源码清单枚举，拒绝夹带本地运行副本中的额外文件。
    root = SDK / "package"
    template = root / "devkit/template"
    resources = [
        Path("devkit/phos.lua"),
        Path("theme/icon/phos_icon.jpg"),
        Path("theme/font/default/font.ttf"),
        Path("theme/font/default/font-cn.otf"),
    ]
    resources.extend(
        p.relative_to(root)
        for p in sorted(template.rglob("*"))
        if p.is_file()
        and not p.is_symlink()
        and not any(name.startswith(".") or name == "__pycache__" for name in p.relative_to(template).parts)
    )
    for rel in resources:
        if sha256_of(root / rel) != sha256_of(BIN / rel):
            raise ValueError(f"运行副本与源码不一致，请重新构建并核对 {rel}")
        items.append((BIN / rel, "build/" + rel.as_posix()))
    notice = work / "NOTICE.txt"
    notice.write_text(notices(), encoding="utf8")
    items.append((notice, notice.name))
    return version, items


def verify_install(root, mcp):
    """从解压结果在另一个目录建项目，移走原 SDK 后用环境变量重新定位。"""
    env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    for key in ("PHOSPHOR_SDK", "PHOSPHOR_SDKS", "PYTHONPATH", "PYTHONHOME"):
        env.pop(key, None)

    def run(cwd, *args):
        cmd = [sys.executable, *args]
        proc = subprocess.run(
            cmd,
            cwd=cwd,
            env=env,
            capture_output=True,
            timeout=45,
            text=True,
            encoding="utf8",
            errors="replace",
        )
        if proc.returncode:
            raise RuntimeError(proc.stderr or proc.stdout or f"SDK 验证退出码 {proc.returncode}")
        return proc.stdout.strip()

    sdk = root / "SDK"
    projects = root / "独立 项目"
    projects.mkdir()
    run(projects, sdk / "tools/project_sdk.py", "new", "--id", "signal")
    project = projects / "signal"
    entry = "dev/phos.py"
    info = Path(run(project, entry, "info"))
    if info != sdk / "build/devkit/phos.lua" or not info.is_file():
        raise ValueError("未读取到解压后的 SDK 注解")
    if "self: phos.Canvas" not in run(project, entry, "info", "--query", "Canvas:blit"):
        raise ValueError("便携 SDK 未能查询画布方法")
    versions = root / "共享 SDK"
    versions.mkdir()
    moved = versions / source_version()
    sdk.rename(moved)

    # 搬迁后先验证真实的旧路径故障。MCP 的 stdout 必须留给协议。
    def expect_stale(source, missing, **settings):
        result = subprocess.run(
            [sys.executable, entry, "mcp"],
            cwd=project,
            env={**env, **settings},
            capture_output=True,
            timeout=10,
        )
        error = result.stderr.decode("utf8")
        if (
            not result.returncode
            or result.stdout
            or source not in error
            or str(missing / "tools/project_sdk.py") not in error
            or "dev/phos.py info" not in error
        ):
            raise ValueError(f"SDK 失效提示异常，来源为 {source}，错误输出为 {error}")

    expect_stale("dev/sdk.local", sdk)
    runtime = moved / "build"
    diagnosis = subprocess.run(
        [runtime / "phosphor-cli.exe", "doctor", "--json"],
        cwd=project,
        env=env,
        capture_output=True,
        timeout=10,
    )
    if diagnosis.returncode:
        raise ValueError((diagnosis.stderr or diagnosis.stdout).decode("utf8", errors="replace"))
    report = json.loads(diagnosis.stdout)
    if not report["ok"] or report["version"] != source_version() or Path(report["root"]) != runtime:
        raise ValueError(f"迁移后 CLI 未识别当前 SDK，诊断结果为 {report}")
    env["PHOSPHOR_SDK"] = str(moved)
    if not json.loads(run(project, entry, "check"))["ok"]:
        raise ValueError("模板检查失败")
    del env["PHOSPHOR_SDK"]
    env["PHOSPHOR_SDKS"] = str(versions)
    (project / "dev/sdk.version").write_text(source_version(), encoding="utf8")
    if Path(run(project, entry, "info")) != moved / "build/devkit/phos.lua":
        raise ValueError("项目未按指定版本选取 SDK")
    expect_stale("PHOSPHOR_SDK", root / "旧路径", PHOSPHOR_SDK=str(root / "旧路径"))
    expect_stale("PHOSPHOR_SDKS", sdk / source_version(), PHOSPHOR_SDKS=str(sdk))
    trace = json.loads(run(project, entry, "test"))
    if not trace["ok"] or not trace["checks"] or not Path(trace["steps"][0]["screenshot"]).is_file():
        raise ValueError("独立 SDK 验收失败")
    with ZipFile(json.loads(run(project, entry, "pack"))["output"]) as cart:
        if "main.lua" not in cart.namelist() or any(p.startswith(("dev/", ".")) for p in cart.namelist()):
            raise ValueError("单卡缺失入口或夹带开发文件")
    if mcp:
        from project_smoke import client

        # MCP 客户端只继承有限环境，用项目本地设置验证服务迁移。
        (project / "dev/sdk.local").write_text(str(moved), encoding="utf8")
        asyncio.run(client(project))
    print(f"独立目录及 SDK 迁移通过，{trace['checks']} 项模板断言通过")


def package(mcp=False):
    out = BIN / "tests-out/sdk/phosphor-sdk-win64.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as temp:
        work = Path(temp)
        version, items = contents(work)
        manifest, _ = manifest_text(version, items)
        readme = (SDK / "tools/sdk-readme.txt").read_text(encoding="utf8")
        staged = work / out.name
        write_zip(staged, items, readme, manifest)
        verify_zip(staged, items, readme, manifest)
        with ZipFile(staged) as archive:
            archive.extractall(work / "SDK")
        verify_install(work, mcp)
        os.replace(staged, out)
    print(out, f"{out.stat().st_size / 1024**2:.2f} MiB")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mcp", action="store_true", help="额外验证 MCP 协议及所有工具")
    package(parser.parse_args().mcp)
