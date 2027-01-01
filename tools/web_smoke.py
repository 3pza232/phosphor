"""用已安装的 Chromium 浏览器离线验收单 HTML。需 playwright、fonttools 和 Web 运行库。"""

import argparse
import json
import zipfile
from unittest.mock import patch
import math
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from export_web import BUILD, ROOT, execute, export_web
from v16_smoke import SOURCE, images

OUT = BUILD / "tests-out/web"
BANKSHOT = ROOT / "package/devkit/examples/bankshot"


def probe(folder):
    cart = folder / "nextgen"
    cart.mkdir()
    (cart / "manifest.lua").write_text(
        'return {id="nextgen",name="API",entry="main.lua",phos_api=16,save=true}', encoding="utf8")
    images(cart)
    (cart / "main.lua").write_text(SOURCE + """
local start,step=init,update
local held,releases=false,0
function init()
  start()
  phos.audio.volume(.25)
  local count=(phos.save.read("visits") or 0)+1
  assert(phos.save.write("visits",count))
  phos.observe({visits=function() return count end, phase=function() return phase end,
                held=function() return held end, releases=function() return releases end,
                volume=function() return phos.audio.volume() end})
end
function update()
  step()
  held=phos.input.down("a")
  if phos.input.released("a") then releases=releases+1 end
end
""", encoding="utf8")
    packed = folder / "nextgen.phos"
    execute(BUILD / "phosphor-cli.exe", "--pack", cart, "--out", packed)
    return export_web(packed, folder / "probe.html", title="</script><script>throw 123</script>")


def load(page, file):
    page.goto(file.as_uri())
    page.wait_for_function("document.body.dataset.failed || window.phosphor?.stats().frame > 0", timeout=10000)
    assert not page.locator("output").is_visible(), page.locator("output").text_content()


def pause_held_key(page):
    """失焦、手动暂停可重叠。恢复后游戏必须看到一次松开，避免拖拽或蓄力卡住。"""
    if page.evaluate("phosphor.stats().audio"):
        for _ in range(2):
            page.locator("#sound").click()
            assert page.evaluate("phosphor.observe().volume") == .25
    page.keyboard.down("a")
    page.wait_for_function("phosphor.observe().held", timeout=3000)
    page.locator("#pause").click()
    page.keyboard.up("a")
    page.evaluate("window.dispatchEvent(new Event('blur'))")
    frame = page.evaluate("phosphor.stats().frame")
    page.locator("#pause").click()
    page.wait_for_function("n => phosphor.stats().frame > n+2", arg=frame, timeout=3000)
    state = page.evaluate("phosphor.observe()")
    assert not state["held"] and state["releases"] == 1, state


def bankshot(page, file, mobile):
    load(page, file)

    def mode(name):
        page.wait_for_function("name => phosphor.observe().mode===name", arg=name, timeout=8000)

    def key(name):
        frame = page.evaluate("phosphor.stats().frame")
        if mobile:
            page.locator(f'button[data-key="{name}"]').tap()
        else:
            page.keyboard.press("ArrowRight" if name == "right" else name)
        page.wait_for_function("n => phosphor.stats().frame>n+1", arg=frame)

    mode("aim")
    if mobile:
        assert page.locator("nav").is_visible()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.locator("#pause").click()
    paused = page.evaluate("phosphor.stats().frame")
    page.wait_for_timeout(125)
    assert page.evaluate("phosphor.stats().frame") == paused
    page.locator("#pause").click()
    key("b")
    mode("miss")
    key("b")
    mode("aim")
    for name in ("a", "right", "right", "a", "b"):
        key(name)
    mode("win")
    state = page.evaluate("phosphor.observe()")
    assert state["turns"] == 3 and state["beacon"] == "lit", state
    tag = "touch" if mobile else "keyboard"
    page.screenshot(path=OUT / (tag + ".png"))
    if mobile:
        rotate(page,844,390)
        screen = page.locator("canvas").bounding_box()
        assert page.locator(".center").bounding_box()["y"] >= screen["y"] + screen["height"]
        page.screenshot(path=OUT / "landscape.png")
    key("b")
    mode("aim")
    assert page.evaluate("phosphor.observe().selected") == 1
    stats = page.evaluate("phosphor.stats()")
    samples = sorted(stats.pop("ms"))
    return dict(stats, samples=len(samples), p95_ms=round(samples[math.ceil(.95 * len(samples)) - 1], 2),
                max_ms=round(samples[-1], 2))


def bumble(page, file):
    """覆盖真实 PNG、相对画布的指针坐标、滚轮、开火和资源复用。"""
    load(page, file)
    rect = page.locator("canvas").bounding_box()

    def point(x, y):
        page.mouse.move(rect["x"] + rect["width"] * x / 80, rect["y"] + rect["height"] * y / 45)

    def expect(expr):
        page.wait_for_function("() => { const s=phosphor.observe(); return " + expr + " }", timeout=5000)

    expect("s.mode==='title' && s.graphics.cached===3")
    point(10, 23)
    page.mouse.down()
    page.mouse.up()
    expect("s.mode==='slots'")
    for mode in ("map", "aim"):
        page.keyboard.press("a")
        expect(f"s.mode==='{mode}'")
    point(24, 33.5)
    page.mouse.wheel(0, 100)
    expect("s.board.power===2 && s.graphics.cached===4")
    point(42, 23.5)
    page.mouse.wheel(0, -100)
    expect("s.board.power===3")
    decodes = page.evaluate("phosphor.observe().graphics.decodes")
    page.mouse.down()
    page.mouse.up()
    expect("s.mode==='win' && s.profile.cleared===1")
    # 蜂球结算的前 0.26 秒屏蔽输入，等结算动画经过至少 18 个逻辑步。
    page.wait_for_function("n => phosphor.stats().frame>=n+18", arg=page.evaluate("phosphor.stats().frame"))
    page.keyboard.press("a")
    expect("s.board.n===2")
    assert page.evaluate("phosphor.observe().graphics.decodes") == decodes


def rotate(page, width, height, tag=None):
    page.set_viewport_size(dict(width=width, height=height))
    page.wait_for_function("wide => document.body.classList.contains('side')===wide", arg=width>height)
    page.evaluate("() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok)))")
    errors = page.evaluate("""() => {
        const screen=document.querySelector('canvas').getBoundingClientRect();
        const errors=[];
        if (Math.abs(screen.width-screen.height*16/9)>1 || screen.width<120) errors.push('aspect');
        const boxes=[screen];
        for (const el of document.querySelectorAll('button:not([hidden]):not(#begin)')) {
            const r=el.getBoundingClientRect();
            if (!r.width || !r.height || r.x<0 || r.y<0 || r.right>innerWidth || r.bottom>innerHeight)
                errors.push([el.outerHTML,r.toJSON()]);
            if (boxes.some(b=>r.x<b.right && r.right>b.x && r.y<b.bottom && r.bottom>b.y))
                errors.push(['overlap',el.outerHTML]);
            boxes.push(r);
        }
        for (const pad of document.querySelectorAll('.pad')) {
            const [up,left,right,down]=Array.from(pad.children,el=>el.getBoundingClientRect());
            if (up.x!==down.x || left.y!==right.y || left.x>=up.x || right.x<=up.x)
                errors.push('pad symmetry');
        }
        const doc=document.documentElement;
        if (doc.scrollWidth>innerWidth || doc.scrollHeight>innerHeight) errors.push('scroll');
        return errors;
    }""")
    assert not errors, (width,height,errors)
    if tag:
        page.screenshot(path=OUT / (tag+".png"))


def playable(browser, folder):
    # 商店地址只进入拦截了 open 的测试桥，不实际访问或上传。
    url = "https://play.google.com/store/apps/details?id=org.phosphor.test"
    for invalid in ("http://apps.apple.com/app/id123", "https://play.google.com/store"):
        try:
            export_web(BANKSHOT, folder / "invalid.html", target="applovin", store_url=invalid)
            raise AssertionError("expected invalid link to fail")
        except ValueError as err:
            assert "商品链接" in str(err)
    sizes = {}
    applovin = export_web(BANKSHOT, folder / "trial.html", target="applovin", store_url=url, sizes=sizes)
    assert sum(sizes[k] for k in ("wasm", "cart", "font", "cjk", "poster", "player")) == sizes["html"]
    assert "localStorage" not in applovin.read_text(encoding="utf8")
    google = export_web(BANKSHOT, OUT / "bankshot-google.zip", True, target="google")
    assert google.stat().st_size < 5_000_000 and sizes["output"] < 5_000_000
    with zipfile.ZipFile(google) as bundle:
        assert bundle.namelist() == ["index.html"]
        doc = bundle.read("index.html")
        assert b"mraid" not in doc and b"localStorage" not in doc
        assert b'<meta name="ad.orientation" content="portrait,landscape">' in doc
        google_page = folder / "index.html"
        google_page.write_bytes(doc)
    with patch("export_web.AD_LIMIT", 10):
        try:
            export_web(BANKSHOT, applovin, True, target="applovin", store_url=url)
            raise AssertionError("expected oversized playable to fail")
        except ValueError as err:
            assert "超过" in str(err)
    assert applovin.stat().st_size == sizes["output"]
    trial = export_web(BANKSHOT, folder / "nolink.html", target="applovin", cell=12)
    for platform, file in (("google", google_page), ("applovin", applovin), ("nolink", trial)):
        page = browser.new_page(offline=True, is_mobile=True, has_touch=True, viewport=dict(width=375,height=720))
        issues = []
        page.on("pageerror", lambda err: issues.append(str(err)))
        page.on("request", lambda req: issues.append(req.url) if req.url != file.as_uri() else None)
        if platform != "google":
            page.add_init_script("""const events={};
                window.clicks=[]; window.state='loading';
                window.mraid={getState:()=>state, isViewable:()=>state==='default',
                  open:url=>clicks.push(url), addEventListener:(k,cb)=>events[k]=cb};
                window.ready=()=>{ state='default'; events.ready(); };
                window.show=v=>events.viewableChange(v);""")
        page.goto(file.as_uri())
        if platform != "google":
            assert not page.locator("#begin").is_visible()
            page.evaluate("ready()")
        page.locator("#begin").wait_for(timeout=8000)
        assert not page.evaluate("!!window.phosphor") and not page.locator("#store").is_visible()
        page.screenshot(path=OUT / (platform + "-intro.png"))
        rotate(page, 480, 270)
        assert not page.evaluate("!!window.phosphor")
        page.locator("#begin").tap()
        page.wait_for_function("window.phosphor?.stats().frame>0", timeout=5000)
        assert not page.evaluate("phosphor.stats().persistent")
        page.locator('[data-key="right"]').tap()
        page.wait_for_function("phosphor.observe().selected===2")
        page.locator("#pause").tap()
        paused = page.evaluate("phosphor.stats().frame")
        for dims in ((320,480),(320,240),(300,300),(568,320),(390,844)):
            rotate(page,*dims)
        assert page.evaluate("phosphor.stats().frame") == paused
        page.locator("#pause").tap()
        rotate(page, 844, 390, platform+"-landscape")
        assert page.evaluate("phosphor.observe().selected") == 2
        page.locator('[data-key="right"]').tap()
        page.wait_for_function("phosphor.observe().selected===3")
        held = page.locator('[data-key="up"]')
        held.hover()
        page.mouse.down()
        assert "on" in held.get_attribute("class")
        rotate(page, 375, 720, platform+"-portrait")
        assert "on" not in (held.get_attribute("class") or "")
        page.mouse.up()
        if platform != "google":
            assert page.evaluate("clicks.length") == 0
            frame = page.evaluate("() => {show(false);return phosphor.stats().frame}")
            page.wait_for_timeout(150)
            assert page.evaluate("phosphor.stats().frame") == frame
            page.evaluate("show(true)")
            page.wait_for_function("n => phosphor.stats().frame>n", arg=frame)
            if platform == "applovin":
                page.locator("#store").tap()
                assert page.evaluate("clicks") == [url]
            else:
                assert not page.locator("#store").is_visible() and not page.evaluate("clicks.length")
                assert page.evaluate("document.querySelector('canvas').width") == 960
        else:
            assert not page.locator("#store").is_visible()
        page.close()
        assert not issues, issues
    return dict(google_zip=google.stat().st_size, applovin_html=sizes["output"])


def ashbound(browser, folder):
    # 半格图标由运行时生成字形。以完整字体的桌面播放器为参照，直接核对两个图标。
    import base64
    from io import BytesIO
    from PIL import Image
    file = export_web("ashbound", folder / "ash.html")
    for key, mode, box in (("m", "armory", (104, 64, 136, 96)), ("h", "relic", (312, 80, 376, 144))):
        page = browser.new_page(offline=True)
        load(page, file)
        for button, state in (("a", "camp"), (key, mode)):
            page.keyboard.down(button)
            page.wait_for_function("m => phosphor.observe().mode === m", arg=state, timeout=5000)
            page.keyboard.up(button)
        data = page.evaluate("document.querySelector('canvas').toDataURL().split(',')[1]")
        actual = Image.open(BytesIO(base64.b64decode(data))).convert("RGB").crop(box)
        page.close()
        shot = folder / (mode + ".png")
        execute(BUILD / "phosphor-player.exe", "--cart", ROOT / "package/carts/ashbound",
                "--headless", "--frames", "30", "--key", "a", "--key", key, "--cell", "8",
                "--screenshot", shot, "--save-dir", folder / mode)
        expected = Image.open(shot).convert("RGB").crop(box)
        assert len(expected.getcolors() or []) > 1 and expected.tobytes() == actual.tobytes(), mode
    return "armory / relic pixels OK"


def run(channel):
    OUT.mkdir(parents=True, exist_ok=True)
    file = export_web(BANKSHOT, OUT / "bankshot.html", True)
    report = {"bytes": file.stat().st_size, "channel": channel}
    with TemporaryDirectory(dir=OUT) as scratch, sync_playwright() as p:
        other = probe(Path(scratch))
        art = export_web("bumble", Path(scratch) / "bumble.html", lang="en")
        try:
            export_web(BANKSHOT, other)
            raise AssertionError("export overwrote an existing file")
        except FileExistsError:
            pass
        browser = p.chromium.launch(channel=channel)
        try:
            report["ashbound"] = ashbound(browser, Path(scratch))
            report["playable"] = playable(browser, Path(scratch))
            for mobile in (False, True):
                context = browser.new_context(viewport=dict(width=390, height=844) if mobile else dict(width=1120, height=780),
                                        is_mobile=mobile, has_touch=mobile, offline=True)
                page = context.new_page()
                issues = []
                page.on("pageerror", lambda error: issues.append(str(error)))
                page.on("request", lambda req: issues.append(req.url) if not req.url.startswith("file:") else None)
                report["touch" if mobile else "keyboard"] = bankshot(page, file, mobile)
                if not mobile:
                    bumble(page, art)
                    for visits in (1, 2):
                        load(page, other)
                        page.wait_for_function("phosphor.observe().phase===2", timeout=5000)
                        assert page.evaluate("phosphor.observe().visits") == visits
                        pause_held_key(page)
                    # 两个真实页面共享同一来源。第二页可以游玩，但不能覆盖第一页。
                    assert page.evaluate("phosphor.stats().persistent")
                    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
                    saved = page.evaluate("localStorage.getItem('phosphor:v1:nextgen.sav')")
                    assert saved
                    second = page.context.new_page()
                    load(second, other)
                    assert second.evaluate("!phosphor.stats().persistent && phosphor.observe().visits===3")
                    second.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
                    second.close()
                    assert page.evaluate("localStorage.getItem('phosphor:v1:nextgen.sav')") == saved
                    # 模拟往返缓存恢复。原页已经交出锁，不能据此恢复写入权。
                    page.evaluate("window.dispatchEvent(new PageTransitionEvent('pagehide',{persisted:true}))")
                    page.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true}))")
                    assert page.evaluate("!phosphor.stats().persistent")
                    # 重载后能重新取得锁。写入配额不足时降级，不损坏上次的记录。
                    page.add_init_script("""Storage.prototype.setItem = () => {
                      throw new DOMException('full','QuotaExceededError')
                    }""")
                    load(page, other)
                    assert page.evaluate("phosphor.stats().persistent && phosphor.observe().visits===3")
                    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
                    assert page.evaluate("!phosphor.stats().persistent")
                    assert page.evaluate("localStorage.getItem('phosphor:v1:nextgen.sav')") == saved
                    # 隐私模式中没有持久存储，仍应可以启动、写入本局进度。
                    page.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw Error('disabled')}})")
                    load(page, other)
                    assert page.evaluate("!phosphor.stats().persistent && phosphor.observe().visits===1")
                context.close()
                assert not issues, issues
        finally:
            browser.close()
    data = json.dumps(report, indent=2)
    print(data)
    (OUT / "results.json").write_text(data, encoding="utf8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--channel", default="chrome")
    run(cli.parse_args().channel)
