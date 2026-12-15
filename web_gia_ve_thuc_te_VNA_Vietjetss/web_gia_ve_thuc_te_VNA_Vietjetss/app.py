#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Website phân tích giá vé SGN→HAN dùng dữ liệu thật, tách rõ chế độ DEMO.

Chạy trong VS Code: python3 -m streamlit run app.py
- Giá công bố từ website: ADVERTISED_FROM (không phải giá thanh toán)
- Giá xác minh tại checkout: FINAL_CHECKOUT
- Dữ liệu mô phỏng: DEMO (luôn nằm ở tab riêng)
"""
from __future__ import annotations

import contextlib
import csv
from datetime import date, datetime, time
import io
from pathlib import Path
import uuid
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.express as px
import streamlit as st

from fare_logic import (
    AIRLINES, REAL_COLUMNS, load_csv, normalize_real, distinct_offers,
    matched_checkout, data_to_excel_bytes,
)

BASE = Path(__file__).resolve().parent
REAL_DIR = BASE / "real_data"
REAL_PUBLISHED = REAL_DIR / "official_published_prices.csv"
REAL_CHECKOUT = REAL_DIR / "verified_checkout_prices.csv"
DEMO_CLEAN = BASE / "data" / "clean" / "demo_clean.csv"
DEMO_CHARTS = BASE / "data" / "analysis"
OFFICIAL_URLS = {
    "Vietnam Airlines": "https://www.vietnamairlines.com/en-vn/flights-from-ho-chi-minh-city-to-hanoi",
    "Vietjet Air": "https://www.vietjetair.com/vi/ve-may-bay/ve-may-bay-tp-ho-chi-minh-di-ha-noi",
}

st.set_page_config(page_title="So sánh giá vé SGN → HAN | Đồ án", page_icon="✈️", layout="wide")
st.markdown("""
<style>
/* ONLY PRESENTATION STYLES. All Python/data/analysis logic is unchanged. */
:root {
  color-scheme: light;
  --navy: #132c4d;
  --navy-2: #1b4b7b;
  --blue: #1767b3;
  --ink: #182b45;
  --subtle: #576b84;
  --page: #f5f8fd;
  --surface: #ffffff;
  --border: #dbe4f0;
  --soft: #eff5fc;
}
html, body, [data-testid="stApp"], [data-testid="stAppViewContainer"],
[data-testid="stMain"], [data-testid="stMainBlockContainer"] {
  background-color: var(--page) !important;
  color: var(--ink) !important;
  color-scheme: light !important;
}
[data-testid="stMainBlockContainer"], .block-container {
  max-width: 1280px !important;
  padding-top: 2.5rem !important;
  padding-bottom: 3rem !important;
}
html, body, p, li, label, textarea, input, button {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif !important;
}
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stMarkdownContainer"] h4,
[data-testid="stWidgetLabel"],
[data-testid="stWidgetLabel"] p,
[data-testid="stText"],
[data-testid="stCaptionContainer"],
[data-testid="stCaptionContainer"] p,
[data-testid="stTextInput"] label,
[data-testid="stNumberInput"] label {
  color: var(--ink) !important;
  opacity: 1 !important;
}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {
  color: var(--subtle) !important;
  font-size: 0.85rem !important;
}
[data-testid="stMarkdownContainer"] a,
[data-testid="stSidebar"] a {
  color: #155aa3 !important;
  text-decoration-color: rgba(21,90,163,.25) !important;
}
/* Compact presentation header */
.hero {
  position: relative;
  overflow: hidden;
  background: linear-gradient(122deg, #0f294a 0%, #154373 58%, #20649b 100%) !important;
  border: 1px solid #214e80;
  box-shadow: 0 12px 30px rgba(19,45,79,.13);
  border-radius: 20px;
  padding: 35px 40px !important;
  margin: 0 0 26px;
}
.hero:after {
  content: "";
  position: absolute;
  width: 230px; height: 230px;
  right: -80px; top: -110px;
  border: 32px solid rgba(255,255,255,.065);
  border-radius: 50%;
  pointer-events:none;
}
.hero h1,
[data-testid="stMarkdownContainer"] .hero h1 {
  color: #fff !important;
  font-weight: 800 !important;
  letter-spacing: -.025em;
  margin: 0 !important;
  font-size: clamp(1.55rem, 2.5vw, 2.25rem);
  line-height: 1.23;
}
.hero p,
[data-testid="stMarkdownContainer"] .hero p {
  color: #e6f1ff !important;
  font-size: 1rem;
  opacity: 1 !important;
  margin: 12px 0 0 !important;
}
.section-title,
[data-testid="stMarkdownContainer"] .section-title {
  color: #13385f !important;
  font-size: 1.27rem !important;
  font-weight: 750 !important;
  margin: 25px 0 11px !important;
  letter-spacing: -.013em;
}
.notice {
  background: #e9f2ff !important;
  color: #1a4268 !important;
  padding: 14px 18px;
  border-radius: 12px;
}
/* Tabs: dark labels with white surface, selected tab clearly visible */
[data-testid="stTabs"] [data-baseweb="tab-list"] {
  background: #fff !important;
  border: 1px solid var(--border) !important;
  border-radius: 14px;
  padding: 6px 8px;
  gap: 4px;
  margin-bottom: 16px;
  box-shadow: 0 2px 12px rgba(17,47,86,.04);
  flex-wrap: wrap;
}
[data-testid="stTabs"] button[role="tab"],
[data-testid="stTabs"] button[data-baseweb="tab"] {
  background: transparent !important;
  color: #344a66 !important;
  opacity: 1 !important;
  border-radius: 9px !important;
  padding: 11px 14px !important;
  font-weight: 650 !important;
  white-space: nowrap;
  border: 0 !important;
}
[data-testid="stTabs"] button[role="tab"] *,
[data-testid="stTabs"] button[data-baseweb="tab"] * {
  color: inherit !important;
  opacity: 1 !important;
}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
  color: #ffffff !important;
  background: #185c9c !important;
  box-shadow: 0 3px 10px rgba(24,92,156,.18);
}
[data-testid="stTabs"] [data-baseweb="tab-highlight"],
[data-testid="stTabs"] [data-baseweb="tab-border"] {
  display:none !important;
}
/* Sidebar: visible text, not grey-on-grey */
[data-testid="stSidebar"],
[data-testid="stSidebar"] > div {
  background: #eef4fb !important;
  color: #1e3959 !important;
}
[data-testid="stSidebar"] {border-right: 1px solid #d5e2f0;}
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] label {
  color: #24405d !important;
  opacity: 1 !important;
}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
  color: #586c80 !important;
}
[data-testid="stSidebarCollapsedControl"] button {
  color: var(--navy) !important;
}
/* Metrics: high-contrast, balanced cards */
[data-testid="stMetric"] {
  background: #fff !important;
  border: 1px solid var(--border) !important;
  border-radius: 15px;
  padding: 17px 20px;
  min-height: 114px;
  box-shadow: 0 4px 14px rgba(24,60,103,.045);
}
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] p,
[data-testid="stMetricLabel"] span {
  color: #586b83 !important;
  opacity: 1 !important;
  font-size: .92rem !important;
  font-weight: 600 !important;
}
[data-testid="stMetricValue"], [data-testid="stMetricValue"] div,
[data-testid="stMetricValue"] span {
  color: #153c68 !important;
  opacity: 1 !important;
  font-size: clamp(1.8rem, 2.6vw, 2.3rem) !important;
  font-weight: 800 !important;
}
/* Forms and widget labels */
[data-testid="stForm"] {
  background: #ffffff !important;
  border: 1px solid #d8e2ee !important;
  border-radius: 16px !important;
  padding: 22px 24px !important;
  box-shadow: 0 5px 22px rgba(15,45,78,.05);
}
[data-testid="stWidgetLabel"] {margin-bottom: 5px !important;}
[data-testid="stWidgetLabel"] p {font-weight: 620 !important;}
/* Input controls are always light, regardless of OS dark theme */
[data-baseweb="input"],
[data-baseweb="textarea"],
[data-baseweb="select"] > div,
[data-baseweb="base-input"],
[data-testid="stDateInput"] [data-baseweb="input"],
[data-testid="stTimeInput"] [data-baseweb="input"] {
  background: #fff !important;
  border-color: #c8d6e7 !important;
  color: #142a46 !important;
  border-radius: 10px !important;
}
[data-baseweb="input"] input,
[data-baseweb="textarea"] textarea,
[data-baseweb="select"] input,
[data-baseweb="select"] div,
[data-baseweb="select"] span,
[data-testid="stNumberInput"] input,
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea {
  color: #142a46 !important;
  background-color: #fff !important;
  opacity: 1 !important;
  -webkit-text-fill-color: #142a46 !important;
}
input::placeholder, textarea::placeholder {
  color: #7b8da1 !important;
  opacity: 1 !important;
  -webkit-text-fill-color: #7b8da1 !important;
}
[data-baseweb="select"] [role="listbox"],
[role="listbox"], [role="option"] {
  background: #fff !important;
  color: #152d4b !important;
}
[data-testid="stCheckbox"] p,
[data-testid="stCheckbox"] label span,
[data-testid="stCheckbox"] label div,
[data-testid="stRadio"] p {
  color: #213e60 !important;
  opacity:1 !important;
}
/* Dropzone */
[data-testid="stFileUploaderDropzone"] {
  background: #ffffff !important;
  border: 1.5px dashed #aabdd6 !important;
  border-radius: 12px !important;
}
[data-testid="stFileUploaderDropzone"] *,
[data-testid="stFileUploader"] small,
[data-testid="stFileUploader"] span,
[data-testid="stFileUploader"] p {
  color: #405671 !important;
  opacity: 1 !important;
}
/* Call to action */
[data-testid="stButton"] button[kind="primary"],
[data-testid="stFormSubmitButton"] button[kind="primary"],
button[data-testid="stBaseButton-primary"] {
  background: #1767b3 !important;
  border: 1px solid #1767b3 !important;
  color: #ffffff !important;
  border-radius: 10px !important;
  font-weight: 700 !important;
  min-height: 44px !important;
}
[data-testid="stButton"] button[kind="primary"] *,
[data-testid="stFormSubmitButton"] button[kind="primary"] * {
  color: #ffffff !important;
}
[data-testid="stButton"] button[kind="secondary"],
[data-testid="stDownloadButton"] button,
[data-testid="stLinkButton"] a,
[data-testid="stFileUploaderDropzone"] button,
button[data-testid="stBaseButton-secondary"] {
  background: #ffffff !important;
  color: #194d80 !important;
  border: 1px solid #bfcfe1 !important;
  border-radius: 10px !important;
  font-weight: 650 !important;
  min-height: 42px !important;
}
[data-testid="stButton"] button[kind="secondary"] *,
[data-testid="stDownloadButton"] button *,
[data-testid="stLinkButton"] a * {
  color: #194d80 !important;
}
[data-testid="stButton"] button:hover,
[data-testid="stDownloadButton"] button:hover,
[data-testid="stLinkButton"] a:hover {
  filter: brightness(.97);
  border-color: #1f659e !important;
}
/* Clean alerts. Keep the semantic Streamlit message type. */
[data-testid="stAlert"] {
  border-radius: 12px !important;
  border: 1px solid #d5e2f0 !important;
  box-shadow: none !important;
}
[data-testid="stAlert"] [data-testid="stMarkdownContainer"] p,
[data-testid="stAlert"] [data-testid="stMarkdownContainer"] strong {
  color: #273b55 !important;
  opacity: 1 !important;
}
[data-testid="stAlert"] [data-baseweb="notification"] {
  border-radius: 12px !important;
}
/* Data and plots */
[data-testid="stDataFrame"],
[data-testid="stPlotlyChart"],
[data-testid="stImage"] {
  background: #fff !important;
  border-radius: 13px !important;
  overflow: hidden;
}
[data-testid="stPlotlyChart"] {border: 1px solid #e1e9f2; padding: 8px;}
[data-testid="stExpander"] {
  border: 1px solid var(--border) !important;
  border-radius: 12px !important;
  background: #fff !important;
}
[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary p {color: #25425e !important;}
hr {border-color:#dce5f0 !important;}
@media (max-width: 760px) {
  .block-container, [data-testid="stMainBlockContainer"] {
    padding: 1.25rem .9rem 2rem !important;
  }
  .hero {padding: 25px 20px !important; border-radius: 15px;}
  .hero h1 {font-size:1.45rem !important;}
  [data-testid="stTabs"] button[role="tab"] {padding: 8px 9px !important; font-size: .84rem !important;}
  [data-testid="stForm"] {padding: 15px !important;}
}
</style>
""", unsafe_allow_html=True)
st.markdown("""<div class='hero'>
<h1>✈️ So sánh giá vé Vietnam Airlines và Vietjet Air</h1>
<p>TP. Hồ Chí Minh (SGN) → Hà Nội (HAN) | Website báo cáo dữ liệu cho đồ án</p>
</div>""", unsafe_allow_html=True)


def csv_from_path(path: Path) -> pd.DataFrame:
    if not path.is_file():
        return pd.DataFrame()
    try:
        return load_csv(path)
    except Exception as exc:
        st.error(f"Không đọc được {path.name}: {exc}")
        return pd.DataFrame()


def real_from_source(local_path: Path, file_upload, expected_type: str):
    label = f"File máy tính: {local_path.as_posix()}"
    try:
        if file_upload is not None:
            data = load_csv(io.BytesIO(file_upload.getvalue()))
            label = f"CSV tải lên: {file_upload.name} (chỉ xem, không ghi đè file máy)"
        else:
            data = csv_from_path(local_path)
        df, report = normalize_real(data, expected_type=expected_type)
        return df, report, label
    except Exception as exc:
        st.error(f"Không phân tích được CSV: {exc}")
        return pd.DataFrame(columns=REAL_COLUMNS), {"input_rows":0,"invalid_rows":0,"invalid_reasons":[str(exc)]}, label


def metrics(df: pd.DataFrame, *, unique_count: int | None = None):
    a,b,c,d = st.columns(4)
    a.metric("Tổng dòng hợp lệ", f"{len(df):,}")
    b.metric("Vietnam Airlines", f"{int((df.airline == AIRLINES[0]).sum()):,}" if not df.empty else "0")
    c.metric("Vietjet Air", f"{int((df.airline == AIRLINES[1]).sum()):,}" if not df.empty else "0")
    d.metric("Giá công bố khác nhau" if unique_count is not None else "Ngày bay", 
             f"{unique_count:,}" if unique_count is not None else str(df.departure_date.nunique() if not df.empty else 0))


def show_quality(report):
    if report["invalid_rows"]:
        st.warning(f"Có {report['invalid_rows']} dòng không hợp lệ đã bị bỏ khi hiển thị. " + "; ".join(report["invalid_reasons"]))


def filter_data(df: pd.DataFrame, *, key: str) -> pd.DataFrame:
    if df.empty:
        return df
    c1,c2,c3 = st.columns([1.1,1.1,1.0])
    with c1:
        airlines = st.multiselect("Hãng hàng không", list(AIRLINES), default=list(AIRLINES),key=key+"_airline")
    with c2:
        fares = sorted(df.fare_type.dropna().astype(str).unique().tolist())
        fare = st.multiselect("Loại vé", fares, default=fares, key=key+"_fare")
    with c3:
        dates = sorted(df.departure_date.dropna().astype(str).unique().tolist())
        chosen = st.selectbox("Ngày khởi hành", ["Tất cả"]+dates, key=key+"_day")
    d=df.loc[df.airline.isin(airlines) & df.fare_type.isin(fare)].copy()
    if chosen!="Tất cả": d=d.loc[d.departure_date == chosen].copy()
    return d


def display_table(df: pd.DataFrame, *, key: str):
    if df.empty:
        st.info("Không có bản ghi nào phù hợp với bộ lọc.")
        return
    cols = [c for c in ["airline","departure_date","departure_time","flight_number","fare_type",
                         "price_vnd","price_type","recorded_at_vn","checked_baggage_kg","source_url"] if c in df.columns]
    st.dataframe(df[cols], hide_index=True, use_container_width=True, height=360,
        column_config={
            "airline": "Hãng bay", "departure_date":"Ngày bay", "departure_time":"Giờ bay",
            "flight_number":"Chuyến bay", "fare_type":"Nhóm vé",
            "price_vnd":st.column_config.NumberColumn("Giá vé (VND)", format="%d"),
            "price_type":"Loại giá", "recorded_at_vn":"Ngày ghi nhận",
            "checked_baggage_kg":"Hành lý ký gửi (kg)",
            "source_url":st.column_config.LinkColumn("Nguồn kiểm tra"),
        })
    c1,c2=st.columns(2)
    c1.download_button("⬇️ Tải bảng đang xem (CSV)",df.to_csv(index=False).encode("utf-8-sig"),
        file_name=key+"_loc.csv",mime="text/csv",use_container_width=True,key="csv_"+key)
    try:
        excel=data_to_excel_bytes({"DU_LIEU":df})
        c2.download_button("⬇️ Xuất bảng đang xem (Excel)",excel,file_name=key+"_loc.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,key="xlsx_"+key)
    except Exception as exc:
        c2.info(f"Chưa xuất được Excel: {exc}. Có thể tải CSV.")


def show_dates_scatter(df:pd.DataFrame, title:str):
    if df.empty:return
    d=df.copy()
    d["series"]=d.airline + " • " + d.fare_type
    d["display_date"]=pd.to_datetime(d.departure_date)
    fig=px.scatter(d,x="display_date",y="price_vnd",color="airline",symbol="fare_type",
        hover_data=["fare_type","price_type","recorded_at_vn","source_url"],
        color_discrete_map={"Vietnam Airlines":"#143E7A","Vietjet Air":"#F97335"},
        labels={"display_date":"Ngày bay","price_vnd":"Giá được công bố (VND)","airline":"Hãng bay","fare_type":"Loại vé"},
        title=title)
    fig.update_traces(marker=dict(size=11,opacity=.83))
    fig.update_layout(template="plotly_white",height=450,legend=dict(orientation="h",y=1.14),
        margin=dict(t=85,b=15,l=20,r=20))
    st.plotly_chart(fig,use_container_width=True)


def write_checkout(row):
    REAL_DIR.mkdir(parents=True, exist_ok=True)
    exists=REAL_CHECKOUT.exists()
    with REAL_CHECKOUT.open("a",newline="",encoding="utf-8-sig" if not exists else "utf-8") as f:
        w=csv.DictWriter(f,fieldnames=REAL_COLUMNS,extrasaction="ignore")
        if not exists:w.writeheader()
        w.writerow(row)


with st.sidebar:
    st.markdown("## 🧭 Hướng dẫn nhanh")
    st.markdown("**Tuyến:** SGN → HAN  ")
    st.markdown("**Dữ liệu:** Vietnam Airlines & Vietjet Air")
    st.info("Giá **công bố từ**, giá **cuối checkout** và giá **DEMO** luôn được lưu và phân tích riêng.")
    st.caption("Website chạy cục bộ tại localhost:8501. Dữ liệu trên máy không tự tải lên mạng.")
    st.markdown("---")
    st.markdown("**Trang nguồn chính thức**")
    st.markdown(f"[Vietnam Airlines]({OFFICIAL_URLS['Vietnam Airlines']})")
    st.markdown(f"[Vietjet Air]({OFFICIAL_URLS['Vietjet Air']})")

tab_real,tab_checkout,tab_demo,tab_collect,tab_about=st.tabs([
    "🌐 Dữ liệu thật (giá công bố)", "🧾 Giá thanh toán thật",
    "🧪 Chạy DEMO", "🔄 Thu thập thêm", "📘 Hướng dẫn",
])

with tab_real:
    st.markdown("<div class='section-title'>Dữ liệu giá vé công bố từ nguồn chính thức</div>",unsafe_allow_html=True)
    st.warning("**ADVERTISED_FROM = giá công bố từ.** Có thể thiếu thuế, phí hoặc hành lý. KHÔNG phải giá thanh toán cuối. Không kết luận hãng nào rẻ hơn từ bảng này.")
    upload=st.file_uploader("Nếu muốn dùng CSV khác, tải file official_published_prices.csv tại đây (không ghi đè file trên máy)",type=["csv"],key="public_file")
    public_df,info,origin=real_from_source(REAL_PUBLISHED,upload,"ADVERTISED_FROM")
    st.caption("Đang đọc: "+origin)
    show_quality(info)
    if public_df.empty:
        st.info("Chưa có dữ liệu. Hãy đặt `official_published_prices.csv` trong thư mục `real_data/` hoặc tải CSV lên ở trên.")
    else:
        distinct=distinct_offers(public_df)
        metrics(public_df,unique_count=len(distinct))
        st.caption("Số dòng có thể tăng do crawler ghi lại cùng giá nhiều lần. Biểu đồ dùng tập giá công bố không trùng điều kiện; CSV lịch sử vẫn được giữ nguyên.")
        st.caption("Thời điểm ghi nhận trong dữ liệu: " + ", ".join(sorted(public_df.recorded_at_vn.dropna().unique().tolist())[:5]))
        st.markdown("<div class='section-title'>Biểu đồ giá công bố theo ngày bay</div>",unsafe_allow_html=True)
        show_dates_scatter(distinct,"Giá công bố theo ngày và loại vé (không phải tổng thanh toán)")
        st.markdown("<div class='section-title'>Phân bố mức giá theo sản phẩm vé</div>",unsafe_allow_html=True)
        grp=(distinct.groupby(["airline","fare_type"],as_index=False)
             .agg(so_quan_sat=("price_vnd","size"),gia_trung_vi=("price_vnd","median")))
        grp["nhom_ve"]=grp.airline+" · "+grp.fare_type
        bar=px.bar(grp,x="nhom_ve",y="gia_trung_vi",color="airline",text="so_quan_sat",
             color_discrete_map={"Vietnam Airlines":"#143E7A","Vietjet Air":"#F97335"},
             labels={"nhom_ve":"Hãng + nhóm vé","gia_trung_vi":"Trung vị giá công bố (VND)","so_quan_sat":"Số mẫu"},
             title="Chỉ phân tích trong từng loại vé; các loại vé không tương đương")
        bar.update_layout(template="plotly_white",showlegend=False,height=400)
        st.plotly_chart(bar,use_container_width=True)
        common=(distinct.groupby("departure_date").airline.nunique())
        overlap=common[common>=2].index.tolist()
        st.markdown("<div class='section-title'>Ngày bay có dữ liệu của cả hai hãng</div>",unsafe_allow_html=True)
        if overlap:
            st.write("Có dữ liệu cùng ngày: "+", ".join(overlap))
            st.dataframe(distinct[distinct.departure_date.isin(overlap)][[
                "airline","departure_date","fare_type","price_vnd","price_type"]],
                hide_index=True,use_container_width=True)
            st.warning("Cùng ngày bay vẫn chưa đủ để so sánh trực tiếp nếu loại vé, thuế, hành lý và thời điểm ghi giá khác nhau.")
        else:st.info("Chưa có ngày bay nào xuất hiện ở cả hai hãng.")
        st.markdown("<div class='section-title'>Bảng dữ liệu thực tế</div>",unsafe_allow_html=True)
        filtered=filter_data(distinct,key="real")
        display_table(filtered,key="gia_thuc_te_cong_bo")
        with st.expander("Xem toàn bộ lịch sử bao gồm quan sát lặp lại"):
            st.dataframe(public_df,hide_index=True,use_container_width=True)
            st.download_button("Tải lịch sử gốc (CSV)",public_df.to_csv(index=False).encode("utf-8-sig"),
                               file_name="lich_su_gia_cong_bo.csv",mime="text/csv")

with tab_checkout:
    st.markdown("<div class='section-title'>Ghi nhận tổng giá cuối tại bước thanh toán</div>",unsafe_allow_html=True)
    st.info("Mở trang bán vé chính thức, tra **SGN → HAN, 1 người lớn, 1 chiều**. Khi thấy tổng tiền phải trả, nhập thông tin bên dưới. Không cần cung cấp thông tin thẻ hay thanh toán thật.")
    col1,col2=st.columns(2)
    col1.link_button("Mở Vietnam Airlines",OFFICIAL_URLS[AIRLINES[0]],use_container_width=True)
    col2.link_button("Mở Vietjet Air",OFFICIAL_URLS[AIRLINES[1]],use_container_width=True)
    with st.form("checkout_form"):
        a,b,c=st.columns(3)
        with a:
            airline=st.selectbox("Hãng bay",list(AIRLINES))
            dep_date=st.date_input("Ngày bay",value=date.today())
            dep_time=st.time_input("Giờ khởi hành",time(8,0))
        with b:
            fare_type=st.text_input("Tên loại vé",placeholder="Eco / Economy...")
            flight=st.text_input("Số chuyến bay",placeholder="VN... / VJ...")
            total=st.number_input("Tổng giá phải trả (VND)",min_value=0,step=1000,value=0)
        with c:
            baggage_known=st.checkbox("Đã xác minh số kg hành lý ký gửi bao gồm")
            baggage=st.number_input("Kg hành lý ký gửi",min_value=0,max_value=100,step=1,value=0)
            url=st.text_input("URL nguồn",placeholder="https://...")
        notes=st.text_area("Ghi chú thuế/phí, khuyến mãi, hành lý xách tay, gói vé...",height=70)
        attest=st.checkbox("Tôi xác nhận đây là giá cuối trực tiếp quan sát trên website, không phải giá DEMO/giá 'từ'")
        submitted=st.form_submit_button("💾 Lưu quan sát giá thật",type="primary")
        if submitted:
            if not attest:st.error("Bạn cần xác nhận đã trực tiếp kiểm tra giá thanh toán.")
            elif not (50000 <= total <= 100000000):st.error("Tổng giá vé không hợp lệ.")
            elif not fare_type.strip():st.error("Vui lòng nhập tên loại vé.")
            elif not url.strip().startswith(("https://","http://")):st.error("Vui lòng nhập địa chỉ trang web nguồn hợp lệ.")
            else:
                row={k:"" for k in REAL_COLUMNS}
                row.update(observation_id=str(uuid.uuid4()),
                    recorded_at_vn=datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(timespec="seconds"),
                    source_type="REAL_CHECKOUT",airline=airline,origin="SGN",destination="HAN",
                    departure_date=dep_date.isoformat(),flight_number=flight.strip(),
                    departure_time=dep_time.strftime("%H:%M"),fare_type=fare_type.strip(),
                    trip_type="One-way",price_type="FINAL_CHECKOUT",price_vnd=int(total),
                    taxes_included="YES",checked_baggage_kg=(str(baggage) if baggage_known else ""),
                    source_url=url.strip(),source_seen_text="Verified by user at booking checkout",notes=notes.strip())
                try:
                    write_checkout(row)
                    st.success("Đã lưu quan sát giá thực tế vào real_data/verified_checkout_prices.csv")
                except Exception as exc:st.error(f"Không thể ghi file: {exc}")
    st.markdown("<div class='section-title'>Dữ liệu giá thanh toán đã lưu</div>",unsafe_allow_html=True)
    ck_upload=st.file_uploader("Hoặc tải file verified_checkout_prices.csv để xem (không ghi đè)",type=["csv"],key="checkout_upload")
    checkout_df,checkout_info,checkout_origin=real_from_source(REAL_CHECKOUT,ck_upload,"FINAL_CHECKOUT")
    st.caption("Đang đọc: "+checkout_origin)
    show_quality(checkout_info)
    if checkout_df.empty:st.info("Chưa có quan sát giá thanh toán thực tế. Hãy ghi nhận ít nhất một giá từ website hãng.")
    else:
        metrics(checkout_df)
        filtered_checkout=filter_data(checkout_df,key="checkout")
        display_table(filtered_checkout,key="gia_thanh_toan")
        matched=matched_checkout(checkout_df)
        if not matched.empty:
            st.markdown("<div class='section-title'>Các cặp cùng ngày và cùng khối lượng hành lý ký gửi</div>",unsafe_allow_html=True)
            st.dataframe(matched,hide_index=True,use_container_width=True)
            st.warning("Đây là so sánh mô tả sơ bộ. Chính sách đổi vé, hành lý xách tay, hoàn vé và các dịch vụ khác vẫn có thể khác nhau.")
        else:
            st.info("Chưa có đủ hai hãng với cùng ngày bay và cùng số kg hành lý đã xác minh để ghép cặp.")

with tab_demo:
    st.markdown("<div class='section-title'>Chế độ thử nghiệm với dữ liệu mô phỏng</div>",unsafe_allow_html=True)
    st.warning("**DEMO KHÔNG PHẢI GIÁ THẬT.** Toàn bộ giá trong phần này do thuật toán tạo ra để kiểm tra hệ thống. Không sử dụng DEMO làm kết luận về thị trường.")
    dates=st.slider("Số ngày bay mô phỏng",min_value=1,max_value=60,value=28)
    if st.button("▶️ Chạy lại DEMO và biểu đồ",type="primary"):
        try:
            import compare_airfares
            with st.spinner("Đang tạo dữ liệu và biểu đồ..."):
                logs=io.StringIO()
                with contextlib.redirect_stdout(logs):
                    path=compare_airfares.demo(dates=int(dates))
                    clean=compare_airfares.clean(path)
                    compare_airfares.analyze(clean)
            st.success("Đã chạy DEMO thành công.\n"+logs.getvalue().splitlines()[-1])
        except Exception as exc:st.error(f"Lỗi khi chạy DEMO: {exc}")
    if not DEMO_CLEAN.exists():
        st.info("Chưa có dữ liệu DEMO. Nhấn Chạy lại DEMO.")
    else:
        try:
            demo=pd.read_csv(DEMO_CLEAN)
            if demo.empty:st.info("File DEMO đang rỗng.")
            else:
                a,b,c=st.columns(3)
                a.metric("Số bản ghi DEMO",f"{len(demo):,}")
                b.metric("Vietnam Airlines",f"{(demo.airline=='Vietnam Airlines').sum():,}")
                c.metric("Vietjet Air",f"{(demo.airline=='Vietjet Air').sum():,}")
                fig=px.bar(demo.groupby("airline",as_index=False).total_price_vnd.mean(),
                    x="airline",y="total_price_vnd",color="airline",
                    color_discrete_map={"Vietnam Airlines":"#143E7A","Vietjet Air":"#F97335"},
                    title="Giá trung bình DEMO (mô phỏng, không phải giá thật)",
                    labels={"airline":"Hãng","total_price_vnd":"VND"})
                fig.update_layout(template="plotly_white",showlegend=False,height=370)
                st.plotly_chart(fig,use_container_width=True)
                charts=[("chart_02_booking_lead.png","Biến động theo thời điểm đặt"),
                        ("chart_03_weekday.png","Theo thứ trong tuần"),
                        ("chart_04_time_band.png","Theo khung giờ bay")]
                for index in range(0,len(charts),2):
                    columns=st.columns(2)
                    for col,(filename,title) in zip(columns,charts[index:index+2]):
                        if (DEMO_CHARTS/filename).exists():
                            col.image(str(DEMO_CHARTS/filename),caption=title,use_container_width=True)
                st.dataframe(demo.head(150),hide_index=True,use_container_width=True)
                st.download_button("Tải đầy đủ dữ liệu DEMO (CSV)",demo.to_csv(index=False).encode("utf-8-sig"),
                    file_name="demo_sgn_han.csv",mime="text/csv")
        except Exception as exc:st.error(f"Không thể mở dữ liệu DEMO: {exc}")

with tab_collect:
    st.markdown("<div class='section-title'>Thử thu thập giá công bố tự động</div>",unsafe_allow_html=True)
    st.write("Chức năng sử dụng `collect_real_fares.py public` đã có trong đồ án. Nó cố gắng đọc mức giá 'từ' công khai trên hai website.")
    st.warning("Website Vietjet có thể tải dữ liệu động hoặc thay đổi cấu trúc. Crawler từng trả về 0 bản ghi Vietjet trong khi có 2 bản ghi Vietnam Airlines. Nút dưới đây **không bảo đảm** thu thập được dữ liệu mới.")
    if st.button("🌐 Thử thu thập từ hai hãng",type="secondary"):
        try:
            import collect_real_fares
            buffer=io.StringIO()
            with st.spinner("Đang truy cập trang giá công bố..."):
                with contextlib.redirect_stdout(buffer):
                    collect_real_fares.public()
            st.code(buffer.getvalue(),language="text")
            st.info("Quay lại tab 'Dữ liệu thật' để tải lại bảng. Dữ liệu lịch sử và giá mới có thể bị lặp.")
        except Exception as exc:
            st.error(f"Không thể thu thập: {exc}")
    st.write("**Cách chắc chắn hơn:** nhập giá thanh toán thật đã xác minh tại tab 'Giá thanh toán thật'.")

with tab_about:
    st.markdown("### Hướng dẫn chạy trong VS Code")
    st.code("cd ~/Desktop/do_an_so_sanh_ve_VNA_Vietjet\npython3 -m pip install -r requirements_web.txt\npython3 -m streamlit run app.py",language="bash")
    st.markdown("1. Copy `app.py`, `fare_logic.py` và `requirements_web.txt` vào thư mục đồ án hiện tại.\n"
                "2. Giữ nguyên hai file `compare_airfares.py`, `collect_real_fares.py` và thư mục `real_data` trên máy.\n"
                "3. Truy cập `http://localhost:8501` khi Terminal hiển thị Streamlit đang chạy.\n"
                "4. Tab **Dữ liệu thật** đọc dữ liệu bạn đã thu thập, tab **DEMO** chạy dữ liệu mô phỏng riêng.\n"
                "5. Nếu không có CSV trong `real_data`, tải CSV lên ngay trên trang.")
    st.markdown("### Ý nghĩa các loại giá")
    st.table(pd.DataFrame([
        ["ADVERTISED_FROM","Giá công bố từ", "Không phải tổng thanh toán, có thể thiếu phụ phí"],
        ["FINAL_CHECKOUT","Giá xác minh tại bước checkout", "Dùng cho phân tích sơ bộ nếu thống nhất điều kiện"],
        ["DEMO","Giá mô phỏng", "Chỉ kiểm thử hệ thống, không đại diện thị trường"],
    ],columns=["price_type","Ý nghĩa","Được phép kết luận?"]))
    st.caption("Ảnh minh họa và bảng trong dự án không thay cho giá bán thời gian thực. Nguồn dữ liệu phải được kiểm tra trước mỗi lần nghiên cứu.")
