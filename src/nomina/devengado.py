"""Calculo de los devengados de la liquidacion mensual.

Aqui vive cuanto gana el empleado en el periodo: el salario, las horas extra
con su recargo, la prima de servicios y las vacaciones. Todo sale en Decimal
y sin redondear; el redondeo a pesos se hace al cerrar el comprobante.

Los porcentajes de recargo son los del Codigo Sustantivo del Trabajo:

- hora extra diurna: 25% sobre la hora ordinaria
- hora extra nocturna: 75%
- hora extra en dominical o festivo diurno: 100%
- hora extra en dominical o festivo nocturno: 150%

La jornada ordinaria es de 8 horas y el mes comercial de 30 dias, asi que el
mes tiene 240 horas ordinarias. Ese es el divisor que convierte el salario
mensual en el valor de la hora.
"""

from decimal import Decimal
from enum import Enum

from .modelo import (
    Comprobante,
    Concepto,
    Empleado,
    Periodo,
    TipoConcepto,
)
from .numeros import a_decimal

# 30 dias comerciales por 8 horas de jornada.
HORAS_MES = 240
HORAS_DIA = 8
DIAS_ANIO = 360

# Prima de servicios: 30 dias de salario por cada ano trabajado.
DIAS_PRIMA_AL_ANIO = Decimal("30")
# Vacaciones: 15 dias habiles por ano, que sobre 360 dias es un dia de
# salario por cada 24 dias trabajados.
DIAS_VACACIONES_AL_ANIO = Decimal("15")

DIAS_TOPE_VACACIONES = 30


class TipoHoraExtra(Enum):
    """Clases de hora extra, cada una con su recargo."""

    DIURNA = "diurna"
    NOCTURNA = "nocturna"
    DOMINICAL_DIURNA = "dominical diurna"
    DOMINICAL_NOCTURNA = "dominical nocturna"

    @classmethod
    def desde_texto(cls, valor: "TipoHoraExtra | str") -> "TipoHoraExtra":
        if isinstance(valor, cls):
            return valor
        if not isinstance(valor, str):
            raise TypeError(
                f"tipo de hora extra no valido: {type(valor).__name__}"
            )
        texto = " ".join(valor.strip().lower().replace("_", " ").split())
        # Se admite el prefijo hablado: "hora extra nocturna", "horas extras"
        for prefijo in ("horas extras ", "hora extra ", "horas extra "):
            if texto.startswith(prefijo):
                texto = texto[len(prefijo) :]
                break
        for opcion in cls:
            if texto in (opcion.value, opcion.name.lower().replace("_", " ")):
                return opcion
        raise ValueError(
            f"tipo de hora extra desconocido: {valor!r}; "
            f"se espera uno de {', '.join(o.value for o in cls)}"
        )

    @property
    def recargo(self) -> Decimal:
        """Porcentaje que se suma a la hora ordinaria."""
        return {
            TipoHoraExtra.DIURNA: Decimal("0.25"),
            TipoHoraExtra.NOCTURNA: Decimal("0.75"),
            TipoHoraExtra.DOMINICAL_DIURNA: Decimal("1.00"),
            TipoHoraExtra.DOMINICAL_NOCTURNA: Decimal("1.50"),
        }[self]

    @property
    def codigo(self) -> str:
        """Codigo del concepto en el comprobante."""
        return {
            TipoHoraExtra.DIURNA: "HED",
            TipoHoraExtra.NOCTURNA: "HEN",
            TipoHoraExtra.DOMINICAL_DIURNA: "HEDF",
            TipoHoraExtra.DOMINICAL_NOCTURNA: "HENF",
        }[self]

    @property
    def nombre(self) -> str:
        return {
            TipoHoraExtra.DIURNA: "Horas extra diurnas",
            TipoHoraExtra.NOCTURNA: "Horas extra nocturnas",
            TipoHoraExtra.DOMINICAL_DIURNA: "Horas extra dominicales diurnas",
            TipoHoraExtra.DOMINICAL_NOCTURNA: "Horas extra dominicales nocturnas",
        }[self]


def valor_hora_ordinaria(salario_base: Decimal) -> Decimal:
    """Valor de una hora ordinaria: el salario mensual sobre 240 horas."""
    salario = a_decimal(salario_base)
    if salario <= 0:
        raise ValueError("el salario base debe ser mayor que cero")
    return salario / HORAS_MES


def valor_hora_extra(salario_base: Decimal, tipo: "TipoHoraExtra | str") -> Decimal:
    """Valor de la hora con el recargo de su tipo ya incluido."""
    clase = TipoHoraExtra.desde_texto(tipo)
    return valor_hora_ordinaria(salario_base) * (1 + clase.recargo)


def _horas_validas(horas) -> Decimal:
    cantidad = a_decimal(horas)
    if cantidad < 0:
        raise ValueError("las horas extra no pueden ser negativas")
    if cantidad > HORAS_MES:
        raise ValueError(
            f"horas extra fuera de rango: {cantidad}; "
            f"el mes comercial tiene {HORAS_MES} horas"
        )
    return cantidad


def concepto_horas_extra(
    empleado: Empleado, horas, tipo: "TipoHoraExtra | str" = TipoHoraExtra.DIURNA
) -> Concepto:
    """Renglon de horas extra: valor de la hora por las horas trabajadas."""
    clase = TipoHoraExtra.desde_texto(tipo)
    cantidad = _horas_validas(horas)
    if cantidad == 0:
        raise ValueError("no se registra un concepto de cero horas extra")
    return Concepto(
        codigo=clase.codigo,
        nombre=clase.nombre,
        tipo=TipoConcepto.DEVENGADO,
        valor=valor_hora_extra(empleado.salario_base, clase),
        cantidad=cantidad,
    )


def concepto_salario(empleado: Empleado, periodo: Periodo) -> Concepto:
    """Salario del periodo, proporcional a los dias liquidados."""
    dias = periodo.dias_liquidables
    return Concepto(
        codigo="SAL",
        nombre="Salario",
        tipo=TipoConcepto.DEVENGADO,
        valor=empleado.salario_del_periodo(dias),
    )


def prima_de_servicios(empleado: Empleado, dias: int) -> Decimal:
    """Prima causada en `dias`: 30 dias de salario por ano, sin redondear.

    Treinta dias de salario al ano sobre 360 dias es un dia de salario por
    cada 12 dias trabajados, o sea el salario de un mes por ano completo.
    """
    dias_validos = _dias_prestacion(dias)
    return empleado.salario_diario * DIAS_PRIMA_AL_ANIO * dias_validos / DIAS_ANIO


def concepto_prima(empleado: Empleado, dias: int) -> Concepto:
    """Renglon de prima de servicios del periodo."""
    return Concepto(
        codigo="PRIMA",
        nombre="Prima de servicios",
        tipo=TipoConcepto.DEVENGADO,
        valor=prima_de_servicios(empleado, dias),
    )


def vacaciones(empleado: Empleado, dias: int) -> Decimal:
    """Vacaciones causadas en `dias`: un dia de salario por cada 24 dias."""
    dias_validos = _dias_prestacion(dias)
    return (
        empleado.salario_diario
        * DIAS_VACACIONES_AL_ANIO
        * dias_validos
        / DIAS_ANIO
    )


def concepto_vacaciones(empleado: Empleado, dias_vacaciones) -> Concepto:
    """Renglon de vacaciones: los dias disfrutados o compensados."""
    cantidad = a_decimal(dias_vacaciones)
    if cantidad <= 0:
        raise ValueError("los dias de vacaciones deben ser mayores que cero")
    if cantidad > DIAS_TOPE_VACACIONES:
        raise ValueError(
            f"dias de vacaciones fuera de rango: {cantidad}; "
            f"el tope por periodo es {DIAS_TOPE_VACACIONES}"
        )
    return Concepto(
        codigo="VAC",
        nombre="Vacaciones",
        tipo=TipoConcepto.DEVENGADO,
        valor=empleado.salario_diario,
        cantidad=cantidad,
    )


def _dias_prestacion(dias) -> Decimal:
    cantidad = a_decimal(dias)
    if cantidad < 0:
        raise ValueError("los dias de prestacion no pueden ser negativos")
    if cantidad > DIAS_ANIO:
        raise ValueError(
            f"dias fuera de rango: {cantidad}; la prestacion se calcula "
            f"sobre un ano de {DIAS_ANIO} dias como maximo"
        )
    return cantidad


def esta_dentro_del_periodo(empleado: Empleado, periodo: Periodo) -> bool:
    """El ingreso del empleado no puede ser posterior al cierre del periodo."""
    return empleado.fecha_ingreso <= periodo.fecha_fin


def dias_causados(empleado: Empleado, periodo: Periodo) -> int:
    """Dias del periodo en los que el empleado ya estaba vinculado.

    Si ingreso a mitad de periodo, la prima y las vacaciones se causan solo
    por los dias posteriores al ingreso.
    """
    if not esta_dentro_del_periodo(empleado, periodo):
        raise ValueError(
            f"el empleado ingreso el {empleado.fecha_ingreso:%d/%m/%Y}, "
            f"despues del cierre del periodo"
        )
    if empleado.fecha_ingreso <= periodo.fecha_inicio:
        return periodo.dias_liquidables
    dias = (periodo.fecha_fin - empleado.fecha_ingreso).days + 1
    return min(dias, periodo.dias_liquidables)


def liquidar_devengado(
    empleado: Empleado,
    periodo: Periodo,
    horas_extra: dict["TipoHoraExtra | str", object] | None = None,
    dias_vacaciones: object = 0,
    incluir_prima: bool = True,
) -> Comprobante:
    """Arma el comprobante con el salario y lo que se causa en el periodo.

    `horas_extra` es un diccionario de tipo de hora extra a cantidad. La prima
    entra por defecto porque se causa mes a mes aunque se pague por semestre;
    las vacaciones solo entran si se dicen los dias.
    """
    if not isinstance(periodo, Periodo):
        raise TypeError("el periodo debe ser un Periodo")
    if not esta_dentro_del_periodo(empleado, periodo):
        raise ValueError(
            "el periodo es anterior al ingreso del empleado; "
            "no hay nada que liquidar"
        )

    comprobante = Comprobante(empleado=empleado, periodo=periodo)
    comprobante.agregar(concepto_salario(empleado, periodo))

    for tipo, cantidad in (horas_extra or {}).items():
        horas = _horas_validas(cantidad)
        if horas == 0:
            continue
        comprobante.agregar(concepto_horas_extra(empleado, horas, tipo))

    dias = dias_causados(empleado, periodo)
    if incluir_prima and dias > 0:
        comprobante.agregar(concepto_prima(empleado, dias))

    dias_vac = a_decimal(dias_vacaciones)
    if dias_vac > 0:
        comprobante.agregar(concepto_vacaciones(empleado, dias_vac))

    return comprobante


def concepto_por_codigo(empleado: Empleado, codigo: str) -> Concepto:
    """Renglon suelto de una hora extra por codigo, una sola hora."""
    if not isinstance(codigo, str):
        raise TypeError("el codigo del concepto debe venir en texto")
    codigo_limpio = codigo.strip().upper()
    if not codigo_limpio:
        raise ValueError("el codigo del concepto no puede quedar vacio")
    for clase in TipoHoraExtra:
        if clase.codigo == codigo_limpio:
            return concepto_horas_extra(empleado, 1, clase)
    raise ValueError(f"concepto de devengado desconocido: {codigo_limpio}")
