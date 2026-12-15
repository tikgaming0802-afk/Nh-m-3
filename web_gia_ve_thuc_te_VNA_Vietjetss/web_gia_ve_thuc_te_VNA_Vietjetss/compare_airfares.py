#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SGN-HAN: Vietnam Airlines vs Vietjet. DEMO and real observed fare pipeline."""
import argparse, csv, re, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE=Path(__file__).resolve().parent
RAW=BASE/"data"/"raw"
CLEAN=BASE/"data"/"clean"
RESULT=BASE/"data"/"analysis"
AIRLINES=("Vietnam Airlines","Vietjet Air")
LEADS=(1,3,7,14,21,30,45,60)
SCHEMA=["observation_id","source_type","airline","origin","destination","flight_number",
        "departure_date","departure_time","collected_at","days_before_departure",
        "fare_type","baggage_included_kg","base_fare_vnd","taxes_fees_vnd",
        "total_price_vnd","currency","source_url","notes"]

def dirs():
    for p in (RAW,CLEAN,RESULT): p.mkdir(parents=True,exist_ok=True)

def demo(seed=2026, dates=28):
    """Generate matched, reproducible, clearly synthetic prices; not airline quotes."""
    dirs()
    rng=np.random.default_rng(seed)
    today=datetime.now().date()
    rows=[]
    # Identical target dates/lead times and time bands across airlines.
    for day_offset in range(65,65+dates):
        date=today+timedelta(days=day_offset)
        weekday=date.weekday()
        for lead in LEADS:
            for band,hour in (("morning","07:30"),("afternoon","14:00"),("evening","20:30")):
                for airline in AIRLINES:
                    va=airline=="Vietnam Airlines"
                    baseline=1450000 if va else 990000
                    lead_effect=round(700000*np.exp(-lead/12))
                    weekend=190000 if weekday>=5 else 0
                    peak=125000 if band=="evening" else 0
                    noise=int(rng.normal(0,95000))
                    base=max(450000,baseline+lead_effect+weekend+peak+noise)
                    taxes=260000 if va else 315000
                    # Included baggage differs by demo product; normalized comparisons require care.
                    bag=23 if va else 0
                    observed=datetime.combine(date-timedelta(days=lead),datetime.min.time()).replace(hour=10)
                    rows.append([str(uuid.uuid4()),"DEMO",airline,"SGN","HAN",
                        ("VN" if va else "VJ")+str(200+day_offset%40),
                        date.isoformat(),hour,observed.isoformat(timespec="seconds"),
                        lead,"Economy demo (not comparable product)",bag,base,taxes,
                        base+taxes,"VND","","Synthetic DEMO, not a live airline fare"])
    df=pd.DataFrame(rows,columns=SCHEMA)
    p=RAW/"sgn_han_demo_raw.csv"
    df.to_csv(p,index=False,encoding="utf-8-sig")
    print(f"Created DEMO: {len(df):,} rows -> {p}")
    return p

def load_real_csv(path):
    """Import only genuine manually verified airline quotes with traceable URLs/notes."""
    dirs()
    df=pd.read_csv(path,dtype=str).fillna("")
    needed=["airline","departure_date","departure_time","collected_at","fare_type","total_price_vnd"]
    missing=[x for x in needed if x not in df.columns]
    if missing: raise ValueError("Missing required columns: "+", ".join(missing))
    for field in SCHEMA:
        if field not in df: df[field]=""
    df["source_type"]="REAL_OBSERVED"
    df["origin"]="SGN"; df["destination"]="HAN"; df["currency"]="VND"
    df["observation_id"]=[str(uuid.uuid4()) if not x else x for x in df["observation_id"]]
    out=RAW/"sgn_han_real_raw.csv"
    if out.exists():
        prev=pd.read_csv(out,dtype=str).fillna("")
        df=pd.concat([prev,df],ignore_index=True)
        df=df.drop_duplicates(subset=["observation_id"])
    df[SCHEMA].to_csv(out,index=False,encoding="utf-8-sig")
    print(f"Saved real observations: {len(df):,} -> {out}")
    return out

def capture(airline, date, lead=None):
    """Assisted Playwright browser collection. User enters fare shown on official checkout.
    Does not scrape arbitrary HTML numbers or bypass anti-bot challenges."""
    if airline not in AIRLINES: raise ValueError("Unknown airline")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        raise SystemExit("Install playwright first: python3 -m pip install playwright") from e
    url="https://www.vietnamairlines.com/" if airline==AIRLINES[0] else "https://www.vietjetair.com/"
    print("Opening airline website. Search SGN → HAN, one adult, one-way.")
    print("Complete booking search manually. Never enter payment details.")
    with sync_playwright() as p:
        try:
            browser=p.chromium.launch(headless=False)
        except Exception as exc:
            raise SystemExit("Chromium unavailable on this Mac. Use 'real-template' and 'import-real' instead. "+str(exc)) from exc
        page=browser.new_page()
        page.goto(url,wait_until="domcontentloaded",timeout=45000)
        input("When you see the final fare and taxes, press Enter here...")
        print("Page URL:",page.url)
        print("Record EXACT displayed values; do not guess or mix price components.")
        flight=input("Flight number (e.g. VN250): ").strip()
        departure_time=input("Departure HH:MM: ").strip()
        fare_type=input("Displayed fare product name: ").strip()
        base=input("Base fare VND (blank if not shown): ").strip()
        taxes=input("Taxes/fees VND (blank if not shown): ").strip()
        total=input("Final payable price VND: ").strip()
        bag=input("Included checked baggage kg (blank if unknown): ").strip()
        notes=input("Conditions/notes (e.g. cabin baggage, checkout stage): ").strip()
        source_url=page.url
        browser.close()
    def number(x):
        if not x: return ""
        digits=re.sub(r"[^\d]","",x)
        return int(digits) if digits else ""
    if not total: raise ValueError("Total payable price is required.")
    observed=datetime.now().astimezone().isoformat(timespec="seconds")
    row={k:"" for k in SCHEMA}
    row.update(observation_id=str(uuid.uuid4()),source_type="REAL_OBSERVED",airline=airline,
               origin="SGN",destination="HAN",flight_number=flight,departure_date=date,
               departure_time=departure_time,collected_at=observed,
               fare_type=fare_type,baggage_included_kg=number(bag),
               base_fare_vnd=number(base),taxes_fees_vnd=number(taxes),
               total_price_vnd=number(total),currency="VND",source_url=source_url,notes=notes)
    load_real_csv(_write_temp(row))
    print("Recorded one real fare observation.")

def _write_temp(row):
    dirs()
    p=RAW/"_capture_input.csv"
    pd.DataFrame([row]).to_csv(p,index=False,encoding="utf-8-sig")
    return p

def clean(path):
    dirs()
    df=pd.read_csv(path,dtype=str).fillna("")
    for c in SCHEMA:
        if c not in df: df[c]=""
    df=df[SCHEMA].copy()
    df["airline"]=df["airline"].str.strip()
    df=df[df.airline.isin(AIRLINES)].copy()
    for c in ["base_fare_vnd","taxes_fees_vnd","total_price_vnd","baggage_included_kg"]:
        df[c]=pd.to_numeric(df[c].astype(str).str.replace(r"[^\d.]","",regex=True),errors="coerce")
    df["departure_date"]=pd.to_datetime(df["departure_date"],errors="coerce")
    df["collected_at"]=pd.to_datetime(df["collected_at"],errors="coerce",utc=True)
    df=df.dropna(subset=["departure_date","collected_at","total_price_vnd"])
    df=df[(df.total_price_vnd>0)&(df.total_price_vnd<100_000_000)]
    df=df[(df.origin=="SGN")&(df.destination=="HAN")].copy()
    # Use the local calendar date recorded in collected_at; avoids UTC midnight shifts.
    local_dates=pd.to_datetime(df["collected_at"].dt.tz_convert("Asia/Ho_Chi_Minh").dt.date)
    # DEMO timestamps were generated as naive Vietnam-local dates, interpreted as UTC by pandas.
    df["days_before_departure"]=(df.departure_date.dt.normalize()-local_dates.dt.normalize()).dt.days
    df=df[df.days_before_departure>=0]
    df["departure_weekday"]=df.departure_date.dt.day_name()
    def band(t):
        try: h=int(str(t).split(":")[0])
        except (ValueError,IndexError): return "Unknown"
        return "Morning" if h<12 else ("Afternoon" if h<18 else "Evening")
    df["time_band"]=df.departure_time.map(band)
    df=df.drop_duplicates(subset=["observation_id"])
    out=CLEAN/("demo_clean.csv" if (df.source_type=="DEMO").all() else "real_clean.csv")
    df.to_csv(out,index=False,encoding="utf-8-sig")
    print(f"Cleaned {len(df):,} rows -> {out}")
    return out

def analyze(path):
    dirs()
    df=pd.read_csv(path)
    if df.empty: raise ValueError("No valid observations.")
    if df.source_type.nunique()!=1:
        raise ValueError("Do not mix DEMO and REAL in the same analysis.")
    typ=df.source_type.iloc[0]
    label="DEMO (synthetic)" if typ=="DEMO" else "REAL OBSERVED (not necessarily comparable)"
    def group(cols):
        return (df.groupby(cols,dropna=False).total_price_vnd
                .agg(observations="count",avg_vnd="mean",min_vnd="min",max_vnd="max")
                .round(0).reset_index())
    outputs={
        "01_by_airline":group(["airline"]),
        "02_by_booking_lead":group(["airline","days_before_departure"]),
        "03_by_weekday":group(["airline","departure_weekday"]),
        "04_by_time_band":group(["airline","time_band"]),
        "05_by_fare_type":group(["airline","fare_type"]),
        "06_by_departure_date":group(["airline","departure_date"]),
    }
    # Fairer descriptive comparison: only common date/lead/time-band buckets.
    grouped=group(["airline","departure_date","days_before_departure","time_band"])
    paired=grouped.pivot(index=["departure_date","days_before_departure","time_band"],
                         columns="airline",values="avg_vnd").dropna().reset_index()
    if not paired.empty:
        paired["difference_va_minus_vj_vnd"]=paired["Vietnam Airlines"]-paired["Vietjet Air"]
        paired["cheaper_airline"]=np.where(paired.difference_va_minus_vj_vnd<0,"Vietnam Airlines",
                                           np.where(paired.difference_va_minus_vj_vnd>0,"Vietjet Air","Tie"))
    outputs["07_matched_comparison"]=paired
    outputs["08_data_quality"]=pd.DataFrame([
        ["source_type",typ],["rows_clean",len(df)],["airlines",df.airline.nunique()],
        ["departure_dates",df.departure_date.nunique()],["matched_buckets",len(paired)],
        ["warning","Products/baggage may differ; comparisons are descriptive only."]],columns=["metric","value"])
    for name,table in outputs.items():
        table.to_csv(RESULT/(name+".csv"),index=False,encoding="utf-8-sig")
    plt.rcParams["font.family"]="DejaVu Sans"
    def save(name):
        plt.tight_layout(); plt.savefig(RESULT/name,dpi=165,bbox_inches="tight"); plt.close()
    p=outputs["01_by_airline"]
    plt.figure(figsize=(8,5)); plt.bar(p.airline,p.avg_vnd/1e6)
    plt.ylabel("Million VND"); plt.title("Average total fare by airline | "+label)
    save("chart_01_airline.png")
    p=outputs["02_by_booking_lead"]
    plt.figure(figsize=(9,5))
    for a,g in p.groupby("airline"):
        plt.plot(g.days_before_departure,g.avg_vnd/1e6,marker="o",label=a)
    plt.xlabel("Days before departure");plt.ylabel("Million VND");plt.legend()
    plt.title("Fare vs booking lead | "+label);save("chart_02_booking_lead.png")
    order=["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
    p=outputs["03_by_weekday"].pivot(index="departure_weekday",columns="airline",values="avg_vnd").reindex(order)
    ax=(p/1e6).plot.bar(figsize=(10,5),rot=30);ax.set_ylabel("Million VND")
    ax.set_title("Fare by departure weekday | "+label);save("chart_03_weekday.png")
    p=outputs["04_by_time_band"].pivot(index="time_band",columns="airline",values="avg_vnd").reindex(["Morning","Afternoon","Evening"])
    ax=(p/1e6).plot.bar(figsize=(9,5),rot=0);ax.set_ylabel("Million VND")
    ax.set_title("Fare by departure time band | "+label);save("chart_04_time_band.png")
    print(f"Analysis complete: {len(df)} records, {len(paired)} matched buckets -> {RESULT}")
    return outputs

def real_template():
    dirs()
    p=BASE/"real_observations_template.csv"
    if not p.exists():
        pd.DataFrame(columns=SCHEMA).to_csv(p,index=False,encoding="utf-8-sig")
    print("Template:",p)
    print("Record only observed prices from official checkout. source_type will be set REAL_OBSERVED.")
    return p

def main():
    ap=argparse.ArgumentParser(description="SGN-HAN Vietnam Airlines vs Vietjet comparison")
    sub=ap.add_subparsers(dest="command",required=True)
    d=sub.add_parser("demo");d.add_argument("--dates",type=int,default=28)
    a=sub.add_parser("analyze");a.add_argument("--input",required=True)
    sub.add_parser("real-template")
    i=sub.add_parser("import-real");i.add_argument("--file",required=True)
    c=sub.add_parser("capture");c.add_argument("--airline",required=True,choices=AIRLINES);c.add_argument("--date",required=True)
    args=ap.parse_args()
    if args.command=="demo":
        p=demo(dates=args.dates); analyze(clean(p))
    elif args.command=="analyze":analyze(clean(Path(args.input)))
    elif args.command=="real-template":real_template()
    elif args.command=="import-real":analyze(clean(load_real_csv(Path(args.file))))
    elif args.command=="capture":capture(args.airline,args.date)

if __name__=="__main__":main()
