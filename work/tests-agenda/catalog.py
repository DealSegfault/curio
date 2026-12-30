"""Local index of source files. Imports are references, never copy or delete originals."""
from pathlib import Path
import json, os, time, unicodedata

SUFFIXES={'.png','.jpg','.jpeg','.webp','.bmp','.tif','.tiff','.svg','.json'}
EXCLUDED={'catalogue.json','benchmark-ermite.json'}

class Catalogue:
    def __init__(self, path):
        self.path=Path(path);self.items={}
        if self.path.is_file():
            try:
                rows=json.loads(self.path.read_text(encoding='utf-8'))
                self.items={str(Path(r['path']).resolve()).casefold():r for r in rows if isinstance(r,dict) and 'path' in r}
            except (OSError,ValueError,TypeError):
                raise ValueError('Le catalogue est illisible. Conserver le fichier avant de le réparer.')
    def save(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        tmp=self.path.with_suffix('.tmp');tmp.write_text(json.dumps(list(self.items.values()),ensure_ascii=False,indent=2),encoding='utf-8');os.replace(tmp,self.path)
    def add(self,path,save=True):
        p=Path(path).resolve(); key=str(p).casefold()
        if p.suffix.lower() not in SUFFIXES or not p.is_file() or p.name.casefold() in EXCLUDED:return False
        if key in self.items:return False
        self.items[key]={'path':str(p),'favorite':False,'added':time.time(),'used':0}
        if save:self.save()
        return True
    def add_folder(self,folder,recursive=True):
        root=Path(folder).resolve()
        if not root.is_dir():raise ValueError('Dossier introuvable.')
        n=0
        for dirpath,dirs,files in os.walk(root,followlinks=False):
            if not recursive:dirs[:]=[]
            else:dirs[:]=[d for d in dirs if not Path(dirpath,d).is_symlink() and not getattr(Path(dirpath,d),'is_junction',lambda:False)()]
            for name in files:
                p=Path(dirpath,name)
                if p.is_symlink():continue
                if p.suffix.lower() in SUFFIXES and name.casefold() not in EXCLUDED:
                    try:n+=self.add(p,save=False)
                    except OSError:pass
        self.save();return n
    def touch(self,path):
        self.add(path,save=False);key=str(Path(path).resolve()).casefold()
        if key in self.items:self.items[key]['used']=time.time();self.save()
    def favorite(self,key):
        self.items[key]['favorite']=not self.items[key].get('favorite',False);self.save()
    def remove(self,key):
        self.remove_many([key])
    def remove_many(self,keys):
        selected=set(keys) & self.items.keys()
        if not selected:return 0
        before=self.items.copy()
        for key in selected:self.items.pop(key)
        try:self.save()
        except Exception:self.items=before;raise
        return len(selected)
    def annotate(self,key,notes,tags):
        item=self.items[key];item['notes']=str(notes);item['tags']=str(tags);self.save()
    def settings(self,path,values):
        k=str(Path(path).resolve()).casefold()
        if k in self.items:self.items[k]['settings']=dict(values);self.save()
    def record_export(self,path,destination):
        k=str(Path(path).resolve()).casefold()
        if k not in self.items:return
        row=self.items[k];history=row.setdefault('exports',[]);dst=str(Path(destination).resolve());history[:]=[e for e in history if e.get('path')!=dst];history.insert(0,{'path':dst,'date':time.time()});del history[20:];self.save()
    def relink(self,key,path):
        p=Path(path).resolve();new=str(p).casefold()
        if not p.is_file() or p.suffix.lower() not in SUFFIXES:raise ValueError('Fichier non pris en charge.')
        if new!=key and new in self.items:raise ValueError('Ce fichier existe déjà dans le catalogue.')
        row=self.items.pop(key);row['path']=str(p);row.pop('evaluation',None);self.items[new]=row;self.save();return new
    def search(self,query='',favorites=False,order='Nom',recent=False):
        def norm(v):return ''.join(c for c in unicodedata.normalize('NFKD',str(v).casefold()) if not unicodedata.combining(c))
        q=norm(query).split();r=[]
        for k,item in self.items.items():
            if favorites and not item.get('favorite'):continue
            if recent and not item.get('used'):continue
            p=Path(item['path'])
            if not all(token in norm(str(p)+' '+item.get('notes','')+' '+item.get('tags','')) for token in q):continue
            r.append((k,item))
        if recent or order=='Récemment utilisés':r.sort(key=lambda i:(-i[1].get('used',0),Path(i[1]['path']).name.casefold()))
        elif order in ('Derniers imports','Importés récemment'):
            def added(value):
                try:return max(0,float(value))
                except (TypeError,ValueError):return 0
            r.sort(key=lambda i:(-added(i[1].get('added')),Path(i[1]['path']).name.casefold()))
        elif order=='Densité (faible → forte)':r.sort(key=lambda i:(i[1].get('evaluation',{}).get('risk_dense_pct',101),Path(i[1]['path']).name.casefold()))
        else:r.sort(key=lambda i:Path(i[1]['path']).name.casefold())
        return r
