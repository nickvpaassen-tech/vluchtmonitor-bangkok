import json, os, urllib.parse, urllib.request
from pathlib import Path
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
NOW = datetime.now(ZoneInfo('Europe/Amsterdam'))
KEY = os.environ.get('SERPAPI_KEY','').strip()
if not KEY:
    raise SystemExit('SERPAPI_KEY ontbreekt')
# 1 zoekopdracht per dag. Iedere 7e scan een alternatieve luchthaven.
index = (NOW.date() - date(2026,12,14)).days
origin = 'BRU' if index % 14 == 6 else 'DUS' if index % 14 == 13 else 'AMS'
outbound = date(2027,7,19) + timedelta(days=index % 7)
return_date = date(2027,8,16) + timedelta(days=(index // 7) % 5)
params = {'engine':'google_flights','departure_id':origin,'arrival_id':'BKK',
          'outbound_date':outbound.isoformat(),'return_date':return_date.isoformat(),
          'type':'1','adults':'2','children':'2','travel_class':'1','currency':'EUR',
          'hl':'nl','gl':'nl','stops':'1','api_key':KEY}
url = 'https://serpapi.com/search.json?' + urllib.parse.urlencode(params)
try:
    with urllib.request.urlopen(url,timeout=120) as r:
        data=json.load(r)
except Exception as e:
    raise SystemExit('API-aanroep mislukt: '+str(e).replace(KEY,'[VERBORGEN]'))
if data.get('error'):
    raise SystemExit('SerpApi: '+str(data['error']).replace(KEY,'[VERBORGEN]'))

records=[]
for group in ('best_flights','other_flights'):
    for offer in data.get(group,[]) or []:
        legs=offer.get('flights',[]) or []
        if not legs: continue
        price=offer.get('price')
        if not isinstance(price,(int,float)) or isinstance(price,bool): continue
        first,last=legs[0],legs[-1]
        records.append({'airline':' + '.join(dict.fromkeys(str(x.get('airline','?')) for x in legs)),
                        'number':' / '.join(str(x.get('flight_number','')) for x in legs),
                        'departure':first.get('departure_airport',{}).get('time'),
                        'arrival':last.get('arrival_airport',{}).get('time'),
                        'duration':offer.get('total_duration'),'stops':len(legs)-1,
                        'price':price,'plane':first.get('airplane'),
                        'class':first.get('travel_class'), 'baggage':'Niet bevestigd',
                        'return_flight':'Niet opgehaald','departure_token':offer.get('departure_token'), 'booking_token':offer.get('booking_token'), 'origin':origin,
                        'outbound':outbound.isoformat(),'return':return_date.isoformat()})
if not records:
    print('Geen vluchten gevonden; bestaande dashboarddata blijft behouden.')
    raise SystemExit(0)

path=ROOT/'vluchtprijzen.json'
existing=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
# Bewaar resultaten van eerdere scans per luchthaven/datumcombinatie.
old=existing.get('offers',[])
old=[x for x in old if not (x.get('origin','AMS')==origin and
     x.get('outbound',existing.get('outbound'))==outbound.isoformat() and
     x.get('return',existing.get('return'))==return_date.isoformat())]
all_offers=old+records
# Toon alleen alternatieve luchthavens als hun prijs > EUR 800 onder de beste AMS-prijs ligt.
ams=[x['price'] for x in all_offers if x.get('origin','AMS')=='AMS' and isinstance(x.get('price'),(int,float))]
reference=min(ams) if ams else None
visible=[x for x in all_offers if x.get('origin','AMS')=='AMS' or
         (reference is not None and x['price'] < reference-800)]
visible.sort(key=lambda x:x['price'])
existing.update({'checked_at':NOW.isoformat(),'route':'AMS → BKK',
                 'outbound':'2027-07-19','return':'2027-08-16',
                 'passengers':{'adults':2,'children':2},'currency':'EUR',
                 'price_scope':'Prijsindicaties per datumcombinatie; terugvlucht niet afzonderlijk bevestigd',
                 'offers':visible,'price_insights':data.get('price_insights',{}),
                 'last_scan':{'origin':origin,'outbound':outbound.isoformat(),
                              'return':return_date.isoformat(),'offers':len(records)}})
path.write_text(json.dumps(existing,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(f'Opgeslagen: {len(records)} vluchtopties voor {origin} {outbound} / {return_date}')
