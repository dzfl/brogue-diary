import subprocess,sys,time
from collections import deque
def cap():
 return subprocess.check_output(['tmux','capture-pane','-t','brogue-diary-run9','-p'],text=True).splitlines()
def find(s):
 for y,l in enumerate(s):
  for i,c in enumerate(l):
   if c=='@' and i>20: return i,y
def nav(tx,ty):
 s=cap(); start=find(s); print('start',start,'target',tx,ty)
 walk=set('."+<>;!?:/()[]=&*')
 # BFS with water cost via 0-? simple deque layers, allow ~ last: two-phase
 for allow_water in (False,True):
  q=deque([start]); prev={start:None}
  while q:
   x,y=q.popleft()
   if (x,y)==(tx,ty): break
   for dx,dy,k in [(1,0,'l'),(-1,0,'h'),(0,1,'j'),(0,-1,'k')]:
    nx,ny=x+dx,y+dy
    if (nx,ny) in prev or ny<0 or ny>=len(s) or nx>=len(s[ny]): continue
    c=s[ny][nx]
    if c=='@': c='.'
    if c in walk or (allow_water and c=='~'):
     # diagonal corner cutting check
     if dx and dy and (s[y][nx]=='#' and s[ny][x]=='#'): continue
     prev[(nx,ny)]=((x,y),k); q.append((nx,ny))
  if (tx,ty) in prev: break
 else:
  print('no path'); return
 path=[]; cur=(tx,ty)
 while prev[cur]: p,k=prev[cur]; path.append(k); cur=p
 path.reverse(); print('keys',''.join(path))
 for k in path:
  subprocess.run(['tmux','send-keys','-t','brogue-diary-run9',k]); time.sleep(.35)
 time.sleep(.8); print('now',find(cap()))
if __name__=='__main__': nav(int(sys.argv[1]),int(sys.argv[2]))
