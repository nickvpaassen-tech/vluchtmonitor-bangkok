"""SerpApi Google Flights test: bewaar alle geretourneerde vluchtinformatie.

Vervangt test_serpapi.py in de hoofdmap van de GitHub-repository.
De bestaande GitHub Actions-workflow hoeft niet aangepast te worden.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API_KEY = os.environ.get('SERPAPI_KEY', '').strip()
if not API_KEY:
    raise SystemExit('SERPAPI_KEY ontbreekt in GitHub Actions Secrets.')

PARAMS = {
    'engine': 'google_flights',
    'departure_id': 'AMS',
    'arrival_id': 'BKK',
    'outbound_date': '2027-07-19',
    'return_date': '2027-08-16',
    'type': '1',
    'adults': '2',
    'children': '2',
    'travel_class': '1',
    'currency': 'EUR',
    'hl': 'nl',
    'gl': 'nl',
    'stops': '1',
    'sort_by': '2',
}


def request_data():
    query = urllib.parse.urlencode({**PARAMS, 'api_key': API_KEY})
    req = urllib.request.Request(
        'https://serpapi.com/search.json?' + query,
        headers={'User-Agent': 'VluchtmonitorBangkok/1.0'},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as response:
            data = json.load(response)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f'SerpApi HTTP {exc.code}') from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f'Verbinding met SerpApi mislukt: {exc.reason}') from exc
    if not isinstance(data, dict):
        raise RuntimeError('Onverwacht antwoordformaat van SerpApi')
    if data.get('error'):
        raise RuntimeError('SerpApi: ' + str(data['error']))
    return data


def sanitize(value):
    """Verwijder API-credentials en potentieel gevoelige metadata uit opslag."""
    if isinstance(value, dict):
        return {k: sanitize(v) for k, v in value.items()
                if k.lower() not in {'api_key', 'api_secret', 'authorization', 'access_token'}}
    if isinstance(value, list):
        return [sanitize(item) for item in value]
    if isinstance(value, str):
        return value.replace(API_KEY, '[VERBORGEN]')
    return value


def main():
    data = request_data()
    offers = []
    for group in ('best_flights', 'other_flights'):
        for offer in data.get(group, []) or []:
            offers.append({'groep': group, **sanitize(offer)})

    prices = [o['price'] for o in offers
              if isinstance(o.get('price'), (int, float)) and not isinstance(o.get('price'), bool)]
    now = datetime.now(timezone.utc).isoformat()
    summary = {
        'checked_at': now,
        'origin': PARAMS['departure_id'],
        'destination': PARAMS['arrival_id'],
        'outbound': PARAMS['outbound_date'],
        'return': PARAMS['return_date'],
        'passengers': {'adults': 2, 'children': 2},
        'results': len(offers),
        'cheapest_displayed_price_eur': min(prices) if prices else None,
        'note': 'Verkennende prijzen. Terugvlucht, overstappen en bagage zijn niet volledig geverifieerd.',
    }
    Path('serpapi-testresultaat.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')

    # Volledige beschikbare aanbodvelden, inclusief segmenten, overstappen,
    # tijden, duur, luchtvaartmaatschappij, prijs en eventuele bagagevelden.
    # Sommige details ontbreken in de API-response en worden niet verzonnen.
    details = {
        'checked_at': now,
        'search_parameters': PARAMS,
        'flights': offers,
        'airports': sanitize(data.get('airports', [])),
        'price_insights': sanitize(data.get('price_insights', {})),
        'important_note': 'De API kan bij een retourzoekopdracht aanvullende '
                          'departure_token-verzoeken vereisen om de exacte terugvlucht te kiezen.',
    }
    Path('serpapi-vluchtgegevens.json').write_text(
        json.dumps(details, ensure_ascii=False, indent=2), encoding='utf-8')

    print('Test afgerond. Aantal vluchtopties:', len(offers))
    print('Laagste getoonde prijs:', summary['cheapest_displayed_price_eur'])
    print('Alle beschikbare vluchtgegevens opgeslagen in serpapi-vluchtgegevens.json')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        raise SystemExit(str(exc).replace(API_KEY, '[VERBORGEN]')) from None
