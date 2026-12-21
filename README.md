# Macroeconomía Argentina

**Lic. José Ignacio González Cabañas** · Análisis económico, desarrollo y visualización de datos.

[Ver tablero online](https://macroeconomia-argentina.onrender.com/) · [Repositorio del proyecto](https://github.com/ignaciogc44/macroeconomia-argentina) · [Capturas del tablero](informe-completo.png)

Publicado en el plan gratuito de Render. Después de un período de inactividad, la primera apertura puede demorar alrededor de un minuto.

Dashboard en Python para estudiar la coyuntura argentina y la evolución de las expectativas del mercado. Usa BCRA, INDEC y la Secretaría de Hacienda, con fuentes y transformaciones identificadas en el tablero.

## Abrir localmente

Python 3.11 o superior. Desde la carpeta del proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

La app inicia con la copia de datos incluida. Para descargar y verificar una copia nueva:

```powershell
.\.venv\Scripts\python.exe datos.py
.\.venv\Scripts\python.exe verificar.py
```

La actualización conserva la copia anterior hasta completar la descarga y las validaciones. Cada serie muestra el último período disponible y su cobertura. La fecha de descarga también aparece en la cabecera.

## Lectura del dashboard

- **Panorama** presenta seis indicadores de coyuntura, cuatro gráficos de precios, actividad, tipo de cambio real y crédito real, una senda de inflación del REM y revisiones para un mismo objetivo. El resumen incluye variaciones contra un mes y un año atrás cuando la frecuencia lo permite, así como resultados fiscales acumulados de doce meses como porcentaje del PIB.
- **Precios e inflación** muestra nivel general, núcleo, regulados y estacionales. Compara inflación interanual con el ritmo mensual y trimestral anualizado. Precios relativos permite elegir mes base y mes objetivo y seguir los índices de divisiones, categorías y bienes o servicios respecto del IPC general. Cada curva lleva nombre y valor al final, con etiquetas separadas y líneas de conexión.
- **Tipo de cambio y reservas** relaciona cambio nominal, ITCRM, reservas brutas y movimientos identificados.
- **Tasas** muestra captación, costo del crédito y mercado interbancario en TNA.
- **Dinero y depósitos** y **Crédito** permiten comparar saldos nominales, saldos reales, crecimiento real interanual y porcentaje del PIB.
- **Actividad y empleo** abre con los niveles del EMAE original y desestacionalizado en una misma base 2004=100. La tendencia-ciclo es opcional y está desactivada al inicio. Las tres series se descargan de una misma planilla oficial del INDEC. Las variaciones mensuales e interanuales y el PIB trimestral se presentan debajo, en gráficos separados. Incluye empleo, participación, desocupación, industria y construcción.
- **Comercio exterior** muestra valores, saldos y variaciones interanuales. Los valores corrientes reflejan precios y cantidades.
- **Finanzas públicas** compara resultado primario y financiero en pesos corrientes, pesos constantes y porcentaje del PIB.
- **REM** comienza con una lectura breve de la próxima inflación mensual, dólar y TAMAR, las revisiones de la senda y el escenario anual. Ediciones, revisiones y errores históricos permiten profundizar.

Los gráficos temáticos abren con el último año disponible. El selector común permite consultar 6 meses, 1, 3 o 5 años y la historia completa de cada gráfico. Los precios relativos conservan su mes base, el REM sus propios períodos y la vista de series su rango de fechas manual. Las descargas de las vistas temáticas conservan la historia completa y las unidades originales; los saldos grandes se muestran en billones de pesos cuando corresponde. Las transformaciones reales empiezan donde comienza el IPC nacional comparable, en diciembre de 2016.

## Criterios económicos

### Nominal, real y PIB

Los saldos mensuales usan la última observación de un mes cerrado. Para expresarlos en pesos constantes se multiplica el saldo por IPC del mes base dividido por IPC del mes del saldo. Para fiscal se deflacta cada flujo mensual antes de sumar los doce meses.

El INDEC publica el PIB trimestral **anualizado**. El PIB de los últimos doce meses se obtiene promediando los cuatro trimestres anualizados. El crédito/PIB usa el saldo al cierre de trimestre dividido por ese flujo de doce meses. Los cocientes fiscales usan flujos nominales de los mismos doce meses.

Esta versión corrige un error del denominador anterior, que sumaba cuatro PIB anualizados. Los cocientes anteriores quedaban divididos por cuatro.

[Metodología de Cuentas Nacionales del INDEC](https://www.indec.gob.ar/ftp/cuadros/publicaciones/indicadores_coyuntura_fichas_2025.pdf)

### Precios

Precio relativo = (índice del rubro / IPC general) del mes dividido por el mismo cociente en el mes base. Todos los rubros parten de 1 en el mes elegido. Un valor de 1,10 equivale a un encarecimiento del rubro frente a la canasta de 10 % desde la base. El gráfico incluye desde el mes base hasta el mes objetivo elegido, que puede ser histórico o el último disponible. Las etiquetas y el CSV usan ese mismo intervalo.

**Aperturas de precios y actividad.** La inflación se puede comparar por las 12 divisiones del IPC nacional, categorías y bienes o servicios, con variaciones mensuales e interanuales y descarga CSV. La actividad incorpora las 15 ramas del EMAE y, por separado, impuestos netos de subsidios: índices de volumen físico originales base 2004=100, historia desde 2004, variación interanual y acumulado enero-mes contra igual período del año previo. Estos índices contienen estacionalidad; sus tasas no equivalen a contribuciones al crecimiento. Fuente: [planilla sectorial oficial del INDEC](https://www.indec.gob.ar/ftp/cuadros/economia/sh_emae_actividad_base2004.xls).

La inflación mensual anualizada eleva el cambio mensual a la potencia 12. La tasa de tres meses anualizada eleva el cambio acumulado trimestral a la potencia 4. Son equivalencias de ritmo bajo repetición de ese cambio.

### REM

Se conservan el mes de la encuesta, el período objetivo y el grupo de participantes. La revisión compara el mismo objetivo entre encuestas. El error es mediana menos observado, usando la última versión publicada del observado.

Para dólar y tasas se usa el promedio de días publicados del mes, con al menos 15 observaciones y presencia de datos del mes siguiente. Los horizontes negativos quedan fuera de los errores. Si varias encuestas corresponden al mismo horizonte trimestral o anual, el mapa muestra el error medio e informa la cantidad.

La banda P10–P90 representa dispersión entre respuestas. La composición del Top 10 puede variar según edición y variable. Las combinaciones contradictorias del histórico se identifican en la metodología.

## GitHub y Render

El proyecto puede subirse como raíz de un repositorio GitHub con `datos.json` incluido. `render.yaml` configura el servicio Python, el puerto asignado por Render y el chequeo de salud.

1. Crear el repositorio y subir estos archivos.
2. En Render, crear un Blueprint desde ese repositorio y revisar el servicio propuesto antes de desplegar.
3. El servicio actual usa la URL pública del repositorio. Tras subir cambios, usar Manual Deploy → Deploy latest commit en Render. La app se sirve desde la copia versionada. Para actualizar, ejecutar `datos.py`, luego `verificar.py` y subir `datos.json`. El despliegue toma la nueva copia al reconstruirse.

También se puede crear el Web Service manualmente:

- Build command: `pip install -r requirements.txt`
- Start command: `python -m streamlit run app.py --server.address 0.0.0.0 --server.port $PORT --server.headless true`
- Health check: `/_stcore/health`

## Fuentes

- [BCRA · APIs](https://www.bcra.gob.ar/apis-banco-central/)
- [INDEC · IPC nacional y aperturas](https://www.indec.gob.ar/Nivel4/Tema/3/5/31)
- [API de Series de Tiempo](https://datos.gob.ar/es/apis)
- [BCRA · REM](https://www.bcra.gob.ar/relevamiento-expectativas-mercado-rem/)
- [Render · configuración Blueprint](https://render.com/docs/blueprint-spec)
