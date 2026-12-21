from dataclasses import dataclass

from analisis import IPC_CSV, PIB_ID
from sectores import EMAE_TOTAL

BCRA = "https://api.bcra.gob.ar/estadisticas/v4.0/monetarias"
DATOS = "https://apis.datos.gob.ar/series/api/series/"
REM = "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/informes/relevamiento-expectativas-mercado-historico.xlsx"
ITCRM = "https://www.bcra.gob.ar/archivos/Pdfs/PublicacionesEstadisticas/ITCRMSerie.xlsx"

PRECIOS = "Precios e inflación"
CAMBIO = "Tipo de cambio y reservas"
TASAS = "Tasas de interés"
DINERO = "Dinero y depósitos"
CREDITO = "Crédito"
ACTIVIDAD = "Actividad y empleo"
EXTERNO = "Comercio exterior"
FISCAL = "Finanzas públicas"
TEMAS = (PRECIOS, CAMBIO, TASAS, DINERO, CREDITO, ACTIVIDAD, EXTERNO, FISCAL)
FRECUENCIAS = {"D": "Diaria", "M": "Mensual", "Q": "Trimestral", "Y": "Anual"}
ARS = "millones ARS"
USD = "millones USD"
TNA = "% TNA"
MENSUAL = "% mensual"
INTERANUAL = "% interanual"


@dataclass(frozen=True)
class Serie:
    tema: str
    nombre: str
    unidad: str
    frecuencia: str
    codigo: int | str | None = None
    escala: int = 1
    calculo: str = ""

    @property
    def fuente(self):
        if isinstance(self.codigo, int):
            return f"{BCRA}/{self.codigo}"
        if self.codigo == "ipc_indec":
            return IPC_CSV
        if self.codigo == "itcrm":
            return ITCRM
        if self.codigo == "emae_indec":
            return EMAE_TOTAL
        if self.codigo:
            return f"{DATOS}?ids={self.codigo}"
        return "Cálculo con series oficiales"

    @property
    def decimales(self):
        return 2 if self.unidad.startswith("%") or self.unidad in {"ARS por USD", "ARS", "Índice"} else 0


SERIES = {
    "ipc": Serie(PRECIOS, "IPC nacional · mensual", MENSUAL, "M", "ipc_indec"),
    "ipc_ia": Serie(PRECIOS, "IPC nacional · interanual", INTERANUAL, "M", "ipc_indec"),
    "nucleo": Serie(PRECIOS, "IPC núcleo · mensual", MENSUAL, "M", "ipc_indec"),
    "nucleo_ia": Serie(PRECIOS, "IPC núcleo · interanual", INTERANUAL, "M", "ipc_indec"),
    "nucleo_indice": Serie(PRECIOS, "IPC núcleo · índice", "Índice", "M", "ipc_indec"),
    "cer": Serie(PRECIOS, "Coeficiente CER", "Índice", "D", 30),
    "uva": Serie(PRECIOS, "Unidad de valor adquisitivo", "ARS", "D", 31),
    "ic_l": Serie(PRECIOS, "Índice para contratos de locación", "Índice", "D", 40),
    "rem_12": Serie(PRECIOS, "Inflación esperada REM · próximos 12 meses", INTERANUAL, "M", 29),
    "dolar": Serie(CAMBIO, "Dólar mayorista A 3500", "ARS por USD", "D", 5),
    "dolar_minorista": Serie(CAMBIO, "Dólar minorista vendedor", "ARS por USD", "D", 4),
    "itcrm": Serie(CAMBIO, "Tipo de cambio real multilateral", "Índice", "D", "itcrm"),
    "reservas": Serie(CAMBIO, "Reservas internacionales brutas", USD, "D", 1),
    "reservas_compras": Serie(CAMBIO, "Variación de reservas por compra de divisas", USD, "D", 78),
    "reservas_organismos": Serie(CAMBIO, "Variación de reservas por operaciones con organismos", USD, "D", 79),
    "reservas_sp": Serie(CAMBIO, "Variación de reservas por otras operaciones públicas", USD, "D", 80),
    "tamar": Serie(TASAS, "TAMAR · bancos privados", TNA, "D", 44),
    "badlar": Serie(TASAS, "BADLAR · bancos privados", TNA, "D", 7),
    "tm20": Serie(TASAS, "TM20 · bancos privados", TNA, "D", 8),
    "baibar": Serie(TASAS, "BAIBAR · préstamos interbancarios", TNA, "D", 11),
    "plazo_30": Serie(TASAS, "Depósitos a 30 días", TNA, "D", 12),
    "adelantos_tasa": Serie(TASAS, "Adelantos en cuenta corriente", TNA, "D", 13),
    "personales_tasa": Serie(TASAS, "Préstamos personales", TNA, "D", 14),
    "politica_tasa": Serie(TASAS, "Tasa de política monetaria · histórica", TNA, "D", 160),
    "base": Serie(DINERO, "Base monetaria", ARS, "D", 15),
    "circulante": Serie(DINERO, "Circulación monetaria", ARS, "D", 16),
    "billetes": Serie(DINERO, "Billetes y monedas en poder del público", ARS, "D", 17),
    "bancos_efectivo": Serie(DINERO, "Efectivo en entidades financieras", ARS, "D", 18),
    "cc_bcra": Serie(DINERO, "Cuentas corrientes de entidades en el BCRA", ARS, "D", 19),
    "m2": Serie(DINERO, "M2", ARS, "D", 109),
    "m2_privado": Serie(DINERO, "M2 transaccional privado", ARS, "D", 197),
    "m2_var": Serie(DINERO, "M2 privado · media móvil de 30 días", INTERANUAL, "D", 25),
    "depositos": Serie(DINERO, "Depósitos privados en pesos", ARS, "D", 104),
    "depositos_usd": Serie(DINERO, "Depósitos privados en dólares", USD, "D", 108),
    "plazos_privados": Serie(DINERO, "Plazos fijos privados sin ajuste CER/UVA", ARS, "D", 96),
    "plazos_ajustables": Serie(DINERO, "Plazos fijos privados ajustables CER/UVA", ARS, "D", 97),
    "credito": Serie(CREDITO, "Crédito privado en pesos", ARS, "D", 117),
    "credito_usd": Serie(CREDITO, "Crédito privado en dólares", USD, "D", 125),
    "hipotecas": Serie(CREDITO, "Créditos hipotecarios en pesos", ARS, "D", 112),
    "prendas": Serie(CREDITO, "Créditos prendarios en pesos", ARS, "D", 113),
    "personales": Serie(CREDITO, "Créditos personales en pesos", ARS, "D", 114),
    "tarjetas": Serie(CREDITO, "Financiación con tarjetas en pesos", ARS, "D", 115),
    "adelantos": Serie(CREDITO, "Adelantos en cuenta en pesos", ARS, "D", 110),
    "documentos": Serie(CREDITO, "Documentos a sola firma y descontados en pesos", ARS, "D", 111),
    "emae_nivel": Serie(ACTIVIDAD, "EMAE · serie original", "Índice · 2004=100", "M", "emae_indec"),
    "emae_nivel_sa": Serie(ACTIVIDAD, "EMAE · serie desestacionalizada", "Índice · 2004=100", "M", "emae_indec"),
    "emae_tendencia": Serie(ACTIVIDAD, "EMAE · tendencia-ciclo", "Índice · 2004=100", "M", "emae_indec"),
    "emae": Serie(ACTIVIDAD, "EMAE · interanual", INTERANUAL, "M", calculo="Variación interanual del índice original del EMAE del INDEC."),
    "emae_sa": Serie(ACTIVIDAD, "EMAE · mensual desestacionalizado", MENSUAL, "M", calculo="Variación mensual del índice desestacionalizado del EMAE del INDEC."),
    "pib": Serie(ACTIVIDAD, "PIB real trimestral", "millones ARS de 2004", "Q", "4.2_OGP_2004_T_17"),
    "pib_nominal": Serie(ACTIVIDAD, "PIB a precios corrientes", ARS, "Q", PIB_ID),
    "pib_sa": Serie(ACTIVIDAD, "PIB real trimestral desestacionalizado", "millones ARS de 2004", "Q", "3.2_OGP_D_2004_T_17"),
    "pib_ia": Serie(ACTIVIDAD, "PIB real · interanual", INTERANUAL, "Q", calculo="Variación contra el mismo trimestre del año anterior."),
    "pib_trim": Serie(ACTIVIDAD, "PIB real · trimestral desestacionalizado", "% trimestral", "Q", calculo="Variación del PIB real desestacionalizado contra el trimestre anterior."),
    "pib_anual": Serie(ACTIVIDAD, "PIB real · crecimiento anual", "% anual", "Y", calculo="Variación del PIB real promedio de cuatro trimestres completos."),
    "desocupacion": Serie(ACTIVIDAD, "Desocupación abierta · EPH", "% de la PEA", "Q", "42.3_EPH_PUNTUATAL_0_M_30", 100),
    "actividad_eph": Serie(ACTIVIDAD, "Tasa de actividad · EPH continua", "% de la población", "Q", "43.2_ECTAT_0_T_33", 100),
    "empleo_eph": Serie(ACTIVIDAD, "Tasa de empleo · EPH continua", "% de la población", "Q", "44.2_ECTET_0_T_30", 100),
    "ipi": Serie(ACTIVIDAD, "Producción industrial manufacturera", "Índice", "M", "453.1_SERIE_ORIGNAL_0_0_14_46"),
    "ipi_ia": Serie(ACTIVIDAD, "Producción industrial · interanual", INTERANUAL, "M", calculo="Variación interanual de la serie original del IPI manufacturero."),
    "construccion": Serie(ACTIVIDAD, "Actividad de la construcción · ISAC", "Índice", "M", "33.2_ISAC_NIVELRAL_0_M_18_63"),
    "construccion_ia": Serie(ACTIVIDAD, "Construcción · interanual", INTERANUAL, "M", calculo="Variación interanual de la serie original del ISAC."),
    "exportaciones": Serie(EXTERNO, "Exportaciones de bienes FOB", USD, "M", "74.3_IET_0_M_16"),
    "importaciones": Serie(EXTERNO, "Importaciones de bienes CIF", USD, "M", "74.3_IIT_0_M_25"),
    "saldo": Serie(EXTERNO, "Saldo comercial de bienes", USD, "M", calculo="Exportaciones FOB menos importaciones CIF."),
    "exportaciones_ia": Serie(EXTERNO, "Exportaciones FOB · interanual", INTERANUAL, "M", calculo="Variación de las exportaciones frente al mismo mes del año anterior."),
    "importaciones_ia": Serie(EXTERNO, "Importaciones CIF · interanual", INTERANUAL, "M", calculo="Variación de las importaciones frente al mismo mes del año anterior."),
    "saldo_12": Serie(EXTERNO, "Saldo comercial · últimos 12 meses", USD, "M", calculo="Suma móvil del saldo de 12 meses completos."),
    "primario": Serie(FISCAL, "Resultado primario SPNF · base caja", ARS, "M", "452.3_RESULTADO_RIO_0_M_18_54"),
    "financiero": Serie(FISCAL, "Resultado financiero SPNF · base caja", ARS, "M", "452.3_RESULTADO_ERO_0_M_20_25"),
    "intereses": Serie(FISCAL, "Intereses netos SPNF · base caja", ARS, "M", "452.3_INTERESES_TOS_0_M_15_62"),
    "primario_12": Serie(FISCAL, "Resultado primario · últimos 12 meses", ARS, "M", calculo="Suma móvil de 12 meses completos, en pesos corrientes."),
    "financiero_12": Serie(FISCAL, "Resultado financiero · últimos 12 meses", ARS, "M", calculo="Suma móvil de 12 meses completos, en pesos corrientes."),
    "primario_anual": Serie(FISCAL, "Resultado primario · total anual", ARS, "Y", calculo="Suma de los 12 meses del año, en pesos corrientes."),
    "financiero_anual": Serie(FISCAL, "Resultado financiero · total anual", ARS, "Y", calculo="Suma de los 12 meses del año, en pesos corrientes."),
}
