"""项目包离线验收。真实 Chrome Canvas 和 Wasm，平台 API 为测试替身。"""

import base64
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from export_mini import BUILD, TARGETS, export_mini
from product_paths import ROOT

OUT = BUILD / "tests-out" / "mini-smoke"
CART = ROOT / "package/devkit/examples/bankshot"

HARNESS = r"""
async ({api, loader, files, entry, host, engine, missing, services, stored, readFailed}) => {
    const handlers = {}, native = WebAssembly;
    let screen, runtime, now = 0, callback;
    if (missing) delete files[missing];
    const read = path => {
        if (!files[path]) throw Error('missing asset ' + path);
        return Uint8Array.from(atob(files[path]), c => c.charCodeAt(0)).buffer;
    };
    // 使用平台路径加载，禁止适配器绕开平台访问全局 Wasm。
    window.WebAssembly = undefined;
    window[loader] = {instantiate: (path, imports) => native.instantiate(read(path), imports)};
    window.storage = stored || {};
    window.writes = 0;
    window.block = false;
    window[api] = {
        getStorageSync(key) {
            if (readFailed) throw Error('read failed');
            return storage[key];
        },
        setStorageSync(key, value) {
            if (block) throw Error('quota');
            storage[key] = value;
            writes++;
        },
        getPerformance: () => ({now: () => performance.now() * 1000}),
        getSystemInfoSync: () => ({windowWidth:innerWidth, windowHeight:innerHeight, pixelRatio:2}),
        getFileSystemManager: () => ({readFileSync:read}),
        createCanvas() {
            const c = document.createElement('canvas');
            if (screen) window.surface = c;
            if (!screen) {
                screen = document.body.appendChild(c);
                c.style.cssText = 'display:block;width:100vw;height:100vh';
            }
            return c;
        }
    };
    for (const name of ['TouchStart','TouchMove','TouchEnd','TouchCancel','Show','Hide','WindowResize'])
        window[api]['on'+name] = fn => handlers[name] = fn;
    if (services) {
        window.audioTest = new OfflineAudioContext(2, 24000, 48000);
        window[api][api === 'wx' ? 'createWebAudioContext' : 'getAudioContext'] = () => ({
            currentTime:0, destination:audioTest.destination,
            createBuffer:(...args)=>audioTest.createBuffer(...args),
            createBufferSource:()=>audioTest.createBufferSource()
        });
    }
    document.body.style.margin = 0;
    for (const [event, name] of [['pointerdown','TouchStart'], ['pointerup','TouchEnd']])
        document.addEventListener(event, e => handlers[name]({changedTouches:[
            {identifier:e.pointerId,clientX:e.clientX,clientY:e.clientY}]}));
    window.requestAnimationFrame = fn => {
        if(callback) throw Error('duplicate clock');
        callback=fn;
        return 1;
    };
    window.cancelAnimationFrame = () => { callback=null; };
    Date.now = () => now;
    window.advance = n => {
        for(let i=0;i<n;i++){
            now += 1000/60;
            const fn=callback;
            callback=null;
            if(fn)fn(now);
        }
    };
    window.lifecycle = name => handlers[name]();
    window.observe = () => JSON.parse(runtime.UTF8ToString(runtime._phos_observe()));
    const modules = {};
    function load(code) {
        const m={exports:{}};
        new Function('module','exports','require',code)(m,m.exports,key => modules[key]);
        return m.exports;
    }
    modules['./engine.js'] = opts => load(engine)(opts).then(m => runtime=m);
    const start = load(host);
    let ready;
    modules['./runtime/host.js'] = (...args) => ready = start(...args);
    load(entry);
    if (!ready) throw Error('entry did not start');
    let timer;
    try {
        await Promise.race([ready, new Promise((_, reject) => {
            timer = setTimeout(() => reject(Error('startup timeout')), 8000);
        })]);
    } finally { clearTimeout(timer); }
    return !!callback;
}
"""


def service_probe(browser, work, target):
    source = work / "probe"
    source.mkdir(exist_ok=True)
    (source / "manifest.lua").write_text(
        'return {id="probe",name="Probe",entry="main.lua",phos_api=16,save=true}', encoding="utf8")
    (source / "main.lua").write_text("""
local count, marker
function init()
  count = (phos.save.read("count") or 0) + 1
  assert(phos.save.write("count", count))
  phos.save.slot(2)
  marker = phos.save.read("marker") or ""
  assert(phos.save.write("marker", "存档"))
  phos.save.slot(0)
  phos.observe({count=function() return count end, marker=function() return marker end})
end
function update()
  if phos.input.pressed("a") then
    phos.audio.beep(660, .1)
    assert(phos.save.write("count", count+1))
  end
end
function draw() end
""", encoding="utf8")
    path = export_mini(source, target=target)
    assert path == source / "build" / target / ("probe-" + target)
    page = browser.new_page(viewport={"width": 844, "height": 390}, offline=True)
    try:
        package = bundle(path, target)
        assert page.evaluate(HARNESS, dict(package, services=True))
        page.evaluate("advance(3)")
        assert page.evaluate("observe()") == {"count": 1, "marker": ""}
        assert page.evaluate("writes") == 2
        page.mouse.click(812, 222)
        page.evaluate("advance(10)")
        peak = page.evaluate("""async () => {
            const pcm = await audioTest.startRendering();
            return [0, 1].map(i => Math.max(...pcm.getChannelData(i).subarray(0, 16000).map(Math.abs)));
        }""")
        assert all(0 < p <= 1 for p in peak), peak
        page.evaluate("block=true; lifecycle('Hide'); advance(90)")
        assert page.evaluate("writes") == 2
        page.evaluate("block=false; lifecycle('Show'); advance(130); lifecycle('Hide')")
        assert page.evaluate("writes") == 3
        saved = page.evaluate("storage")
        assert set(saved) == {"phosphor:v1:probe.sav", "phosphor:v1:probe.s2.sav"}
        page.reload()
        assert page.evaluate(HARNESS, dict(package, stored=saved))
        page.evaluate("advance(2)")
        assert page.evaluate("observe()") == {"count": 3, "marker": "存档"}
        page.evaluate("storage['phosphor:v1:probe.sav']='external'")
        page.mouse.click(812, 222)
        page.evaluate("advance(10); lifecycle('Hide')")
        assert page.evaluate("storage['phosphor:v1:probe.sav']") == "external"
        page.reload()
        assert page.evaluate(HARNESS, dict(package, stored=saved, readFailed=True))
        page.evaluate("advance(2);lifecycle('Hide')")
        assert page.evaluate("storage") == saved
        print(target, "audio peaks", [round(p, 4) for p in peak], "save / retry / reload / external change / read failure OK")
    finally:
        page.close()


def bundle(path, target):
    api, loader, _ = TARGETS[target]
    assets = {p.relative_to(path).as_posix(): base64.b64encode(p.read_bytes()).decode()
              for p in path.rglob("*") if p.suffix in (".wasm", ".bin", ".ttf")}
    return dict(api=api, loader=loader, files=assets,
                engine=(path / "runtime/engine.js").read_text(encoding="utf8"),
                host=(path / "runtime/host.js").read_text(encoding="utf8"),
                entry=(path / "game.js").read_text(encoding="utf8"))


def exercise(browser, path, target):
    config = json.loads((path / "project.config.json").read_bytes())
    assert "appid" not in config
    wasm = (path / "runtime/engine.wasm").read_bytes()
    for prefix in {str(ROOT), ROOT.as_posix()}:
        assert prefix.encode() not in wasm, "engine.wasm contains a local source path"
    if target == "wechat":
        assert config["compileType"] == "game", "微信会把 minigame 当作小程序"
    assert json.loads((path / "game.json").read_bytes())["deviceOrientation"] == "landscape"
    page = browser.new_page(viewport={"width": 844, "height": 390}, offline=True)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.on("request", lambda req: errors.append(req.url))
    try:
        package = bundle(path, target)
        for missing, phase in (("runtime/engine.wasm", "wasm"), ("assets/game.bin", "game.bin")):
            running = page.evaluate(HARNESS, dict(package, missing=missing))
            assert not running and len(errors) == 1, errors
            assert f"[PHOSPHOR] {target} {phase}" in errors[0] and missing in errors[0], errors
            errors.clear()
            page.reload()
        running = page.evaluate(HARNESS, package)
        assert running, errors

        def state():
            return page.evaluate("observe()")

        def tap(name):
            page.mouse.click(*{"a": (812, 222), "b": (768, 266), "right": (120, 222)}[name])
            page.evaluate("advance(3)")

        page.evaluate("advance(3)")
        assert state()["mode"] == "aim"
        assert page.evaluate("""() => {
            const canvas = document.querySelector('canvas');
            const pixels = canvas.getContext('2d').getImageData(canvas.width/2-200,canvas.height/2-150,400,300);
            return pixels.data.some((v,i) => i%4 === 1 && v>180);
        }"""), "no bright pixels in the game area"
        assert page.evaluate("[surface.width,surface.height]") == [960, 540]
        page.screenshot(path=OUT / f"{target}-start.png")
        tap("b")
        page.evaluate("advance(60)")
        assert state()["mode"] == "miss", state()
        for key in ("b", "a", "right", "right", "a", "b"):
            tap(key)
        page.evaluate("advance(60)")
        mid = state()
        assert mid["mode"] == "flight" and mid["turns"] == 2, mid
        page.evaluate("lifecycle('Hide');advance(300)")
        assert state() == mid
        page.evaluate("lifecycle('Show');advance(1)")
        assert state()["mode"] == "flight"
        page.evaluate("advance(60)")
        win = state()
        assert win["mode"] == "win" and win["turns"] == 3 and win["beacon"] == "lit", win
        page.screenshot(path=OUT / f"{target}-win.png")
        tap("b")
        assert state()["mode"] == "aim" and state()["selected"] == 1
        assert not errors, errors
        print(target, "miss / retry / suspend / win / replay OK", win)
    except Exception:
        if errors:
            print(errors)
        raise
    finally:
        page.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as work, sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        try:
            for target in TARGETS:
                path = export_mini(CART, Path(work) / target, target=target, cell=12)
                try:
                    export_mini(CART, path, target=target)
                except FileExistsError:
                    pass
                else:
                    raise AssertionError("overwrote IDE project")
                exercise(browser, path, target)
                service_probe(browser, Path(work), target)
        finally:
            browser.close()
    for scene in ("start", "win"):
        assert (OUT / f"wechat-{scene}.png").read_bytes() == (OUT / f"douyin-{scene}.png").read_bytes()


if __name__ == "__main__":
    main()
