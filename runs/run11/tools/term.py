#!/usr/bin/env python3
"""Minimal PTY driver + ANSI screen emulator for Brogue terminal mode.
Commands on stdin (one per line):
  send <base64>   send raw bytes to the game
  screen          print current screen text
  shot <path>     render current screen to PNG
  alive           print whether game process is running
  quit            terminate
"""
import base64, codecs, fcntl, os, pty, struct, subprocess, sys, termios, threading, time

ROWS, COLS = 34, 100
BIN = os.path.expanduser("~/workspace/games/brogue-ce/bin/brogue")
CWD = os.path.expanduser("~/workspace/brogue-diary/runs/run11")
SEED = "20261211"

grid = [[[" ", None, None] for _ in range(COLS)] for _ in range(ROWS)]
cx = cy = 0
fg = bg = None
lock = threading.Lock()

def put_char(ch):
    global cx, cy
    if ch == "\n":
        cy = min(ROWS - 1, cy + 1); cx = 0; return
    if ch == "\r":
        cx = 0; return
    if ch == "\x08":
        cx = max(0, cx - 1); return
    if ord(ch) < 32:
        return
    if 0 <= cy < ROWS and 0 <= cx < COLS:
        grid[cy][cx] = [ch, fg, bg]
    cx += 1
    if cx >= COLS:
        cx = COLS - 1

def sgr(params):
    global fg, bg
    if not params:
        params = [0]
    i = 0
    while i < len(params):
        p = params[i]
        if p == 0:
            fg = bg = None
        elif p == 39:
            fg = None
        elif p == 49:
            bg = None
        elif 30 <= p <= 37:
            fg = p - 30
        elif 40 <= p <= 47:
            bg = p - 40
        elif 90 <= p <= 97:
            fg = p - 90 + 8
        elif 100 <= p <= 107:
            bg = p - 100 + 8
        elif p in (38, 48):
            if i + 2 < len(params) and params[i + 1] == 5:
                if p == 38: fg = params[i + 2]
                else: bg = params[i + 2]
                i += 2
            elif i + 4 < len(params) and params[i + 1] == 2:
                rgb = tuple(params[i + 2:i + 5])
                if p == 38: fg = rgb
                else: bg = rgb
                i += 4
        i += 1

def csi(params_str, final):
    global cx, cy
    private = params_str.startswith("?")
    nums = []
    for part in params_str.lstrip("?").split(";"):
        nums.append(int(part) if part.isdigit() else 0)
    if private:
        return
    n = nums[0] if nums and nums[0] else 1
    if final in "Hf":
        cy = max(0, (nums[0] - 1) if nums and nums[0] else 0)
        cx = max(0, (nums[1] - 1) if len(nums) > 1 and nums[1] else 0)
    elif final == "A": cy = max(0, cy - n)
    elif final == "B": cy = min(ROWS - 1, cy + n)
    elif final == "C": cx = min(COLS - 1, cx + n)
    elif final == "D": cx = max(0, cx - n)
    elif final == "G": cx = max(0, n - 1)
    elif final == "d": cy = max(0, n - 1)
    elif final == "J":
        mode = nums[0] if nums else 0
        if mode == 2:
            for y in range(ROWS):
                for x in range(COLS):
                    grid[y][x] = [" ", None, None]
    elif final == "K":
        mode = nums[0] if nums else 0
        rng = range(cx, COLS) if mode == 0 else range(0, cx + 1) if mode == 1 else range(COLS)
        for x in rng:
            grid[cy][x] = [" ", None, None]
    elif final == "X":
        for x in range(cx, min(COLS, cx + n)):
            grid[cy][x] = [" ", None, None]
    elif final == "P":
        row = grid[cy]
        del row[cx:cx + n]
        row.extend([[" ", None, None] for _ in range(n)])
    elif final == "@":
        row = grid[cy]
        for _ in range(n):
            row.insert(cx, [" ", None, None])
        del row[COLS:]
    elif final == "L":
        for _ in range(n):
            grid.insert(cy, [[" ", None, None] for _ in range(COLS)])
        del grid[ROWS:]
    elif final == "M":
        for _ in range(n):
            del grid[cy]
            grid.append([[" ", None, None] for _ in range(COLS)])
    elif final == "S":
        for _ in range(n):
            del grid[0]
            grid.append([[" ", None, None] for _ in range(COLS)])
    elif final == "T":
        for _ in range(n):
            grid.insert(0, [[" ", None, None] for _ in range(COLS)])
        del grid[ROWS:]
    elif final == "m":
        sgr(nums if params_str else [0])

def feed(text):
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\x1b" and i + 1 < len(text):
            nxt = text[i + 1]
            if nxt == "[":
                j = i + 2
                while j < len(text) and not ("@" <= text[j] <= "~"):
                    j += 1
                if j >= len(text):
                    return text[i:]
                csi(text[i + 2:j], text[j])
                i = j + 1
                continue
            elif nxt == "]":
                j = text.find("\x07", i)
                if j == -1:
                    return text[i:]
                i = j + 1
                continue
            elif nxt in "()#%":
                i += 3
                continue
            else:
                i += 2
                continue
        put_char(ch)
        i += 1
    return ""

master, slave = pty.openpty()
fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLS, 0, 0))
env = dict(os.environ, TERM="xterm-256color")
proc = subprocess.Popen([BIN, "-t", "-o", "LastGame"], cwd=CWD,
                        stdin=slave, stdout=slave, stderr=slave, env=env, close_fds=True)
os.close(slave)

def reader():
    dec = codecs.getincrementaldecoder("utf-8")("replace")
    buf = ""
    while True:
        try:
            data = os.read(master, 65536)
        except OSError:
            return
        if not data:
            return
        with lock:
            buf = feed(buf + dec.decode(data))

threading.Thread(target=reader, daemon=True).start()
time.sleep(1.0)
print("READY", flush=True)

PALETTE = [(0,0,0),(205,0,0),(0,205,0),(205,205,0),(0,0,238),(205,0,205),(0,205,205),(229,229,229),
           (127,127,127),(255,0,0),(0,255,0),(255,255,0),(92,92,255),(255,0,255),(0,255,255),(255,255,255)]
def color(c, default):
    if c is None: return default
    if isinstance(c, tuple): return c
    if c < 16: return PALETTE[c]
    if c < 232:
        c -= 16
        vals = [0, 95, 135, 175, 215, 255]
        return (vals[c // 36], vals[(c // 6) % 6], vals[c % 6])
    v = 8 + (c - 232) * 10
    return (v, v, v)

def shot(path):
    from PIL import Image, ImageDraw, ImageFont
    cw, chh = 10, 18
    img = Image.new("RGB", (COLS * cw, ROWS * chh), (0, 0, 0))
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 15)
    with lock:
        snap = [[tuple(cell) for cell in row] for row in grid]
    for y, row in enumerate(snap):
        for x, (ch, f, b) in enumerate(row):
            bgc = color(b, (0, 0, 0))
            if bgc != (0, 0, 0):
                d.rectangle([x * cw, y * chh, x * cw + cw - 1, y * chh + chh - 1], fill=bgc)
            if ch != " ":
                d.text((x * cw, y * chh + 1), ch, font=font, fill=color(f, (220, 220, 220)))
    img.save(path)

for line in sys.stdin:
    line = line.rstrip("\n")
    if not line:
        continue
    cmd, _, arg = line.partition(" ")
    if cmd == "send":
        os.write(master, base64.b64decode(arg))
        time.sleep(0.35)
        print("SENT", flush=True)
    elif cmd == "keys":
        data = arg.encode("utf-8").decode("unicode_escape").encode("latin-1")
        os.write(master, data)
        time.sleep(0.35)
        print("SENT", flush=True)
    elif cmd == "screen":
        time.sleep(0.15)
        with lock:
            rows = ["".join(cell[0] for cell in row).rstrip() for row in grid]
        print("\n".join(rows))
        print("---END SCREEN---", flush=True)
    elif cmd == "shot":
        shot(arg)
        print("SHOT " + arg, flush=True)
    elif cmd == "alive":
        print("ALIVE" if proc.poll() is None else f"EXITED {proc.returncode}", flush=True)
    elif cmd == "quit":
        proc.terminate()
        break
