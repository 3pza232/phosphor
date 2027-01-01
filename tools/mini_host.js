// 共用的单卡宿主。第一个 Canvas 属于屏幕，后续画布只用于上传游戏分辨率的 RGBA 图像。
const STEP = 1000 / 60;
const BG = '#09101e', INK = '#d9eaff', MINT = '#49efd3';

function display(api, W, H) {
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
function controls(api, view, game, sound) {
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
  api.onTouchStart(e => { if (sound) sound.unlock(); sample(e, false); });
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

// 平台按应用隔离，应用内按卡带和槽位隔离。原始字节按单字节字符保存，
// 不依赖小程序环境通常缺少的 TextDecoder、btoa 或浏览器存储。
function saves(api, fs, id) {
  const slots = new Map();
  let due = 0;
  function warn(slot, error) {
    if (!slot.warned) console.warn('[PHOSPHOR] save', slot.key, String(error));
    slot.warned = true;
  }
  for (let n = 0; n <= 9; n++) {
    const file = id + (n ? '.s' + n : '') + '.sav';
    const slot = {key:'phosphor:v1:' + file, path:'/saves/' + file, ino:0};
    try {
      const value = api.getStorageSync(slot.key);
      if (value != null && value !== '') {
        if (typeof value !== 'string' || !value.startsWith('v1:') || value.length > 6500000)
          throw Error('invalid save');
        const bytes = new Uint8Array(value.length - 3);
        for (let i = 0; i < bytes.length; i++) bytes[i] = value.charCodeAt(i + 3);
        fs.writeFile(slot.path, bytes, {canOwn:true});
        slot.ino = fs.stat(slot.path).ino;
      }
      slot.base = value ?? '';
      slots.set(file, slot);
    } catch (err) {
      // 读失败时禁止写回此槽，避免把未读出的原存档覆盖为空白进度。
      warn(slot, err);
    }
  }
  return function flush(now) {
    if (now !== undefined && now < due) return;
    if (now !== undefined) due = now + 2000;
    for (const file of fs.readdir('/saves')) {
      const slot = slots.get(file);
      if (!slot) continue;
      try {
        // SaveStore 每次成功写入都会用临时文件替换旧 inode。
        const ino = fs.stat(slot.path).ino;
        if (ino === slot.ino) continue;
        const bytes = fs.readFile(slot.path);
        let text = 'v1:';
        for (let i = 0; i < bytes.length; i += 4096)
          text += String.fromCharCode(...bytes.subarray(i, i + 4096));
        // 同步存储没有事务接口，检测到已完成的外部改写就不再覆盖此槽。
        if ((api.getStorageSync(slot.key) ?? '') !== slot.base) {
          slots.delete(file);
          warn(slot, 'save changed outside this session');
          continue;
        }
        api.setStorageSync(slot.key, text);
        slot.base = text;
        slot.ino = ino;
        slot.warned = false;
      } catch (err) { warn(slot, err); } // 未标记成功，下一轮重试
    }
  };
}

// 只用平台音频节点播放引擎混好的 PCM。按逻辑步消费队列，后台丢弃未播片段。
function audio(api, game) {
  let ctx, next = 0, failed = false;
  const active = new Set();
  function stop() {
    for (const src of active) {
      try { src.stop(0); } catch (_) {}
      src.disconnect && src.disconnect();
    }
    active.clear();
    next = 0;
  }
  function disable(err) {
    failed = true;
    stop();
    console.warn('[PHOSPHOR] audio', String(err));
  }
  try {
    ctx = api.createWebAudioContext ? api.createWebAudioContext() :
      api.getAudioContext && api.getAudioContext();
    if (!ctx || !ctx.createBuffer || !ctx.createBufferSource) return null;
  } catch (err) { disable(err); return null; }
  return {
    stop,
    unlock() {
      if (failed || !ctx.resume || ctx.state === 'running') return;
      try {
        const pending = ctx.resume();
        if (pending && pending.catch) pending.catch(e => console.warn('[PHOSPHOR] resume', String(e)));
      } catch (err) { console.warn('[PHOSPHOR] resume', String(err)); }
    },
    play(steps) {
      const ptr = game._phos_mix(steps);
      if (failed || !ptr || ctx.state === 'suspended') return;
      try {
        const time = ctx.currentTime || 0;
        if (next > time + .12 || active.size >= 12) return;
        const length = steps * 800;
        const data = new Float32Array(game.HEAPU8.buffer, ptr, length * 2);
        const buffer = ctx.createBuffer(2, length, 48000);
        for (let ch = 0; ch < 2; ch++) {
          const channel = buffer.getChannelData(ch);
          for (let i = 0; i < length; i++) channel[i] = data[i * 2 + ch];
        }
        const src = ctx.createBufferSource();
        src.buffer = buffer;
        src.connect(ctx.destination);
        src.onended = () => { active.delete(src); };
        active.add(src);
        if (next <= time) next = time + .025;
        src.start(next);
        next += length / 48000;
      } catch (err) { disable(err); }
    }
  };
}

module.exports = async function start(api, wasm, options) {
  const W = options.cell * 80, H = options.cell * 45;
  let sound, flush;
  let view, game, input, hidden = false, stopped = false, queued = null;
  let last, elapsed = 0, frame;
  let phase = 'canvas';
  function fail(error) {
    stopped = true;
    if (sound) sound.stop();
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
        if (sound) sound.play(steps);
        flush(now);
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
    view = display(api, W, H);
    view.message('PHOSPHOR', options.id);
    api.onHide(() => {
      hidden = true;
      if (queued !== null && typeof cancelAnimationFrame === 'function') {
        cancelAnimationFrame(queued);
        queued = null;
      }
      if (input) input.clear();
      if (sound) sound.stop();
      if (flush) flush();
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
    flush = saves(api, game.FS, options.id);
    sound = audio(api, game);
    if (!game.ccall('phos_load', 'number', ['string', 'number', 'number'], [options.lang, sound ? 1 : 0, options.cell]))
      throw Error(game.UTF8ToString(game._phos_error()));
    input = controls(api, view, game, sound);
    phase = 'frame';
    resume();
    console.info('[PHOSPHOR]', options.platform, options.id, 'ready');
  } catch (err) { fail(err); }
};
