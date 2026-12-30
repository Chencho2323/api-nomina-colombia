"""Retencion en la fuente sobre los pagos laborales.

El empleador retiene sobre lo que le paga al trabajador y consigna esa plata
a la DIAN. La tabla de retencion laboral es la del articulo 383 del Estatuto
Tributario, en la version que dejo la Ley 2277 de 2022: siete rangos, cada
uno con su tarifa marginal y un impuesto acumulado para el excedente.

Los rangos se leen en UVT y no en pesos, de modo que la tabla no cambia cada
ano: cambia el valor de la UVT. La base que llega aqui ya viene depurada,
sin ingresos no constitutivos ni deducciones, que es el procedimiento de
depuracion del articulo 386.

Todo se calcula en `Decimal`: una UVT tiene decimales y redondear a mitad de
camino descuadra el comprobante. El redondeo a pesos se hace al final.
"""

from decimal import Decimal

from .modelo import Comprobante, Concepto, Empleado, TipoConcepto
from .numeros import a_decimal, redondear_pesos

# UVT de referencia. La DIAN publica la nueva cada ano, asi que el valor
# vigente se pasa como argumento; este solo sirve para no obligar a quien
# calcula un periodo viejo.
UVT_REFERENCIA = Decimal("49799")

# Codigo del renglon de retencion en el comprobante.
CODIGO_RETENCION = "RFTE"


class RangoRetencion:
    """Tramo de la tabla del articulo 383: tarifa marginal y base acumulada.

    `desde_uvt` no entra en el tramo y `hasta_uvt` si; un `hasta_uvt` en
    `None` es el ultimo tramo, que no tiene techo. `impuesto_base_uvt` es lo
    que ya se causo en los tramos anteriores y se suma al excedente.
    """

    __slots__ = ("desde_uvt", "hasta_uvt", "tarifa", "impuesto_base_uvt")

    def __init__(
        self,
        desde_uvt: str,
        hasta_uvt: str | None,
        tarifa: str,
        impuesto_base_uvt: str = "0",
    ) -> None:
        self.desde_uvt = a_decimal(desde_uvt)
        self.hasta_uvt = None if hasta_uvt is None else a_decimal(hasta_uvt)
        self.tarifa = a_decimal(tarifa)
        self.impuesto_base_uvt = a_decimal(impuesto_base_uvt)

    def __repr__(self) -> str:
        techo = "en adelante" if self.hasta_uvt is None else f"{self.hasta_uvt}"
        return (
            f"RangoRetencion({self.desde_uvt} a {techo} UVT, "
            f"tarifa {self.tarifa})"
        )

    def contiene(self, base_uvt: Decimal) -> bool:
        """La base cae en el tramo si supera el piso y no pasa el techo.

        El primer tramo arranca en cero, asi que su piso entra; en los demas
        el piso ya lo cobro el tramo anterior y no se repite.
        """
        if self.desde_uvt == 0:
            if base_uvt < 0:
                return False
        elif base_uvt <= self.desde_uvt:
            return False
        return self.hasta_uvt is None or base_uvt <= self.hasta_uvt

    def impuesto_en_uvt(self, base_uvt: Decimal) -> Decimal:
        """Impuesto del tramo: base acumulada mas la tarifa del excedente."""
        if not self.contiene(base_uvt):
            raise ValueError(
                f"la base de {base_uvt} UVT no pertenece al tramo {self!r}"
            )
        excedente = base_uvt - self.desde_uvt
        return self.impuesto_base_uvt + excedente * self.tarifa


def _rango(
    desde: str, hasta: str | None, tarifa: str, base: str = "0"
) -> RangoRetencion:
    return RangoRetencion(desde, hasta, tarifa, base)


# Articulo 383 del Estatuto Tributario, Ley 2277 de 2022.
TABLA_RETENCION: tuple[RangoRetencion, ...] = (
    _rango("0", "95", "0"),
    _rango("95", "150", "0.19"),
    _rango("150", "360", "0.28", "10"),
    _rango("360", "640", "0.33", "69"),
    _rango("640", "945", "0.35", "162"),
    _rango("945", "2300", "0.37", "268"),
    _rango("2300", None, "0.39", "770"),
)


def _base_no_negativa(base) -> Decimal:
    valor = a_decimal(base)
    if valor < 0:
        raise ValueError("la base de retencion no puede ser negativa")
    return valor


def _uvt_valida(uvt) -> Decimal:
    valor = a_decimal(uvt)
    if valor <= 0:
        raise ValueError("el valor de la UVT debe ser mayor que cero")
    return valor


def base_en_uvt(base_pesos, uvt=UVT_REFERENCIA) -> Decimal:
    """Convierte una base en pesos a UVT, sin redondear."""
    valor_uvt = _uvt_valida(uvt)
    return _base_no_negativa(base_pesos) / valor_uvt


def tramo_para(base_uvt) -> RangoRetencion:
    """Tramo de la tabla que le corresponde a la base.

    Una base de cero o menor cae en el primer tramo, que no cobra.
    """
    base = _base_no_negativa(base_uvt)
    for rango in TABLA_RETENCION:
        if rango.contiene(base):
            return rango
    # La tabla cubre de cero en adelante; llegar aqui es un error de la
    # tabla y no de los datos.
    raise ValueError(f"la tabla no cubre una base de {base} UVT")


def retencion_en_uvt(base_pesos, uvt=UVT_REFERENCIA) -> Decimal:
    """Impuesto de renta que se retiene, expresado en UVT."""
    valor_uvt = _uvt_valida(uvt)
    base = base_en_uvt(base_pesos, valor_uvt)
    return tramo_para(base).impuesto_en_uvt(base)


def retencion(base_pesos, uvt=UVT_REFERENCIA) -> Decimal:
    """Retencion en pesos, sin redondear.

    El resultado no se redondea aqui: el comprobante redondea al cerrar, y
    redondear dos veces mueve pesos de un renglon a otro.
    """
    valor_uvt = _uvt_valida(uvt)
    return retencion_en_uvt(base_pesos, valor_uvt) * valor_uvt


def retencion_en_pesos(base_pesos, uvt=UVT_REFERENCIA) -> int:
    """Retencion redondeada a pesos completos, como sale impresa."""
    return redondear_pesos(retencion(base_pesos, uvt))


def concepto_retencion(base_pesos, uvt=UVT_REFERENCIA) -> Concepto:
    """Renglon de retencion en la fuente, del lado de las deducciones."""
    valor = retencion(base_pesos, uvt)
    if redondear_pesos(valor) == 0:
        raise ValueError(
            "la base no alcanza para retencion: el impuesto vale cero pesos"
        )
    return Concepto(
        codigo=CODIGO_RETENCION,
        nombre="Retencion en la fuente",
        tipo=TipoConcepto.DEDUCCION,
        valor=valor,
    )


def agregar_retencion(
    comprobante: Comprobante,
    uvt=UVT_REFERENCIA,
    base=None,
    empleado: Empleado | None = None,
) -> Comprobante:
    """Suma la retencion al comprobante.

    La base por defecto es el total devengado del comprobante. Si se pasa
    `base`, se usa esa, que es el caso normal cuando ya se descontaron los
    aportes obligatorios a salud y pension. Si `empleado` viene, se revisa
    que sea el mismo del comprobante: retenerle a otra persona es un error
    que no se ve en los totales.
    """
    if not isinstance(comprobante, Comprobante):
        raise TypeError("el comprobante debe ser un Comprobante")
    if empleado is not None and empleado != comprobante.empleado:
        raise ValueError(
            "el empleado no corresponde al del comprobante; "
            "no se retiene sobre otra persona"
        )

    base_calculada = comprobante.total_devengado if base is None else a_decimal(base)
    valor = retencion(base_calculada, uvt)
    if redondear_pesos(valor) == 0:
        # Un renglon de cero pesos no se imprime.
        return comprobante

    comprobante.agregar(
        Concepto(
            codigo=CODIGO_RETENCION,
            nombre="Retencion en la fuente",
            tipo=TipoConcepto.DEDUCCION,
            valor=valor,
        )
    )
    return comprobante
