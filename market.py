import csv, io, json, urllib.request, datetime as dt, pathlib, os, threading, time, unicodedata
URL='https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-484a-4a59-8184-7676580c81e3/resource/796d2059-14e9-44e3-80c9-2d9e30b405c1/download/precotaxatesourodireto.csv'
def norm(s): return ''.join(c for c in unicodedata.normalize('NFD',s.lower().strip()) if unicodedata.category(c)!='Mn')
def date(s): return dt.datetime.strptime(s.strip(),'%d/%m/%Y').date().isoformat()
def num(s): return float(s.replace('.','').replace(',','.')) if ',' in s else float(s)
def parse(raw):
 try: txt=raw.decode('utf-8-sig')
 except UnicodeDecodeError: txt=raw.decode('latin1')
 rows={}
 for r in csv.DictReader(io.StringIO(txt),delimiter=';'):
  r={norm(k):v for k,v in r.items() if k}
  try:
   name=r['tipo titulo']; end=date(r['data vencimento']); day=date(r['data base']); pu=num(r['pu venda manha']); buy=num(r['pu compra manha']); rate=num(r['taxa venda manha']); br=num(r['taxa compra manha'])
   if pu<=0: continue
   key=(name,end); item={'name':name,'end':end,'date':day,'pu':pu,'buy_pu':buy,'rate':rate,'buy_rate':br}
   if key not in rows or day>rows[key]['date']: rows[key]=item
  except (KeyError,ValueError,AttributeError): continue
 if not rows: raise ValueError('CSV sem registros reconhecidos')
 return list(rows.values())
class Market:
 def __init__(self,path): self.path=path; self.error=None
 def get(self):
  try: data=json.loads(self.path.read_text())
  except (OSError,ValueError): data={'quotes':[],'updated':None}
  return {**data,'error':self.error,'source':URL}
 def refresh(self):
  try:
   with urllib.request.urlopen(URL,timeout=90) as r: raw=r.read(60_000_001)
   if len(raw)>60_000_000: raise ValueError('CSV muito grande')
   data={'quotes':parse(raw),'updated':dt.datetime.now(dt.timezone.utc).isoformat()}; self.path.parent.mkdir(parents=True,exist_ok=True); tmp=self.path.with_suffix('.tmp'); tmp.write_text(json.dumps(data)); tmp.replace(self.path); self.error=None
  except Exception as e: self.error=str(e)
 def loop(self):
  while True: self.refresh(); time.sleep(3600)
def ir(d): return .225 if d<=180 else .20 if d<=360 else .175 if d<=720 else .15
def days(a,b): return (dt.date.fromisoformat(b)-dt.date.fromisoformat(a)).days
def thresholds(lot):
 # Percentages. Keep the requested pair for future changes to target.
 radar, pre, target = (float(lot.get(k, default)) for k, default in
                       [('radar',65), ('pre_meta',75), ('target',80)])
 if not (0 < radar < pre <= 100 and 0 <= target <= 100):
  raise ValueError('Faixas inválidas')
 if pre >= target:
  radar, pre = (radar / pre) * (target * 15 / 16), target * 15 / 16
 return radar, pre, target

def classify(lot, capture, principal, net, maturity):
 radar, pre, target = thresholds(lot)
 if net < principal:
  kind = 'prejuizo'
 elif capture is None:
  kind = 'acompanhamento'
 elif capture >= target/100:
  kind = 'meta'
 elif capture >= pre/100:
  kind = 'pre_meta'
 elif capture >= radar/100:
  kind = 'radar'
 else:
  kind = 'acompanhamento'
 return dict(kind=kind, radar=radar, pre_meta=pre, target=target,
             distance_pp=None if capture is None else round(max(0,target-100*capture),6),
             distance_brl=None if capture is None else round(max(0,principal+(maturity-principal)*target/100-net),2))

def alerts(state,market):
 out=[]; today=dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).date().isoformat()
 for t in state.get('lots',[]):
  try:
   q=next((q for q in market['quotes'] if q['name']==t.get('marketName') and q['end']==t['end']),None)
   if not q or q.get("coupon") or days(q['date'],today)>4 or not t.get('quantity') or not t.get('purchasePU'): continue
   p=float(t['amount']); d=days(t['buy'],q['date']); left=days(q['date'],t['end']); total=d+left
   if d<0 or left<0: continue
   g=float(t['quantity'])*q['pu']; fee=float(t.get('agent',0))/100
   def fees(value,n):
    avg=(p+value)/2
    return (avg*fee+.002*max(0,avg-(10000 if q['basis']=='selic' else 0)))*n/365.25
   cost=fees(g,d); io=max(0,g-p)*([100,96,93,90,86,83,80,76,73,70,66,63,60,56,53,50,46,43,40,36,33,30,26,23,20,16,13,10,6,3][d]/100 if d<30 else 0); n=g-cost-io-max(0,g-p-io)*ir(d)
   # Approximate nominal maturity from purchase rate and explicit annual inflation assumption.
   m=p*(1+float(t['rate'])/100)**(total/365.25)*(1+(0 if q['basis']=='fixed' else float(t['infl']))/100)**(total/365.25); m=m-fees(m,total)-max(0,m-p)*ir(total)
   capture=(n-p)/(m-p) if m>p else None
   band=classify(t,capture,p,n,m)
   kind=band['kind']
   out.append({'id':str(t['id'])+':'+q['date']+':'+kind,'title':t['name'],**band,'lot_id':str(t['id']),'updated':market.get('updated'),'error':market.get('error'),'quote_date':q['date'],'net_estimate':round(n,2),'maturity_estimate':round(m,2),'capture':capture,'days_remaining':left,'ir':ir(d),'estimated':True})
  except (ValueError,TypeError,KeyError,OverflowError): continue
 return out
