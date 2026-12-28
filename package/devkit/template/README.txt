__NAME__ / __ID__

左右移动到信号下方，按 A 接收。首次接收后开始计时。
接收五次获胜，失误或超时三次失败。Start 暂停，结算后按 A 重开。

manifest.lua   身份、接口世代、侧栏与存档声明
game.lua       规则和参数，随机函数由调用方传入
main.lua       输入、场景、事件音效与 phos.observe
view.lua       可玩区、半格精灵、暂停画面
panel.lua      声明式侧栏和当前按键名

从主机目录运行
    phosphor-shell.exe --cart carts/__ID__
    phosphor-shell.exe --check-cart carts/__ID__
    phosphor-shell.exe --pack carts/__ID__
