"""Transformaciones para precios relativos, crédito y resultado fiscal."""

from io import BytesIO

import pandas as pd

IPC_CSV = "https://www.indec.gob.ar/ftp/cuadros/economia/serie_ipc_divisiones.csv"
PIB_ID = "4.4_OGP_2004_T_17"
GRUPOS_IPC = {
    "Divisiones": tuple(f"{n:02d}" for n in range(1, 13)),
    "Categorías": ("Núcleo", "Regulados", "Estacional"),
    "Bienes y servicios": ("B", "S"),
}


def leer_ipc(contenido, corte):
    csv = pd.read_csv(BytesIO(contenido), sep=";", encoding="latin1", dtype=str)
    codigos = {"0", *(c for grupo in GRUPOS_IPC.values() for c in grupo)}
    filas = csv.loc[csv.Region.eq("Nacional") & csv.Codigo.isin(codigos)].copy()
    filas["fecha"] = pd.to_datetime(filas.Periodo, format="%Y%m")
    filas = filas.loc[filas.fecha <= pd.Timestamp(corte)]
    for columna in ("Indice_IPC", "v_m_IPC", "v_i_a_IPC"):
        filas[columna] = pd.to_numeric(filas[columna].str.replace(",", ".", regex=False), errors="raise")
    if filas.duplicated(["fecha", "Codigo"]).any() or set(filas.Codigo) != codigos:
        raise ValueError("La planilla del IPC tiene códigos faltantes o meses duplicados")
    indices = filas.pivot(index="fecha", columns="Codigo", values="Indice_IPC").sort_index()
    if indices.isna().any().any() or (indices <= 0).any().any():
        raise ValueError("Hay índices del IPC faltantes o no positivos")
    nombres = filas.dropna(subset=["Descripcion"]).drop_duplicates("Codigo").set_index("Codigo").Descripcion.to_dict()
    nombres.update({"0": "IPC nacional", "Núcleo": "Núcleo", "Regulados": "Regulados",
                    "Estacional": "Estacionales", "B": "Bienes", "S": "Servicios"})
    tasas = {}
    for clave, codigo, campo in (("ipc", "0", "v_m_IPC"), ("ipc_ia", "0", "v_i_a_IPC"),
                                ("nucleo", "Núcleo", "v_m_IPC"), ("nucleo_ia", "Núcleo", "v_i_a_IPC")):
        tasa = filas.loc[filas.Codigo.eq(codigo)].set_index("fecha")[campo].dropna().sort_index()
        tasas[clave] = [[f"{fecha:%Y-%m-%d}", float(valor)] for fecha, valor in tasa.items()]
    indices.index = indices.index.strftime("%Y-%m-%d")
    tasas["nucleo_indice"] = [[fecha, float(valor)] for fecha, valor in indices["Núcleo"].items()]
    return {"nombres": nombres, "indices": indices.to_dict(orient="index")}, tasas


def relativos(indices, base):
    relacion = indices.drop(columns="0").div(indices["0"], axis=0)
    return relacion.loc[base:].div(relacion.loc[base]).mul(100)


def serie_periodica(tabla, frecuencia):
    return tabla.set_index(tabla.fecha.dt.to_period(frecuencia)).valor.sort_index()


def ventana_completa(serie, periodos):
    calendario = pd.period_range(serie.index.min(), serie.index.max(), freq=serie.index.freq)
    return serie.reindex(calendario).rolling(periodos, min_periods=periodos).sum()


def credito_mensual(tabla):
    diario = tabla.sort_values("fecha")
    cierres = diario.groupby(diario.fecha.dt.to_period("M")).tail(1)
    periodos = cierres.fecha.dt.to_period("M")
    # Una observación del mes siguiente confirma que el mes anterior terminó en la fuente.
    return serie_periodica(cierres.loc[periodos < periodos.max()], "M")


def magnitudes(series, ipc, base, nominal=False):
    deflactor = ipc["0"].copy()
    deflactor.index = deflactor.index.to_period("M")
    factor = 1.0 if nominal else deflactor.loc[base] / deflactor
    pib = serie_periodica(series["pib_nominal"], "Q")
    # INDEC publica el trimestre a tasa anual. El promedio de cuatro
    # trimestres representa la producción efectiva de esos doce meses.
    denominador = ventana_completa(pib, 4) / 4
    credito = credito_mensual(series["credito"])
    cierre = credito.loc[credito.index.month.isin([3, 6, 9, 12])].copy()
    cierre.index = cierre.index.asfreq("Q")
    mensual = {"Crédito privado en pesos": credito.mul(factor)}
    cocientes = {"Crédito privado en pesos": cierre.div(denominador).mul(100)}
    for clave, nombre in (("primario", "Resultado primario"), ("financiero", "Resultado financiero")):
        flujo = serie_periodica(series[clave], "M")
        mensual[nombre] = ventana_completa(flujo.mul(factor), 12)
        suma = ventana_completa(flujo, 12)
        fin_trimestre = suma.loc[suma.index.month.isin([3, 6, 9, 12])].copy()
        fin_trimestre.index = fin_trimestre.index.asfreq("Q")
        cocientes[nombre] = fin_trimestre.div(denominador).mul(100)
    return pd.DataFrame(mensual).dropna(how="all"), pd.DataFrame(cocientes).dropna(how="all")


def saldos_comparables(series, claves, ipc, base, medida):
    """Saldos nominales, reales o relativos al PIB, sin interpolar el PIB."""
    precios = ipc["0"].set_axis(ipc.index.to_period("M"))
    denominador = ventana_completa(serie_periodica(series["pib_nominal"], "Q"), 4) / 4
    columnas = {}
    for clave in claves:
        saldo = credito_mensual(series[clave])
        if medida == "% del PIB":
            saldo = saldo.loc[saldo.index.month.isin([3, 6, 9, 12])]
            saldo.index = saldo.index.asfreq("Q")
            saldo = saldo.div(denominador).mul(100)
        elif medida in ("Pesos constantes", "Variación real interanual"):
            saldo = saldo.mul(precios.loc[base]).div(precios)
            if medida == "Variación real interanual":
                calendario = pd.period_range(saldo.index.min(), saldo.index.max(), freq="M")
                saldo = saldo.reindex(calendario).pct_change(12, fill_method=None).mul(100)
        columnas[clave] = saldo
    return pd.DataFrame(columnas).dropna(how="all")
