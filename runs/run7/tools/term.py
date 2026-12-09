#!/usr/bin/env python3
"""Diary-local Brogue terminal driver via tmux + ANSI screenshot renderer."""
import subprocess, sys, time, re, pathlib
SESSION="brogue-diary-run7"
RUN=pathlib.Path.home()/"workspace/brogue-diary/runs/run7"
def run(*args, **kw): return subprocess.run(args, text=True, capture_output=True, **kw)
def capture(ansi=False):
    args=["tmux","capture-pane","-t",SESSION,"-p"]
    if ansi: args.append("-e")
    r=run(*args); return r.stdout
def start(seed):
    run("tmux","kill-session","-t",SESSION)
    (RUN/"home").mkdir(parents=True, exist_ok=True)
    cmd=(f"cd {RUN} && HOME={RUN}/home TERM=xterm-256color "
         f"{pathlib.Path.home()}/workspace/games/brogue-ce/bin/brogue --term -n -s {seed} "
         f"--data-dir {pathlib.Path.home()}/workspace/games/brogue-ce/bin")
    r=run("tmux","new-session","-d","-s",SESSION,"-x","100","-y","34",cmd)
    print(r.stdout, r.stderr)
    time.sleep(1.5); print(capture())
def send(keys):
    # keys: literal string; special tokens <Enter> <Esc> <Space>
    parts=re.split(r'(<Enter>|<Esc>|<Space>)', keys)
    for p in parts:
        if not p: continue
        if p=="<Enter>": run("tmux","send-keys","-t",SESSION,"Enter")
        elif p=="<Esc>": run("tmux","send-keys","-t",SESSION,"Escape")
        elif p=="<Space>": run("tmux","send-keys","-t",SESSION,"Space")
        else: run("tmux","send-keys","-t",SESSION,"-l",p)
        time.sleep(0.15)
    time.sleep(0.6); print(capture())
# ANSI SGR rendering
COLORS={30:(0,0,0),31:(205,0,0),32:(0,205,0),33:(205,205,0),34:(0,0,238),35:(205,0,205),36:(0,205,205),37:(229,229,229),
90:(127,127,127),91:(255,0,0),92:(0,255,0),93:(255,255,0),94:(92,92,255),95:(255,0,255),96:(0,255,255),97:(255,255,255)}
def xterm256(n):
    if n<16:
        base=[(0,0,0),(205,0,0),(0,205,0),(205,205,0),(0,0,238),(205,0,205),(0,205,205),(229,229,229),
              (127,127,127),(255,0,0),(0,255,0),(255,255,0),(92,92,255),(255,0,255),(0,255,255),(255,255,255)]
        return base[n]
    if n>=232:
        v=8+(n-232)*10; return (v,v,v)
    n-=16; r,g,b=n//36,(n%36)//6,n%6
    f=lambda v: 0 if v==0 else 55+v*40
    return (f(r),f(g),f(b))
def render(out):
    from PIL import Image, ImageDraw, ImageFont
    text=capture(ansi=True)
    (RUN/"screens"/(pathlib.Path(out).stem+".ansi.txt")).write_text(text)
    lines=text.split("\n")
    while lines and lines[-1]=="": lines.pop()
    font_path="/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
    font=ImageFont.truetype(font_path,16)
    cw,ch=10,21
    img=Image.new("RGB",(100*cw,34*ch),(0,0,0)); d=ImageDraw.Draw(img)
    ansi=re.compile(r'\x1b\[([0-9;]*)m')
    for y,line in enumerate(lines[:34]):
        fg=(229,229,229); bg=(0,0,0); x=0; pos=0
        tokens=ansi.split(line)
        # split returns text, codes, text, codes...
        for i,tok in enumerate(tokens):
            if i%2==1:
                codes=[int(c) if c else 0 for c in tok.split(";")] if tok else [0]
                j=0
                while j<len(codes):
                    c=codes[j]
                    if c==0: fg=(229,229,229); bg=(0,0,0)
                    elif c in COLORS: fg=COLORS[c]
                    elif 40<=c<=47: bg=COLORS[c-10]
                    elif 100<=c<=107: bg=COLORS[c-10]
                    elif c==39: fg=(229,229,229)
                    elif c==49: bg=(0,0,0)
                    elif c==38 and j+2<len(codes) and codes[j+1]==5: fg=xterm256(codes[j+2]); j+=2
                    elif c==48 and j+2<len(codes) and codes[j+1]==5: bg=xterm256(codes[j+2]); j+=2
                    elif c==38 and j+4<len(codes) and codes[j+1]==2: fg=tuple(codes[j+2:j+5]); j+=4
                    elif c==48 and j+4<len(codes) and codes[j+1]==2: bg=tuple(codes[j+2:j+5]); j+=4
                    j+=1
            else:
                for ch_ in tok:
                    if x>=100: break
                    if bg!=(0,0,0): d.rectangle([x*cw,y*ch,(x+1)*cw-1,(y+1)*ch-1],fill=bg)
                    if ch_!=" ": d.text((x*cw+1,y*ch+1),ch_,font=font,fill=fg)
                    x+=1
    img=img.resize((948,722),Image.NEAREST)
    img.save(out); print("saved",out)
if __name__=="__main__":
    cmd=sys.argv[1]
    if cmd=="start": start(sys.argv[2])
    elif cmd=="send": send(sys.argv[2])
    elif cmd=="cap": print(capture())
    elif cmd=="render": render(sys.argv[2])
    elif cmd=="kill": run("tmux","kill-session","-t",SESSION)
