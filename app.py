import os, json, sqlite3, threading, urllib.request, urllib.error, time, smtplib
from email.message import EmailMessage
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse

ROOT=os.path.dirname(__file__); DB=os.path.join(ROOT,'prices.db'); TZ=ZoneInfo('Europe/Amsterdam'); LOCK=threading.Lock(); STATE={'running':False,'progress':'Nog geen scan uitgevoerd','last':None,'error':None}
AIRPORTS=['AMS','BRU','DUS']; DEPART=date(2027,7,19); RETURN=date(2027,8,16)
def init():
 with sqlite3.connect(DB) as c:
  c.execute('CREATE TABLE IF NOT EXISTS offers (scan TEXT, origin TEXT, outbound TEXT, inbound TEXT, price REAL, currency TEXT, airline TEXT, stops_out INTEGER, stops_back INTEGER, duration_out TEXT, duration_back TEXT, bag_text TEXT, bag_status TEXT, offer_id TEXT, expires TEXT)')
  c.execute('CREATE TABLE IF NOT EXISTS scans (scan TEXT PRIMARY KEY, status TEXT, message TEXT)')
def api(path, method='GET', payload=None):
 token=os.getenv('DUFFEL_TOKEN','').strip()
 if not token: raise RuntimeError('DUFFEL_TOKEN ontbreekt. Voeg een live API-token toe aan je serveromgeving.')
 headers={'Authorization':'Bearer '+token,'Duffel-Version':'v2','Accept':'application/json','Content-Type':'application/json'}
 body=json.dumps(payload).encode() if payload else None
 req=urllib.request.Request('https://api.duffel.com'+path,data=body,headers=headers,method=method)
 try:
  with urllib.request.urlopen(req,timeout=90) as r: return json.load(r)
 except urllib.error.HTTPError as e: raise RuntimeError('Duffel HTTP '+str(e.code)+': '+e.read(500).decode('utf-8','replace'))
def days(start,n): return [(start+timedelta(days=i)).isoformat() for i in range(n)]
def mins_duration(s): return s.get('duration') or 'onbekend'
def extract(offer,origin,out,back,stamp):
 slices=offer.get('slices',[])
 if len(slices)!=2:return None
 legs=[x.get('segments',[]) for x in slices]
 if any(not seg or len(seg)>2 for seg in legs):return None
 try: price=float(offer['total_amount'])
 except (ValueError,KeyError,TypeError):return None
 bag=[]; known=True
 for p in offer.get('passengers',[]):
  b=p.get('baggages',[]) or []
  checked=[x for x in b if x.get('type')=='checked' and x.get('quantity',0)>0]
  if not b:known=False
  bag.append(str(sum(int(x.get('quantity',0)) for x in checked))+' ruimbagage')
 carriers=sorted(set(str(s.get('marketing_carrier',{}).get('name') or s.get('marketing_carrier',{}).get('iata_code') or '?') for leg in legs for s in leg))
 return (stamp,origin,out,back,price,offer.get('total_currency',''),', '.join(carriers),len(legs[0])-1,len(legs[1])-1,mins_duration(slices[0]),mins_duration(slices[1]),', '.join(bag) if bag else 'Niet opgegeven','bekend' if known else 'onbekend',offer.get('id',''),offer.get('expires_at',''))
def search(origin,out,back,stamp):
 payload={'data':{'slices':[{'origin':origin,'destination':'BKK','departure_date':out},{'origin':'BKK','destination':origin,'departure_date':back}],'passengers':[{'type':'adult'},{'type':'adult'},{'age':7},{'age':5}],'cabin_class':'economy','max_connections':1}}
 res=api('/air/offer_requests?return_offers=true','POST',payload)
 return [r for o in res.get('data',{}).get('offers',[]) if (r:=extract(o,origin,out,back,stamp))]
def email_report(stamp, offers):
 target=os.getenv('REPORT_EMAIL',''); host=os.getenv('SMTP_HOST','')
 if not target or not host:return
 port=int(os.getenv('SMTP_PORT','587')); user=os.getenv('SMTP_USER',''); password=os.getenv('SMTP_PASSWORD',''); sender=os.getenv('SMTP_FROM',user)
 top=sorted(offers,key=lambda x:x[4])[:10]
 lines=['Vluchtmonitor: '+stamp,'','Prijzen zijn momentopnames; controleer bagage en beschikbaarheid voor boeken.','']
 for x in top: lines.append(f'{x[1]} - BKK | {x[2]} t/m {x[3]} | {x[4]:.2f} {x[5]} totaal | {x[6]} | overstappen {x[7]}/{x[8]} | bagage: {x[11]}')
 msg=EmailMessage(); msg['Subject']='Vluchtmonitor Bangkok - '+stamp; msg['From']=sender; msg['To']=target; msg.set_content('\n'.join(lines))
 with smtplib.SMTP(host,port,timeout=30) as smtp:
  smtp.starttls();
  if user:smtp.login(user,password)
  smtp.send_message(msg)
def run_scan():
 stamp=datetime.now(TZ).isoformat(timespec='seconds'); errors=[]; all_rows=[]
 try:
  with sqlite3.connect(DB) as c:c.execute('INSERT INTO scans VALUES (?,?,?)',(stamp,'bezig',''))
  combos=[(a,b) for a in days(DEPART,7) for b in days(RETURN,5)]
  for origin in AIRPORTS:
   for i,(out,back) in enumerate(combos,1):
    STATE['progress']=f'{origin}: {i}/35 datumcombinaties'
    try:
     rows=search(origin,out,back,stamp); all_rows.extend(rows)
     with sqlite3.connect(DB) as c:c.executemany('INSERT INTO offers VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',rows)
    except Exception as e:
     errors.append(f'{origin} {out}/{back}: {e}')
     if 'DUFFEL_TOKEN ontbreekt' in str(e) or 'HTTP 401' in str(e):raise
    time.sleep(float(os.getenv('REQUEST_PAUSE','0.15')))
  if not all_rows:raise RuntimeError('Geen aanbiedingen gevonden. '+(' | '.join(errors[:2]) if errors else ''))
  status='gedeeltelijk' if errors else 'klaar'; message=f'{len(all_rows)} aanbiedingen; {len(errors)} mislukte zoekopdrachten'
  with sqlite3.connect(DB) as c:c.execute('UPDATE scans SET status=?,message=? WHERE scan=?',(status,message,stamp))
  STATE.update(last=stamp,progress=message,error=' | '.join(errors[:3]) if errors else None)
  try:email_report(stamp,all_rows)
  except Exception as e:STATE['error']='E-mail niet verstuurd: '+str(e)
 except Exception as e:
  STATE['error']=str(e);STATE['progress']='Scan mislukt'
  with sqlite3.connect(DB) as c:c.execute('UPDATE scans SET status=?,message=? WHERE scan=?',('fout',str(e),stamp))
 finally:
  STATE['running']=False;LOCK.release()
def start():
 if not LOCK.acquire(blocking=False):return False
 STATE.update(running=True,progress='Scan gestart',error=None)
 threading.Thread(target=run_scan,daemon=True).start();return True
def scheduler():
 last_day=None
 while True:
  now=datetime.now(TZ)
  if now.hour==8 and now.minute>=0 and last_day!=now.date():
   if start():last_day=now.date()
  time.sleep(20)
def results():
 with sqlite3.connect(DB) as c:
  c.row_factory=sqlite3.Row
  latest=c.execute("SELECT scan FROM scans WHERE status IN ('klaar','gedeeltelijk') ORDER BY scan DESC LIMIT 1").fetchone()
  if not latest:return {'scan':None,'offers':[],'history':[]}
  rows=[dict(r) for r in c.execute('SELECT * FROM offers WHERE scan=? ORDER BY price',(latest['scan'],))]
  history=[dict(r) for r in c.execute('SELECT substr(scan,1,10) day, min(price) price FROM offers WHERE origin=? GROUP BY substr(scan,1,10) ORDER BY day DESC LIMIT 30',('AMS',))]
 # Only show BRU/DUS if saving > 200 per person = > 800 total versus cheapest AMS offer.
 eur=[r for r in rows if r['currency']=='EUR']; ams=[r for r in eur if r['origin']=='AMS']
 base=min((r['price'] for r in ams),default=None)
 eligible=[r for r in eur if r['origin']=='AMS' or (base is not None and r['price']<base-800)]
 return {'scan':latest['scan'],'offers':eligible[:60],'history':history[::-1], 'ams_reference':base,'excluded_other_currencies':len(rows)-len(eur)}
class Handler(BaseHTTPRequestHandler):
 def send(self,code,obj):
  raw=json.dumps(obj,ensure_ascii=False).encode();self.send_response(code);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
 def do_GET(self):
  path=urlparse(self.path).path
  if path=='/api/status':self.send(200,STATE)
  elif path=='/api/results':self.send(200,results())
  elif path=='/':
   raw=open(os.path.join(ROOT,'index.html'),'rb').read();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
  else:self.send(404,{'error':'Niet gevonden'})
 def do_POST(self):
  if urlparse(self.path).path=='/api/scan':self.send(202 if start() else 409,{'started':STATE['running'],'message':STATE['progress']})
  else:self.send(404,{'error':'Niet gevonden'})
if __name__=='__main__':
 init();threading.Thread(target=scheduler,daemon=True).start();print('Open http://localhost:8080');ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','8080'))),Handler).serve_forever()
