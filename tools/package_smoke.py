"""验证内容同步、运行副本保护与发行清单。所有写操作均在临时目录内。"""

import os
import subprocess
import tempfile
from pathlib import Path

import package_release as release


def setup_publication(root):
    from windows_release import checked_previous, publish

    package = root / "setup.exe"
    destination = root / "dist"
    package.write_bytes(b"accepted build")
    digest = release.sha256_of(package)
    publish(package, destination, digest, False)
    target = destination / package.name
    proof = target.with_suffix(".exe.sha256")
    assert proof.read_text(encoding="ascii") == f"{digest}  setup.exe\n"
    assert checked_previous(target, root).read_bytes() == package.read_bytes()
    package.write_bytes(b"changed after testing")
    package.with_suffix(".exe.sha256").write_bytes(proof.read_bytes())
    try:
        checked_previous(package, destination)
    except release.PackageError:
        pass
    else:
        raise AssertionError("未拒绝摘要不匹配的旧安装包")
    for rehearsal, expected in ((True, digest), (False, release.sha256_of(package))):
        try:
            publish(package, destination, expected, rehearsal)
        except release.PackageError:
            pass
        else:
            raise AssertionError("未拒绝摘要失效或覆盖正式安装程序")
        assert release.sha256_of(target) == digest
        assert proof.read_text(encoding="ascii") == f"{digest}  setup.exe\n"


def check_cleanup(build):
    from clean import clean

    out = build / "tests-out"
    kept = ("android/avd", "web/emsdk", "release", "setup", "sdk", "unknown", "editor/notes")
    for name in (*kept, "unit", "hosts", "editor/package"):
        folder = out / name
        folder.mkdir(parents=True)
        (folder / "sample").write_bytes(b"keep")
    clean(build)
    assert (out / "unit/sample").exists()
    marker = out / "unit/.git"
    marker.touch()
    try:
        clean(build, apply=True)
    except ValueError:
        assert (out / "hosts/sample").exists()
    else:
        raise AssertionError("未保护嵌套仓库")
    marker.unlink()
    clean(build, apply=True)
    assert not (out / "unit").exists() and not (out / "editor/package").exists()
    assert all((out / name / "sample").read_bytes() == b"keep" for name in kept)


def main():
    script = Path(__file__).with_name("sync_package.cmake").resolve()
    with tempfile.TemporaryDirectory() as tmp:
        # Windows Runner 的 TEMP 可能含 RUNNER~1。只规范化我们刚创建的临时根，
        # 后续子路径保持原样，让清理和发布检查仍能识别目录重定向。
        root = Path(tmp).resolve(strict=True)
        src, build = root / "package", root / "build"
        for name in release.REPO_FILES:
            (root / name).touch()
        for name in release.CONTENT_DIRS:
            parent = root if name == "docs" else src
            (parent / name).mkdir(parents=True)
            (parent / name / "sample").write_bytes(b"original")
        readme = src / "README.md"
        readme.write_text("[manual](docs/sample)", encoding="utf8")

        def sync():
            subprocess.run(
                ["cmake", f"-DSRC={src}", f"-DDOCS={root / 'docs'}", f"-DDEST={build}", "-P", str(script)],
                check=True, capture_output=True,
            )

        sync()
        source, local = src / "carts/sample", build / "carts/sample"
        assert local.read_bytes() == b"original"
        source.write_bytes(b"revision")
        sync()
        assert local.read_bytes() == b"revision"
        local.write_bytes(b"player edit")
        source.write_bytes(b"new version")
        sync()
        sync()
        assert local.read_bytes() == b"player edit"

        (build / "phosphor-shell.exe").touch()
        (build / "carts/obsolete").touch()
        old = release.REPO
        try:
            release.REPO = root
            try:
                release.collect(build)
            except release.PackageError as exc:
                assert "carts/sample" in str(exc)
            else:
                raise AssertionError("未拦截与源码不一致的运行副本")
            local.unlink()
            sync()
            assert local.read_bytes() == b"new version"
            files = dict(release.collect(build)).values()
            assert "carts/obsolete" not in files
            assert "devkit/phos.py" in files
            assert "README.md" in files
            # 即使仓库存在同名文档，解压后的读者也无法打开被排除的路径。
            internal = root / "docs/engine/private.md"
            internal.parent.mkdir()
            internal.touch()
            for url in ("docs/engine/private.md", "docs/start.md#missing"):
                (root / "docs/start.md").write_text("# Start\n", encoding="utf8")
                readme.write_text(f"[bad]({url})", encoding="utf8")
                sync()
                try:
                    release.collect(build)
                except release.PackageError as exc:
                    assert url in str(exc)
                else:
                    raise AssertionError(f"未拦截失效链接 {url}")
            readme.write_text("[manual](docs/start.md#start)", encoding="utf8")
            cart = src / "carts/demo"
            (cart / "resources").mkdir(parents=True)
            for name in ("manifest.lua", "main.lua", "resources/board.png"):
                (cart / name).write_bytes(b"demo")
            for name in release.CART_PRIVATE:
                hidden = cart / "resources" / name / "private.txt"
                hidden.parent.mkdir()
                hidden.write_bytes(b"private")
            sync()
            assert not list(build.rglob("private.txt"))
            files = set(dict(release.collect(build)).values())
            assert {"carts/demo/manifest.lua", "carts/demo/main.lua", "carts/demo/resources/board.png"} <= files
            entries = release.collect(build)
            target = root / "demo.zip"
            manifest, _ = release.manifest_text("1.0.0", entries)
            release.publish_zip(target, entries, "readme", manifest, False)
            old_zip = target.read_bytes()
            local.write_bytes(b"after manifest")
            try:
                release.publish_zip(target, entries, "readme", manifest, True)
            except release.PackageError as exc:
                assert "carts/sample" in str(exc)
            else:
                raise AssertionError("压缩期间的更改未被识别")
            assert target.read_bytes() == old_zip
            local.write_bytes(source.read_bytes())
            (src / "carts/demo.phos").touch()
            sync()
            try:
                release.collect(build)
            except release.PackageError as exc:
                assert "demo.phos" in str(exc)
            else:
                raise AssertionError("未拦截混入出厂目录的单卡包")
        finally:
            release.REPO = old
        check_cleanup(build)
        if os.name == "nt":
            setup_publication(root)
    print("package sync OK")


if __name__ == "__main__":
    main()
