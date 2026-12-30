import sys, secrets, time, json, threading, re, html
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlparse
ROOT=Path(__file__).parent; sys.path.insert(0,str(ROOT/'deps'));import segno
HOST='192.168.1.16';PORT=8765;TOKEN='9hhwdwjDR1kT_rRUs1nZEg';URL=f'http://{HOST}:{PORT}/{TOKEN}';UPLOAD=ROOT/('session-'+TOKEN);UPLOAD.mkdir(exist_ok=True); lock=threading.Lock(); expiry=time.time()+1800
segno.make(URL,error='m').save(str(ROOT/'QR-photos.png'),scale=12,border=4)
(ROOT/'session.json').write_text(json.dumps({'url':URL,'folder':str(UPLOAD),'expires':expiry}),encoding='utf-8')
page='''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Photos Curio 2</title><style>body{font:20px system-ui;background:#f4f6f7;color:#17283a;margin:0;padding:24px}main{max-width:480px;margin:auto;background:white;border-radius:20px;padding:24px;box-shadow:0 6px 25px #0001}h1{font-size:30px}button,label{display:block;width:100%;box-sizing:border-box;padding:20px;margin-top:16px;border:0;border-radius:12px;background:#1a635b;color:white;text-align:center;font-weight:650;font-size:21px}input{width:100%;margin:12px 0;font-size:18px}button:disabled{opacity:.5}#status{line-height:1.6;white-space:pre-line}</style><main><h1>Envoyer les deux photos</h1><p>Choisissez les deux photos du porte-stylo, prises de chaque côté.</p><input id="pics" type="file" accept="image/*" multiple><button id="send">Envoyer les photos</button><p id="status" role="status">Aucune photo envoyée.</p></main><script>const s=document.querySelector('#status'),p=document.querySelector('#pics'),b=document.querySelector('#send');b.onclick=async()=>{if(!p.files.length){s.textContent='Choisissez d’abord une ou deux photos.';return;}b.disabled=true;try{for(const f of Array.from(p.files).slice(0,2)){s.textContent='Envoi en cours…';const r=await fetch(location.pathname+'/upload',{method:'POST',headers:{'Content-Type':f.type||'application/octet-stream'},body:f});if(!r.ok)throw Error(await r.text());const j=await r.json();s.textContent='Photo envoyée. '+j.count+' / 2 reçue(s).';if(j.count>=2){s.textContent='✓ Deux photos reçues. Merci !';break;}}}catch(e){s.textContent='Envoi impossible : '+e.message;}finally{b.disabled=false;p.value='';}};</script></html>'''
class H(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def reply(self,status,body,ct='text/plain; charset=utf-8'):
  if isinstance(body,str):body=body.encode('utf-8')
  self.send_response(status);self.send_header('Content-Type',ct);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
 def do_GET(self):
  if time.time()>expiry:return self.reply(410,'Lien expiré')
  if urlparse(self.path).path=='/'+TOKEN:return self.reply(200,page,'text/html; charset=utf-8')
  self.reply(404,'Page introuvable')
 def do_POST(self):
  if urlparse(self.path).path!='/'+TOKEN+'/upload' or time.time()>expiry:return self.reply(404,'Lien invalide')
  try:n=int(self.headers.get('Content-Length','0'))
  except ValueError:return self.reply(400,'Longueur invalide')
  if not 0<n<=25*1024*1024:return self.reply(413,'Photo trop volumineuse (25 Mo maximum)')
  raw=self.rfile.read(n)
  if len(raw)!=n:return self.reply(400,'Envoi incomplet')
  typ=self.headers.get('Content-Type','').split(';')[0]; ext={'image/jpeg':'.jpg','image/png':'.png','image/webp':'.webp','image/heic':'.heic','image/heif':'.heif','image/gif':'.gif'}.get(typ)
  if not ext:
   if raw[:3]==b'\xff\xd8\xff':ext='.jpg'
   elif raw[:8]==b'\x89PNG\r\n\x1a\n':ext='.png'
   elif raw[4:8]==b'ftyp':ext='.heic'
   else:return self.reply(415,'Sélectionnez une image')
  with lock:
   count=len(list(UPLOAD.glob('photo-*')))
   if count>=2:return self.reply(409,'Deux photos ont déjà été reçues')
   dest=UPLOAD/f'photo-{count+1}{ext}';dest.write_bytes(raw);count+=1
  self.reply(200,json.dumps({'count':count}),'application/json')
  if count>=2:threading.Timer(3,self.server.shutdown).start()
server=ThreadingHTTPServer((HOST,PORT),H);threading.Timer(1800,server.shutdown).start();print(URL,flush=True);server.serve_forever();server.server_close()

