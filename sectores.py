"""Índices originales del EMAE por rama, publicados por INDEC."""

from io import BytesIO
import re

import pandas as pd

EMAE_SECTORES = "https://www.indec.gob.ar/ftp/cuadros/economia/sh_emae_actividad_base2004.xls"
EMAE_TOTAL = "https://www.indec.gob.ar/ftp/cuadros/economia/sh_emae_mensual_base2004.xls"
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def leer_emae(contenido, corte):
    tabla = pd.read_excel(BytesIO(contenido), sheet_name="Tabla", header=None, engine="xlrd")
    cabecera = next(i for i, fila in tabla.iterrows()
                    if "Serie Original" in str(fila.iloc[2]) and "Serie Desestacionalizada" in str(fila.iloc[4]))
    columnas = {2: "emae_nivel", 4: "emae_nivel_sa", 6: "emae_tendencia"}
    resultados = {clave: [] for clave in columnas.values()}
    anio = None
    for _, fila in tabla.iloc[cabecera + 1:].iterrows():
        valor_anio = re.match(r"^(20\d{2})(?:\D|$)", str(fila.iloc[0]).strip())
        if valor_anio:
            anio = int(valor_anio.group(1))
        texto_mes = str(fila.iloc[1]).strip().lower()
        if texto_mes not in MESES:
            continue
        if anio is None:
            raise ValueError("Mes sin año en la serie del EMAE")
        fecha = pd.Timestamp(anio, MESES.index(texto_mes) + 1, 1)
        if fecha > pd.Timestamp(corte):
            continue
        for columna, clave in columnas.items():
            valor = float(fila.iloc[columna])
            if not 0 < valor < float("inf"):
                raise ValueError("Índice del EMAE inválido")
            resultados[clave].append([fecha.strftime("%Y-%m-%d"), valor])
    for filas in resultados.values():
        fechas = pd.DatetimeIndex([fila[0] for fila in filas])
        if fechas.empty or not fechas.equals(pd.date_range(fechas.min(), fechas.max(), freq="MS")):
            raise ValueError("Historia del EMAE incompleta o con meses duplicados")
    return resultados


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
