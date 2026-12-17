"""Versioned additive layout policy for trusted source trees, not hostile image parsing."""
import hashlib,json,os,stat
from pathlib import Path
POLICY='additive-harness-v1'
def validate_inventory(kind,entries):
 paths={e['path']:e for e in entries}
 for e in entries:
  p=e['path'];parts=Path(p).parts
  if p.startswith('/') or '..' in parts or not parts:raise ValueError('noncanonical inventory path')
  if kind=='harness':
   if p in ('opt','opt/harness'):
    if e['type']!='directory' or e['mode']!=0o755 or e['uid']!=0 or e['gid']!=0:raise ValueError('harness ancestors must be real root-owned 0755 directories')
   elif not p.startswith('opt/harness/'):raise ValueError('harness may only add /opt/harness content: '+p)
   if e['type']=='symlink':raise ValueError('harness symlinks are not supported by additive-harness-v1')
   if e['mode']&0o7000:raise ValueError('harness special mode forbidden')
  elif kind=='task':
   if p=='opt/harness' or p.startswith('opt/harness/'):raise ValueError('task must reserve /opt/harness for additive harness')
   if p=='opt' and e['type']!='directory':raise ValueError('task /opt must be a real directory')
  for n in range(1,len(parts)):
   parent=paths.get('/'.join(parts[:n]))
   if not parent or parent['type']!='directory':raise ValueError('missing or symlink inventory ancestor: '+p)
 return entries

def inventory(root,kind):
 root=Path(root);entries=[]
 if kind=='harness':
  r=root.lstat()
  if hasattr(os,'listxattr') and os.listxattr(root,follow_symlinks=False):raise ValueError('harness root extended attributes unsupported')
  if not stat.S_ISDIR(r.st_mode) or stat.S_IMODE(r.st_mode)!=0o755 or r.st_uid!=0 or r.st_gid!=0:raise ValueError('harness root must be root-owned 0755 directory')
 for p in sorted(root.rglob('*')):
  relative=p.relative_to(root).as_posix()
  if relative=='.composer-artifact.json':continue
  s=p.lstat();mode=s.st_mode
  if kind=='harness' and hasattr(os,'listxattr') and os.listxattr(p,follow_symlinks=False):raise ValueError('harness extended attributes unsupported')
  e={'path':relative,'mode':stat.S_IMODE(mode),'uid':s.st_uid,'gid':s.st_gid}
  if stat.S_ISDIR(mode):e['type']='directory'
  elif stat.S_ISREG(mode):
   e['type']='file';h=hashlib.sha256()
   with p.open('rb') as f:
    for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
   e['sha256']=h.hexdigest()
  elif stat.S_ISLNK(mode):e.update(type='symlink',target=os.readlink(p))
  else:raise ValueError('unsupported inventory file: '+relative)
  entries.append(e)
 return validate_inventory(kind,entries)

def digest(entries):return hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def metadata_policy(m):
 if m.get('inventory_policy')!=POLICY or not isinstance(m.get('inventory'),list):raise ValueError('artifact needs rebuild with current inventory policy')
 validate_inventory(m['kind'],m['inventory'])
 if digest(m['inventory'])!=m.get('inventory_sha256'):raise ValueError('inventory digest mismatch')
