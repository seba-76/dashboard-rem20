""" cargar comandos """
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st

# configurar pagina de Streamlit y nombres de meses """
st.set_page_config(page_title="Dashboard REM20", page_icon="🏥", layout="wide")
MESES = {1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr", 5: "May", 6: "Jun",
         7: "Jul", 8: "Ago", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dic"}

# cargar CSV limpio en cache y clasificar camas """
@st.cache_data
def cargar_datos():
    df = pd.read_csv("rem20_limpio.zip", compression="zip")
    df[["PERIODO", "MES"]] = df[["PERIODO", "MES"]].apply(pd.to_numeric, errors="coerce").astype("Int64")
    claves = ("larga estad", "mediana estad", "psiquiatr", "forense", "crónic", "cronic")
    df["TIPO_CAMA"] = df["AREA_FUNCIONAL"].apply(
        lambda a: "Larga Estadía / Psiquiatría" if any(k in str(a).lower() for k in claves) else "Camas Agudas / Generales"
    )
    return df

#funcion para calcular indicadores ponderados reales """
def agregar_indicadores(df_in, cols):
    agg = df_in.groupby(cols, as_index=False).agg(
        DIAS_CAMAS_OCUPADAS=("DIAS_CAMAS_OCUPADAS", "sum"),
        DIAS_CAMAS_DISPONIBLES=("DIAS_CAMAS_DISPONIBLES", "sum"),
        DIAS_ESTADA=("DIAS_ESTADA", "sum"),
        TOTAL_EGRESOS=("NUMERO_EGRESOS", "sum"),
        EGRESOS_FALLECIDOS=("EGRESOS_FALLECIDOS", "sum"),
    )
    d_disp = agg["DIAS_CAMAS_DISPONIBLES"].replace(0, np.nan)
    egr = agg["TOTAL_EGRESOS"].replace(0, np.nan)
    agg["INDICE_OCUPACIONAL"] = (agg["DIAS_CAMAS_OCUPADAS"] / d_disp * 100).round(2)
    agg["PROMEDIO_DIAS_ESTADA"] = (agg["DIAS_ESTADA"] / egr).round(2)
    agg["LETALIDAD"] = (agg["EGRESOS_FALLECIDOS"] / egr * 100).round(2)
    agg["INDICE_ROTACION"] = (agg["TOTAL_EGRESOS"] / (d_disp / 365.0)).round(2)
    agg["TOTAL_EGRESOS"] = agg["TOTAL_EGRESOS"].round(0)
    return agg

# cargar datos y mostrar titulo principal """
df = cargar_datos()
st.title("🏥 Dashboard de Indicadores Hospitalarios (REM20 - DEIS)")
st.markdown("Indicadores **ponderados (reales)** obtenidos desde la API REST de **datos.gob.cl**.")

#crear filtros interactivos en barra lateral """
st.sidebar.header("🔎 Filtros")
anios = sorted(df["PERIODO"].dropna().astype(int).unique())
anios_sel = st.sidebar.multiselect("Año(s)", anios, default=anios[-2:])
tipos = sorted(df["TIPO_CAMA"].dropna().unique())
tipo_sel = st.sidebar.multiselect("Tipo de Cama", tipos, default=tipos)
sss_sel = st.sidebar.multiselect("Servicio de Salud (opcional)", sorted(df["GLOSA_SSS"].dropna().unique()))
areas_disp = df[df["TIPO_CAMA"].isin(tipo_sel)]["AREA_FUNCIONAL"].dropna().unique() if tipo_sel else df["AREA_FUNCIONAL"].dropna().unique()
area_sel = st.sidebar.multiselect("Área Funcional (opcional)", sorted(areas_disp))
if st.sidebar.button("Limpiar / Ver todo"):
    st.rerun()

# aplicar filtros al dataframe """
df_f = df.copy()
if anios_sel: df_f = df_f[df_f["PERIODO"].isin(anios_sel)]
if tipo_sel: df_f = df_f[df_f["TIPO_CAMA"].isin(tipo_sel)]
if sss_sel: df_f = df_f[df_f["GLOSA_SSS"].isin(sss_sel)]
if area_sel: df_f = df_f[df_f["AREA_FUNCIONAL"].isin(area_sel)]
if df_f.empty:
    st.warning("No hay datos para los filtros seleccionados.")
    st.stop()

# mostrar tarjetas KPI superiores """
d_disp, egr = df_f["DIAS_CAMAS_DISPONIBLES"].sum(), df_f["NUMERO_EGRESOS"].sum()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Índice Ocupacional Real", f"{df_f['DIAS_CAMAS_OCUPADAS'].sum()/d_disp*100:.2f}%" if d_disp > 0 else "N/D")
c2.metric("Promedio Días Estada", f"{df_f['DIAS_ESTADA'].sum()/egr:.2f} días" if egr > 0 else "N/D")
c3.metric("Letalidad Real", f"{df_f['EGRESOS_FALLECIDOS'].sum()/egr*100:.2f}%" if egr > 0 else "N/D")
c4.metric("Total de Egresos", f"{egr:,.0f}")
st.markdown("---")

# crear pestañas del dashboard """
tab1, tab2, tab3, tab4 = st.tabs([
    "🏥 Por Servicio de Salud", "📅 Estacionalidad Mensual",
    "🛏️ Agudas vs. Larga Estadía", "📄 Datos y Descarga"
])

# pestaña 1: grafico y tabla por Servicio de Salud """
with tab1:
    kpi_sss = agregar_indicadores(df_f, ["GLOSA_SSS"]).sort_values("INDICE_OCUPACIONAL", ascending=False)

    top = kpi_sss.head(15).sort_values("INDICE_OCUPACIONAL")
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.barh(top["GLOSA_SSS"], top["INDICE_OCUPACIONAL"], color="#1f77b4")
    ax.set(title="Top 15 SSS - Ocupación Real (%)", xlabel="%")
    ax.grid(axis="x", linestyle="--", alpha=0.5)
    plt.tight_layout()
    st.pyplot(fig)
    plt.close(fig)

    st.dataframe(
        kpi_sss[[
            "GLOSA_SSS", "INDICE_OCUPACIONAL", "PROMEDIO_DIAS_ESTADA",
            "LETALIDAD", "INDICE_ROTACION", "TOTAL_EGRESOS"
        ]],
        use_container_width=True,
        hide_index=True,
    )

#pestaña 2: estacionalidad mensual por año """
with tab2:
    estac = agregar_indicadores(df_f, ["PERIODO", "MES"]).sort_values(["PERIODO", "MES"])
    estac["MES_NOMBRE"] = estac["MES"].map(MESES)
    fig, ax = plt.subplots(figsize=(10, 4.5))
    for anio, g in estac.groupby("PERIODO"):
        ax.plot(g["MES"], g["INDICE_OCUPACIONAL"], marker="o", label=str(int(anio)))
    ax.set(xlabel="Mes", ylabel="Ocupación Real (%)")
    ax.set_xticks(range(1, 13)); ax.set_xticklabels(list(MESES.values()))
    ax.legend(title="Año", bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=8)
    ax.grid(True, linestyle="--", alpha=0.5)
    st.pyplot(fig); plt.close(fig)
    st.dataframe(estac[["PERIODO", "MES", "MES_NOMBRE", "INDICE_OCUPACIONAL", "PROMEDIO_DIAS_ESTADA", "LETALIDAD", "TOTAL_EGRESOS"]], use_container_width=True, hide_index=True)

# pestaña 3: comparativa agudas vs larga estadia """
with tab3:
    comp = agregar_indicadores(df_f, ["PERIODO", "TIPO_CAMA"]).sort_values(["PERIODO", "TIPO_CAMA"])
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    for tipo, g in comp.groupby("TIPO_CAMA"):
        axes[0].plot(g["PERIODO"], g["PROMEDIO_DIAS_ESTADA"], marker="o", label=tipo)
        axes[1].plot(g["PERIODO"], g["INDICE_ROTACION"], marker="o", label=tipo)
    axes[0].set(title="Días de Estada Real", xlabel="Año", ylabel="Días")
    axes[1].set(title="Rotación Real", xlabel="Año", ylabel="Egresos/cama")
    for a in axes: a.grid(True, linestyle="--", alpha=0.5); a.legend(fontsize=8)
    st.pyplot(fig); plt.close(fig)
    st.dataframe(agregar_indicadores(df_f, ["PERIODO", "GLOSA_SSS", "TIPO_CAMA", "AREA_FUNCIONAL"])[["PERIODO", "GLOSA_SSS", "TIPO_CAMA", "AREA_FUNCIONAL", "INDICE_OCUPACIONAL", "PROMEDIO_DIAS_ESTADA", "LETALIDAD", "INDICE_ROTACION", "TOTAL_EGRESOS"]], use_container_width=True, hide_index=True)

# pestaña 4: vista previa y descarga CSV """
with tab4:
    st.caption(f"Mostrando 300 de {len(df_f):,} filas filtradas.")
    st.dataframe(df_f.head(300), use_container_width=True, hide_index=True)
    st.download_button("⬇️ Descargar CSV", df_f.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig"), "rem20_filtrado.csv", "text/csv")

# pestaña 5: resumen de diseño y pruebas de usabilidad """

#permitir abrir la app directamente con python / boton Play """
if __name__ == "__main__":
    import sys
    from streamlit.web import cli as stcli
    from streamlit.runtime.scriptrunner import get_script_run_ctx

    if get_script_run_ctx() is None:
        sys.argv = ["streamlit", "run", __file__]
        sys.exit(stcli.main())
