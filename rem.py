"""Normalización del histórico del REM y emparejamiento de observados."""

import json
import re
from dataclasses import dataclass
from datetime import date

import pandas as pd

CONJUNTO = "Conjunto"
TOP = "Top 10"
TIPOS = {"M": "Mensual", "Q": "Trimestral", "Y": "Anual", "H": "Horizonte móvil"}


@dataclass(frozen=True)
class Variable:
    nombre: str
    unidad: str
    observados: dict


VARIABLES = {
    "ipc": Variable("Inflación nacional", "%", {"M": ("ipc", "directo"), "Y": ("ipc_ia", "diciembre")}),
    "nucleo": Variable("Inflación núcleo", "%", {"M": ("nucleo", "directo"), "Y": ("nucleo_ia", "diciembre")}),
    "dolar": Variable("Dólar mayorista A 3500", "ARS por USD", {"M": ("dolar", "promedio")}),
    "tamar": Variable("TAMAR · bancos privados", "% TNA", {"M": ("tamar", "promedio")}),
    "badlar": Variable("BADLAR · bancos privados", "% TNA", {"M": ("badlar", "promedio")}),
    "pib": Variable("PIB real", "%", {"Q": ("pib_trim", "directo"), "Y": ("pib_anual", "directo")}),
    "desocupacion": Variable("Desocupación abierta", "% de la PEA", {"Q": ("desocupacion", "directo")}),
    "exportaciones": Variable("Exportaciones de bienes FOB", "millones USD", {
        "M": ("exportaciones", "directo"), "Y": ("exportaciones", "suma")}),
    "importaciones": Variable("Importaciones de bienes CIF", "millones USD", {
        "M": ("importaciones", "directo"), "Y": ("importaciones", "suma")}),
    "primario": Variable("Resultado primario SPNF", "miles de millones ARS", {"Y": ("primario", "suma")}),
}

NOMBRES = {
    "Precios minoristas (IPC nivel general; INDEC)": "ipc",
    "Precios minoristas (IPC núcleo; INDEC)": "nucleo",
    "Tipo de cambio nominal": "dolar",
    "Tasa de interés (TAMAR)": "tamar",
    "Tasa de interés (BADLAR)": "badlar",
    "PIB a precios constantes": "pib",
    "Desocupación abierta": "desocupacion",
    "Exportaciones": "exportaciones",
    "Importaciones": "importaciones",
    "Resultado primario del SPNF": "primario",
}
NOMBRES = {nombre.casefold(): clave for nombre, clave in NOMBRES.items()}
IDENTIDAD = ["variable", "tipo", "objetivo", "encuesta", "grupo"]
ESTADISTICOS = {"Mediana": "mediana", "Promedio": "promedio", "Percentil 10": "p10",
                "Percentil 90": "p90", "Cantidad de participantes": "participantes"}


def periodo(valor):
    if isinstance(valor, date) and not pd.isna(valor):
        return "M", f"{valor:%Y-%m}"
    texto = str(valor).strip()
    if re.fullmatch(r"20\d{2}(?:\.0)?", texto):
        return "Y", texto[:4]
    trimestre = re.fullmatch(r"Trim\. (I{1,3}|IV)-(\d{2}|20\d{2})", texto)
    if trimestre:
        romano, anio = trimestre.groups()
        return "Q", f"20{anio[-2:]}Q{('I', 'II', 'III', 'IV').index(romano) + 1}"
    movil = re.fullmatch(r"Próx\.\s*(\d+) meses", texto, flags=re.IGNORECASE)
    if movil:
        return "H", movil[1]
    return None, None


def pronosticos(libro):
    hojas = {"Base de Datos Completa": CONJUNTO, "Base Completa TOP-10": TOP}
    base = pd.read_excel(libro, sheet_name=list(hojas), header=1, engine="openpyxl")
    partes = []
    for hoja, grupo in hojas.items():
        datos = base[hoja].rename(columns=ESTADISTICOS)
        datos["variable"] = datos.Variable.astype(str).str.strip().str.casefold().map(NOMBRES)
        datos["encuesta"] = pd.to_datetime(datos["Fecha de pronóstico"], errors="coerce").dt.strftime("%Y-%m")
        datos = datos.loc[datos.variable.notna() & datos.encuesta.notna()].copy()
        referencia = datos.Referencia.astype(str).str.split(";").str[0].str.strip()
        datos = datos.loc[~datos.variable.eq("pib") | referencia.isin(["var. % trim. s.e.", "var. % prom. anual"])]
        datos[["tipo", "objetivo"]] = pd.DataFrame(datos["Período"].map(periodo).tolist(), index=datos.index)
        datos["grupo"] = grupo
        for columna in ESTADISTICOS.values():
            datos[columna] = pd.to_numeric(datos[columna], errors="coerce")
        partes.append(datos[IDENTIDAD + list(ESTADISTICOS.values())].dropna(subset=["tipo", "mediana"]))
    filas = pd.concat(partes, ignore_index=True).drop_duplicates().sort_values(IDENTIDAD)
    ambiguos = filas.duplicated(IDENTIDAD, keep=False)
    omitidos = filas.loc[ambiguos, IDENTIDAD].drop_duplicates()
    filas = filas.loc[~ambiguos].copy()
    if set(VARIABLES) != set(filas.variable) or set(filas.grupo) != {CONJUNTO, TOP}:
        raise ValueError("Cambió la cobertura del histórico del REM")
    # Una banda incoherente se deja vacía. La mediana y el promedio se conservan.
    banda_invalida = filas.p10.gt(filas.mediana) | filas.p90.lt(filas.mediana)
    filas.loc[banda_invalida, ["p10", "p90"]] = None
    return [json.loads(tabla.to_json(orient="records", double_precision=12)) for tabla in (filas, omitidos)]


def horizontes(filas, tipo):
    if tipo == "H":
        return filas.objetivo.astype(int)
    objetivo = pd.PeriodIndex(filas.objetivo, freq=tipo)
    encuesta = pd.PeriodIndex(filas.encuesta, freq="M").asfreq(tipo)
    return objetivo.asi8 - encuesta.asi8


def reales(variable, tipo, series, corte):
    comparacion = VARIABLES[variable].observados.get(tipo)
    if not comparacion:
        return pd.Series(dtype=float)
    clave, regla = comparacion
    datos = series[clave]
    valores = datos.set_index("fecha").valor.sort_index()
    if regla == "directo":
        valores.index = valores.index.to_period(tipo)
    elif regla == "diciembre":
        valores = valores.loc[valores.index.month == 12]
        valores.index = valores.index.to_period("Y")
    elif regla == "suma":
        grupos = valores.groupby(valores.index.to_period("Y"))
        meses = datos.fecha.dt.to_period("M").groupby(datos.fecha.dt.year).nunique()
        total = grupos.sum()
        valores = total.loc[total.index.year.isin(meses.index[meses.eq(12)])]
        if variable == "primario":
            valores = valores / 1000
    else:
        meses = valores.index.to_period("M")
        grupos = valores.groupby(meses)
        valores = grupos.mean().loc[grupos.size().ge(15)]
        # Si el proveedor todavía está publicando datos del último mes, se espera
        # a que esa serie tenga al menos una observación del mes siguiente.
        valores = valores.loc[valores.index < meses.max()]
    valores = valores.loc[valores.index < pd.Period(corte, freq=tipo)]
    if valores.index.has_duplicates:
        raise ValueError(f"Observados con períodos duplicados: {variable} {tipo}")
    valores.index = valores.index.astype(str)
    return valores


def con_error(filas, reales_por_periodo, tipo):
    return filas.assign(
        horizonte=horizontes(filas, tipo),
        observado=filas.objetivo.map(reales_por_periodo),
    ).assign(error=lambda t: t.mediana - t.observado)
