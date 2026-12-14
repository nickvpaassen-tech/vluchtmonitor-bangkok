import json, os, urllib.parse, urllib.request
from datetime import datetime, timezone

key = os.environ.get('SERPAPI_KEY', '').strip()
if not key:
    raise SystemExit('SERPAPI_KEY ontbreekt in GitHub Actions secrets')
params = {
    'engine': 'google_flights', 'departure_id': 'AMS', 'arrival_id': 'BKK',
    'outbound_date': '2027-07-19', 'return_date': '2027-08-16',
    'type': '1', 'adults': '2', 'children': '2', 'travel_class': '1',
    'currency': 'EUR', 'hl': 'nl', 'gl': 'nl', 'stops': '1',
    'sort_by': '2', 'api_key': key
}
url = 'https://serpapi.com/search.json?' + urllib.parse.urlencode(params)
try:
    with urllib.request.urlopen(url, timeout=100) as response:
        data = json.load(response)
except Exception as exc:
    raise SystemExit('API-aanroep mislukt: ' + str(exc).replace(key, '[VERBORGEN]'))
if 'error' in data:
    raise SystemExit('SerpApi fout: ' + str(data['error']).replace(key, '[VERBORGEN]'))
flights = data.get('best_flights', []) + data.get('other_flights', [])
summary = {
    'checked_at': datetime.now(timezone.utc).isoformat(),
    'origin': 'AMS', 'destination': 'BKK',
    'outbound': '2027-07-19', 'return': '2027-08-16',
    'passengers': {'adults': 2, 'children': 2},
    'results': len(flights),
    'cheapest_displayed_price_eur': min((f['price'] for f in flights if isinstance(f.get('price'), (int,float))), default=None),
    'note': 'Verkennende zoekresultaten; definitieve retourprijs en bagage moeten apart gecontroleerd worden.'
}
with open('serpapi-testresultaat.json', 'w', encoding='utf-8') as f:
    json.dump(summary, f, indent=2, ensure_ascii=False)
print('Test afgerond. Aantal vluchtopties:', summary['results'])
print('Laagste getoonde prijs:', summary['cheapest_displayed_price_eur'])
