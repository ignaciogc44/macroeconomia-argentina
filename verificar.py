"""Comprobaciones de integridad y regresión para la copia del tablero.

Ejecutar con python verificar.py antes de subir una actualización de datos.
"""

import json
import math
from pathlib import Path

import pandas as pd

from analisis import credito_mensual, magnitudes, relativos, saldos_comparables
from catalogo import SERIES


def verificar():
    datos = json.loads(Path(__file__).with_name("datos.json").read_text(encoding="utf-8"))
    assert datos.get("historia_completa"), "Actualizar con datos.py para cargar las historias completas"
    assert set(datos["series"]) == set(SERIES), "La copia no coincide con el catálogo"
    series = {}
    for clave, filas in datos["series"].items():
        tabla = pd.DataFrame(filas, columns=["fecha", "valor"])
        tabla["fecha"] = pd.to_datetime(tabla.fecha)
        assert tabla.fecha.is_unique and tabla.fecha.is_monotonic_increasing, clave
        assert tabla.valor.map(math.isfinite).all(), clave
        series[clave] = tabla
    indices = pd.DataFrame.from_dict(datos["ipc_aperturas"]["indices"], orient="index")
    indices.index = pd.to_datetime(indices.index)
    indices = indices.sort_index()
    base = indices.index[-1].to_period("M")
    tabla_relativa = relativos(indices, indices.index[0])
    assert tabla_relativa.iloc[0].eq(100).all()
    nombre = "04"
    esperado = 100 * (indices[nombre].iloc[-1] / indices[nombre].iloc[0]) / (indices["0"].iloc[-1] / indices["0"].iloc[0])
    assert math.isclose(tabla_relativa[nombre].iloc[-1], esperado)

    real, pib = magnitudes(series, indices, base)
    nominal, _ = magnitudes(series, indices, base, nominal=True)
    assert nominal.index.min() <= real.index.min()
    trimestre = pib["Crédito privado en pesos"].dropna().index[-1]
    pib_datos = series["pib_nominal"].set_index("fecha").valor
    # Trimestres anualizados: el flujo de doce meses es su promedio.
    pib_12 = pib_datos.loc[pib_datos.index <= trimestre.end_time].tail(4).mean()
    mensual = credito_mensual(series["credito"])
    cierre = mensual.loc[str(trimestre.asfreq("M", how="end"))]
    assert math.isclose(pib.loc[trimestre, "Crédito privado en pesos"], 100 * cierre / pib_12)
    generic = saldos_comparables(series, ["credito"], indices, base, "% del PIB")
    assert math.isclose(generic.loc[trimestre, "credito"], 100 * cierre / pib_12)
    rem = pd.DataFrame(datos["rem"])
    assert not rem.duplicated(["variable", "tipo", "objetivo", "encuesta", "grupo"]).any()
    assert rem.grupo.isin(["Conjunto", "Top 10"]).all()
    print(f"Copia validada: {len(series)} series, {len(rem)} pronósticos. Crédito/PIB usa el PIB anualizado correctamente.")


if __name__ == "__main__":
    verificar()
