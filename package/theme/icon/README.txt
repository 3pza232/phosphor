PHOSPHOR 图标

phosphor-shell.png   Shell 启动时读取的窗口图标
phosphor-shell.ico   编译时嵌入 Windows Shell 可执行文件
phos_icon.jpg        独立播放器与游戏导出的默认图标
phos_icon.ico        编译时嵌入独立播放器

Editor 的图标在源码仓库 tools/art/ 中。更换源图后运行 python tools/make_icon.py，
重新构建对应的程序。已生成的可执行文件不会随外部 ICO 改变。
