"""Auxilio de cesantias e interes sobre las cesantias.

Las cesantias son la prestacion social que equivale a un mes de salario por
cada ano trabajado. Se liquidan sobre el mismo mes comercial de 30 dias que
el resto de la nomina, de modo que treinta dias de salario al ano sobre 360
dias dan un dia de salario por cada doce dias trabajados, igual que la prima.

El interes sobre las cesantias es del 12% anual sobre el saldo de cesantias
del trabajador. Aqui se calcula sobre las cesantias causadas en el mismo
tramo de dias, que es el caso de la liquidacion mensual y de la liquidacion
definitiva. Cuando el empleador ya trae un saldo acumulado del ano anterior,
se pasa como `base` y el interes se cobra sobre ese saldo.

Los dos valores salen en `Decimal` y sin redondear; el redondeo a pesos se
hace al cerrar el comprobante.
"""

from decimal import Decimal

from .devengado import DIAS_ANIO, _dias_prestacion
from .modelo import Comprobante, Concepto, Empleado, TipoConcepto
from .numeros import a_decimal

# Un mes de salario por cada ano trabajado.
DIAS_CESANTIAS_AL_ANIO = Decimal("30")

# El interes de cesantias es del 12% anual.
TASA_INTERES_CESANTIAS = Decimal("0.12")

# Codigos del comprobante.
CODIGO_CESANTIAS = "CES"
CODIGO_INTERES_CESANTIAS = "ICES"


def cesantias(empleado: Empleado, dias) -> Decimal:
    """Cesantias causadas en `dias`: un mes de salario por ano, sin redondear.

    Para un ano completo (360 dias) el resultado es el salario mensual
    exacto. Para el mes comercial (30 dias) es la doceava parte.
    """
    dias_validos = _dias_prestacion(dias)
    return (
        empleado.salario_diario * DIAS_CESANTIAS_AL_ANIO * dias_validos / DIAS_ANIO
    )


def interes_cesantias(
    empleado: Empleado,
    dias,
    base: object | None = None,
) -> Decimal:
    """Interes del 12% anual sobre el saldo de cesantias.

    Si no se pasa `base`, el interes corre sobre las cesantias causadas en
    los mismos dias. Si se pasa, se cobra sobre ese saldo: es el caso del
    trabajador que ya tenia cesantias acumuladas al empezar el tramo.
    """
    dias_validos = _dias_prestacion(dias)
    if base is None:
        saldo = cesantias(empleado, dias_validos)
    else:
        saldo = a_decimal(base)
        if saldo < 0:
            raise ValueError("el saldo de cesantias no puede ser negativo")
    return saldo * TASA_INTERES_CESANTIAS * dias_validos / DIAS_ANIO


def concepto_cesantias(empleado: Empleado, dias) -> Concepto:
    """Renglon del auxilio de cesantias del tramo liquidado."""
    valor = cesantias(empleado, dias)
    if valor == 0:
        raise ValueError("no se registra un concepto de cesantias de cero pesos")
    return Concepto(
        codigo=CODIGO_CESANTIAS,
        nombre="Auxilio de cesantias",
        tipo=TipoConcepto.DEVENGADO,
        valor=valor,
    )


def concepto_interes_cesantias(
    empleado: Empleado, dias, base: object | None = None
) -> Concepto:
    """Renglon del interes sobre las cesantias."""
    valor = interes_cesantias(empleado, dias, base)
    return Concepto(
        codigo=CODIGO_INTERES_CESANTIAS,
        nombre="Interes sobre cesantias",
        tipo=TipoConcepto.DEVENGADO,
        valor=valor,
    )


def agregar_cesantias(
    comprobante: Comprobante,
    empleado: Empleado,
    dias=None,
    base: object | None = None,
    incluir_interes: bool = True,
) -> Comprobante:
    """Suma las cesantias y su interes al comprobante que ya existe.

    `dias` se toma del periodo del comprobante cuando no se dice. El interes
    solo entra si las cesantias del tramo valen algo: un interes de cero
    pesos no es un renglon del comprobante.
    """
    if not isinstance(comprobante, Comprobante):
        raise TypeError("el comprobante debe ser un Comprobante")
    if dias is None:
        dias = comprobante.periodo.dias_liquidables

    valor_cesantias = cesantias(empleado, dias)
    if valor_cesantias == 0:
        return comprobante

    comprobante.agregar(concepto_cesantias(empleado, dias))

    if incluir_interes:
        valor_interes = interes_cesantias(empleado, dias, base)
        if valor_interes > 0:
            comprobante.agregar(concepto_interes_cesantias(empleado, dias, base))

    return comprobante
