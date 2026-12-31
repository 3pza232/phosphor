package org.phosphor.player;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.graphics.*;
import android.os.Bundle;
import android.util.SparseArray;
import android.view.*;
import java.io.*;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

// JNI state and the reusable bitmap are owned by one Activity on the UI thread.
public final class GameActivity extends Activity {
    static { System.loadLibrary("phosphor-android"); }
    private static native long create(String path, boolean english, int cell);
    private static native void destroy(long session);
    private static native void suspend(long session, boolean paused, boolean mute);
    private static native void key(long session, String name, boolean down);
    private static native void pointer(long session, float x, float y, float wheel);
    private static native void tick(long session, int steps, Bitmap bitmap);

    private int cell;
    private long session;
    private GameView game;
    private boolean resumed, focused, failed, english;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(0xff0a101a);
        getWindow().setNavigationBarColor(0xff0a101a);
        try {
            File root = getFilesDir();
            prepareAssets(root);
            try (InputStream input = getAssets().open("language")) {
                english = input.read() == 'e';
            }
            try (InputStream input = getAssets().open("cell")) {
                cell = input.read();
            }
            session = create(root.getAbsolutePath(), english, cell);
            game = new GameView(this);
            setContentView(game);
        } catch (Exception error) {
            fail(error);
        }
    }

    // APK 内部资源按大小和 CRC 判断是否变化。只替换完整文件，存档在独立目录。
    private void prepareAssets(File root) throws IOException {
        byte[] buffer = new byte[65536];
        try (ZipFile apk = new ZipFile(getApplicationInfo().sourceDir)) {
            for (String name : new String[]{"game.phos", "font.ttf", "font-cn.otf"}) {
                ZipEntry entry = apk.getEntry("assets/" + name);
                if (entry == null) throw new IOException("Missing " + name);
                File target = new File(root, name);
                File stamp = new File(root, name + ".stamp");
                if (target.isFile() && target.length() == entry.getSize() && stamp.length() == 8) {
                    try (DataInputStream in = new DataInputStream(new FileInputStream(stamp))) {
                        if (in.readLong() == entry.getCrc()) continue;
                    }
                }
                File tmp = new File(root, name + ".tmp");
                try (InputStream input = apk.getInputStream(entry);
                     OutputStream output = new FileOutputStream(tmp)) {
                    for (int n; (n = input.read(buffer)) != -1;) output.write(buffer, 0, n);
                }
                if (tmp.length() != entry.getSize()) throw new IOException("Incomplete " + name);
                Files.deleteIfExists(stamp.toPath());
                Files.move(tmp.toPath(), target.toPath(), StandardCopyOption.ATOMIC_MOVE,
                           StandardCopyOption.REPLACE_EXISTING);
                try (DataOutputStream out = new DataOutputStream(new FileOutputStream(stamp))) {
                    out.writeLong(entry.getCrc());
                }
            }
        }
    }

    private void fail(Exception error) {
        failed = true;
        sync();
        new AlertDialog.Builder(this).setTitle(getTitle()).setMessage(error.toString())
            .setPositiveButton(android.R.string.ok, (d, i) -> finish())
            .setOnCancelListener(d -> finish()).show();
    }

    private void sync() {
        if (game != null) game.run(resumed && focused && !failed && !game.paused);
    }

    @Override protected void onResume() { super.onResume(); resumed = true; sync(); }
    @Override protected void onPause() { resumed = false; sync(); super.onPause(); }
    @Override public void onWindowFocusChanged(boolean focus) {
        super.onWindowFocusChanged(focus);
        focused = focus;
        sync();
    }
    @Override protected void onDestroy() {
        resumed = false;
        sync();
        // 窗口失焦回调可能晚于 onDestroy。断开视图，防止再把空句柄交给 JNI。
        game = null;
        if (session != 0) destroy(session);
        session = 0;
        super.onDestroy();
    }

    private final class GameView extends View implements Choreographer.FrameCallback {
        private final Bitmap frame = Bitmap.createBitmap(80 * cell, 45 * cell, Bitmap.Config.ARGB_8888);
        private final RectF screen = new RectF();
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final String[] names = {"up","left","right","down","y","x","a","b","select","start","mute","pause"};
        private final String[] labels = {"↑","←","→","↓","Y","X","A","B","SELECT","START","",""};
        private final RectF[] buttons = new RectF[names.length];
        private final SparseArray<String> held = new SparseArray<>();
        private final Choreographer clock = Choreographer.getInstance();
        private float unit;
        private boolean running, paused, muted;
        private long last, fraction;
        private int screenFinger = -1;

        GameView(Context context) {
            super(context);
            setBackgroundColor(0xff0a101a);
            paint.setTypeface(Typeface.DEFAULT_BOLD);
            paint.setTextAlign(Paint.Align.CENTER);
            for (int i = 0; i < buttons.length; i++) buttons[i] = new RectF();
            setFocusableInTouchMode(true);
            requestFocus();
            setOnApplyWindowInsetsListener((v, insets) -> {
                setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                           insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
                return insets;
            });
        }

        void run(boolean active) {
            clock.removeFrameCallback(this);
            last = fraction = 0;
            running = active;
            if (!active) {
                held.clear();
                screenFinger = -1;
            }
            suspend(session, !active, muted);
            setKeepScreenOn(active);
            if (active) clock.postFrameCallback(this);
            invalidate();
        }

        @Override public void doFrame(long time) {
            if (!running) return;
            long delta = last == 0 ? 16666667L : Math.max(0, time - last);
            last = time;
            fraction = Math.min(4000000000L, fraction + delta * 60);
            int steps = (int)(fraction / 1000000000L);
            fraction %= 1000000000L;
            if (steps > 0) {
                try { tick(session, steps, frame); }
                catch (RuntimeException error) { fail(error); return; }
                invalidate();
            }
            clock.postFrameCallback(this);
        }

        private void button(int i, float x, float y, float w, float h) {
            buttons[i].set(x-w/2, y-h/2, x+w/2, y+h/2);
        }

        private void pad(int i, float x, float y) {
            float w = unit * .94f;
            button(i, x, y-unit, w, w);
            button(i+1, x-unit, y, w, w);
            button(i+2, x+unit, y, w, w);
            button(i+3, x, y+unit, w, w);
        }

        @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
            if (changed) releaseTouches();
            float w = getWidth()-getPaddingLeft()-getPaddingRight();
            float h = getHeight()-getPaddingTop()-getPaddingBottom();
            float cx = getPaddingLeft()+w/2, cy = getPaddingTop()+h/2;
            boolean wide = w > h;
            unit = Math.min(58 * getResources().getDisplayMetrics().density,
                            wide ? Math.min(w/16, h/5.6f) : Math.min(w/7.3f, h/10));
            float u = unit;
            float width = wide ? Math.min(w-6.4f*u, h*16/9) : Math.min(w-.3f*u, (h-5.8f*u)*16/9);
            float y = wide ? cy : cy-1.65f*u;
            screen.set(cx-width/2, y-width*9/32, cx+width/2, y+width*9/32);
            float controlY = wide ? cy : screen.bottom+1.75f*u;
            float left = getPaddingLeft()+1.58f*u, right = getPaddingLeft()+w-1.58f*u;
            pad(0, left, controlY);
            pad(4, right, controlY);
            float bottom = wide ? cy+2.12f*u : controlY+2.04f*u;
            button(8, left, bottom, 1.68f*u, .73f*u);
            button(9, right, bottom, 1.68f*u, .73f*u);
            float top = wide ? cy-2.12f*u : screen.top-.6f*u;
            button(10, left, top, 1.68f*u, .73f*u);
            button(11, right, top, 1.68f*u, .73f*u);
        }

        private void text(Canvas canvas, String label, float x, float y, float px, int color) {
            paint.setTextSize(px);
            paint.setColor(color);
            canvas.drawText(label, x, y-(paint.ascent()+paint.descent())/2, paint);
        }

        @Override protected void onDraw(Canvas canvas) {
            canvas.drawBitmap(frame, null, screen, null);
            if (paused) {
                paint.setColor(0xc00a101a);
                canvas.drawRect(screen, paint);
                text(canvas, english ? "Paused" : "已暂停", screen.centerX(), screen.centerY(), unit*.45f, 0xff70f4ca);
            }
            labels[10] = muted ? (english ? "Muted" : "静音") : (english ? "Sound" : "有声");
            labels[11] = paused ? (english ? "Resume" : "继续") : (english ? "Pause" : "暂停");
            for (int i = 0; i < buttons.length; ++i) {
                RectF box = buttons[i];
                boolean active = held.indexOfValue(names[i]) >= 0;
                paint.setColor(active ? 0xff6bf1bf : i == 6 ? 0xff194439 : 0xff222b3d);
                float radius = unit * (i >= 4 && i <= 7 ? .47f : .22f);
                canvas.drawRoundRect(box, radius, radius, paint);
                text(canvas, labels[i], box.centerX(), box.centerY(), (i < 8 ? .38f : .23f)*unit,
                     active ? 0xff081122 : i == 6 ? 0xff70f4ca : 0xffd1e3ff);
            }
        }

        private void press(int id, String name) {
            if (!running || held.get(id) != null) return;
            if (held.indexOfValue(name) < 0) key(session, name, true);
            held.put(id, name);
        }

        private void release(int id) {
            String name = held.get(id);
            held.remove(id);
            if (name != null && held.indexOfValue(name) < 0) key(session, name, false);
            if (screenFinger == id) screenFinger = -1;
        }

        private void point(float x, float y, float wheel) {
            pointer(session, (x-screen.left)*80/screen.width(), (y-screen.top)*45/screen.height(), wheel);
        }

        @Override public boolean onTouchEvent(MotionEvent e) {
            if (session == 0 || failed) return false;
            int index = e.getActionIndex(), id = e.getPointerId(index);
            float x = e.getX(index), y = e.getY(index);
            switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
            case MotionEvent.ACTION_POINTER_DOWN:
                for (int i = 0; i < buttons.length; i++) {
                    if (!buttons[i].contains(x,y)) continue;
                    if (i == 11) { paused = !paused; sync(); }
                    else if (i == 10) { muted = !muted; suspend(session,!running,muted); invalidate(); }
                    else press(id, names[i]);
                    return true;
                }
                if (running && screenFinger < 0 && screen.contains(x,y)) {
                    screenFinger = id;
                    point(x,y,0);
                    press(id,"mouse1");
                }
                break;
            case MotionEvent.ACTION_MOVE:
                int k = screenFinger < 0 ? -1 : e.findPointerIndex(screenFinger);
                if (k >= 0) point(e.getX(k), e.getY(k),0);
                break;
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_POINTER_UP:
                release(id);
                break;
            case MotionEvent.ACTION_CANCEL:
                releaseTouches();
                break;
            }
            return true;
        }

        private void releaseTouches() {
            for (int j = held.size()-1; j >= 0; j--)
                if (held.keyAt(j) >= 0) release(held.keyAt(j));
        }

        @Override public boolean onGenericMotionEvent(MotionEvent e) {
            if (running && e.getActionMasked() == MotionEvent.ACTION_SCROLL) {
                point(e.getX(), e.getY(), e.getAxisValue(MotionEvent.AXIS_VSCROLL));
                return true;
            }
            return super.onGenericMotionEvent(e);
        }

        private String physical(int code) {
            switch (code) {
            case KeyEvent.KEYCODE_DPAD_UP: return "up";
            case KeyEvent.KEYCODE_DPAD_LEFT: return "left";
            case KeyEvent.KEYCODE_DPAD_RIGHT: return "right";
            case KeyEvent.KEYCODE_DPAD_DOWN: return "down";
            case KeyEvent.KEYCODE_A: case KeyEvent.KEYCODE_BUTTON_A: return "a";
            case KeyEvent.KEYCODE_B: case KeyEvent.KEYCODE_BUTTON_B: return "b";
            case KeyEvent.KEYCODE_X: case KeyEvent.KEYCODE_BUTTON_X: return "x";
            case KeyEvent.KEYCODE_Y: case KeyEvent.KEYCODE_BUTTON_Y: return "y";
            case KeyEvent.KEYCODE_ENTER: case KeyEvent.KEYCODE_BUTTON_START: return "start";
            case KeyEvent.KEYCODE_SHIFT_LEFT: case KeyEvent.KEYCODE_BUTTON_SELECT: return "select";
            default: return null;
            }
        }

        @Override public boolean onKeyDown(int code, KeyEvent e) {
            String name = physical(code);
            if (name == null) return super.onKeyDown(code,e);
            if (e.getRepeatCount() == 0) press(-code,name);
            return true;
        }
        @Override public boolean onKeyUp(int code, KeyEvent e) {
            if (physical(code) == null) return super.onKeyUp(code,e);
            release(-code);
            return true;
        }
    }
}
