# PHOSPHOR 2.1.1

从开始菜单打开 **PHOSPHOR Shell**，用方向键选卡，Enter 启动，Esc 暂停或返回。个人卡带、存档和设置在 `%LOCALAPPDATA%\PHOSPHOR\shell`。安装目录中的文件可能在升级和修复时被替换。

从 **PHOSPHOR Editor** 新建或导入项目。项目目录可交给 Agent，关闭 Editor 后仍可用 CLI 与 MCP。若安装时勾选了 PATH，在新终端执行以下命令。未勾选时使用安装目录下 `cli\phosphor-cli.exe` 的完整路径。

```powershell
phosphor-cli doctor
phosphor-cli project --project "$HOME" new --id mygame
Set-Location "$HOME/mygame"
phosphor-cli project test
phosphor-cli project config --format codex
```

- [安装版开发、MCP、旧版迁移与导出](docs/devkit.md#发行包开发)
- [项目导出目录与微信、抖音小游戏](docs/devkit.md#导出位置与小游戏)
- [操作、设置与存档](docs/playing.md) · [机壳、主题与字体](docs/content-packs.md)
- [卡带格式](docs/cart-format.md) · [Lua API](docs/api-reference.md) · [自动化控制](docs/agent-interface.md)
- [版本记录](CHANGELOG.md) · [许可证](LICENSE)

重新运行 Setup 可在原目录修复。换位置请先卸载，再安装到新目录。卸载保留项目和个人数据。程序文件清单见 `MANIFEST.txt`，第三方许可见 `licenses/`。
