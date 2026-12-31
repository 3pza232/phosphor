PHOSPHOR 开发套件
=================

开发套件包含卡带模板、示例和 Lua API 类型定义。


1. 模板 —— devkit/template/
--------------------------------
用命令生成可玩的信号接收范例。右移一次再按 A 接收，Start 暂停。

    phosphor-shell.exe --new carts/mygame

卡带 ID 和标题默认使用目录名。作者、简介、图标、侧栏和存档设置在 manifest.lua 中配置。

game.lua 处理游戏规则，main.lua 处理输入、事件和状态观测。
view.lua 绘制游戏画面，panel.lua 绘制侧栏。

    phosphor-shell.exe --cart carts/mygame

也可从卡带架启动。发布前先检查卡带，再打包为 .phos 文件。

    phosphor-shell.exe --check-cart carts/mygame      （不运行卡带：manifest/入口/常见错误写法）
    phosphor-shell.exe --pack carts/mygame            （产出 carts/mygame/build/phos/mygame.phos）


2. 编辑器支持 —— devkit/phos.lua
-------------------------------------
整套 phos.* API 的类型定义（EmmyLua / Lua Language Server 用）。
把它加进你的卡带工作区，就有补全与参数提示。VSCode：在卡带旁建一个 .luarc.json：

    {
      "workspace.library": ["../devkit/phos.lua"],
      "runtime.version": "Lua 5.4"
    }

注解必须与实现一致，主机可以当场核对：

    phosphor-shell.exe --check-api        （退出码 0 = 一致，2 = 有漂移）


3. 控制通道 —— 给自动化测试与 agent 用
-------------------------------------------------------
带一个控制端口启动主机：

    phosphor-shell.exe --cart carts/mygame --control 7654

然后在 127.0.0.1:7654 上收发按行分隔的 JSON：

    {"id":1,"cmd":"state.query"}
    {"id":2,"cmd":"screen.read"}
    {"id":3,"cmd":"input.inject","key":"right","frames":5}
    {"id":4,"cmd":"time.step","frames":60}     <- 精确推进 60 个逻辑帧
    {"id":5,"cmd":"cart.reload"}               <- 改完代码热重载

命令：ping / state.query / screen.read / screenshot / carts.scan /
      input.inject / input.text / input.clear / time.step / time.resume /
      ui.list / ui.focus / ui.activate / save.export / save.import /
      cart.load / cart.reload / cart.eject / quit
      （参数全表见 docs/agent-interface.md）

不想开通道的话，还有一次性的办法：

    phosphor-shell.exe --cart carts/mygame --headless --frames 300 --dump-screen


参考
----------
  docs/api-reference.md      每个 phos.* 调用（含 phos.ui.render / scene / score / observe 等新栈）
  docs/cart-format.md        manifest 字段、生命周期、沙箱
  docs/agent-interface.md    命令行与控制通道协议
  docs/devkit.md             上手流程、模板文件、踩坑清单
  devkit/phos.py             发行版 Python 控制客户端，示例见 docs/devkit.md
  carts/bumble/              多槽存档、鼠标瞄准和像素球台
  devkit/examples/           示例目录，含 prism（API 10 投影）和 relay（API 11 卷轴、动画与光效）
