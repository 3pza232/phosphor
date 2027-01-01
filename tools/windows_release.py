"""Windows Desktop 发布事务。所有验收使用待交付的同一份 EXE。"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from install_smoke import Sandbox
from package_release import REPO, PackageError, manifest_text, sha256_of, source_version
from setup_smoke import lifecycle
from stage_product import BUILD, OUT, stage


def revision(clean):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=REPO).decode().strip()

    if clean and git("status", "--porcelain"):
        raise PackageError("正式打包要求干净工作树")
    return git("rev-parse", "--verify", "HEAD")


def check_manifest(root, commit):
    items = [(p, p.relative_to(root).as_posix()) for p in root.rglob("*")
             if p.is_file() and p != root / "MANIFEST.txt"]
    manifest, _ = manifest_text(source_version(), sorted(items, key=lambda item: item[1]))
    if manifest != (root / "MANIFEST.txt").read_text(encoding="utf-8-sig"):
        raise PackageError("安装树与文件清单不一致")
    if json.loads((root / "version.json").read_bytes())["revision"] != commit:
        raise PackageError("安装树提交号不匹配")


def compile_setup(work, root, version):
    seed = work / "seed.ini"
    seed.write_text("[PHOSPHOR]\n", encoding="utf-16")
    compiler = Path(os.environ.get("ISCC", BUILD / "inno/ISCC.exe")).resolve(strict=True)
    if not subprocess.check_output([compiler, "--version"]).strip().startswith(b"7."):
        raise PackageError("需要 Inno Setup 7")
    subprocess.run([compiler, "-q", "-ni", f"-o{work}", f"-dStage={root}", f"-dSeed={seed}",
                    f"-dVersion={version}", f"-dManifestHash={sha256_of(root / 'MANIFEST.txt')}", REPO / "tools/windows/setup.iss"], check=True, cwd=REPO)
    return work / f"PHOSPHOR-Setup-{version}-x64.exe"


def upgrade_fixture(work, root):
    # 没有历史安装包的环境也应覆盖旧文件改名后的升级清理。
    previous = work / "fixture"
    (previous / "cli").mkdir(parents=True)
    shutil.copyfile(root / "cli/phosphor-mcp.exe", previous / "cli/phosphor-mcp.exe")
    (previous / "cli/phosphor_player.exe").write_bytes(b"old player")
    (previous / "version.json").write_text('{"version":"0.1.0"}', encoding="utf8")
    contents = [(p, p.relative_to(previous).as_posix()) for p in previous.rglob("*") if p.is_file()]
    manifest, _ = manifest_text("0.1.0", contents)
    (previous / "MANIFEST.txt").write_text(manifest, encoding="utf-8-sig")
    return compile_setup(work, previous, "0.1.0")


def publish(setup, destination, digest, rehearse):
    if destination.resolve() != destination:
        raise PackageError("发行路径不能重定向")
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / setup.name
    checksum = target.with_suffix(".exe.sha256")
    if not rehearse and (target.exists() or checksum.exists()):
        raise PackageError("发行文件已存在，拒绝覆盖")
    with TemporaryDirectory(dir=destination, prefix=".phos-") as folder:
        candidate = Path(folder) / target.name
        proof = Path(folder) / checksum.name
        shutil.copyfile(setup, candidate)
        if sha256_of(candidate) != digest:
            raise PackageError("Setup 验收后文件发生变化")
        proof.write_text(f"{digest}  {target.name}\n", encoding="ascii", newline="\n")
        if rehearse:
            candidate.replace(target)
            proof.replace(checksum)
        else:
            candidate.rename(target)
            try:
                proof.rename(checksum)
            except OSError:
                target.rename(candidate)
                raise
    print(target, digest, flush=True)


def checked_previous(setup, work):
    """只使用显式指定的本地旧版，在私有工作目录复核副本后才交给隔离测试。"""
    if not setup.is_file() or setup.suffix.lower() != ".exe":
        raise PackageError("旧版 Setup 路径无效")
    proof = setup.with_suffix(".exe.sha256").read_text(encoding="ascii").strip()
    candidate = work / "previous" / setup.name
    candidate.parent.mkdir()
    shutil.copyfile(setup, candidate)
    if proof != f"{sha256_of(candidate)}  {setup.name}":
        raise PackageError("旧版 Setup 校验失败")
    return candidate


def release(rehearse, gui, previous=None):
    commit = revision(not rehearse)
    version = source_version()
    dest = BUILD / "tests-out/release" if rehearse else REPO / "dist"
    target = dest / f"PHOSPHOR-Setup-{version}-x64.exe"
    if not rehearse and (target.exists() or target.with_suffix(".exe.sha256").exists()):
        raise PackageError("此版本已有正式安装程序")
    for folder in (BUILD, BUILD / "web", BUILD / "android/arm64-v8a", BUILD / "android/x86_64"):
        targets = ["--target", "phosphor-web", "phosphor-mini"] if folder == BUILD / "web" else []
        subprocess.run(["cmake", "--build", folder, *targets, "-j", "6"], cwd=REPO, check=True)
    if not rehearse:
        subprocess.run([sys.executable, REPO / "tools/release_check.py", "--background"], cwd=REPO, check=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT, prefix="release-") as folder:
        work = Path(folder)
        root = stage(parent=work)
        check_manifest(root, commit)
        box = Sandbox(work)
        box.check(root, gui, exports=False)
        check_manifest(root, commit)
        setup = compile_setup(work, root, version)
        digest = sha256_of(setup)
        prior = checked_previous(previous, work) if previous else upgrade_fixture(work, root)
        lifecycle(setup, root, prior=prior, gui=gui, android=True)
        check_manifest(root, commit)
        if revision(not rehearse) != commit:
            raise PackageError("验收期间 HEAD 已变化")
        publish(setup, dest, digest, rehearse)
