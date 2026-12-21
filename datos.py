"""Actualiza la copia local a partir de las fuentes oficiales."""

import json
import math
import tempfile
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from analisis import IPC_CSV, leer_ipc
from catalogo import BCRA, DATOS, ITCRM, REM, SERIES
from rem import pronosticos
from sectores import EMAE_SECTORES, EMAE_TOTAL, leer_sectores, leer_emae

ROOT = Path(__file__).resolve().parent
SNAPSHOT = ROOT / "datos.json"


def sesion():
    cliente = requests.Session()
    cliente.mount("https://", HTTPAdapter(max_retries=Retry(
        total=3, backoff_factor=0.6, status_forcelist=(429, 500, 502, 503, 504),
    )))
    return cliente


def obtener(cliente, url, **params):
    respuesta = cliente.get(url, params=params, timeout=(8, 35))
    respuesta.raise_for_status()
    return respuesta


def normalizar(serie):
    tabla = pd.DataFrame(serie, columns=["fecha", "valor"])
    tabla["fecha"] = pd.to_datetime(tabla["fecha"], errors="raise")
    tabla["valor"] = pd.to_numeric(tabla["valor"], errors="raise")
    tabla = tabla.dropna().sort_values("fecha")
    if tabla.empty or tabla["fecha"].duplicated().any() or not tabla.valor.map(math.isfinite).all():
        raise ValueError("Serie vacía, con períodos repetidos o con valores no finitos")
    return [[fecha.date().isoformat(), float(valor)] for fecha, valor in tabla.itertuples(index=False)]


def monetaria(cliente, identificador, hasta):
    registros = []
    while True:
        respuesta = obtener(cliente, f"{BCRA}/{identificador}",
                            hasta=hasta, limit=3000, offset=len(registros)).json()
        total = respuesta["metadata"]["resultset"]["count"]
        detalle = [fila for bloque in respuesta["results"] for fila in bloque["detalle"]]
        if not detalle:
            raise ValueError(f"Página vacía en la serie {identificador}")
        registros.extend((fila["fecha"], fila["valor"]) for fila in detalle)
        if len(registros) >= total:
            return normalizar(registros)


def descargar_serie(ficha, hoy):
    with sesion() as cliente:
        if isinstance(ficha.codigo, int):
            return monetaria(cliente, ficha.codigo, hoy)
        if ficha.codigo == "itcrm":
            libro = BytesIO(obtener(cliente, ITCRM).content)
            filas = pd.read_excel(libro, sheet_name="ITCRM y bilaterales", skiprows=2, header=None, usecols=[0, 1])
            fechas = pd.to_datetime(filas[0].astype(str), format="mixed", errors="coerce")
            valores = pd.to_numeric(filas[1], errors="coerce")
            validas = fechas.notna() & fechas.le(pd.Timestamp(hoy)) & valores.notna()
            return normalizar(zip(fechas[validas], valores[validas]))
        filas = []
        while True:
            respuesta = obtener(cliente, DATOS, ids=ficha.codigo, limit=5000, start=len(filas)).json()
            pagina = respuesta["data"]
            if not pagina:
                raise ValueError(f"Página vacía para {ficha.codigo}")
            filas.extend(pagina)
            if len(filas) >= respuesta.get("count", len(filas)):
                break
        return normalizar((fecha, valor * ficha.escala) for fecha, valor in filas
                          if valor is not None and fecha <= hoy)


def indice(filas, frecuencia):
    fechas, valores = zip(*filas)
    periodos = pd.DatetimeIndex(fechas).to_period(frecuencia)
    if periodos.has_duplicates:
        raise ValueError("Más de una observación por período")
    return pd.Series(valores, index=periodos, dtype=float).sort_index()


def regularizar(serie):
    return serie.reindex(pd.period_range(serie.index.min(), serie.index.max(), freq=serie.index.freq))


def variacion(serie, periodos):
    return regularizar(serie).pct_change(periodos, fill_method=None).mul(100).dropna()


def anuales_completos(serie, observaciones, agregacion):
    grupos = serie.groupby(serie.index.asfreq("Y"))
    return grupos.agg(agregacion).loc[grupos.size().eq(observaciones)]


def calcular_series(series):
    pib = indice(series["pib"], "Q")
    pib_sa = indice(series["pib_sa"], "Q")
    exportaciones = indice(series["exportaciones"], "M")
    importaciones = indice(series["importaciones"], "M")
    saldo = exportaciones.sub(importaciones).dropna()
    derivadas = {
        "emae": variacion(indice(series["emae_nivel"], "M"), 12),
        "emae_sa": variacion(indice(series["emae_nivel_sa"], "M"), 1),
        "pib_ia": variacion(pib, 4),
        "pib_trim": variacion(pib_sa, 1),
        "pib_anual": variacion(anuales_completos(pib, 4, "mean"), 1),
        "saldo": saldo,
        "exportaciones_ia": variacion(exportaciones, 12),
        "importaciones_ia": variacion(importaciones, 12),
        "saldo_12": regularizar(saldo).rolling(12).sum().dropna(),
        "ipi_ia": variacion(indice(series["ipi"], "M"), 12),
        "construccion_ia": variacion(indice(series["construccion"], "M"), 12),
    }
    for clave in ("primario", "financiero"):
        mensual = indice(series[clave], "M")
        derivadas[f"{clave}_12"] = regularizar(mensual).rolling(12).sum().dropna()
        derivadas[f"{clave}_anual"] = anuales_completos(mensual, 12, "sum")
    return {clave: normalizar(zip(serie.index.to_timestamp(), serie)) for clave, serie in derivadas.items()}


def actualizar():
    hoy = pd.Timestamp.now(tz="America/Argentina/Buenos_Aires").date().isoformat()
    with ThreadPoolExecutor(max_workers=5) as pool, sesion() as cliente:
        descargas = {clave: pool.submit(descargar_serie, ficha, hoy)
                     for clave, ficha in SERIES.items() if ficha.codigo not in (None, "ipc_indec", "emae_indec")}
        rem, omitidos = pronosticos(BytesIO(obtener(cliente, REM).content))
        precios, series = leer_ipc(obtener(cliente, IPC_CSV).content, hoy)
        sectores = leer_sectores(obtener(cliente, EMAE_SECTORES).content, hoy)
        series.update(leer_emae(obtener(cliente, EMAE_TOTAL).content, hoy))
        for clave, futuro in descargas.items():
            try:
                series[clave] = futuro.result()
            except (requests.RequestException, KeyError, ValueError) as error:
                raise RuntimeError(f"No se pudo actualizar {SERIES[clave].nombre}") from error
            print(f"{clave}: {len(series[clave])} datos hasta {series[clave][-1][0]}", flush=True)
    series.update(calcular_series(series))
    contenido = {"version": 5, "historia_completa": True, "descarga": hoy, "series": series, "ipc_aperturas": precios,
                 "actividad_sectores": sectores,
                 "rem": rem, "rem_conflictos": omitidos}
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=ROOT, delete=False) as archivo:
        temporal = Path(archivo.name)
    try:
        temporal.write_text(json.dumps(contenido, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
                            encoding="utf-8")
        temporal.replace(SNAPSHOT)
    finally:
        temporal.unlink(missing_ok=True)
    return contenido


if __name__ == "__main__":
    datos = actualizar()
    print(f"{len(datos['series'])} series y {len(datos['rem'])} registros del REM.")
