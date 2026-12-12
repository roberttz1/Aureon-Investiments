import os, json, secrets, base64, pathlib, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from market import Market, alerts, thresholds
ROOT=pathlib.Path(__file__).parent
DATA=pathlib.Path(os.getenv('DATA_FILE',str(ROOT/'data'/'state.json')))
USER=os.getenv('APP_USER','investidor'); PASSWORD=os.environ['APP_PASSWORD']
if len(PASSWORD)<16: raise SystemExit('APP_PASSWORD deve ter pelo menos 16 caracteres')
TOKEN='Basic '+base64.b64encode(f'{USER}:{PASSWORD}'.encode()).decode(); LOCK=threading.Lock()
MARKET=Market(DATA.parent / "market.json")
API_KEY=os.getenv("READ_API_KEY", "")
import hashlib, uuid, datetime as dt, math
WRITE_KEY=os.getenv('LOT_API_KEY','')
def current():
 return DATA.read_bytes() if DATA.exists() else b'{"lots":[],"history":[]}'
def tag(raw): return '"'+hashlib.sha256(raw).hexdigest()+'"'
def catalog():
 m=MARKET.get()
 today=dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).date().isoformat()
 rows=[]
 for q in m['quotes']:
  name=q['name'].lower()
  idx=next((v for k,v in [('selic','selic'),('prefixado','fixed'),('ipca','ipca'),('igpm','igpm')] if k in name),None)
  if not idx or 'educa' in name or 'renda' in name or q['end']<today: continue
  rows.append(dict(q,basis=idx,coupon='semestra' in name,quote_id=hashlib.sha256((name+q['end']).encode()).hexdigest()[:20]))
 return dict(m,quotes=sorted(rows,key=lambda q:(q['name'],q['end'])))
def validated(x):
 if not isinstance(x,dict): raise ValueError()
 allowed='request_id asset basis name code amount buy end rate eval quote acc market infl target radar pre_meta agent cost quantity purchasePU quote_id tax'.split()
 if set(x)-set(allowed): raise ValueError('Campos desconhecidos')
 def number(k,default=None,minimum=-99.999,maximum=10000):
  n=x.get(k,default)
  if type(n) not in (int,float) or not minimum<=n<=maximum: raise ValueError(k)
  return n
 def text(k,default=None):
  v=x.get(k,default)
  if not isinstance(v,str) or len(v)>120 or not v.strip() or '<' in v or '>' in v: raise ValueError(k)
  return v.strip()
 asset=text('asset')
 if asset not in ['TD','LCI','LCA','CDB','CRI','CRA']: raise ValueError('asset')
 q=None
 if 'quote_id' in x:
  q=next((q for q in catalog()['quotes'] if q['quote_id']==x['quote_id']),None)
  if not q or asset!='TD' or any(k in x and x[k]!=q[k] for k in ('end','basis')): raise ValueError('quote_id')
 idx=q['basis'] if q else text('basis')
 if idx not in (['ipca','selic','fixed','igpm'] if asset=='TD' else ['ipca','selic','fixed','cdi','plus','igpm']): raise ValueError('basis')
 tax=text('tax','standard' if asset=='TD' else None)
 if tax not in ['standard','exempt'] or asset=='TD' and tax!='standard': raise ValueError('tax')
 end=q['end'] if q else text('end')
 buy=text('buy');day=text('eval')
 for d in [buy,end,day]:
  if dt.date.fromisoformat(d).isoformat()!=d: raise ValueError('data')
 today=dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).date().isoformat()
 if not buy<=day<=end or end<=buy or day>today: raise ValueError('datas')
 amount=number('amount',None,.01,1e12)
 qty=number('quantity',None,1e-10,1e12) if q or 'quantity' in x else ''
 rate=number('rate',None,0 if idx=='cdi' else -99.999,1000)
 t=dict(id=str(uuid.uuid4()),request_id=text('request_id'),asset=asset,basis=idx,tax=tax,
  name=text('name',q['name']+' '+end[:4] if q else None),code=text('code') if 'code' in x else '',
  marketName=q['name'] if q else '',amount=amount,buy=buy,end=end,eval=day,quantity=qty,
  purchasePU=number('purchasePU',amount/qty,1e-10,1e15) if qty else '',rate=rate,
  acc=number('acc',0 if idx=='fixed' or day==buy else None),infl=number('infl',0 if idx=='fixed' else None),
  market=number('market',q['rate'] if q else rate if idx=='cdi' or day==buy or 'quote' in x else None),
  quote=number('quote',None,0,1e13) if 'quote' in x else '',cost=number('cost',None,0,1e12) if 'cost' in x else '',
  target=number('target',80,0,100),radar=number('radar',65,0,100),pre_meta=number('pre_meta',75,0,100),agent=number('agent',0,0,100))
 thresholds(t)
 if idx=='fixed' and (t['acc'] or t['infl']): raise ValueError('fixed')
 if q and q['coupon'] and 'quote' not in x and q['date']<buy: raise ValueError('quote')
 return t
def create(self):
 if self.path not in ('/api/v1/lots','/api/v1/lots/validate'):return self.reply(404,b'{}')
 if len(WRITE_KEY)<32 or not secrets.compare_digest(self.headers.get('Authorization',''),'Bearer '+WRITE_KEY):return self.reply(403,b'{}')
 try:
  size=int(self.headers.get('Content-Length','0'))
  if not 0<size<=12000 or self.headers.get_content_type()!='application/json': raise ValueError()
  x=json.loads(self.rfile.read(size)); t=validated(x)
  if self.path.endswith('validate'):return self.reply(200,json.dumps(dict(valid=True,lot=t)).encode())
  with LOCK:
   s=json.loads(current())
   if any(y.get('request_id')==t['request_id'] for y in s['lots']+s['history']):return self.reply(409,b'{"error":"request_id"}')
   s['lots'].append(t)
   data=json.dumps(s,allow_nan=False).encode()
   if len(data)>1900000:return self.reply(413,b'{}')
   tmp=DATA.with_suffix('.tmp');tmp.write_bytes(data);os.chmod(tmp,0o600);tmp.replace(DATA)
  return self.reply(201,json.dumps({'id':t['id']}).encode())
 except (TypeError,ValueError,OverflowError) as e:return self.reply(422,json.dumps({'error':str(e)[:100] or 'Dados invalidos'}).encode())


class App(BaseHTTPRequestHandler):
 do_POST=create
 def auth(self):
  if secrets.compare_digest(self.headers.get('Authorization',''),TOKEN): return True
  self.send_response(401); self.send_header('WWW-Authenticate','Basic realm="Aureon", charset="UTF-8"'); self.end_headers(); return False
 def reply(self,code,body,kind='application/json; charset=utf-8'):
  self.send_response(code);
  if hasattr(self,'etag'): self.send_header('ETag',self.etag)
  self.send_header('Content-Type',kind); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY'); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)
 def do_GET(self):
  if self.path in ('/api/v1/market','/api/v1/alerts'):
   bearer=self.headers.get('Authorization','')
   if not (len(API_KEY)>=24 and secrets.compare_digest(bearer,'Bearer '+API_KEY)) and not self.auth(): return
   m=catalog()
   with LOCK: state=json.loads(DATA.read_text()) if DATA.exists() else {'lots':[]}
   result=m if self.path.endswith('market') else {'alerts':alerts(state,m),'updated':m['updated'],'error':m['error']}
   return self.reply(200,json.dumps(result,ensure_ascii=False).encode())
  if not self.auth(): return
  if self.path=='/api/state':
   with LOCK: data=DATA.read_bytes() if DATA.exists() else b'{"lots":[],"history":[]}'
   self.etag=tag(data);self.reply(200,data)
  elif self.path in ('/','/index.html'): self.reply(200,(ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
  else: self.reply(404,b'{}')
 def do_PUT(self):
  if not self.auth(): return
  if self.path!='/api/state': return self.reply(404,b'{}')
  if self.headers.get('Content-Type','').split(';')[0]!='application/json': return self.reply(415,b'{}')
  try:
   size=int(self.headers.get('Content-Length','0'))
   if not 0<size<=2000000: raise ValueError()
   s=json.loads(self.rfile.read(size))
   if not isinstance(s,dict) or not all(isinstance(s.get(k),list) for k in ('lots','history')): raise ValueError()
   for lot in s['lots']:
    if not isinstance(lot,dict): raise ValueError()
    thresholds(lot)
   with LOCK:
    if self.headers.get('If-Match')!=tag(current()):return self.reply(412,b'{}')
    DATA.parent.mkdir(parents=True,exist_ok=True); tmp=DATA.with_suffix('.tmp'); tmp.write_text(json.dumps(s,ensure_ascii=False,allow_nan=False),encoding='utf-8'); os.chmod(tmp,0o600); tmp.replace(DATA); self.etag=tag(current())
   self.reply(200,b'{"ok":true}')
  except (ValueError,TypeError, OSError): self.reply(400,b'{}')
threading.Thread(target=MARKET.loop,daemon=True).start()
ThreadingHTTPServer((os.getenv('BIND','127.0.0.1'),int(os.getenv('PORT','8000'))),App).serve_forever()
