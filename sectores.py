"""Índices originales del EMAE por rama, publicados por INDEC."""

from io import BytesIO
import re

import pandas as pd

EMAE_SECTORES = "https://www.indec.gob.ar/ftp/cuadros/economia/sh_emae_actividad_base2004.xls"
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def leer_sectores(contenido, corte):
    tabla = pd.read_excel(BytesIO(contenido), sheet_name="Tabla Letras", header=None, engine="xlrd")
    cabecera = next(i for i, fila in tabla.iterrows()
                    if any(str(v).strip().startswith("A -") for v in fila))
    nombres = {}
    columnas = {}
    for j in range(2, tabla.shape[1]):
        nombre = re.sub(r"\s+", " ", str(tabla.iloc[cabecera, j])).strip()
        letra = re.match(r"^([A-O])\s*-\s*(.+)$", nombre)
        if letra:
            codigo, descripcion = letra.groups()
            nombres[codigo] = descripcion
        elif nombre.startswith("Impuestos netos"):
            codigo = "impuestos"
            nombres[codigo] = nombre
        else:
            raise ValueError(f"Columna sectorial desconocida: {nombre}")
        columnas[j] = codigo
    if set(nombres) != {*"ABCDEFGHIJKLMNO", "impuestos"}:
        raise ValueError("Faltan ramas del EMAE")
    anio = None
    filas = {}
    for _, fila in tabla.iloc[cabecera + 1:].iterrows():
        valor_anio = re.match(r"^(20\d{2})(?:\D|$)", str(fila.iloc[0]).strip())
        if valor_anio:
            anio = int(valor_anio.group(1))
        texto_mes = str(fila.iloc[1]).strip().lower()
        if texto_mes not in MESES:
            continue
        if anio is None:
            raise ValueError("Mes sin año en el EMAE")
        fecha = pd.Timestamp(anio, MESES.index(texto_mes) + 1, 1)
        if fecha > pd.Timestamp(corte):
            continue
        valores = pd.to_numeric(fila[list(columnas)], errors="raise")
        if valores.isna().any() or not valores.map(lambda x: 0 < x < float("inf")).all():
            raise ValueError("Índices sectoriales incompletos o no positivos")
        clave = fecha.strftime("%Y-%m-%d")
        if clave in filas:
            raise ValueError("Mes sectorial duplicado")
        filas[clave] = {columnas[j]: float(valores[j]) for j in columnas}
    indices = pd.DataFrame.from_dict(filas, orient="index").sort_index()
    fechas = pd.DatetimeIndex(indices.index)
    if indices.empty or not fechas.equals(pd.date_range(fechas.min(), fechas.max(), freq="MS")):
        raise ValueError("Historia sectorial vacía o con meses faltantes")
    return {"fuente": EMAE_SECTORES, "base": "2004=100", "nombres": nombres,
            "indices": indices.to_dict(orient="index")}
