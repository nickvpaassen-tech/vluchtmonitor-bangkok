# Vluchtmonitor Bangkok 2027

Een Nederlandstalige webapp voor telefoon en desktop, met een knop **Nu scannen**, prijsopslag in SQLite en een automatische scan om 08:00 uur Nederlandse tijd zolang de server draait.

## Starten

1. Installeer Python 3.10+.
2. Maak een live Duffel API-account en zorg dat de toegang tot live flight offers actief is. Een testtoken levert geen betrouwbare echte ticketprijzen.
3. Stel de omgevingsvariabele `DUFFEL_TOKEN` in. Deel het token nooit met anderen of via de browser.
4. Start: `python app.py`
5. Open `http://localhost:8080` op de computer. Op een telefoon in hetzelfde netwerk gebruik je het lokale IP-adres van de computer en poort 8080.
6. Voor automatische controles moet deze server continu draaien, bijvoorbeeld op een eigen VPS. De ingebouwde server is bedoeld als prototype, niet voor onbeveiligde publieke internettoegang.

### Optionele e-mailrapportage

Stel in: `REPORT_EMAIL`, `SMTP_HOST`, `SMTP_PORT` (standaard 587), `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`. De app verstuurt na elke geslaagde scan een samenvatting. Zonder SMTP-instellingen stuurt hij niets. Voor een publieke installatie zijn authenticatie en HTTPS nodig.

## Wat de app doet

- 35 retourdatumcombinaties per luchthaven, 105 API-zoekopdrachten per volledige scan.
- Maximaal 1 overstap op zowel heen- als terugreis.
- Twee volwassenen, kinderen van 7 en 5, economy.
- AMS als referentie. BRU en DUS alleen tonen als de totale prijs voor vier personen meer dan EUR 800 onder de laagste AMS-prijs ligt. Vergelijking is op totaalprijs; reistijd/transfer naar andere luchthaven wordt niet meegerekend.
- Alleen aanbiedingen in EUR worden in de vergelijking getoond.
- Bestaande ruimbagage per reiziger wordt getoond voor zover de API deze levert. Een tweede all-in prijs inclusief toe te voegen ruimbagage wordt **nog niet** berekend. Dit vereist een extra ancillaries/offer-pricing-integratie.
- Bewaart prijzen per scan en toont de laagste dagprijs vanaf AMS.

## Grenzen

- Een live Duffel API-token en toegestane API-quota zijn nodig; 105 zoekopdrachten per scan kunnen kosten of limieten veroorzaken.
- De API dekt niet noodzakelijk alle luchtvaartmaatschappijen en kan voor juli/augustus 2027 nog geen resultaten hebben.
- Aanbiedingen zijn tijdelijk geldig. De app is een monitor, geen boekingssysteem.
- E-mail is een dagelijks rapport, geen prijsalarm.
- Dit is een werkende basisimplementatie, maar nog niet gehost of met live API getest.
