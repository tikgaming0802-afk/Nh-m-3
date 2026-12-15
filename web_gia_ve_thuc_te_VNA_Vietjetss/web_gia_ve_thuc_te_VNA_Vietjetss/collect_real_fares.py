#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Collect REAL official published starting fares and manually verified checkout fares.

Run: python3 collect_real_fares.py public
     python3 collect_real_fares.py manual
     python3 collect_real_fares.py summary
Public fares are NOT checkout totals; never mix these price metrics.
"""
import argparse
import csv
import re
import uuid
import webbrowser
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'real_data'
TZ = ZoneInfo('Asia/Ho_Chi_Minh')
PAGES = {
 'Vietnam Airlines': 'https://www.vietnamairlines.com/en-vn/flights-from-ho-chi-minh-city-to-hanoi',
 'Vietjet Air': 'https://www.vietjetair.com/vi/ve-may-bay/ve-may-bay-tp-ho-chi-minh-di-ha-noi',
}
COLUMNS = ['observation_id','recorded_at_vn','source_type','airline','origin','destination',
           'departure_date','flight_number','departure_time','fare_type','trip_type',
           'price_type','price_vnd','taxes_included','checked_baggage_kg',
           'source_url','source_seen_text','notes']

def timestamp(): return datetime.now(TZ).isoformat(timespec='seconds')

def save(rows, name):
    DATA.mkdir(parents=True,exist_ok=True)
    out = DATA / name
    old=[]
    if out.exists():
        with out.open(encoding='utf-8-sig',newline='') as f: old=list(csv.DictReader(f))
    existing={(r.get('airline'),r.get('departure_date'),r.get('fare_type'),r.get('price_vnd'),
               r.get('recorded_at_vn'),r.get('price_type')) for r in old}
    for row in rows:
        key=(row['airline'],row['departure_date'],row['fare_type'],row['price_vnd'],row['recorded_at_vn'],row['price_type'])
        if key not in existing: old.append(row);existing.add(key)
    with out.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=COLUMNS,extrasaction='ignore');w.writeheader();w.writerows(old)
    print(f'Wrote {len(old)} observations to {out}')
    return out

def normal_row(airline,depart,fare,price,source_type,source_url,price_type,seen='',notes=''):
    return dict(observation_id=str(uuid.uuid4()),recorded_at_vn=timestamp(),
        source_type=source_type,airline=airline,origin='SGN',destination='HAN',
        departure_date=depart,flight_number='',departure_time='',fare_type=fare,
        trip_type='One-way',price_type=price_type,price_vnd=int(price),
        taxes_included='UNKNOWN',checked_baggage_kg='',source_url=source_url,
        source_seen_text=seen,notes=notes)

def date_fmt(s):
    d,m,y=map(int,s.split('/'));return date(y,m,d).isoformat()

def parse_vna(text):
    """Conservative extraction of visible SEO fare table (not checkout)."""
    rows=[]
    # E.g. One-way/Economy | Depart: 14/02/2027 | From 888.181 VND*
    for m in re.finditer(r'(One-way\s*/\s*(Economy|Business))\s*\|?\s*Depart\s*:\s*(\d{2}/\d{2}/\d{4})\s*\|?\s*From\s*([\d.,\s]+)\s*VND',text,re.I):
        fare,day,price=m.group(2),m.group(3),m.group(4)
        digits=re.sub(r'[^\d]','',price)
        if digits and 50_000 <= int(digits) <= 50_000_000:
            rows.append(normal_row('Vietnam Airlines',date_fmt(day),fare,int(digits),
                'OFFICIAL_MARKETING','https://www.vietnamairlines.com/en-vn/flights-from-ho-chi-minh-city-to-hanoi',
                'ADVERTISED_FROM',notes='Published lowest starting fare, may be outdated; NOT final total.'))
    # Business cards are often not table formatted; avoid guessing if unparseable.
    return rows

def parse_vietjet(text):
    """Extract only snippets with the SGN -> HAN route and immediately adjacent fare.

    Website layout changes may require updating this pattern. Entries are verified
    by their in-page route/date/fare structure, not arbitrary monetary numbers.
    """
    rows=[]
    norm=re.sub(r'\s+',' ',text)
    pattern=(r'(?:Tp\. Hồ Chí Minh|Ho Chi Minh(?: City)?)\s*\(SGN\)\s*'
             r'(?:đến|to)?\s*(?:Hà Nội|Ha Noi|Hanoi)\s*\(HAN\)\s*'
             r'(\d{2}/\d{2}/\d{4})\s*'
             r'(?:Chặng đi|Một chiều|One-way|Departure flight)\s*'
             r'(Eco|Deluxe|SkyBoss|Business)\s*/\s*'
             r'(?:Chặng đi|Một chiều|One-way|Departure flight)\s*'
             r'(?:Từ|From)\s*([\d.,]+)\s*VND')
    for m in re.finditer(pattern,norm,re.I):
        day,fare,price=m.groups(); amount=int(re.sub(r'[^\d]','',price))
        if not (50_000 <= amount <= 50_000_000): continue
        rows.append(normal_row('Vietjet Air',date_fmt(day),fare,amount,
            'OFFICIAL_MARKETING',PAGES['Vietjet Air'],'ADVERTISED_FROM',
            notes='Published starting fare, checked baggage excluded; NOT final total.'))
    return rows

def public():
    try: import requests
    except ImportError: raise SystemExit('Install requests and beautifulsoup4: python3 -m pip install requests beautifulsoup4')
    try: from bs4 import BeautifulSoup
    except ImportError: raise SystemExit('Install BeautifulSoup: python3 -m pip install beautifulsoup4')
    found=[]
    for airline,url in PAGES.items():
        print('Checking',airline,url)
        try:
            r=requests.get(url,timeout=30,headers={'User-Agent':'Mozilla/5.0 (compatible; research-data-project/1.0)'})
            r.raise_for_status()
            soup=BeautifulSoup(r.text,'html.parser')
            for item in soup(['script','style','noscript']): item.decompose()
            text=soup.get_text(' ',strip=True)
            rows = parse_vna(text) if airline=='Vietnam Airlines' else parse_vietjet(text)
            # dedup within one page and never multiply duplicate cards
            seen=set();new=[]
            for row in rows:
                key=(row['airline'],row['departure_date'],row['fare_type'],row['price_vnd'])
                if key not in seen: new.append(row);seen.add(key)
            print('  verified offer patterns:',len(new))
            found.extend(new)
        except Exception as e:
            print('  Could not retrieve/parse this site:',type(e).__name__,str(e)[:150])
    if not found:
        print('No validated records were parsed. The websites may render data in JavaScript or block requests.')
        print('Use `manual` to capture prices in your normal browser. No fictitious rows will be saved.')
        return
    save(found,'official_published_prices.csv')
    print('WARNING: published starting fares only; do not compare as final checkout prices.')

def manual():
    print('Capture one-way SGN → HAN, 1 adult. Use both official sites for the SAME date and comparable baggage.')
    print('This works on macOS 13 without Playwright Chromium.')
    rows=[]
    while True:
        airline=input('Airline [1=Vietnam Airlines, 2=Vietjet, q=quit]: ').strip().lower()
        if airline in ('q','quit',''): break
        if airline not in ('1','2'): print('Choose 1 or 2');continue
        airline=('Vietnam Airlines' if airline=='1' else 'Vietjet Air')
        url=PAGES[airline];webbrowser.open(url)
        try:
            day=input('Departure date YYYY-MM-DD: ').strip()
            date.fromisoformat(day)
            fare=input('Fare name as shown: ').strip()
            flight=input('Flight number (blank if unknown): ').strip()
            dep_time=input('Time HH:MM (blank if unknown): ').strip()
            raw=input('Final checkout payable price (VND, digits only): ').strip()
            if not re.fullmatch(r'\d+',raw): raise ValueError('Price must be positive integer VND')
            amount=int(raw)
            if not 50_000<=amount<=100_000_000: raise ValueError('Unreasonable price')
            baggage=input('Checked baggage KG included (blank if unknown): ').strip()
            if baggage and not baggage.isdigit():raise ValueError('Baggage KG must be number')
            source=input('Booking page URL (Enter for airline page): ').strip() or url
            notes=input('What taxes, baggage, promo conditions were included? ').strip()
            row=normal_row(airline,day,fare,amount,'REAL_CHECKOUT',source,'FINAL_CHECKOUT',notes=notes)
            row.update(flight_number=flight,departure_time=dep_time,taxes_included='YES',checked_baggage_kg=baggage)
            rows.append(row)
            print(f'Captured: {airline}, {day}, {amount:,} VND')
        except (ValueError,KeyboardInterrupt) as e:
            print('Skipped invalid/incomplete record:',e)
    if rows:save(rows,'verified_checkout_prices.csv')
    else:print('Nothing recorded.')

def summary():
    f=DATA/'official_published_prices.csv'; g=DATA/'verified_checkout_prices.csv'
    for p in (f,g):
        if not p.exists():print('Missing',p);continue
        with p.open(encoding='utf-8-sig',newline='') as file: rows=list(csv.DictReader(file))
        print('\n',p.name,':',len(rows),'rows')
        for a in PAGES:print(' ',a,sum(r['airline']==a for r in rows))
    print('\nNever combine ADVERTISED_FROM and FINAL_CHECKOUT as if the prices were equivalent.')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description='SGN-HAN official real fares (NO demo)')
    ap.add_argument('command',choices=['public','manual','summary'])
    args=ap.parse_args()
    {'public':public,'manual':manual,'summary':summary}[args.command]()
