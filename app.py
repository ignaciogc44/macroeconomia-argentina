import json
from html import escape
from pathlib import Path
from textwrap import wrap

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analisis import GRUPOS_IPC, IPC_CSV, magnitudes, relativos, saldos_comparables
from catalogo import ACTIVIDAD, CAMBIO, CREDITO, DINERO, EXTERNO, FISCAL, FRECUENCIAS, PRECIOS, REM, SERIES, TASAS, TEMAS, Serie
from datos import SNAPSHOT
from rem import CONJUNTO, TIPOS, TOP, VARIABLES, con_error, reales
from sectores import EMAE_SECTORES

st.set_page_config(page_title="Macroeconomía Argentina", page_icon="📈", layout="wide")
st.html(Path(__file__).with_name("editorial.css"))

MESES = "ene feb mar abr may jun jul ago sep oct nov dic".split()
ACCENT = "#f34b18"
INK = "#171c23"
PERIODOS_GRAFICO = {"6 meses": 6, "1 año": 12, "3 años": 36, "5 años": 60, "Histórico": None}
NAV_LABELS = {
    PRECIOS: "Precios", CAMBIO: "Cambio y reservas", TASAS: "Tasas", DINERO: "Dinero y depósitos",
    CREDITO: "Crédito", ACTIVIDAD: "Actividad y empleo", EXTERNO: "Comercio exterior",
    FISCAL: "Finanzas públicas",
}
ICONOS = {
    "grafico": '<path d="M3 3v18h18M7 15l4-5 4 3 6-7M17 6h4v4"/>',
    "calendario": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4M17 3v4M3 11h18M7 15h3M14 15h3"/>',
    "tabla": '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M3 15h18M9 9v12"/>',
    "porcentaje": '<path d="m5 19 14-14"/><circle cx="7" cy="7" r="3"/><circle cx="17" cy="17" r="3"/>',
    "dolar": '<path d="M12 2v20M17 6H9a3 3 0 1 0 0 6h6a3 3 0 1 1 0 6H7"/>',
    "banco": '<path d="m3 9 9-5 9 5H3Zm2 3v5m5-5v5m4-5v5m5-5v5M3 20h18"/>',
    "actividad": '<path d="M3 12h4l3-7 4 14 3-7h4"/>',
}



def icono(nombre):
    return (f'<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            f'{ICONOS[nombre]}</svg>')


def encabezado(titulo, nota, icono_nombre="grafico"):
    st.markdown(f'<div class="chart-heading"><span class="chart-icon">{icono(icono_nombre)}</span>'
                f'<h2>{escape(titulo)}</h2></div><div class="chart-note">{escape(nota)}</div>',
                unsafe_allow_html=True)


def etiqueta_tabla():
    st.markdown(f'<div class="table-label">{icono("tabla")} Datos del gráfico</div>', unsafe_allow_html=True)


def mes(fecha):
    return f"{MESES[fecha.month - 1]} {fecha.year}"


def numero(valor, decimales=1):
    return f"{valor:,.{decimales}f}".translate(str.maketrans(",.", ".,"))


@st.cache_data(show_spinner=False)
def cargar(_ruta, modificacion):
    datos = json.loads(_ruta.read_text(encoding="utf-8"))
    series = {clave: pd.DataFrame(filas, columns=["fecha", "valor"]).assign(
        fecha=lambda t: pd.to_datetime(t["fecha"])) for clave, filas in datos["series"].items()}
    rem = pd.DataFrame(datos["rem"])

    return datos["descarga"], series, rem, datos.get("rem_conflictos", []), datos.get("ipc_aperturas"), datos.get("actividad_sectores")


def recorte_grafico(tabla):
    """Limita sólo la visualización, después de efectuar todas las transformaciones."""
    meses = PERIODOS_GRAFICO[st.session_state.get("periodo_macro", "5 años")]
    if meses is None or tabla.empty:
        return tabla
    ultimo = tabla.index.max()
    inicio = ultimo - pd.DateOffset(months=meses)
    return tabla.loc[tabla.index >= inicio]


def escala_visual(tabla, unidad):
    """Presenta saldos grandes en billones de pesos sin alterar el dato exportado."""
    if unidad.lower().startswith(("millones de ars", "millones ars")):
        maximo = tabla.abs().max().max() if isinstance(tabla, pd.DataFrame) else tabla.abs().max()
        if pd.notna(maximo) and maximo >= 1_000_000:
            unidad_nueva = "Billones de ARS" + unidad[len("millones de ARS") if unidad.lower().startswith("millones de ars") else len("millones ARS"):]
            return tabla / 1_000_000, unidad_nueva
    return tabla, unidad


def estilo(figura, unidad, leyenda=False, altura=286):
    figura.update_layout(
        template="plotly_white", height=altura, margin=dict(l=8, r=22, t=14, b=62 if leyenda else 34),
        paper_bgcolor="white", plot_bgcolor="white",
        font=dict(color=INK, family="Arial, Helvetica, sans-serif", size=12),
        separators=",.", hovermode="x unified", yaxis_title=unidad,
        legend=dict(orientation="h", yanchor="top", y=-0.18, x=0, font=dict(size=11)),
    )
    figura.update_xaxes(showgrid=False, showline=True, linecolor="#bdbeba", nticks=7,
                       tickformat="%m/%Y", tickfont=dict(color="#65707b", size=11))
    figura.update_yaxes(gridcolor="#e8e8e5", zerolinecolor="#bdbeba", automargin=True,
                       tickfont=dict(color="#65707b", size=12), nticks=5, tickformat=",.2~f", separatethousands=True)
    return figura


def linea(tabla, clave, recortar=True, altura=286):
    ficha = SERIES[clave]
    valores = tabla.set_index("fecha").valor
    if recortar:
        valores = recorte_grafico(valores)
    valores, unidad = escala_visual(valores, ficha.unidad)
    decimales = 2 if unidad.startswith("Billones") else ficha.decimales
    trazo = go.Scatter(x=valores.index, y=valores, name=ficha.nombre,
                       mode="lines+markers" if ficha.frecuencia != "D" and len(valores) <= 40 else "lines",
                       line=dict(color=ACCENT, width=2.8), marker=dict(size=5),
                       hovertemplate=f"%{{y:,.{decimales}f}} {unidad}<extra></extra>")
    return estilo(go.Figure(trazo), unidad, altura=altura)


def mostrar(figura, clave):
    st.plotly_chart(figura, key=clave, width="stretch", config={"displaylogo": False})


def descarga(tabla, archivo, historico=False):
    st.download_button("Descargar CSV histórico" if historico else "Descargar CSV", tabla.to_csv(index=False).encode("utf-8-sig"), archivo, "text/csv",
                       icon=":material/download:", key=archivo)


def periodo(valor, tipo):
    if tipo == "M":
        return mes(pd.Timestamp(valor))
    if tipo == "Q":
        return f"{valor[-1]}T {valor[:4]}"
    if tipo == "H":
        return f"Próximos {valor} meses"
    return str(valor)


def fecha_serie(fecha, frecuencia):
    return fecha.strftime("%d/%m/%Y") if frecuencia == "D" else periodo(str(fecha.to_period(frecuencia)), frecuencia)


def unidad_cambio(unidad):
    return "p.p." if unidad.startswith("%") else unidad


def mini_tendencia(tabla, frecuencia):
    """Trazo compacto de las últimas observaciones; no codifica bueno/malo por color."""
    import math
    cantidad = {"D": 22, "M": 12, "Q": 8}.get(frecuencia, 8)
    serie = tabla.valor.dropna().tail(cantidad).tolist()
    if len(serie) < 2:
        return ""
    bajo, alto = min(serie), max(serie)
    ancho, alto_px = 104, 28
    puntos = [(2 + i * (ancho - 4) / (len(serie) - 1),
               2 + (alto_px - 4) * (1 - (v - bajo) / (alto - bajo)) if alto != bajo else alto_px / 2)
              for i, v in enumerate(serie)]
    segmentos = []
    for (x1, y1), (x2, y2) in zip(puntos, puntos[1:]):
        dx, dy = x2 - x1, y2 - y1
        longitud = math.hypot(dx, dy)
        angulo = math.degrees(math.atan2(dy, dx))
        segmentos.append(f'<i style="left:{x1:.2f}px;top:{y1:.2f}px;width:{longitud:.2f}px;transform:rotate({angulo:.2f}deg)"></i>')
    x, y = puntos[-1]
    segmentos.append(f'<b style="left:{x:.2f}px;top:{y:.2f}px"></b>')
    titulo = f"Últimas {len(serie)} observaciones: {numero(serie[0], 2)} a {numero(serie[-1], 2)}"
    return f'<span class="metric-spark" role="img" aria-label="{escape(titulo)}" title="{escape(titulo)}">{"".join(segmentos)}</span>'


def tarjeta(clave, tabla, ficha=None):
    ficha = ficha or SERIES[clave]
    if tabla.empty:
        return f'<article class="metric"><div class="metric-label">{escape(ficha.nombre)}</div><div class="metric-value">—</div><div class="metric-context">Sin datos disponibles</div></article>'
    ultimo = tabla.iloc[-1]
    fecha = fecha_serie(ultimo.fecha, ficha.frecuencia)
    iconos = {"ipc": "porcentaje", "dolar": "dolar", "reservas": "banco", "tamar": "porcentaje", "emae": "actividad", "fiscal_rel": "banco"}
    valor = numero(ultimo.valor, ficha.decimales) + (" %" if ficha.unidad.startswith("%") else "")
    cambio = "Sin observación previa"
    if len(tabla) >= 2:
        anterior = tabla.iloc[-2]
        delta = ultimo.valor - anterior.valor
        unidad_delta = unidad_cambio(ficha.unidad)
        signo = "+" if delta > 0 else ""
        cambio = f"{signo}{numero(delta, ficha.decimales)} {unidad_delta} vs. {fecha_serie(anterior.fecha, ficha.frecuencia)}"
    return (f'<article class="metric"><div class="metric-top"><span class="metric-icon">{icono(iconos.get(clave, "grafico"))}</span>'
            f'<span class="metric-label">{escape(ficha.nombre)}</span></div>'
            f'<div class="metric-value">{escape(valor)}</div>'
            f'<div class="metric-context">{escape(ficha.unidad)} · {escape(fecha)}</div>'
            f'<div class="metric-trend"><span class="metric-comparison">{escape(cambio)}</span>'
            f'{mini_tendencia(tabla, ficha.frecuencia)}</div></article>')


def fichas(claves, series):
    filas = []
    for clave in claves:
        ficha = SERIES[clave]
        tabla = series[clave]
        ultimo = tabla.iloc[-1]
        cambio = ultimo.valor - tabla.iloc[-2].valor if len(tabla) > 1 else None
        filas.append({"Tema": ficha.tema, "Indicador": ficha.nombre,
                      "Último valor": numero(ultimo.valor, ficha.decimales), "Unidad": ficha.unidad,
                      "Período": fecha_serie(ultimo.fecha, ficha.frecuencia),
                      "Frecuencia": FRECUENCIAS[ficha.frecuencia],
                      "Cambio vs. anterior": f"{numero(cambio, ficha.decimales)} {unidad_cambio(ficha.unidad)}" if cambio is not None else "—",
                      "Fuente": ficha.fuente})
    return pd.DataFrame(filas)


def tendencia_rem(filas, unidad, estadistico="mediana"):
    figura = go.Figure()
    paleta = {CONJUNTO: ACCENT, TOP: "#45698a"}
    conjunto = filas.loc[filas.grupo.eq(CONJUNTO)]
    if not conjunto.empty and conjunto[["p10", "p90"]].dropna().shape[0] >= 2:
        fechas = pd.to_datetime(conjunto.encuesta)
        figura.add_scatter(x=fechas, y=conjunto.p10, mode="lines", line=dict(width=0),
                           showlegend=False, hoverinfo="skip")
        figura.add_scatter(x=fechas, y=conjunto.p90, mode="lines", line=dict(width=0),
                           fill="tonexty", fillcolor="rgba(243,75,24,.15)", name="P10–P90 · Conjunto", legendrank=4,
                           hovertemplate="P90 %{y:,.2f}<extra></extra>")
    for grupo, tabla in filas.groupby("grupo", sort=False):
        figura.add_scatter(x=pd.to_datetime(tabla.encuesta), y=tabla[estadistico], mode="lines+markers", name=grupo,
                           line=dict(color=paleta[grupo], width=2.7), marker=dict(size=6), legendrank=1 if grupo == CONJUNTO else 2,
                           hovertemplate="%{y:,.2f}")
    if "observado" in filas and filas.observado.notna().any():
        fechas = sorted(pd.to_datetime(filas.encuesta.unique()))
        figura.add_scatter(x=fechas, y=[filas.observado.dropna().iloc[0]] * len(fechas),
                           mode="lines+markers" if len(fechas) == 1 else "lines",
                           name="Observado", line=dict(color=INK, dash="dash", width=1.8), legendrank=3)
    return estilo(figura, unidad, leyenda=True)


def elegir_variable(filas, clave):
    opciones = [variable for variable in VARIABLES if variable in set(filas.variable)]
    columna, periodo_columna = st.columns([2, 1])
    with columna:
        variable = st.selectbox("Variable", opciones, format_func=lambda v: VARIABLES[v].nombre, key=f"{clave}_variable")
    disponibles = filas.loc[filas.variable.eq(variable)]
    with periodo_columna:
        tipo = st.selectbox("Tipo de período", [t for t in TIPOS if t in set(disponibles.tipo)],
                           format_func=TIPOS.get, key=f"{clave}_{variable}_tipo")
    return variable, tipo, disponibles.loc[disponibles.tipo.eq(tipo)]


def tabla_derivada(valores):
    """Convierte una serie periódica ya calculada a la estructura fecha-valor."""
    valores = valores.dropna()
    return valores.rename("valor").set_axis(valores.index.to_timestamp()).rename_axis("fecha").reset_index()


def variacion_panorama(tabla, ficha, meses):
    """Compara contra el mismo período anterior; no mezcla frecuencias."""
    if tabla.empty or (ficha.frecuencia == "Q" and meses % 3) or ficha.frecuencia == "Y":
        return "—"
    ultimo = tabla.iloc[-1]
    objetivo = ultimo.fecha - pd.DateOffset(months=meses)
    if ficha.frecuencia == "D":
        disponibles = tabla.loc[tabla.fecha.between(objetivo - pd.Timedelta(days=7), objetivo)]
    else:
        disponibles = tabla.loc[tabla.fecha.dt.to_period(ficha.frecuencia).eq(objetivo.to_period(ficha.frecuencia))]
    if disponibles.empty:
        return "—"
    anterior = disponibles.iloc[-1].valor
    if ficha.unidad.startswith("%"):
        cambio, unidad = ultimo.valor - anterior, "p.p."
    elif ficha.unidad in ("millones USD", "millones ARS") and (anterior <= 0 or ultimo.valor < 0):
        cambio, unidad = ultimo.valor - anterior, ficha.unidad
    elif anterior > 0:
        cambio, unidad = 100 * (ultimo.valor / anterior - 1), "%"
    else:
        return "—"
    precision = 2 if unidad != ficha.unidad else ficha.decimales
    return f"{'+' if cambio > 0 else ''}{numero(cambio, precision)} {unidad}"


def resumen_panorama(claves, series, fichas_extra):
    filas = []
    for clave in claves:
        ficha = fichas_extra.get(clave) or SERIES[clave]
        tabla = series[clave].dropna(subset=["valor"]).sort_values("fecha")
        if tabla.empty:
            continue
        ultimo = tabla.iloc[-1]
        filas.append({
            "Tema": ficha.tema, "Indicador": ficha.nombre,
            "Último dato": numero(ultimo.valor, ficha.decimales),
            "Unidad": ficha.unidad, "Período": fecha_serie(ultimo.fecha, ficha.frecuencia),
            "Cambio mensual": variacion_panorama(tabla, ficha, 1),
            "Cambio interanual": variacion_panorama(tabla, ficha, 12),
        })
    return pd.DataFrame(filas)


def vista_panorama(series, pronosticos, corte, indices):
    # Las magnitudes conservan las transformaciones de los módulos temáticos.
    base = indices.index[-1].to_period("M")
    crecimiento_credito = saldos_comparables(series, ["credito"], indices, base, "Variación real interanual")
    _, cocientes = magnitudes(series, indices, base)
    fichas_extra = {
        "credito_real_ia": Serie(CREDITO, "Crédito privado en pesos · variación real", "% interanual", "M"),
        "fiscal_rel": Serie(FISCAL, "Resultado financiero · 12 meses", "% del PIB", "Q"),
        "primario_rel": Serie(FISCAL, "Resultado primario · 12 meses", "% del PIB", "Q"),
    }
    tablas = {**series,
              "credito_real_ia": tabla_derivada(crecimiento_credito["credito"]),
              "fiscal_rel": tabla_derivada(cocientes["Resultado financiero"]),
              "primario_rel": tabla_derivada(cocientes["Resultado primario"])}
    principales = ("ipc", "emae", "dolar", "reservas", "tamar", "fiscal_rel")
    st.markdown('<div class="metrics panorama-metrics">' +
                "".join(tarjeta(k, tablas[k], fichas_extra.get(k)) for k in principales) + "</div>",
                unsafe_allow_html=True)
    izquierda, derecha = st.columns(2)
    with izquierda.container(key="panel_ipc"):
        encabezado("Inflación mensual y núcleo", "IPC nacional · variaciones mensuales", "porcentaje")
        comp = pd.concat({"Nivel general": series["ipc"].set_index("fecha").valor,
                          "Núcleo": series["nucleo"].set_index("fecha").valor}, axis=1).sort_index()
        mostrar(grafico_comparado(comp, "% mensual", altura=292), "panorama-ipc")
    with derecha.container(key="panel_actividad_panorama"):
        encabezado("Actividad económica", "EMAE · variación mensual desestacionalizada", "actividad")
        mostrar(linea(series["emae_sa"], "emae_sa", altura=292), "panorama-actividad")
    izquierda, derecha = st.columns(2)
    with izquierda.container(key="panel_itcrm_panorama"):
        encabezado("Tipo de cambio real multilateral", "ITCRM · una suba indica depreciación real", "dolar")
        mostrar(linea(series["itcrm"], "itcrm", altura=292), "panorama-itcrm")
    with derecha.container(key="panel_credito_panorama"):
        encabezado("Evolución real del crédito privado", "Saldo de cierre mensual · variación interanual deflactada por IPC", "banco")
        credito = tablas["credito_real_ia"].set_index("fecha").valor.rename("Crédito real").to_frame()
        mostrar(grafico_comparado(credito, "% interanual real", referencia=0, altura=292), "panorama-credito")

    pron_ipc = pronosticos.loc[pronosticos.variable.eq("ipc") & pronosticos.tipo.eq("M")]
    conjunto = pron_ipc.loc[pron_ipc.grupo.eq(CONJUNTO)]
    observado = reales("ipc", "M", series, corte)
    izquierda, derecha = st.columns(2)
    with izquierda.container(key="panel_rem_senda_panorama"):
        if conjunto.empty:
            encabezado("Inflación esperada", "Sin pronósticos disponibles")
        else:
            actual = conjunto.encuesta.max()
            ultimo_obs = observado.index.max() if not observado.empty else ""
            futuro = conjunto.loc[conjunto.encuesta.eq(actual) & conjunto.objetivo.gt(ultimo_obs)].sort_values("objetivo")
            encabezado("Inflación esperada", f"REM de {periodo(actual, 'M')} · mediana del conjunto y últimos datos observados")
            fig = go.Figure()
            ultimos = observado.sort_index().tail(6)
            if not ultimos.empty:
                fig.add_scatter(x=pd.to_datetime(ultimos.index), y=ultimos.to_numpy(), name="Observado",
                                mode="lines+markers", line=dict(color=INK, width=2.4))
            if not futuro.empty:
                fig.add_scatter(x=pd.to_datetime(futuro.objetivo), y=futuro.mediana, name="REM",
                                mode="lines+markers", line=dict(color=ACCENT, dash="dash", width=2.7))
            mostrar(estilo(fig, "% mensual", leyenda=True, altura=292), "panorama-rem-senda")
    with derecha.container(key="panel_rem_resumen"):
        if conjunto.empty:
            encabezado("Revisiones del REM", "Sin pronósticos disponibles")
        else:
            actual = conjunto.encuesta.max()
            disponibles = conjunto.loc[conjunto.encuesta.eq(actual), "objetivo"]
            futuros = sorted(v for v in disponibles.unique() if observado.empty or v > observado.index.max())
            objetivo = futuros[0] if futuros else disponibles.max()
            evolucion = con_error(pron_ipc.loc[pron_ipc.objetivo.eq(objetivo)].sort_values("encuesta"), observado, "M")
            encabezado(f"Revisiones para {periodo(objetivo, 'M')}", "Mismo mes objetivo · evolución entre encuestas")
            figura = tendencia_rem(evolucion, "% mensual")
            figura.update_layout(height=292)
            mostrar(figura, "panorama-rem")
    with st.container(key="panel_estado"):
        encabezado("Resumen macroeconómico", "Última observación y comparación con el mismo período anterior", "tabla")
        claves = ("ipc", "ipc_ia", "nucleo", "emae", "emae_sa", "desocupacion", "dolar", "itcrm",
                  "reservas", "tamar", "credito_real_ia", "saldo_12", "primario_rel", "fiscal_rel")
        st.dataframe(resumen_panorama(claves, tablas, fichas_extra), hide_index=True, width="stretch", height=530)
        st.caption("Tasas: cambios en puntos porcentuales. Niveles: variación porcentual (o diferencia en USD/ARS si el saldo no es positivo). Datos diarios: observación disponible más cercana por detrás de la fecha de comparación (hasta siete días). Indicadores trimestrales: sin cambio mensual. Los resultados fiscales suman doce meses y se expresan como porcentaje del PIB del mismo período.")


PALETA = ["#f34b18", "#45698a", "#477e6c", "#7e527a", "#966918", "#333b43",
          "#cc6677", "#228899", "#887733", "#aa4499", "#44aa99", "#6699cc",
          "#882255", "#117733", "#ddaa33", "#777777"]


def grafico_comparado(tabla, unidad, referencia=None, recortar=True, altura=286):
    tabla = tabla.dropna(how="all")
    if recortar:
        tabla = recorte_grafico(tabla)
    tabla, unidad = escala_visual(tabla, unidad)
    figura = go.Figure()
    for i, (nombre, valores) in enumerate(tabla.items()):
        figura.add_scatter(x=tabla.index, y=valores, name=nombre,
                           mode="lines+markers" if len(tabla) <= 12 else "lines",
                           line=dict(color=PALETA[i % len(PALETA)], width=2.4),
                           hovertemplate="%{y:,.2f} " + unidad)
    if referencia is not None:
        figura.add_hline(y=referencia, line_color="#65707b", line_dash="dot", line_width=1.4)
    return estilo(figura, unidad, leyenda=len(tabla.columns) > 1, altura=altura)


def grafico_aperturas(tabla, unidad, referencia=None, recortar=True):
    figura = grafico_comparado(tabla, unidad, referencia, recortar=recortar)
    margen = 110 if len(tabla.columns) <= 4 else 210
    figura.update_layout(height=330 + margen, margin=dict(b=margen), legend=dict(y=-0.24))
    return figura


def etiquetar_curvas(figura, nombres):
    """Nombres y valores en el extremo derecho, unidos a cada curva."""
    extremos = []
    for trazo in figura.data:
        pares = [(x, float(y)) for x, y in zip(trazo.x, trazo.y) if pd.notna(y)]
        if pares:
            extremos.append((pares[-1][1], trazo))
    if not extremos:
        return figura
    extremos.sort(key=lambda par: par[0])
    valores = [y for y, _ in extremos]
    todos = [float(y) for trazo in figura.data for y in trazo.y if pd.notna(y)]
    amplitud = max(max(todos) - min(todos), 0.2)
    separacion = amplitud * 0.065
    posiciones = []
    for valor in valores:
        posiciones.append(max(valor, posiciones[-1] + separacion) if posiciones else valor)
    desplazamiento = sum(a - b for a, b in zip(posiciones, valores)) / len(valores)
    posiciones = [y - desplazamiento for y in posiciones]
    abreviados = {
        "01": "Alimentos y bebidas no alcohólicas", "02": "Bebidas alcohólicas y tabaco",
        "03": "Prendas de vestir y calzado", "04": "Vivienda, servicios y combustibles",
        "05": "Equipamiento y mantenimiento del hogar", "06": "Salud", "07": "Transporte",
        "08": "Comunicación", "09": "Recreación y cultura", "10": "Educación",
        "11": "Restaurantes y hoteles", "12": "Bienes y servicios varios",
    }
    nombres_cortos = {nombres[k]: v for k, v in abreviados.items()}
    for (valor, trazo), posicion in zip(extremos, posiciones):
        nombre = nombres_cortos.get(trazo.name, trazo.name)
        figura.add_shape(type="line", x0=1, x1=1.04, xref="paper", y0=valor, y1=posicion, yref="y",
                         line=dict(color=trazo.line.color, width=1))
        figura.add_annotation(x=1.04, xref="paper", y=posicion, yref="y",
                              text=f"{nombre} · <b>{numero(valor, 3)}</b>", showarrow=False,
                              font=dict(color=INK, size=11), bgcolor="white", borderpad=2,
                              xanchor="left", align="left")
    inferior = min(min(todos), min(posiciones), 1) - amplitud * 0.07
    superior = max(max(todos), max(posiciones), 1) + amplitud * 0.07
    figura.update_yaxes(range=[inferior, superior])
    figura.update_layout(showlegend=False, height=max(440, 42 * len(extremos) + 100),
                         margin=dict(l=8, r=315, t=20, b=40))
    return figura


def panel_series(series, claves, titulo, nota, identidad):
    """Comparación temática con todas las fechas y un detalle exportable."""
    tabla = pd.concat({SERIES[k].nombre: series[k].set_index("fecha").valor for k in claves}, axis=1, sort=True).sort_index()
    with st.container(key=f"panel_{identidad}"):
        encabezado(titulo, nota)
        mostrar(grafico_comparado(tabla, SERIES[claves[0]].unidad), identidad)
        st.caption(f"Historia disponible desde {mes(tabla.index[0])} hasta {mes(tabla.index[-1])}.")
        with st.expander("Datos y fuentes"):
            st.dataframe(tabla.round(3), width="stretch")
            for k in claves:
                if SERIES[k].calculo:
                    st.caption(f"{SERIES[k].nombre} · {SERIES[k].calculo}")
                else:
                    st.markdown(f"[{SERIES[k].nombre}]({SERIES[k].fuente})")
            descarga(tabla.rename_axis("fecha").reset_index(), f"{identidad}.csv", historico=True)


def vista_inflacion(series, indices, nombres):
    composicion = indices[["0", "Núcleo", "Regulados", "Estacional"]]
    calendario = pd.date_range(composicion.index.min(), composicion.index.max(), freq="MS")
    composicion = composicion.reindex(calendario)
    mensual = composicion.pct_change(fill_method=None).mul(100).rename(columns={"0": "Nivel general", "Estacional": "Estacionales"})
    with st.container(key="panel_composicion_ipc"):
        encabezado("Ritmo y composición de la inflación", "Variación mensual · nacional, núcleo, regulados y estacionales")
        mostrar(grafico_comparado(mensual, "% mensual", altura=330), "inflacion-composicion")
        ultima = mensual.dropna().iloc[-1]
        st.markdown(f"**{mes(mensual.dropna().index[-1])}** · Nivel general **{numero(ultima['Nivel general'])} %**"
                    f" · Núcleo **{numero(ultima['Núcleo'])} %**.")
        descarga(mensual.rename_axis("mes").reset_index(), "inflacion-composicion.csv", historico=True)
    ritmo = indices["0"].reindex(calendario)
    aceleracion = pd.DataFrame({
        "Mensual anualizada": ritmo.pct_change(fill_method=None).add(1).pow(12).sub(1).mul(100),
        "Tres meses anualizada": ritmo.pct_change(3, fill_method=None).add(1).pow(4).sub(1).mul(100),
        "Interanual": ritmo.pct_change(12, fill_method=None).mul(100),
    })
    with st.container(key="panel_ritmo_ipc"):
        encabezado("Ritmo reciente y efecto de base", "Tasas equivalentes anuales · la anualización supone que se repite el ritmo reciente")
        mostrar(grafico_comparado(aceleracion, "% anual", altura=310), "inflacion-ritmo")
        descarga(aceleracion.rename_axis("mes").reset_index(), "inflacion-ritmo.csv")
    with st.container(key="panel_rubros_ipc"):
        encabezado("Inflación por rubro", "Compará divisiones de consumo, categorías y bienes o servicios · IPC nacional")
        izquierda, derecha = st.columns(2)
        with izquierda:
            grupo = st.selectbox("Desagregación", list(GRUPOS_IPC), key="inflacion_grupo")
        with derecha:
            medida = st.radio("Variación", ["Mensual", "Interanual"], horizontal=True, key="inflacion_medida")
        codigos = list(GRUPOS_IPC[grupo])
        seleccion = st.multiselect("Rubros para comparar", codigos,
                                   default=codigos[:3], format_func=nombres.get, key=f"ipc_rubros_{grupo}")
        tasas = indices.reindex(calendario).pct_change(1 if medida == "Mensual" else 12, fill_method=None).mul(100)
        unidad = "% mensual" if medida == "Mensual" else "% interanual"
        tabla = tasas[["0", *seleccion]].rename(columns=nombres).dropna(how="all")
        mostrar(grafico_aperturas(tabla, unidad, 0), "inflacion-rubros")
        ultimo = tasas[codigos].dropna().iloc[-1].sort_values(ascending=False)
        fecha = tasas[codigos].dropna().index[-1]
        general = tasas.loc[fecha, "0"]
        st.markdown(f"**{mes(fecha)}** · IPC general **{numero(general)} %** · "
                    f"Mayor suba: **{nombres[ultimo.index[0]]} ({numero(ultimo.iloc[0])} %)**.")
        detalle = ultimo.rename(index=nombres).rename("Variación (%)").rename_axis("Rubro").reset_index()
        st.dataframe(detalle.round(2), hide_index=True, width="stretch")
        st.caption("Para seguir la evolución de cada rubro respecto del IPC general desde un mes base, elegí Precios relativos.")
        descarga(tasas[["0", *codigos]].rename(columns=nombres).dropna(how="all").rename_axis("mes").reset_index(),
                 f"inflacion-{grupo}-{medida}.csv")


def vista_saldos(series, indices, tema):
    es_credito = tema == CREDITO
    candidatos = [k for k, ficha in SERIES.items() if ficha.tema == tema and ficha.unidad == "millones ARS" and ficha.frecuencia == "D"]
    predeterminados = ["credito", "hipotecas", "personales"] if es_credito else ["base", "m2", "depositos"]
    claves = st.multiselect("Saldos en pesos", candidatos, default=predeterminados,
                           format_func=lambda k: SERIES[k].nombre, key=f"saldos_{tema}")
    medida = st.radio("Medida", ["Pesos constantes", "Pesos corrientes", "Variación real interanual", "% del PIB"],
                      horizontal=True, key=f"saldos_medida_{tema}")
    if not claves:
        st.info("Elegí al menos un saldo para comparar.")
        return
    base = indices.index[-1].to_period("M")
    tabla = saldos_comparables(series, claves, indices, base, medida).rename(columns=lambda k: SERIES[k].nombre)
    unidades = {"Pesos constantes": f"Millones de ARS de {mes(base.to_timestamp())}", "Pesos corrientes": "Millones de ARS",
                "Variación real interanual": "% interanual real", "% del PIB": "% del PIB"}
    nota = "Saldo al cierre de cada mes completo."
    if medida in ("Pesos constantes", "Variación real interanual"):
        nota += f" Deflactado por IPC nacional, disponible desde {mes(indices.index[0])}."
    if medida == "% del PIB":
        nota = "Saldo de cierre trimestral / promedio de cuatro PIB trimestrales anualizados × 100."
    with st.container(key="panel_saldos"):
        encabezado("Crédito y sus líneas" if es_credito else "Dinero y depósitos", nota)
        mostrar(grafico_comparado(tabla.set_axis(tabla.index.to_timestamp()), unidades[medida],
                                0 if medida == "Variación real interanual" else None, altura=340), "saldos-comparados")
        with st.expander("Último dato de cada serie"):
            filas = []
            for nombre in tabla:
                validos = tabla[nombre].dropna()
                if not validos.empty:
                    filas.append({"Serie": nombre, "Período": str(validos.index[-1]), "Valor": validos.iloc[-1]})
            st.dataframe(pd.DataFrame(filas).round(3), hide_index=True)
        descarga(tabla.rename_axis("periodo").reset_index().assign(unidad=unidades[medida], metodo=nota),
                 f"{'credito' if es_credito else 'dinero'}-{medida}.csv", historico=True)


def vista_actividad(series):
    claves = ["emae_nivel", "emae_nivel_sa"]
    if st.checkbox("Agregar tendencia-ciclo", value=False, key="actividad_tendencia"):
        claves.append("emae_tendencia")
    panel_series(series, claves, "Nivel de actividad económica",
                 "EMAE · serie original y desestacionalizada · índices base 2004=100", "actividad-nivel")
    st.caption("La serie original conserva la estacionalidad. La desestacionalizada permite seguir el nivel de actividad entre meses.")
    izquierda, derecha = st.columns(2)
    with izquierda:
        panel_series(series, ["emae_sa"], "Pulso mensual", "EMAE · variación desestacionalizada", "actividad-mensual")
    with derecha:
        panel_series(series, ["pib_trim"], "Pulso trimestral", "PIB real · variación desestacionalizada", "actividad-trimestral")
    panel_series(series, ["emae"], "Actividad · variación interanual", "EMAE original · comparación con el mismo mes del año anterior", "actividad-ia")
    panel_series(series, ["pib_ia"], "PIB · variación interanual", "PIB real trimestral · comparación con igual trimestre del año anterior", "pib-ia")
    panel_series(series, ["desocupacion"], "Mercado de trabajo", "Desocupación EPH · porcentaje de la población económicamente activa", "desocupacion")
    panel_series(series, ["actividad_eph", "empleo_eph"], "Participación y empleo",
                 "EPH continua · porcentajes sobre la población de los aglomerados urbanos", "actividad-empleo")
    panel_series(series, ["ipi_ia", "construccion_ia"], "Industria y construcción",
                 "Variación interanual · series originales de IPI manufacturero e ISAC", "sectores-actividad")
    st.caption("Las series de actividad pueden revisarse con nuevas publicaciones. EMAE y PIB tienen frecuencias diferentes.")


def vista_sectores(sectores):
    if not sectores:
        st.info("Actualizá la copia de datos para cargar la apertura sectorial del EMAE.")
        return
    indices = pd.DataFrame.from_dict(sectores["indices"], orient="index").sort_index()
    indices.index = pd.to_datetime(indices.index)
    nombres = sectores["nombres"]
    ramas = [k for k in nombres if k != "impuestos"]
    with st.container(key="panel_actividad_sectores"):
        encabezado("Actividad por sector", "EMAE · 15 ramas de actividad · índices de volumen físico, base 2004=100", "actividad")
        medida = st.radio("Medida sectorial", ["Variación interanual", "Acumulado del año", "Índice de actividad"],
                          horizontal=True, key="sector_medida")
        seleccion = st.multiselect("Sectores para comparar", list(nombres), default=["A", "D", "F", "G"],
                                   format_func=nombres.get, key="sectores_seleccion")
        if medida == "Variación interanual":
            tabla = indices.pct_change(12, fill_method=None).mul(100)
            unidad = "% interanual"
        elif medida == "Acumulado del año":
            acumulados = indices.groupby(indices.index.year).cumsum()
            tabla = acumulados.div(acumulados.shift(12)).sub(1).mul(100)
            unidad = "% vs. igual período del año anterior"
        else:
            tabla = indices
            unidad = "Índice · 2004=100"
        tabla = tabla.dropna(how="all")
        if seleccion:
            mostrar(grafico_aperturas(tabla[seleccion].rename(columns=nombres), unidad,
                                      None if medida == "Índice de actividad" else 0), "actividad-ramas")
        fecha = tabla.index[-1]
        ultimo = tabla.loc[fecha, ramas].sort_values(ascending=False)
        if medida != "Índice de actividad":
            positivas = int(ultimo.gt(0).sum())
            st.markdown(f"**{mes(fecha)}** · **{positivas} de 15 sectores en expansión** · "
                        f"Mayor crecimiento: **{nombres[ultimo.index[0]]} ({numero(ultimo.iloc[0])} %)** · "
                        f"Menor variación: **{nombres[ultimo.index[-1]]} ({numero(ultimo.iloc[-1])} %)**.")
            figura = go.Figure(go.Bar(x=ultimo.values, y=[nombres[k] for k in ultimo.index], orientation="h",
                                     marker_color=[ACCENT if v >= 0 else "#45698a" for v in ultimo.values],
                                     hovertemplate="%{y}: %{x:.2f}%<extra></extra>"))
            estilo(figura, "")
            figura.update_layout(height=570, margin=dict(l=8, r=22, t=12, b=40), xaxis_title=unidad)
            figura.update_xaxes(tickformat=".1f", nticks=6)
            figura.update_yaxes(autorange="reversed", showgrid=False,
                                tickvals=[nombres[k] for k in ultimo.index],
                                ticktext=["<br>".join(wrap(nombres[k], 46)) for k in ultimo.index])
            mostrar(figura, "actividad-ranking")
        detalle = tabla.iloc[-1].rename(index=nombres).rename(unidad).rename_axis("Sector").reset_index()
        with st.expander(f"Todos los sectores · {mes(fecha)}"):
            st.dataframe(detalle.round(2), hide_index=True, width="stretch")
        st.caption("Series originales: contienen estacionalidad. La variación interanual compara el mismo mes; "
                   "el acumulado compara enero al mes indicado con los mismos meses del año previo. "
                   "Los niveles son índices de volumen, no pesos corrientes. Las tasas sectoriales no son contribuciones al EMAE; "
                   "las ramas tienen ponderaciones diferentes. Impuestos netos de subsidios se muestra por separado de las 15 ramas.")
        st.markdown(f"[Fuente: INDEC · apertura sectorial del EMAE]({EMAE_SECTORES}) · "
                    f"Historia completa: {mes(indices.index[0])} a {mes(indices.index[-1])}.")
        descarga(tabla.rename(columns=nombres).rename_axis("mes").reset_index().assign(medida=medida), "actividad-por-sector.csv")


def vista_externo(series):
    panel_series(series, ["exportaciones", "importaciones"], "Intercambio comercial de bienes",
                 "Exportaciones FOB e importaciones CIF · valores corrientes en USD", "comercio")
    panel_series(series, ["saldo", "saldo_12"], "Balance comercial", "Saldo mensual y acumulado móvil de doce meses · USD corrientes", "comercio-saldo")
    panel_series(series, ["exportaciones_ia", "importaciones_ia"], "Dinamismo del comercio",
                 "Variación interanual del valor exportado e importado", "comercio-ia")
    st.caption("La variación de valores combina cambios de precios y cantidades.")


def vista_cambiaria(series):
    panel_series(series, ["dolar", "dolar_minorista"], "Tipo de cambio nominal", "Mayorista de referencia y minorista vendedor", "cambio-nominal")
    panel_series(series, ["itcrm"], "Competitividad cambiaria", "ITCRM · un aumento representa depreciación real multilateral", "cambio-real")
    panel_series(series, ["reservas"], "Reservas internacionales brutas", "Saldo en millones de USD · cifras provisorias", "reservas-brutas")
    panel_series(series, ["reservas_compras", "reservas_organismos", "reservas_sp"], "Movimientos identificados de reservas",
                 "Variaciones diarias por compras de divisas, organismos y otras operaciones públicas", "reservas-movimientos")
    st.caption("Los movimientos seleccionados cubren parte de la explicación de reservas. El saldo también cambia por otros conceptos y valuación.")


def vista_tasas(series):
    panel_series(series, ["tamar", "badlar", "tm20"], "Tasas de captación", "Porcentaje nominal anual · series e instrumentos con distinta cobertura", "tasas-captacion")
    panel_series(series, ["personales_tasa", "adelantos_tasa", "baibar"], "Costo del crédito y mercado interbancario",
                 "TNA de préstamos personales, adelantos y operaciones entre bancos", "tasas-credito")
    st.caption("Las tasas expresadas en TNA requieren conversión al plazo efectivo antes de compararlas con inflación.")


def vista_relativos(indices, nombres):
    with st.container(key="panel_precios_relativos"):
        encabezado("Precios relativos", "Índice de cada rubro dividido por el IPC general · base 1 en el mes elegido", "grafico")
        izquierda, centro, fin, derecha = st.columns([1, 1, 1, 2])
        with izquierda:
            grupo = st.selectbox("Apertura del IPC", list(GRUPOS_IPC))
        with centro:
            meses = list(indices.index)
            base = st.selectbox("Mes base", meses, index=0, format_func=mes, key="relativos_base")
        with fin:
            objetivos = list(indices.index[indices.index >= base])
            objetivo = st.selectbox("Mes objetivo", objetivos, index=len(objetivos) - 1,
                                    format_func=mes, key="relativos_objetivo")
        with derecha:
            codigos = GRUPOS_IPC[grupo]
            defecto = ["01", "04", "07"] if grupo == "Divisiones" else list(codigos)
            seleccion = st.multiselect("Rubros en el gráfico", codigos, default=defecto,
                                       format_func=nombres.get, key=f"relativos_{grupo}")
        tabla = relativos(indices, base).loc[:objetivo, list(codigos)].rename(columns=nombres)
        st.markdown(f"**Base 1: {mes(base)}** · Evolución hasta {mes(tabla.index[-1])}.")
        if seleccion:
            figura = grafico_aperturas(tabla[[nombres[k] for k in seleccion]], "Índice relativo · base 1", 1, recortar=False)
            figura.update_xaxes(range=[base if base < objetivo else base - pd.Timedelta(days=1), objetivo])
            figura = etiquetar_curvas(figura, nombres)
            figura.add_annotation(x=0, xref="paper", y=1, text="IPC general = 1", showarrow=False,
                                  xanchor="left", yshift=12, bgcolor="white")
            mostrar(figura, "ipc-relativo")
        with st.expander("Evolución de los índices · base 1"):
            st.dataframe(tabla.round(3).rename_axis("Mes"), width="stretch")
        st.caption("Todos los rubros parten de 1 en el mes elegido. Índice relativo = (índice del rubro / IPC general) "
                   "dividido por ese cociente en el mes base. 1,20 equivale a un encarecimiento del 20 % frente a la canasta; "
                   "0,80 equivale a un abaratamiento del 20 %. El IPC general permanece en 1.")
        descarga(tabla.rename_axis("mes").reset_index(), f"precios-relativos-{base:%Y-%m}-{objetivo:%Y-%m}.csv")


def vista_magnitudes(series, indices, tema):
    es_credito = tema == CREDITO
    titulo = "Crédito privado en pesos" if es_credito else "Resultado primario y financiero"
    with st.container(key="panel_magnitudes"):
        encabezado(titulo, "Evolución real y tamaño en relación con la economía", "banco")
        medida = st.radio("Medida", ["Pesos constantes", "Pesos corrientes", "% del PIB"], horizontal=True, key=f"medida_{tema}")
        base = indices.index[-1].to_period("M")
        real, pib = magnitudes(series, indices, base, nominal=medida == "Pesos corrientes")
        tabla = pib if medida == "% del PIB" else real
        columnas = [tabla.columns[0]] if es_credito else list(tabla.columns[1:])
        tabla = tabla[columnas].dropna(how="all")
        serie_grafico = tabla.set_axis(tabla.index.to_timestamp(how="end"))
        unidad = {"Pesos constantes": f"Millones de ARS de {mes(base.to_timestamp())}",
                  "Pesos corrientes": "Millones de ARS corrientes", "% del PIB": "% del PIB nominal"}[medida]
        mostrar(grafico_comparado(serie_grafico, unidad, 0 if not es_credito else None, altura=330), f"magnitud-{tema}")
        if medida != "% del PIB":
            nota = ("Último saldo informado de cada mes cerrado."
                    if es_credito else "Suma móvil de 12 flujos mensuales completos.")
            if medida == "Pesos constantes":
                nota += " Cada observación mensual se deflacta por su propio IPC."
        else:
            nota = ("Saldo al cierre del trimestre dividido por el PIB nominal de los últimos doce meses."
                    if es_credito else "Flujo nominal de los últimos 12 meses dividido por el PIB nominal de los mismos doce meses.")
            nota += " PIB de doce meses = promedio de cuatro trimestres publicados a tasa anual."
        ultimo = tabla.dropna().iloc[-1]
        periodo_ultimo = fecha_serie(tabla.dropna().index[-1].to_timestamp(), "Q" if medida == "% del PIB" else "M")
        decimales = 3 if medida == "% del PIB" and not es_credito else 2 if medida == "% del PIB" else 0
        st.markdown(f"**{periodo_ultimo}** · " + " · ".join(
            f"{nombre}: **{numero(valor, decimales)}**" for nombre, valor in ultimo.items()) + f" · {unidad}")
        st.caption(nota)
        if not es_credito:
            st.caption("Resultado primario y financiero corresponden al mismo informe IMIG del SPNF, en base caja.")
        exportacion = tabla.rename_axis("periodo").reset_index().assign(unidad=unidad, metodo=nota)
        descarga(exportacion, f"{'credito' if es_credito else 'fiscal'}-comparables.csv", historico=True)


def vista_macro(series, indices, nombres, tema, sectores=None):
    with st.container(key="filtros_series"):
        claves = [clave for clave, ficha in SERIES.items() if ficha.tema == tema]
        vistas = {
            PRECIOS: ["Precios relativos", "Inflación y composición", "Series"],
            CREDITO: ["Crédito por líneas", "Series"], DINERO: ["Saldos comparables", "Series"],
            FISCAL: ["Resultados comparables", "Series"], ACTIVIDAD: ["Coyuntura", "Sectores de actividad", "Series"],
            EXTERNO: ["Comercio exterior", "Series"], CAMBIO: ["Cambios y reservas", "Series"],
            TASAS: ["Mercados de tasas", "Series"],
        }[tema]
        vista = st.radio("Vista temática", vistas, horizontal=True, key=f"vista_{tema}") if len(vistas) > 1 else "Series"
    if vista == "Precios relativos":
        vista_relativos(indices, nombres)
        return
    if vista == "Inflación y composición":
        vista_inflacion(series, indices, nombres)
        return
    if vista == "Sectores de actividad":
        vista_sectores(sectores)
        return
    if vista in ("Crédito por líneas", "Saldos comparables"):
        vista_saldos(series, indices, tema)
        return
    if vista == "Resultados comparables":
        vista_magnitudes(series, indices, tema)
        return
    tematicas = {"Coyuntura": vista_actividad, "Comercio exterior": vista_externo,
                "Cambios y reservas": vista_cambiaria, "Mercados de tasas": vista_tasas}
    if vista in tematicas:
        tematicas[vista](series)
        return
    with st.container(key="filtros_periodo_series"):
        izquierda, derecha = st.columns([2, 1])
        with izquierda:
            seleccion = st.multiselect("Series para graficar", claves, default=claves[:2],
                                       format_func=lambda k: SERIES[k].nombre, key=f"series_{TEMAS.index(tema)}")
        minimo = min(series[clave].fecha.min() for clave in claves).date()
        maximo = max(series[clave].fecha.max() for clave in claves).date()
        with derecha:
            fechas = st.date_input("Rango de observación", (minimo, maximo), min_value=minimo, max_value=maximo,
                                   key=f"fechas_{TEMAS.index(tema)}", format="DD/MM/YYYY")
    with st.container(key="panel_catalogo"):
        encabezado(tema, f"{len(claves)} series · última observación de cada indicador", "tabla")
        st.dataframe(fichas(claves, series), hide_index=True, width="stretch",
                     column_order=["Indicador", "Último valor", "Unidad", "Período", "Frecuencia", "Cambio vs. anterior"])
    if not seleccion or len(fechas) != 2:
        st.info("Elegí indicadores y completá el rango para ver los gráficos.")
        return
    comparables = len(seleccion) > 1 and len({(SERIES[k].unidad, SERIES[k].frecuencia) for k in seleccion}) == 1
    superponer = comparables and st.checkbox("Superponer series con la misma unidad y frecuencia")
    recortes = []
    for clave in seleccion:
        ficha = SERIES[clave]
        tabla = series[clave].loc[lambda t: t.fecha.between(*map(pd.Timestamp, fechas))]
        if not tabla.empty:
            recortes.append(tabla.assign(indicador=ficha.nombre, unidad=ficha.unidad,
                                         frecuencia=FRECUENCIAS[ficha.frecuencia], fuente=ficha.fuente,
                                         calculo=ficha.calculo))
        if superponer:
            continue
        with st.container(key=f"panel_serie_{clave}"):
            encabezado(ficha.nombre, f"{ficha.unidad} · frecuencia {FRECUENCIAS[ficha.frecuencia].lower()}")
            if tabla.empty:
                st.caption("Sin observaciones en este rango.")
                continue
            mostrar(linea(tabla, clave, recortar=False), f"explorar-{clave}")
            if ficha.calculo:
                st.caption(ficha.calculo)
            else:
                st.markdown(f"[Fuente de la serie]({ficha.fuente})")
    if superponer and recortes:
        unidad = SERIES[seleccion[0]].unidad
        with st.container(key="panel_comparacion"):
            encabezado("Comparación de series", unidad)
            tabla_comparada = pd.concat({t.indicador.iloc[0]: t.set_index("fecha").valor for t in recortes}, axis=1).sort_index()
            mostrar(grafico_comparado(tabla_comparada, unidad, recortar=False, altura=330), "macro-comparacion")
    if recortes:
        descarga(pd.concat(recortes, ignore_index=True), "series-macro.csv")


def portada_rem(datos):
    mensual = datos.loc[datos.grupo.eq(CONJUNTO) & datos.tipo.eq("M")]
    actual = mensual.encuesta.max()
    previa = str(pd.Period(actual, freq="M") - 1)
    objetivo = str(pd.Period(actual, freq="M") + 1)
    comparar = mensual.loc[mensual.encuesta.isin([previa, actual])]
    revision = comparar.loc[comparar.objetivo.eq(objetivo)].pivot(index="variable", columns="encuesta", values="mediana")
    tarjetas = []
    for variable, nombre, unidad, glyph in (("ipc", "Inflación mensual", "%", "porcentaje"),
                                            ("dolar", "Dólar mayorista", "ARS/USD", "dolar"),
                                            ("tamar", "TAMAR", "% TNA", "banco")):
        if variable not in revision.index or pd.isna(revision.loc[variable].get(actual)):
            continue
        valor = revision.loc[variable, actual]
        previo = revision.loc[variable].get(previa)
        decimales = 1 if variable == "ipc" else 2
        diferencia = round(valor - previo, decimales) if pd.notna(previo) else None
        unidad_delta = "ARS/USD" if variable == "dolar" else "p.p."
        cambio = "Sin dato en la edición previa" if diferencia is None else (
            f"{'+' if diferencia > 0 else ''}{numero(diferencia, decimales)} {unidad_delta} vs. edición previa")
        tarjetas.append(
            f'<article class="metric"><div class="metric-top"><span class="metric-icon">{icono(glyph)}</span>'
            f'<span class="metric-label">{nombre}</span></div><div class="metric-value">{numero(valor, decimales)} '
            f'{unidad}</div><div class="metric-comparison">{escape(cambio)}</div></article>')
    with st.container(key="panel_rem_portada"):
        encabezado(f"REM de {periodo(actual, 'M')}", f"Consenso para {periodo(objetivo, 'M')} · mediana de los participantes")
        st.markdown('<div class="metrics rem-metrics">' + "".join(tarjetas) + '</div>', unsafe_allow_html=True)
        if "ipc" in revision.index and {actual, previa}.issubset(revision.columns):
            anterior, nuevo = revision.loc["ipc", [previa, actual]]
            if pd.notna(anterior) and pd.notna(nuevo):
                diferencia = round(nuevo - anterior, 1)
                cambio = ("quedó sin cambios" if diferencia == 0 else
                          f"{'subió' if diferencia > 0 else 'bajó'} de {numero(anterior)} % a {numero(nuevo)} %")
                st.markdown(f"**La inflación esperada para {periodo(objetivo, 'M')} {cambio}.**")
    with st.container(key="panel_rem_senda"):
        variables = [v for v in ("ipc", "nucleo", "dolar", "tamar", "badlar", "exportaciones", "importaciones")
                     if v in set(comparar.loc[comparar.encuesta.eq(actual), "variable"])]
        variable = st.selectbox("Variable mensual", variables, format_func=lambda v: VARIABLES[v].nombre)
        tabla = comparar.loc[comparar.variable.eq(variable) & comparar.objetivo.ge(actual)]
        senda = tabla.pivot(index="objetivo", columns="encuesta", values="mediana").sort_index()
        senda.columns = [periodo(columna, "M") for columna in senda]
        senda.index = pd.to_datetime(senda.index)
        encabezado("Qué cambió en la senda esperada", "Mediana de las dos ediciones por mes objetivo")
        mostrar(grafico_comparado(senda[senda.columns[::-1]], VARIABLES[variable].unidad, recortar=False), "rem-sendas")
        descarga(senda.rename_axis("mes_objetivo").reset_index(), f"rem-senda-{variable}.csv")
    anuales = datos.loc[datos.grupo.eq(CONJUNTO) & datos.tipo.eq("Y") & datos.encuesta.isin([actual, previa])]
    anios = sorted(anuales.loc[anuales.encuesta.eq(actual), "objetivo"].unique())
    if not anios:
        return
    with st.container(key="panel_rem_anual"):
        encabezado("Escenario anual", "Inflación a diciembre, crecimiento del PIB y agregados anuales")
        anio = st.selectbox("Año del escenario", anios)
        comparacion = anuales.loc[anuales.objetivo.eq(anio)].pivot(index="variable", columns="encuesta", values="mediana")
        filas = []
        for variable in ("ipc", "pib", "primario", "exportaciones", "importaciones"):
            if variable not in comparacion.index or actual not in comparacion or pd.isna(comparacion.loc[variable, actual]):
                continue
            nuevo = comparacion.loc[variable, actual]
            anterior = comparacion.loc[variable].get(previa)
            cambio = nuevo - anterior if pd.notna(anterior) else None
            unidad = VARIABLES[variable].unidad
            filas.append({"Variable": VARIABLES[variable].nombre, "Consenso": nuevo,
                          "Edición previa": anterior, "Revisión": cambio, "Unidad": unidad})
        st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch", column_config={
            nombre: st.column_config.NumberColumn(nombre, format="%.2f")
            for nombre in ("Consenso", "Edición previa", "Revisión")
        })
        st.caption("Inflación anual = diciembre contra diciembre. PIB = variación del promedio anual. Fiscal y comercio = totales del año.")


def vista_ediciones(datos):
    ediciones = sorted(datos.loc[datos.grupo.eq(CONJUNTO), "encuesta"].unique(), reverse=True)
    controles = st.columns(3)
    with controles[0]:
        encuesta = st.selectbox("Edición del REM", ediciones, format_func=lambda x: periodo(x, "M"))
    with controles[1]:
        variable = st.selectbox("Variable del informe", [None, *VARIABLES],
                                format_func=lambda x: VARIABLES[x].nombre if x else "Todas")
    with controles[2]:
        tipo = st.selectbox("Período del pronóstico", [None, *TIPOS], format_func=lambda x: TIPOS[x] if x else "Todos")
    resumen = not (variable or tipo) and st.toggle("Mostrar una fila por variable", value=True)
    clave = ["variable", "tipo", "objetivo"]
    actual = datos.loc[datos.encuesta.eq(encuesta)]
    anterior = str(pd.Period(encuesta, freq="M") - 1)
    previo = datos.loc[datos.encuesta.eq(anterior) & datos.grupo.eq(CONJUNTO), clave + ["mediana"]]
    top = actual.loc[actual.grupo.eq(TOP), clave + ["mediana"]]
    tabla = (actual.loc[actual.grupo.eq(CONJUNTO)].merge(previo.rename(columns={"mediana": "mediana_anterior"}),
                                                         on=clave, how="left", validate="one_to_one")
             .merge(top.rename(columns={"mediana": "top_10"}), on=clave, how="left", validate="one_to_one"))
    if variable:
        tabla = tabla.loc[tabla.variable.eq(variable)]
    if tipo:
        tabla = tabla.loc[tabla.tipo.eq(tipo)]
    if resumen:
        preferencia = {"ipc": "M", "nucleo": "M", "dolar": "M", "tamar": "M", "badlar": "M",
                       "pib": "Y", "desocupacion": "Q", "exportaciones": "Y", "importaciones": "Y", "primario": "Y"}
        filas = []
        for clave_variable, grupo in tabla.groupby("variable"):
            preferido = grupo.loc[grupo.tipo.eq(preferencia[clave_variable])]
            if preferido.empty:
                preferido = grupo.loc[grupo.tipo.eq(grupo.tipo.iloc[0])]
            tipo_preferido = preferido.tipo.iloc[0]
            if tipo_preferido != "H":
                actual = str(pd.Period(encuesta, freq="M").asfreq(tipo_preferido))
                if clave_variable in {"tamar", "badlar", "dolar"} and tipo_preferido == "M":
                    actual = str(pd.Period(encuesta, freq="M") + 1)
                futuros = preferido.loc[preferido.objetivo.ge(actual)]
                if not futuros.empty:
                    preferido = futuros
            filas.append(preferido.sort_values("objetivo").head(1))
        tabla = pd.concat(filas, ignore_index=True)
    if tabla.empty:
        st.info("Esta edición no tiene pronósticos para esa selección.")
        return
    tabla = tabla.assign(
        revision=lambda t: t.mediana - t.mediana_anterior,
        Variable=lambda t: t.variable.map(lambda k: VARIABLES[k].nombre),
        Unidad=lambda t: t.variable.map(lambda k: VARIABLES[k].unidad),
        Período=[periodo(valor, t) for valor, t in zip(tabla.objetivo, tabla.tipo)],
    ).sort_values(["Variable", "tipo", "objetivo"])
    with st.container(key="panel_edicion"):
        encabezado(f"REM de {periodo(encuesta, 'M')}", f"Comparación con la edición de {periodo(anterior, 'M')} · mediana del conjunto y Top 10", "tabla")
        st.dataframe(tabla, column_order=["Variable", "Período", "Unidad", "mediana", "mediana_anterior", "revision",
                                          "top_10", "p10", "p90", "participantes"],
                     hide_index=True, width="stretch", height=410 if resumen else 430, column_config={
                         "mediana": "Mediana", "mediana_anterior": "Edición previa", "revision": "Revisión",
                         "top_10": "Mediana Top 10", "p10": "P10", "p90": "P90", "participantes": "Respuestas",
                     })
        st.caption("La revisión compara el mismo período objetivo o, para horizontes móviles, el mismo plazo de cada edición.")
        descarga(tabla, f"rem-edicion-{encuesta}.csv")


def vista_revisiones(datos, series, corte):
    variable, tipo, filas = elegir_variable(datos, "revision")
    objetivos = sorted(filas.objetivo.unique(), key=int if tipo == "H" else None, reverse=tipo != "H")
    reales_por_periodo = reales(variable, tipo, series, corte)
    primero_comparable = next((i for i, objetivo in enumerate(objetivos) if objetivo in reales_por_periodo.index), 0)
    izquierda, derecha = st.columns([2, 1])
    with izquierda:
        objetivo = st.selectbox("Horizonte móvil" if tipo == "H" else "Período pronosticado", objetivos,
                                index=primero_comparable, format_func=lambda x: periodo(x, tipo),
                                key=f"objetivo_{variable}_{tipo}")
    with derecha:
        medida = st.radio("Estadístico", ["mediana", "promedio"], format_func=str.capitalize, horizontal=True)
    resultado = con_error(filas.loc[filas.objetivo.eq(objetivo)].sort_values("encuesta"), reales_por_periodo, tipo)
    nota = "Cada edición pronostica un período distinto a igual plazo" if tipo == "H" else "Un mismo período objetivo a través de distintas ediciones"
    with st.container(key="panel_revisiones"):
        encabezado(f"{VARIABLES[variable].nombre} · {periodo(objetivo, tipo)}", nota)
        mostrar(tendencia_rem(resultado, VARIABLES[variable].unidad, medida), "revision-rem")
        if reales_por_periodo.get(objetivo) is None:
            st.caption("La selección no tiene un observado comparable en la copia.")
        st.dataframe(resultado.sort_values(["encuesta", "grupo"], ascending=[False, True]), hide_index=True, width="stretch",
                     column_order=["encuesta", "grupo", "mediana", "promedio", "p10", "p90", "participantes", "observado", "error"],
                     column_config={"encuesta": "Edición", "grupo": "Grupo", "mediana": "Mediana", "promedio": "Promedio",
                                    "p10": "P10", "p90": "P90", "participantes": "Respuestas",
                                    "observado": "Observado", "error": "Error de la mediana"})
        descarga(resultado, f"rem-revisiones-{variable}-{objetivo}.csv")


def vista_errores(datos, series, corte):
    comparables = [(clave, tipo) for clave, ficha in VARIABLES.items() for tipo in ficha.observados]
    variable, tipo = st.selectbox("Serie comparable", comparables,
                                  format_func=lambda par: f"{VARIABLES[par[0]].nombre} · {TIPOS[par[1]].lower()}")
    filas = datos.loc[datos.variable.eq(variable) & datos.tipo.eq(tipo)]
    con_observados = con_error(filas, reales(variable, tipo, series, corte), tipo)
    con_observados = con_observados.loc[con_observados.horizonte.ge(0) & con_observados.error.notna()]
    if con_observados.empty:
        st.info("Todavía no hay pronósticos emparejados con observados para esta serie.")
        return
    izq, der = st.columns(2)
    with izq:
        grupo = st.selectbox("Grupo evaluado", [g for g in (CONJUNTO, TOP) if g in set(con_observados.grupo)])
    muestra = con_observados.loc[con_observados.grupo.eq(grupo)].copy()
    with der:
        anios = sorted(muestra.objetivo.str[:4].astype(int).unique())
        intervalo = st.select_slider("Años de los períodos objetivo", options=anios,
                                     value=(anios[0], anios[-1])) if len(anios) > 1 else (anios[0], anios[0])
    muestra = muestra.loc[muestra.objetivo.str[:4].astype(int).between(*intervalo)]
    resumen = muestra.assign(absoluto=muestra.error.abs()).groupby("horizonte", as_index=False).agg(
        evaluados=("error", "size"), sesgo=("error", "mean"), mae=("absoluto", "mean"),
    )
    unidad = unidad_cambio(VARIABLES[variable].unidad)
    tiempo = {"M": "meses", "Q": "trimestres", "Y": "años"}[tipo]
    celdas = muestra.groupby(["horizonte", "objetivo"]).error
    matriz = celdas.mean().unstack()
    conteos = celdas.size().unstack().reindex_like(matriz)
    escala = max(muestra.error.abs().max(), 0.01)
    figura = go.Figure(go.Heatmap(
        z=matriz.values, x=matriz.columns, y=[f"{x}" for x in matriz.index],
        zmin=-escala, zmax=escala, colorscale=[[0, "#31658c"], [.5, "#f8f7f4"], [1, "#bc3f16"]],
        colorbar=dict(title=unidad), hoverongaps=False, customdata=conteos.values,
        hovertemplate=(f"Objetivo %{{x}}<br>Horizonte %{{y}} {tiempo}<br>Error medio %{{z:,.2f}} {unidad}"
                       "<br>Pronósticos %{customdata:.0f}<extra></extra>"),
    ))
    estilo(figura, f"Horizonte ({tiempo})")
    figura.update_layout(height=320, hovermode="closest")
    salto = max(1, (len(matriz.columns) + 9) // 10)
    marcas = matriz.columns[::salto]
    figura.update_xaxes(type="category", tickmode="array", tickvals=marcas,
                        ticktext=[periodo(valor, tipo) for valor in marcas])
    figura.update_yaxes(type="category", nticks=None)
    with st.container(key="panel_errores"):
        encabezado("Error de pronóstico por período y horizonte", f"Mediana menos observado · {unidad}")
        mostrar(figura, "rem-errores")
        st.dataframe(resumen.round(3), hide_index=True, width="stretch", column_config={
            "horizonte": f"Horizonte ({tiempo})", "evaluados": "Pronósticos evaluados",
            "sesgo": f"Error medio ({unidad})", "mae": f"Error absoluto medio ({unidad})",
        })
        st.caption("Azul indica subestimación y naranja indica sobreestimación. Si un período y horizonte reúne varias ediciones, la celda muestra su error medio.")
        descarga(muestra.sort_values(["objetivo", "horizonte"]), f"rem-errores-{variable}-{tipo}.csv")


if not SNAPSHOT.is_file():
    st.title("Macroeconomía Argentina")
    st.error("Falta la copia de datos. Ejecutá python datos.py desde la carpeta del tablero.")
    st.stop()

corte, series, pronosticos, conflictos, precios, sectores = cargar(SNAPSHOT, SNAPSHOT.stat().st_mtime_ns)
if not precios or "variable" not in pronosticos or set(SERIES).difference(series):
    st.error("La copia de datos corresponde a una versión anterior. Actualizala con python datos.py.")
    st.stop()
indices = pd.DataFrame.from_dict(precios["indices"], orient="index")
indices.index = pd.to_datetime(indices.index)
indices = indices.sort_index()

st.markdown(
    f'<header class="appbar"><div class="appbar-brand"><span class="appmark">{icono("grafico")}</span>'
    '<div><h1>Macroeconomía Argentina</h1><div class="appbar-subtitle">Lic. José Ignacio González Cabañas</div></div>'
    f'</div><div class="appbar-meta"><span>Datos descargados el {pd.Timestamp(corte):%d/%m/%Y}</span>'
    '<span>BCRA · INDEC · Secretaría de Hacienda</span></div></header>',
    unsafe_allow_html=True,
)
with st.container(key="navegacion"):
    pagina = st.segmented_control("Sección", ["Panorama", *TEMAS, "REM"], default="Panorama",
                                  format_func=lambda tema: NAV_LABELS.get(tema, tema),
                                  required=True, label_visibility="collapsed", width="stretch", key="pagina")
# El REM conserva sus propios períodos. Series y precios relativos tienen sus propios filtros.
if pagina != "REM":
    with st.container(key="periodo_global"):
        izquierda, derecha = st.columns([1, 3], vertical_alignment="center")
        with izquierda:
            st.markdown('<div class="range-label">Período de gráficos</div>', unsafe_allow_html=True)
        with derecha:
            rango = st.segmented_control("Período de gráficos temáticos", list(PERIODOS_GRAFICO),
                                          default=st.session_state.get("periodo_macro", "5 años"),
                                          required=True, label_visibility="collapsed", key="rango_widget")
            st.session_state["periodo_macro"] = rango
        st.caption("Desde el último dato de cada gráfico. Las series con fechas propias, los precios relativos y las revisiones REM conservan su rango.")
if pagina == "Panorama":
    vista_panorama(series, pronosticos, corte, indices)
elif pagina == "REM":
    portada, edicion, revisiones, errores = st.tabs(["En breve", "Ediciones", "Revisiones", "Errores históricos"])
    with portada:
        portada_rem(pronosticos)
    with edicion:
        vista_ediciones(pronosticos)
    with revisiones:
        vista_revisiones(pronosticos, series, corte)
    with errores:
        vista_errores(pronosticos, series, corte)
else:
    vista_macro(series, indices, precios["nombres"], pagina, sectores)

with st.expander("Fuentes y metodología"):
    st.markdown(f"""- [API de Estadísticas Monetarias v4 del BCRA](https://www.bcra.gob.ar/apis-banco-central/) · dinero, reservas, tipo de cambio, tasas y crédito.
- [IPC nacional y aperturas del INDEC]({IPC_CSV}) · índices y variaciones oficiales. Precio relativo = (índice del rubro / IPC general) del mes dividido por ese mismo cociente en el mes base. Todos parten de 1 en la fecha elegida.
- [EMAE por sector del INDEC]({EMAE_SECTORES}) · 15 ramas e impuestos netos de subsidios. Índices originales de volumen físico, base 2004=100, desde 2004. Variaciones interanuales y acumuladas contra iguales períodos.
- [API de Series de Tiempo](https://datos.gob.ar/es/apis) · indicadores de INDEC y del Ministerio de Economía.
- [Histórico oficial del REM]({REM}) · conjunto de participantes y Top 10 por variable, según la cobertura que publica el BCRA.
- Para tipo de cambio y tasas se usa el promedio de las observaciones diarias publicadas de meses cerrados. El IPC anual se compara con diciembre contra diciembre. El PIB trimestral usa la serie desestacionalizada y el anual usa el promedio de los cuatro trimestres. Para comercio y resultado fiscal anual se suman los 12 meses.
- El error usa la última versión disponible del dato observado. El horizonte 0 corresponde a una encuesta hecha dentro del período objetivo. El horizonte 1 significa un período de anticipación. Los errores históricos excluyen las encuestas realizadas después del período objetivo.
""")
    if conflictos:
        st.caption(f"Se omitieron {len(conflictos)} combinaciones con registros contradictorios en la planilla histórica.")
        st.dataframe(pd.DataFrame(conflictos), hide_index=True)
    rangos = pd.DataFrame([
        {"Indicador": SERIES[k].nombre, "Desde": tabla.fecha.min().date(), "Hasta": tabla.fecha.max().date(),
         "Observaciones": len(tabla), "Fuente": SERIES[k].fuente}
        for k, tabla in series.items()
    ])
    st.dataframe(rangos, hide_index=True, width="stretch")
    st.caption("La fecha de descarga identifica esta copia. Cada fuente tiene su propio período publicado y su propia cobertura histórica.")




