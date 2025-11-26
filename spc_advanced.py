import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import numpy as np
from scipy import stats
import os

# --- AYARLAR ---
SABIT_DOSYA_ADI = "SPC.xlsx"
LOGO_DOSYA_ADI = "logo.png"
SIRKET_ISMI = "MALHOTRA KABLO" 

# --- Sayfa Konfigürasyonu ---
st.set_page_config(page_title="SPC - Malhotra Kablo", layout="wide", page_icon="🏭")

# ==========================================
# --- GELİŞMİŞ CSS ---
# ==========================================
st.markdown("""
    <style>
    .stApp { background: linear-gradient(to bottom, #f8f9fa, #e9ecef); }
    .stButton>button { width: 100%; border-radius: 8px; height: 3em; font-weight: bold; box-shadow: 0 2px 5px rgba(0,0,0,0.1); transition: all 0.3s ease; }
    .stButton>button:hover { box-shadow: 0 5px 10px rgba(0,0,0,0.2); transform: translateY(-2px); }
    .metric-card { background-color: #ffffff; padding: 15px; border-radius: 12px; border-left: 5px solid #3498db; box-shadow: 0 4px 6px rgba(0,0,0,0.05); }
    
    .landing-logo-container img { border-radius: 20px; box-shadow: 0 10px 25px rgba(0,0,0,0.15); margin-bottom: 20px; }
    .landing-subtitle { font-size: 1.8em !important; font-weight: 500; color: #2c3e50; text-align: center; margin-top: 0px; margin-bottom: 40px; }
    .enter-button-container { display: flex; justify-content: center; align-items: center; padding: 20px; }
    
    /* Yorum Alanı Stili */
    .report-box { background-color: #eaf2f8; padding: 20px; border-radius: 10px; border: 1px solid #a9cce3; margin-bottom: 20px; }
    .report-title { color: #2980b9; font-weight: bold; font-size: 1.2em; display: flex; align-items: center; }
    </style>
    """, unsafe_allow_html=True)

# --- Session State ---
if 'entered_site' not in st.session_state: st.session_state.entered_site = False
if 'page' not in st.session_state: st.session_state.page = 'dashboard'
if 'selected_product' not in st.session_state: st.session_state.selected_product = None

# --- Yardımcı Fonksiyonlar ---
def enter_site(): st.session_state.entered_site = True; st.rerun()
def go_to_detail(product_name): st.session_state.selected_product = product_name; st.session_state.page = 'detail'
def go_to_dashboard(): st.session_state.page = 'dashboard'; st.session_state.selected_product = None

def generate_smart_report(mean, sigma, cpk, data, ucl, lcl, usl, lsl):
    """Verileri analiz edip detaylı Türkçe yorum yazar (NÖTR DİL)."""
    report = []
    
    # 1. Kontrol Limit Analizi (Stabilite)
    outliers_control = data[(data > ucl) | (data < lcl)]
    if len(outliers_control) > 0:
        report.append(f"ℹ️ **Süreç Değişkenliği:** Toplam **{len(outliers_control)}** adet nokta, istatistiksel kontrol limitlerinin (UCL/LCL) dışında seyrediyor. Özel neden kaynaklı değişkenlik incelenebilir.")
    else:
        report.append("✅ **Süreç Stabil:** Ölçümler istatistiksel kontrol limitleri (UCL/LCL) içerisinde seyrediyor.")

    # 2. Tolerans Analizi (Müşteri Limiti)
    defective_count = 0
    if usl is not None:
        defective_count += len(data[data > usl])
    if lsl is not None:
        defective_count += len(data[data < lsl])
        
    if defective_count > 0:
        report.append(f"⚠️ **Tolerans Dışı Veri:** **{defective_count}** adet ölçüm, belirlenen tolerans aralığının (USL/LSL) dışında kalmaktadır.")
    else:
        report.append("✅ **Tolerans Uyumu:** Tüm ölçümler belirlenen spesifikasyonlara (USL/LSL) uygundur.")

    # 3. Yeterlilik Analizi (Cpk)
    if cpk is not None:
        if cpk < 1.00:
            report.append(f"📉 **Süreç Yeterliliği (Cpk: {cpk:.2f}):** Cpk değeri 1.00'in altında. Süreç dağılımı tolerans aralığına göre geniştir.")
        elif cpk < 1.33:
            report.append(f"📊 **Süreç Yeterliliği (Cpk: {cpk:.2f}):** Cpk değeri kabul edilebilir sınırlar (1.00 - 1.33) arasındadır.")
        else:
            report.append(f"📈 **Yüksek Yeterlilik (Cpk: {cpk:.2f}):** Cpk değeri 1.33 üzerindedir. Süreç yeteneği yüksektir.")
    
    return report

# ==========================================
# 1. GİRİŞ EKRANI
# ==========================================
if not st.session_state.entered_site:
    for _ in range(5): st.write("")
    col_spacer1, col_content, col_spacer2 = st.columns([1, 2, 1])
    with col_content:
        if os.path.exists(LOGO_DOSYA_ADI):
            st.markdown('<div class="landing-logo-container">', unsafe_allow_html=True)
            st.image(LOGO_DOSYA_ADI, use_container_width=True) 
            st.markdown('</div>', unsafe_allow_html=True)
        else:
            st.markdown("<h1 style='text-align: center; font-size: 100px;'>🏭</h1>", unsafe_allow_html=True)

        st.markdown("<h3 class='landing-subtitle'>İstatistiksel Süreç Kontrol (SPC) Sistemi</h3>", unsafe_allow_html=True)
        
        st.markdown('<div class="enter-button-container">', unsafe_allow_html=True)
        if st.button("Sisteme Giriş Yap 🚀", type="primary", use_container_width=True):
            enter_site()
        st.markdown('</div>', unsafe_allow_html=True)
    for _ in range(5): st.write("")
    st.stop()

# ==========================================
# 2. ANA PROGRAM
# ==========================================
st.sidebar.title(f"🎛️ {SIRKET_ISMI}") 

df = None
if os.path.exists(SABIT_DOSYA_ADI):
    try:
        df = pd.read_excel(SABIT_DOSYA_ADI)
        if st.sidebar.button("🔄 Verileri Yenile"): st.cache_data.clear(); st.rerun()
    except Exception as e: st.sidebar.error(f"Hata: {e}")
if df is None:
    uploaded_file = st.sidebar.file_uploader("Dosya Yükle", type=["xlsx", "csv"])
    if uploaded_file: df = pd.read_excel(uploaded_file) if uploaded_file.name.endswith('.xlsx') else pd.read_csv(uploaded_file)
if df is None: st.info("Veri bekleniyor..."); st.stop()

col_date, col_val, col_group = 'TARİH', 'KALİTE ÖLÇÜLEN DİRENÇ', 'KESİT'
st.sidebar.markdown("---"); st.sidebar.header("📅 Tarih Filtresi")
if col_date in df.columns:
    df[col_date] = pd.to_datetime(df[col_date])
    min_d, max_d = df[col_date].min().date(), df[col_date].max().date()
    dates = st.sidebar.date_input("Aralık:", value=(min_d, max_d), min_value=min_d, max_value=max_d)
    df_filtered = df[(df[col_date].dt.date >= dates[0]) & (df[col_date].dt.date <= dates[1])].copy() if isinstance(dates, tuple) and len(dates) == 2 else df.copy()
else: df_filtered = df.copy()
if len(df_filtered) == 0: st.error("Seçilen tarihte veri yok."); st.stop()

if st.session_state.page == 'dashboard':
    c_head1, c_head2 = st.columns([3,1])
    with c_head1: st.title("Genel Bakış")
    with c_head2: st.write(""); st.write(""); st.caption(f"📅 {dates[0]} / {dates[1]}")
    if col_group in df_filtered.columns:
        products = df_filtered[col_group].unique()
        cols = st.columns(3)
        for i, p in enumerate(products):
            sub_df = df_filtered[df_filtered[col_group] == p]
            if len(sub_df) > 1:
                mean = sub_df[col_val].mean()
                with cols[i % 3]:
                    with st.container():
                        st.markdown(f"### 📦 {p}")
                        st.write(f"Ort: **{mean:.3f}** | Adet: **{len(sub_df)}**")
                        if st.button("🔎 İncele", key=p): go_to_detail(p)
                        st.markdown("---")

elif st.session_state.page == 'detail':
    if st.button("⬅️ Listeye Dön"): go_to_dashboard(); st.rerun()
    sel_prod = st.session_state.selected_product
    st.title(f"Detay: {sel_prod}")
    sub_df = df_filtered[df_filtered[col_group] == sel_prod].copy()
    data = sub_df[col_val]
    
    if len(data) < 2: 
        st.warning("Yetersiz veri.")
    else:
        # İstatistikler
        mean_x = data.mean(); sigma_est = data.diff().abs().mean() / 1.128
        ucl, lcl = mean_x + 3*sigma_est, mean_x - 3*sigma_est
        
        # --- EĞİTİM BÖLÜMÜ (SÖZLÜK) ---
        with st.expander("📚 SPC Sözlüğü (Tıkla ve Öğren)"):
            st.markdown("""
            | Terim | Anlamı |
            | :--- | :--- |
            | **USL / LSL** | (Müşteri Limiti) Spesifikasyon sınırları. |
            | **UCL / LCL** | (Proses Limiti) İstatistiksel doğal sınırlar. |
            | **Cpk** | Süreç Yeterlilik İndeksi. |
            """)

        # --- TOLERANS AYARLARI ---
        st.sidebar.markdown("---")
        st.sidebar.header("🛠️ Tolerans Ayarları")
        
        use_usl = st.sidebar.checkbox("Üst Limit (USL) Kullan", value=True)
        usl = None
        if use_usl: usl = st.sidebar.number_input("USL Değeri", value=float(mean_x + 4*sigma_est))
            
        use_lsl = st.sidebar.checkbox("Alt Limit (LSL) Kullan", value=False)
        lsl = None
        if use_lsl: lsl = st.sidebar.number_input("LSL Değeri", value=float(mean_x - 4*sigma_est))
            
        # Cpk Hesaplama
        cpk = None
        if use_usl and use_lsl:
            cpu = (usl - mean_x) / (3 * sigma_est)
            cpl = (mean_x - lsl) / (3 * sigma_est)
            cpk = min(cpu, cpl)
        elif use_usl: cpk = (usl - mean_x) / (3 * sigma_est)
        elif use_lsl: cpk = (mean_x - lsl) / (3 * sigma_est)
        
        # --- GRAFİK ALANI ---
        st.write("")
        t1, t2 = st.tabs(["Kontrol Grafiği", "Histogram"])
        with t1:
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=sub_df[col_date], y=data, mode='lines+markers', name='Ölçüm'))
            fig.add_hline(y=ucl, line_dash='dash', line_color='red', annotation_text="UCL")
            fig.add_hline(y=lcl, line_dash='dash', line_color='red', annotation_text="LCL")
            fig.add_hline(y=mean_x, line_color='green', annotation_text="Ortalama")
            
            # Sadece Temiz Çizgiler (Boyama Yok)
            if usl is not None: 
                fig.add_hline(y=usl, line_color='orange', line_width=2, annotation_text="USL")
            if lsl is not None: 
                fig.add_hline(y=lsl, line_color='orange', line_width=2, annotation_text="LSL")
                
            outliers = data[(data > ucl) | (data < lcl)]
            if not outliers.empty: fig.add_trace(go.Scatter(x=sub_df.loc[outliers.index, col_date], y=outliers, mode='markers', marker=dict(color='red', size=10), name='Limit Dışı'))
            
            fig.update_layout(template="plotly_white", margin=dict(l=20, r=20, t=30, b=20), height=500)
            st.plotly_chart(fig, use_container_width=True)

        # --- AKILLI YORUMLAYICI (REPORT BOX) ---
        report_lines = generate_smart_report(mean_x, sigma_est, cpk, data, ucl, lcl, usl, lsl)
        
        st.markdown('<div class="report-box">', unsafe_allow_html=True)
        st.markdown('<div class="report-title">📝 Süreç Analiz Notları</div>', unsafe_allow_html=True)
        for line in report_lines:
            st.markdown(f"- {line}")
        st.markdown('</div>', unsafe_allow_html=True)

        # KPI KARTLARI
        k1, k2, k3, k4 = st.columns(4)
        with k1: st.markdown('<div class="metric-card">', unsafe_allow_html=True); st.metric("Ortalama", f"{mean_x:.3f}"); st.markdown('</div>', unsafe_allow_html=True)
        with k2: st.markdown('<div class="metric-card">', unsafe_allow_html=True); st.metric("Sigma", f"{sigma_est:.4f}"); st.markdown('</div>', unsafe_allow_html=True)
        with k3: 
            cpk_str = f"{cpk:.2f}" if cpk is not None else "-"
            st.markdown('<div class="metric-card">', unsafe_allow_html=True); st.metric("Cpk", cpk_str); st.markdown('</div>', unsafe_allow_html=True)
        with k4: st.markdown('<div class="metric-card">', unsafe_allow_html=True); st.metric("Limitler", f"{lcl:.2f} - {ucl:.2f}"); st.markdown('</div>', unsafe_allow_html=True)

        with t2:
            fig_h = px.histogram(sub_df, x=col_val, nbins=20, opacity=0.7)
            if len(data) > 5 and sigma_est > 0:
                x_r = np.linspace(data.min(), data.max(), 100); pdf = stats.norm.pdf(x_r, mean_x, sigma_est); scale = len(data)*(data.max()-data.min())/20
                fig_h.add_trace(go.Scatter(x=x_r, y=pdf*scale, mode='lines', line=dict(color='red'), name="Normal Dağılım"))
            if usl is not None: fig_h.add_vline(x=usl, line_color='orange', annotation_text="USL")
            if lsl is not None: fig_h.add_vline(x=lsl, line_color='orange', annotation_text="LSL")
            fig_h.update_layout(template="plotly_white", margin=dict(l=20, r=20, t=30, b=20)); st.plotly_chart(fig_h, use_container_width=True)