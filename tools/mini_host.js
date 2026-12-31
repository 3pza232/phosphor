// 共用的单卡宿主。第一个 Canvas 属于屏幕，后续画布只用于上传 640×360 RGBA。
const W = 640, H = 360, STEP = 1000 / 60;
const BG = '#09101e', INK = '#d9eaff', MINT = '#49efd3';

function display(api) {
  const screen = api.createCanvas(), ctx = screen.getContext('2d');
  const surface = api.createCanvas();
  surface.width = W;
  surface.height = H;
  const pixels = surface.getContext('2d');
  const image = pixels.createImageData ? pixels.createImageData(W, H) : pixels.getImageData(0, 0, W, H);
  const buttons = [];
  let width, height, box;

  function resize() {
    const info = api.getWindowInfo ? api.getWindowInfo() : api.getSystemInfoSync();
    const w = info.windowWidth, h = info.windowHeight;
    const area = info.safeArea;
    const safe = area && area.left < area.right && area.top < area.bottom &&
      area.right <= w && area.bottom <= h ? area : {left: 0, top: 0, right: w, bottom: h};
    const ratio = Math.min(info.pixelRatio || 1, 1600 / Math.max(w, h));
    screen.width = Math.round(w * ratio);
    screen.height = Math.round(h * ratio);
    const sx = screen.width / w, sy = screen.height / h;
    if (ctx.setTransform) ctx.setTransform(sx, 0, 0, sy, 0, 0);
    else ctx.scale(sx, sy);
    ctx.imageSmoothingEnabled = false;
    width = w;
    height = h;
    const left = Math.max(0, safe.left), top = Math.max(0, safe.top);
    const avail = Math.min(w, safe.right) - left, high = Math.min(h, safe.bottom) - top;
    const side = avail > high;
    const pad = Math.min(avail * (side ? .18 : .43), high * .46);
    const scale = Math.min((avail - (side ? 2 * pad : 0)) / W, (high - (side ? 0 : pad)) / H);
    const x = left + (avail - W * scale) / 2, y = top + (high - H * scale - (side ? 0 : pad)) / 2;
    box = {x, y, w: W * scale, h: H * scale};
    buttons.length = 0;
    function add(name, label, right, dx, dy) {
      const cx = left + (right ? avail - pad / 2 : pad / 2);
      const cy = top + (side ? high * .57 : high - pad / 2);
      buttons.push({name, label, x: cx + dx * pad * .29, y: cy + dy * pad * .29, r: pad * .137});
    }
    add('left', '◀', false, -1, 0);
    add('right', '▶', false, 1, 0);
    add('up', '▲', false, 0, -1);
    add('down', '▼', false, 0, 1);
    add('a', 'A', true, 1, 0);
    add('b', 'B', true, 0, 1);
    add('x', 'X', true, -1, 0);
    add('y', 'Y', true, 0, -1);
  }

  function message(title, detail) {
    ctx.fillStyle = BG;
    ctx.fillRect(0, 0, width, height);
    ctx.textAlign = 'center';
    ctx.fillStyle = MINT;
    ctx.font = 'bold 18px sans-serif';
    ctx.fillText(title, width / 2, height / 2 - 10);
    ctx.fillStyle = INK;
    ctx.font = '13px sans-serif';
    ctx.fillText(detail, width / 2, height / 2 + 20, width - 24);
  }

  function paint(held) {
    ctx.fillStyle = BG;
    ctx.fillRect(0, 0, width, height);
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    for (const b of buttons) {
      const on = held.has(b.name);
      ctx.fillStyle = on ? MINT : '#192841';
      ctx.beginPath();
      ctx.arc(b.x, b.y, b.r, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = on ? BG : b.name === 'a' ? MINT : b.name === 'b' ? '#ffce69' : INK;
      ctx.font = 'bold ' + Math.round(b.r * .91) + 'px sans-serif';
      ctx.fillText(b.label, b.x, b.y);
    }
  }

  function hit(touch) {
    const x = touch.clientX == null ? touch.pageX : touch.clientX;
    const y = touch.clientY == null ? touch.pageY : touch.clientY;
    const button = buttons.find(b => Math.hypot(x - b.x, y - b.y) <= b.r * 1.18);
    return button && button.name;
  }

  function present(bytes) {
    image.data.set(bytes);
    pixels.putImageData(image, 0, 0);
    ctx.drawImage(surface, box.x, box.y, box.w, box.h);
  }
  resize();
  return {message, resize, paint, hit, present};
}

function loadEngine(api, wasm) {
  const create = require('./engine.js');
  // 真机使用包内路径。仅当模拟器没有平台加载器时，尝试标准 Wasm。
  const file = 'runtime/engine.wasm';
  let rejectLoad;
  const failed = new Promise((resolve, reject) => { rejectLoad = reject; });
  const ready = create({
    instantiateWasm(imports, receive) {
      Promise.resolve().then(() => {
        if (wasm) return wasm.instantiate(file, imports);
        if (typeof WebAssembly === 'undefined') throw Error('WebAssembly unavailable');
        return WebAssembly.instantiate(api.getFileSystemManager().readFileSync(file), imports);
      }).then(result => receive(result.instance, result.module)).catch(rejectLoad);
      return {};
    }
  });
  return Promise.race([ready, failed]);
}

// 记录物理按键和逻辑按键的差异。帧间的短按至少传入一次按下和一次松开。
function controls(api, view, game) {
  const touches = new Map(), held = new Set(), pending = new Map();
  function sample(event, end) {
    for (const touch of event.changedTouches || []) {
      if (end) touches.delete(touch.identifier);
      else touches.set(touch.identifier, view.hit(touch));
    }
    const next = new Set(touches.values());
    next.delete(undefined);
    for (const name of new Set([...next, ...held])) {
      if (held.has(name) === next.has(name)) continue;
      if (!pending.has(name)) pending.set(name, []);
      pending.get(name).push(next.has(name));
    }
    held.clear();
    for (const name of next) held.add(name);
  }
  api.onTouchStart(e => sample(e, false));
  api.onTouchMove(e => sample(e, false));
  api.onTouchEnd(e => sample(e, true));
  api.onTouchCancel(e => sample(e, true));
  let dirty = true;
  return {
    flush() {
      if (pending.size || dirty) {
        view.paint(held);
        dirty = false;
      }
      for (const [key, changes] of pending) {
        game.ccall('phos_key', null, ['string', 'number'], [key, +changes.shift()]);
        if (!changes.length) pending.delete(key);
      }
    },
    clear() {
      touches.clear();
      held.clear();
      pending.clear();
      game._phos_pause(1);
      dirty = true;
    }
  };
}

module.exports = async function start(api, wasm, options) {
  let view, game, input, hidden = false, stopped = false, queued = null;
  let last, elapsed = 0, frame;
  let phase = 'canvas';
  function fail(error) {
    stopped = true;
    console.error('[PHOSPHOR]', options.platform, phase, error);
    if (view) view.message('PHOSPHOR  /  ' + phase, String(error).slice(0, 110));
  }
  function schedule() {
    if (queued === null && !hidden && !stopped) {
      queued = requestAnimationFrame(tick);
    }
  }
  function tick() {
    queued = null;
    if (hidden || stopped) return;
    try {
      const now = Date.now();
      elapsed += Math.max(0, Math.min(4 * STEP, now - last));
      last = now;
      const steps = Math.floor(elapsed / STEP);
      if (steps) {
        elapsed -= steps * STEP;
        input.flush();
        const ptr = game._phos_frame(steps);
        if (!ptr) throw Error(game.UTF8ToString(game._phos_error()) || 'Frame failed');
        // 内存增长或图像重新分配时，旧视图可能已经失效。
        if (!frame || frame.buffer !== game.HEAPU8.buffer || frame.byteOffset !== ptr)
          frame = game.HEAPU8.subarray(ptr, ptr + W * H * 4);
        view.present(frame);
      }
      schedule();
    } catch (err) { fail(err); }
  }
  function resume() {
    if (!input || hidden || stopped) return;
    view.resize();
    input.clear();
    game._phos_pause(0);
    last = Date.now();
    elapsed = STEP;
    schedule();
  }
  try {
    view = display(api);
    view.message('PHOSPHOR', options.id);
    api.onHide(() => {
      hidden = true;
      if (queued !== null && typeof cancelAnimationFrame === 'function') {
        cancelAnimationFrame(queued);
        queued = null;
      }
      if (input) input.clear();
    });
    api.onShow(() => { hidden = false; resume(); });
    if (api.onWindowResize) api.onWindowResize(resume);
    phase = 'wasm';
    game = await loadEngine(api, wasm);
    const fs = api.getFileSystemManager();
    game.FS.mkdir('/saves');
    for (const [path, src] of [['/game.phos', 'game.bin'], ['/font.ttf', 'font.ttf'], ['/font-cn.otf', 'cjk.bin']]) {
      phase = src;
      game.FS.writeFile(path, new Uint8Array(fs.readFileSync('assets/' + src)), {canOwn: true});
    }
    phase = 'load';
    if (!game.ccall('phos_load', 'number', ['string', 'number'], [options.lang, 0]))
      throw Error(game.UTF8ToString(game._phos_error()));
    input = controls(api, view, game);
    phase = 'frame';
    resume();
    console.info('[PHOSPHOR]', options.platform, options.id, 'ready');
  } catch (err) { fail(err); }
};
