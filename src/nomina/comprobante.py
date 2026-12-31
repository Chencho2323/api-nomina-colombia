"""Cierre del comprobante: neto a pagar y version impresa en texto.

El comprobante se arma concepto por concepto en los modulos de calculo y se
cierra aqui. El neto es lo devengado menos lo deducido.

Hay dos cifras y no son la misma por construccion:

- `neto_a_pagar` conserva los decimales de todos los conceptos, que es lo que
  necesita la contabilidad.
- `totales_en_pesos` redondea cada renglon a pesos completos y suma esos
  renglones. Es lo que se imprime, porque un comprobante en el que los
  renglones no suman el total es un comprobante que nadie cree.

La diferencia entre las dos es de un peso a lo sumo. Lo que se paga es lo
impreso: el trabajador cobra la suma de los renglones que ve.
"""

from dataclasses import dataclass
from decimal import Decimal

from .modelo import Comprobante, Concepto
from .numeros import redondear_pesos

# Ancho de la tirilla. Cada linea del comprobante mide exactamente esto.
ANCHO = 62

# Reparto del ancho entre las cuatro columnas del detalle.
COL_CODIGO = 5
COL_NOMBRE = 34
COL_CANTIDAD = 8
COL_TOTAL = 15

SEPARADOR = "-" * ANCHO
DOBLE = "=" * ANCHO


@dataclass(frozen=True)
class Totales:
    """Totales del comprobante, ya en pesos completos."""

    devengado: int
    deducciones: int
    neto: int


def _validar(comprobante: Comprobante) -> None:
    if not isinstance(comprobante, Comprobante):
        raise TypeError("el comprobante debe ser un Comprobante")
    if comprobante.esta_vacio():
        raise ValueError("el comprobante no tiene conceptos: no hay nada que cerrar")


def neto_a_pagar(comprobante: Comprobante) -> Decimal:
    """Lo devengado menos lo deducido, sin redondear.

    Un neto negativo significa que al trabajador le tocaria poner plata, y eso
    no es una liquidacion de nomina sino un error de los datos.
    """
    _validar(comprobante)
    neto = comprobante.total_devengado - comprobante.total_deducciones
    if neto < 0:
        raise ValueError(
            f"las deducciones ({comprobante.total_deducciones}) superan lo "
            f"devengado ({comprobante.total_devengado}): el neto no puede ser "
            f"negativo"
        )
    return neto


def neto_en_pesos(comprobante: Comprobante) -> int:
    """El neto exacto redondeado a pesos completos."""
    return redondear_pesos(neto_a_pagar(comprobante))


def totales_en_pesos(comprobante: Comprobante) -> Totales:
    """Suma de los renglones ya redondeados: es lo que sale impreso."""
    _validar(comprobante)
    devengado = sum(
        redondear_pesos(c.valor_total) for c in comprobante.conceptos if c.es_devengado
    )
    deducciones = sum(
        redondear_pesos(c.valor_total) for c in comprobante.conceptos if c.es_deduccion
    )
    return Totales(
        devengado=devengado,
        deducciones=deducciones,
        neto=devengado - deducciones,
    )


def _pesos(valor) -> str:
    """Pesos completos con el separador de miles de punto: 2.400.000."""
    return f"{redondear_pesos(valor):,}".replace(",", ".")


def _cantidad(cantidad: Decimal) -> str:
    """Cantidad sin ceros de relleno: 1, 10, 10,5 sale como 10.5."""
    return format(cantidad.normalize(), "f")


def _centrado(texto: str) -> str:
    return texto[:ANCHO].center(ANCHO).rstrip()


def _campo(etiqueta: str, valor: str) -> str:
    """Etiqueta a la izquierda y el valor recortado al ancho de la tirilla."""
    disponible = ANCHO - len(etiqueta)
    if disponible < 1:
        return etiqueta[:ANCHO]
    return (etiqueta + " ".join(valor.split())[:disponible]).rstrip()


def _renglon(concepto: Concepto) -> str:
    codigo = concepto.codigo[:COL_CODIGO].ljust(COL_CODIGO)
    nombre = " ".join(concepto.nombre.split())[:COL_NOMBRE].ljust(COL_NOMBRE)
    cantidad = _cantidad(concepto.cantidad).rjust(COL_CANTIDAD)
    total = _pesos(concepto.valor_total).rjust(COL_TOTAL)
    return codigo + nombre + cantidad + total


def _linea_total(etiqueta: str, valor: int) -> str:
    texto = _pesos(valor)
    relleno = ANCHO - len(etiqueta) - len(texto)
    if relleno < 0:
        return etiqueta[:ANCHO]
    return etiqueta + " " * relleno + texto


def _encabezado_columnas() -> str:
    return (
        "COD".ljust(COL_CODIGO)
        + "CONCEPTO".ljust(COL_NOMBRE)
        + "CANT.".rjust(COL_CANTIDAD)
        + "TOTAL".rjust(COL_TOTAL)
    )


def comprobante_en_texto(comprobante: Comprobante) -> str:
    """El comprobante listo para imprimir, en una tirilla de ancho fijo.

    Las lineas miden `ANCHO` caracteres o menos, sin relleno a la derecha, de
    modo que se pueda pegar en un correo o en un PDF sin que se descuadre.
    Devuelve el texto sin salto de linea final.
    """
    totales = totales_en_pesos(comprobante)
    empleado = comprobante.empleado

    lineas = [
        DOBLE,
        _centrado("COMPROBANTE DE PAGO DE NOMINA"),
        DOBLE,
        _campo("Empleado : ", empleado.nombre),
        _campo("Documento: ", empleado.documento_enmascarado),
        _campo("Cargo    : ", empleado.cargo),
        _campo("Periodo  : ", comprobante.periodo.etiqueta()),
        SEPARADOR,
        _encabezado_columnas(),
        SEPARADOR,
    ]

    devengados = [c for c in comprobante.conceptos if c.es_devengado]
    deducciones = [c for c in comprobante.conceptos if c.es_deduccion]

    for concepto in devengados:
        lineas.append(_renglon(concepto))

    if deducciones:
        lineas.append(SEPARADOR)
        for concepto in deducciones:
            lineas.append(_renglon(concepto))

    lineas.append(SEPARADOR)
    lineas.append(_linea_total("Total devengado", totales.devengado))
    lineas.append(_linea_total("Total deducciones", totales.deducciones))
    lineas.append(DOBLE)
    lineas.append(_linea_total("NETO A PAGAR", totales.neto))
    lineas.append(DOBLE)

    return "\n".join(linea.rstrip() for linea in lineas)
