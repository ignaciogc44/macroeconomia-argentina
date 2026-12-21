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
    assert tabla_relativa.iloc[0].eq(1).all()
    nombre = "04"
    esperado = (indices[nombre].iloc[-1] / indices[nombre].iloc[0]) / (indices["0"].iloc[-1] / indices["0"].iloc[0])
    assert math.isclose(tabla_relativa[nombre].iloc[-1], esperado)
    # Cambiar la base debe recortar la historia y recalcular todos los cocientes.
    nueva_base = indices.index[len(indices) // 2]
    cambio_base = relativos(indices, nueva_base)
    assert cambio_base.index.min() == nueva_base and cambio_base.iloc[0].eq(1).all()
    esperado = (indices[nombre].iloc[-1] / indices[nombre].loc[nueva_base]) / (indices["0"].iloc[-1] / indices["0"].loc[nueva_base])
    assert math.isclose(cambio_base[nombre].iloc[-1], esperado)
    ejemplo = pd.DataFrame({"0": [100., 200.], "01": [100., 240.]}, index=pd.date_range("2020-01-01", periods=2, freq="MS"))
    assert math.isclose(relativos(ejemplo, ejemplo.index[0])["01"].iloc[-1], 1.2)
    sectores = pd.DataFrame.from_dict(datos["actividad_sectores"]["indices"], orient="index")
    assert set(sectores) == {*"ABCDEFGHIJKLMNO", "impuestos"}
    fechas = pd.DatetimeIndex(sectores.index)
    assert fechas.equals(pd.date_range(fechas.min(), fechas.max(), freq="MS"))
    assert sectores.map(lambda x: math.isfinite(x) and x > 0).all().all()
    original = series["emae_nivel"].set_index("fecha").valor
    ajustado = series["emae_nivel_sa"].set_index("fecha").valor
    tendencia = series["emae_tendencia"].set_index("fecha").valor
    assert original.index.equals(ajustado.index) and original.index.equals(tendencia.index)
    assert math.isclose(original.iloc[:12].mean(), 100, abs_tol=1e-6)
    esperado_mensual = (ajustado.iloc[-1] / ajustado.iloc[-2] - 1) * 100
    esperado_anual = (original.iloc[-1] / original.iloc[-13] - 1) * 100
    assert math.isclose(series["emae_sa"].valor.iloc[-1], esperado_mensual, abs_tol=1e-8)
    assert math.isclose(series["emae"].valor.iloc[-1], esperado_anual, abs_tol=1e-8)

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
