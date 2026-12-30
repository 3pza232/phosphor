#!/usr/bin/env python3
"""PHOSPHOR 控制通道回归：握手、状态查询、单步确定性、读屏、输入注入、
热重载、卡带扫描、未知命令、退出。

跨平台、带超时、不依赖 BOM。
每段都**断言**而不是只打印：失败以非 0 退出码结束，可直接当门禁用。

用法（工作目录必须是含 phosphor-shell.exe 的构建目录）::

    cd build
    python ../tools/control_test.py
"""

from __future__ import annotations

import time

from phos import Host, main_guard, reporter

#: 卡带屏幕上的两处文案，按主机当前界面语言取。
#: 界面语言是用户可切的设置，把中文写进断言只会在中文机器上通过——那才是硬编码。
#: （读数行本身按项目政策保持 ASCII，是更稳的锚点；这两条同时验证 i18n 生效）
CART_WORDS = {
    "zh": ("得分", "贪吃蛇"),
    "en": ("SCORE", "SNAKE"),
}


def run() -> int:
    report, _ = reporter("control channel")

    with Host(cart="carts/snake") as host:
        time.sleep(0.08)  # 模拟首次连接或准备输入时的延迟
        state = host.state()
        report.check(state.get("frame") == 0 and state.get("stepping") is True,
                     "headless Host waits at frame zero before the first command")
        report.check(state.get("ok") is True, "state.query answers ok")
        report.check(isinstance(state.get("frame"), int), "state.query reports a frame number")
        report.check(state.get("mode") == "PLAYING", "snake is running (mode=PLAYING)")
        report.check(state.get("video") == "headless", "headless run reports video=headless")
        report.check(state.get("cart", {}).get("id") == "snake", "cart metadata identifies snake")
        report.check(state.get("ime") is False,
                     "no IME field active while playing snake (it declares no ime fields)")
        print(f"state   : frame={state.get('frame')} grid={state.get('grid_w')}x{state.get('grid_h')}")

        # 调试篮子（phos.debug.number）：snake 注册了可调参数，agent 可读可写。
        # 参数名**随界面语言变**（本机会按 config 的语言给），故用状态里报出的名字，不写死中文
        params = state.get("debug_params") or []
        report.check(len(params) >= 1, "state.query exposes the cart's debug params")
        if params:
            pname = params[0]["name"]
            set_reply = host.send("debug.set", name=pname, value=0.05)
            report.check(set_reply.get("ok") is True, "debug.set writes a cart param")
            after = host.state().get("debug_params") or []
            report.check(any(p["name"] == pname and abs(p.get("value", 0) - 0.05) < 1e-6
                             for p in after),
                         "debug.set took effect (read back 0.05)")

        # 单步的确定性：两次 time.step 的帧号差必须精确等于请求的帧数
        first = host.step(30).get("frame")
        report.check(first == 30, "first step starts at frame zero")
        second = host.step(10)
        report.check(second.get("frame", 0) - first == 10, "time.step is exact (30 then 10 -> delta 10)")
        report.check(second.get("stepping") is True, "stepping mode is on after time.step")
        print(f"step    : 30 frames -> {first}, then 10 frames -> {second.get('frame')}")

        # time.step 在途时 time.resume：在途请求必须收到明确回包（曾经被静默丢弃 → agent 永久挂起）。
        # 走异步发送，让两条命令真正同时在途；先到的回包可能是任意一条，按 id 归档
        step_id = host.send_async("time.step", frames=100000)
        resume_id = host.send_async("time.resume")
        replies: dict[int, dict] = {}
        for _ in range(2):
            reply = host.read_reply()
            replies[int(reply.get("id", -1))] = reply
        aborted = replies.get(step_id, {})
        report.check(aborted.get("ok") is False and "abandoned" in str(aborted.get("error", "")),
                     "time.resume replies to the in-flight time.step instead of dropping it")
        report.check(replies.get(resume_id, {}).get("ok") is True, "time.resume succeeds")
        host.step(2)  # 回到单步模式，后续用例照旧

        own_ui, cart_title = CART_WORDS.get(state.get("language", "zh"), CART_WORDS["zh"])
        screen = host.screen_text()
        report.check(own_ui in screen, "screen.read contains the cart's own UI")
        report.check(cart_title in screen, "screen.read contains the cart title")

        report.check(host.key("right", frames=3).get("ok") is True, "input.inject is accepted")

        reload_reply = host.send("cart.reload")
        report.check(reload_reply.get("ok") is True, "cart.reload succeeds")
        report.check(reload_reply.get("host_time") == 0, "reload resets the cart's own clock")

        carts = host.carts()
        # 卡带显示名现在按界面语言本地化，故按 id 找、名字非空即可（不写死中文/英文）
        report.check(any(c.get("id") == "snake" and c.get("name") for c in carts),
                     "carts.scan lists the installed cart")

        report.check(host.send("bogus").get("ok") is False, "unknown command is rejected, not ignored")

        host.close()
        # quit 之后进程必须**自己**退干净；要动 kill 才死就是没收拾好
        report.check(host.exited, "quit makes the host exit")
        report.check(host.exited_cleanly, "exit was clean (no kill needed)")

        errors = host.stderr_text().strip()
        if errors:
            print("stderr  : " + " | ".join(errors.splitlines()))

    # 输入法"举手"：卡带架搜索在输入时应请求中文输入法（state.query.ime=true），收起后回到
    # false。搜索是**主机界面**功能，用无卡带的一次运行验证（此时在卡带架而非游戏里）
    with Host() as host:
        host.step(320)  # 跳过自检，回到卡带架
        report.check(host.state().get("mode") == "SHELF", "second run reaches the shelf")
        host.key("f")  # 打开搜索框（进入输入态）
        host.step(2)
        report.check(host.state().get("ime") is True, "shelf search editing asks for the IME")
        host.key("escape")  # 搜索框内 Esc：收起并清空（不是关机）
        host.step(2)
        report.check(host.state().get("ime") is False, "IME released after the search closes")
        host.close()

    # 超大单行：必须被拒绝并断开，而不是把内存吃光；断开后主机仍活着（之后可重连）
    with Host(cart="carts/snake") as huge:
        huge._sock.sendall(b'{"cmd":"state.query","id":1}' + b" " * (1 << 20) + b"\n")
        reply = huge.read_reply()
        report.check(reply.get("ok") is False and "line too long" in str(reply.get("error", "")),
                     "oversized command line is rejected")
        report.check(huge._proc.poll() is None, "oversized line does not kill the host")
        # 对端拒绝请求后会断开旧连接。重新握手并正常 quit，不能让 close 等满超时后强杀。
        huge._reader.close()
        huge._sock.close()
        huge._connect()
        report.check(huge.state().get("cart", {}).get("id") == "snake", "reconnected to the same cart")
    report.check(huge.exited_cleanly, "reconnected host exits without a kill")

    with Host(cart="carts/snake", start_stepping=False) as realtime:
        initial = realtime.state()
        report.check(not initial["stepping"] and realtime.state()["frame"] > initial["frame"],
                     "headless real-time startup remains available")

    with Host(cart="carts/snake", extra=("--frames", "3")) as limited:
        report.check(limited.step(8)["frame"] == 3 and limited.wait() == 0,
                     "frame limit completes the pending step before exit")

    return report.finish()


if __name__ == "__main__":
    main_guard(run)
