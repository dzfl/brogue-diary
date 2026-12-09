import subprocess,sys
s=subprocess.check_output(['tmux','capture-pane','-t','brogue-diary-run9','-p'],text=True).splitlines()
for l in s[:3]: print(l[21:].rstrip())
for y,l in enumerate(s):
 if y>=3 and y<=31: print(f"{y:2} {l[38:100]}")
