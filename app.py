import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import calendar

# Configuración de página
st.set_page_config(
    page_title="Cuadro de Mando UCI",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Estilos visuales ejecutivos
st.markdown("""
    <style>
    .main { background-color: #F8FAFC; }
    div[data-testid="metric-container"] {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        padding: 16px 20px;
        border-radius: 10px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }
    h1, h2, h3 { color: #0F172A; font-family: 'Segoe UI', sans-serif; }
    </style>
""", unsafe_allow_html=True)

MAPA_MESES = {
    'ENE': 1, 'FEB': 2, 'MAR': 3, 'ABR': 4, 'MAY': 5, 'JUN': 6,
    'JUL': 7, 'AGO': 8, 'SEP': 9, 'OCT': 10, 'NOV': 11, 'DIC': 12
}
ORDEN_MESES = list(MAPA_MESES.keys())

@st.cache_data
def cargar_datos(archivo):
    # Lee tanto el archivo limpio 'datos_uci.xlsx' como el original si se sube directamente
    xl = pd.ExcelFile(archivo)
    if "DATOS" in xl.sheet_names:
        df = pd.read_excel(archivo, sheet_name="DATOS", header=12)
    else:
        df = pd.read_excel(archivo)
        
    columnas_validas = ['Fecha ingreso', 'Fecha alta', 'Tipo ingreso', 'Estancias', 'Año', 'Mes', 'Categoría']
    df = df[columnas_validas].dropna(subset=['Fecha ingreso', 'Tipo ingreso']).copy()
    
    df['Fecha ingreso'] = pd.to_datetime(df['Fecha ingreso'])
    df['Fecha alta'] = pd.to_datetime(df['Fecha alta'])
    df['Año'] = df['Año'].astype(int)
    df['Estancias'] = pd.to_numeric(df['Estancias'], errors='coerce').fillna(0)
    df['Mes_num'] = df['Mes'].map(MAPA_MESES)
    df['Mes'] = pd.Categorical(df['Mes'], categories=ORDEN_MESES, ordered=True)
    return df

# Encabezado
st.title("🏥 Cuadro de Mando — Actividad Asistencial UCI")
st.markdown("Monitorización ejecutiva de ingresos, estancias, ocupación de boxes y evolución interanual.")

# Carga del archivo
try:
    df = cargar_datos("datos_uci.xlsx")
except Exception:
    archivo_subido = st.sidebar.file_uploader("Sube el archivo Excel de UCI", type=["xlsx"])
    if archivo_subido is not None:
        df = cargar_datos(archivo_subido)
    else:
        st.info("👈 Sube tu archivo `datos_uci.xlsx` en el panel lateral o añádelo al repositorio.")
        st.stop()

# --- PANEL LATERAL DE FILTROS Y PARÁMETROS ---
st.sidebar.header("🎛️ Filtros de Consulta")

años_disp = sorted(df['Año'].unique())
sel_años = st.sidebar.multiselect("Año", options=años_disp, default=años_disp)

meses_disp = [m for m in ORDEN_MESES if m in df['Mes'].unique()]
sel_meses = st.sidebar.multiselect("Mes", options=meses_disp, default=meses_disp)

cat_disp = sorted(df['Categoría'].dropna().unique())
sel_cat = st.sidebar.multiselect("Categoría asistencial", options=cat_disp, default=cat_disp)

tipos_disp = sorted(df[df['Categoría'].isin(sel_cat)]['Tipo ingreso'].unique())
sel_tipos = st.sidebar.multiselect("Motivo / Procedimiento", options=tipos_disp, default=tipos_disp)

st.sidebar.markdown("---")
st.sidebar.header("🛏️ Parámetros de Ocupación")
num_camas = st.sidebar.number_input("Nº de camas (boxes) de la UCI", min_value=1, max_value=30, value=4, step=1)
solo_uci_ocupacion = st.sidebar.checkbox("Calcular ocupación solo con ingresos UCI (excluir estancia 0)", value=False)

# Filtrado principal
df_filtrado = df[
    (df['Año'].isin(sel_años)) &
    (df['Mes'].isin(sel_meses)) &
    (df['Categoría'].isin(sel_cat)) &
    (df['Tipo ingreso'].isin(sel_tipos))
]

if df_filtrado.empty:
    st.warning("No hay registros que coincidan con los filtros seleccionados.")
    st.stop()

# --- CÁLCULO DE KPIs PRINCIPALES ---
total_pacientes = len(df_filtrado)
total_estancias = int(df_filtrado['Estancias'].sum())
estancia_media_global = df_filtrado['Estancias'].mean()

tipos_uci_pura = ['UCI desde Urgencias', 'UCI programado', 'UCI desde planta', 'UCI complicación Quirófano']
df_uci_pura = df_filtrado[df_filtrado['Tipo ingreso'].isin(tipos_uci_pura)]
estancia_media_uci = df_uci_pura['Estancias'].mean() if not df_uci_pura.empty else 0.0

# Cálculo de ocupación media del periodo activo
df_occ_base = df_filtrado[df_filtrado['Estancias'] > 0] if solo_uci_ocupacion else df_filtrado
periodos_activos = df_filtrado[['Año', 'Mes_num']].drop_duplicates()
dias_disponibles_totales = sum(
    calendar.monthrange(int(r['Año']), int(r['Mes_num']))[1] * num_camas
    for _, r in periodos_activos.iterrows()
)
tasa_ocupacion_global = (df_occ_base['Estancias'].sum() / dias_disponibles_totales * 100) if dias_disponibles_totales > 0 else 0

# Variación interanual en meses comparables (Marzo-Diciembre)
df_yoy_base = df[
    (df['Mes'].isin(sel_meses)) &
    (df['Categoría'].isin(sel_cat)) &
    (df['Tipo ingreso'].isin(sel_tipos))
]
meses_2025 = set(df_yoy_base[df_yoy_base['Año'] == 2025]['Mes'].unique())
meses_2026 = set(df_yoy_base[df_yoy_base['Año'] == 2026]['Mes'].unique())
meses_comparables = sorted(list(meses_2025.intersection(meses_2026)), key=lambda x: MAPA_MESES[x])

if meses_comparables:
    pac_25 = len(df_yoy_base[(df_yoy_base['Año'] == 2025) & (df_yoy_base['Mes'].isin(meses_comparables))])
    pac_26 = len(df_yoy_base[(df_yoy_base['Año'] == 2026) & (df_yoy_base['Mes'].isin(meses_comparables))])
    delta_yoy_pct = ((pac_26 - pac_25) / pac_25 * 100) if pac_25 > 0 else 0
    texto_delta = f"{delta_yoy_pct:+.1f}% vs 2025 (meses comp.)"
else:
    texto_delta = None

# Fila de 5 KPIs
col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Total Pacientes / Actos", f"{total_pacientes:,}".replace(",", "."), delta=texto_delta)
col2.metric("Estancias Totales", f"{total_estancias:,}".replace(",", ".") + " días")
col3.metric("Estancia Media Global", f"{estancia_media_global:.2f} días")
col4.metric("Estancia Media UCI Pura", f"{estancia_media_uci:.2f} días")
col5.metric(f"Ocupación Media ({num_camas} camas)", f"{tasa_ocupacion_global:.1f}%")

st.markdown("---")

# --- SECCIÓN 1: EVOLUCIÓN MENSUAL Y TASA DE OCUPACIÓN ---
c1, c2 = st.columns(2)

with c1:
    st.subheader("Evolución Mensual de Pacientes / Actos")
    evolucion = df_filtrado.groupby(['Año', 'Mes'], observed=True).size().reset_index(name='Pacientes')
    evolucion['Año'] = evolucion['Año'].astype(str)
    fig_mes = px.bar(
        evolucion, x='Mes', y='Pacientes', color='Año', barmode='group',
        color_discrete_sequence=['#94A3B8', '#0284C7'],
        text_auto=True
    )
    fig_mes.update_layout(plot_bgcolor='white', xaxis_title="", yaxis_title="Nº de pacientes", legend_title="Año")
    st.plotly_chart(fig_mes, use_container_width=True)

with c2:
    st.subheader(f"Tasa de Ocupación Mensual ({num_camas} camas)")
    occ_mensual = df_occ_base.groupby(['Año', 'Mes', 'Mes_num'], observed=True)['Estancias'].sum().reset_index()
    occ_mensual['Dias_Mes'] = occ_mensual.apply(
        lambda r: calendar.monthrange(int(r['Año']), int(r['Mes_num']))[1], axis=1
    )
    occ_mensual['Ocupacion_Pct'] = (occ_mensual['Estancias'] / (occ_mensual['Dias_Mes'] * num_camas) * 100).round(1)
    occ_mensual['Año'] = occ_mensual['Año'].astype(str)
    
    fig_occ = px.line(
        occ_mensual, x='Mes', y='Ocupacion_Pct', color='Año', markers=True,
        color_discrete_sequence=['#94A3B8', '#0D9488'],
        text='Ocupacion_Pct'
    )
    fig_occ.update_traces(textposition="top center", texttemplate='%{text:.1f}%')
    fig_occ.update_layout(
        plot_bgcolor='white', xaxis_title="", yaxis_title="% Ocupación",
        yaxis_range=[0, max(100, occ_mensual['Ocupacion_Pct'].max() * 1.2 if not occ_mensual.empty else 100)]
    )
    st.plotly_chart(fig_occ, use_container_width=True)

# --- SECCIÓN 2: COMPARATIVA INTERANUAL (2026 vs 2025) ---
st.subheader("📊 Comparativa Interanual Mes a Mes (2026 vs. 2025)")

if meses_comparables:
    comp_pac = df_yoy_base[df_yoy_base['Mes'].isin(meses_comparables)].pivot_table(
        index='Mes', columns='Año', values='Estancias', aggfunc='count', observed=True
    ).reindex(meses_comparables).fillna(0)
    
    comp_est = df_yoy_base[df_yoy_base['Mes'].isin(meses_comparables)].pivot_table(
        index='Mes', columns='Año', values='Estancias', aggfunc='sum', observed=True
    ).reindex(meses_comparables).fillna(0)

    tabla_yoy = pd.DataFrame({
        'Mes': meses_comparables,
        'Pacientes 2025': comp_pac[2025].astype(int).values,
        'Pacientes 2026': comp_pac[2026].astype(int).values,
        'Dif. Pacientes': (comp_pac[2026] - comp_pac[2025]).astype(int).values,
        'Var. Pacientes (%)': np.where(comp_pac[2025] > 0, ((comp_pac[2026] - comp_pac[2025]) / comp_pac[2025] * 100), np.nan),
        'Estancias 2025': comp_est[2025].astype(int).values,
        'Estancias 2026': comp_est[2026].astype(int).values,
        'Var. Estancias (%)': np.where(comp_est[2025] > 0, ((comp_est[2026] - comp_est[2025]) / comp_est[2025] * 100), np.nan)
    })

    cy1, cy2 = st.columns((1.2, 1.3))
    with cy1:
        tabla_yoy['Color'] = np.where(tabla_yoy['Var. Pacientes (%)'] >= 0, '#0284C7', '#EF4444')
        fig_yoy = go.Figure(go.Bar(
            x=tabla_yoy['Mes'],
            y=tabla_yoy['Var. Pacientes (%)'],
            marker_color=tabla_yoy['Color'],
            text=tabla_yoy['Var. Pacientes (%)'].apply(lambda v: f"{v:+.1f}%" if pd.notna(v) else "N/A"),
            textposition='outside'
        ))
        fig_yoy.add_hline(y=0, line_dash="dash", line_color="#64748B")
        fig_yoy.update_layout(
            title="Variación % de Pacientes (2026 vs 2025)",
            plot_bgcolor='white', xaxis_title="", yaxis_title="% Variación",
            yaxis_range=[
                min(-30, tabla_yoy['Var. Pacientes (%)'].min() * 1.25),
                max(30, tabla_yoy['Var. Pacientes (%)'].max() * 1.25)
            ]
        )
        st.plotly_chart(fig_yoy, use_container_width=True)

    with cy2:
        st.markdown("**Detalle Interanual por Mes Comparable**")
        tabla_mostrar = tabla_yoy.drop(columns=['Color']).copy()
        tabla_mostrar['Var. Pacientes (%)'] = tabla_mostrar['Var. Pacientes (%)'].apply(lambda x: f"{x:+.1f}%" if pd.notna(x) else "—")
        tabla_mostrar['Var. Estancias (%)'] = tabla_mostrar['Var. Estancias (%)'].apply(lambda x: f"{x:+.1f}%" if pd.notna(x) else "—")
        st.dataframe(tabla_mostrar, use_container_width=True, hide_index=True)
else:
    st.info("Selecciona meses comunes entre 2025 y 2026 (Marzo a Diciembre) para visualizar la comparativa interanual.")

st.markdown("---")

# --- SECCIÓN 3: DISTRIBUCIÓN CLÍNICA Y PROCEDIMIENTOS ---
c3, c4 = st.columns((1, 1.4))

with c3:
    st.subheader("Distribución por Categoría")
    cat_df = df_filtrado['Categoría'].value_counts().reset_index()
    cat_df.columns = ['Categoría', 'Pacientes']
    fig_cat = px.pie(
        cat_df, names='Categoría', values='Pacientes', hole=0.45,
        color_discrete_sequence=['#0284C7', '#0D9488', '#6366F1', '#F59E0B']
    )
    fig_cat.update_traces(textposition='inside', textinfo='percent+label')
    fig_cat.update_layout(showlegend=False)
    st.plotly_chart(fig_cat, use_container_width=True)

with c4:
    st.subheader("Volumen por Motivo / Procedimiento")
    tipo_df = df_filtrado['Tipo ingreso'].value_counts().reset_index()
    tipo_df.columns = ['Tipo ingreso', 'Pacientes']
    fig_tipo = px.bar(
        tipo_df.sort_values('Pacientes', ascending=True),
        x='Pacientes', y='Tipo ingreso', orientation='h',
        color_discrete_sequence=['#0F766E'], text_auto=True
    )
    fig_tipo.update_layout(plot_bgcolor='white', xaxis_title="Nº de pacientes", yaxis_title="")
    st.plotly_chart(fig_tipo, use_container_width=True)

# --- TABLA RESUMEN FINAL ---
st.subheader("📋 Resumen Detallado por Motivo y Categoría")
resumen = df_filtrado.groupby(['Categoría', 'Tipo ingreso'], observed=True).agg(
    Pacientes=('Estancias', 'count'),
    Estancias_Totales=('Estancias', 'sum'),
    Estancia_Media=('Estancias', 'mean'),
    Estancia_Maxima=('Estancias', 'max')
).reset_index().sort_values('Pacientes', ascending=False)

resumen['Estancia_Media'] = resumen['Estancia_Media'].round(2)
st.dataframe(resumen, use_container_width=True, hide_index=True)