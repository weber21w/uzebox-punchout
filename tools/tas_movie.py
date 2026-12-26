"""Read NES FM2/BK2 input frames without changing their timing or commands."""
from pathlib import Path
import zipfile

def read_movie(path):
 path=Path(path)
 if path.suffix.lower()=='.bk2':
  with zipfile.ZipFile(path) as z:
   header=dict(line.split(' ',1) for line in z.read('Header.txt').decode('utf-8-sig').splitlines() if ' ' in line)
   lines=z.read('Input Log.txt').decode('utf-8-sig').splitlines()
  assert header.get('Platform')=='NES',header.get('Platform')
  key=next(x for x in lines if x.startswith('LogKey:'))
  assert key=='LogKey:#Power|Reset|#P1 Up|P1 Down|P1 Left|P1 Right|P1 Start|P1 Select|P1 B|P1 A|',key
  result=[]
  for line in lines:
   if not line.startswith('|'):continue
   _,commands,pad,_=line.split('|');assert len(commands)==2 and len(pad)==8
   command=(2 if commands[0]!='.' else 0)|(1 if commands[1]!='.' else 0)
   result.append((command,sum(mask for char,mask in zip(pad,(8,4,2,1,16,32,64,128)) if char!='.')))
  return header,result
 header={};result=[]
 for line in path.read_text().splitlines():
  if line.startswith('|'):
   p=line.split('|');assert len(p[2])==8
   result.append((int(p[1]),sum((c!='.')<<i for i,c in enumerate(p[2]))))
  elif ' ' in line:k,v=line.split(' ',1);header[k]=v
 return header,result
