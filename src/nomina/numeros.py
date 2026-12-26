"""Utilidades numericas compartidas por el calculo de nomina.

En Colombia los valores de una liquidacion se expresan en pesos completos.
Los calculos intermedios conservan decimales y solo se redondea al final,
de modo que el redondeo no se acumule concepto por concepto.
"""

from decimal import Decimal, ROUND_HALF_UP

PESO = Decimal("1")


def a_decimal(valor: int | float | str | Decimal) -> Decimal:
    """Convierte un valor a Decimal sin arrastrar el error del punto flotante.

    Recibe enteros, cadenas o Decimal. Un float se convierte pasando por su
    representacion en texto, que es la unica forma de que 0.1 siga siendo 0.1.
    """
    if isinstance(valor, Decimal):
        return valor
    if isinstance(valor, bool):
        raise TypeError("un booleano no es un valor de nomina")
    if isinstance(valor, int):
        return Decimal(valor)
    if isinstance(valor, float):
        return Decimal(repr(valor))
    if isinstance(valor, str):
        texto = valor.strip().replace(" ", "")
        if not texto:
            raise ValueError("el valor llego vacio")
        # Se admite el separador de miles colombiano: 1.234.567
        if texto.count(".") > 1 and "," not in texto:
            texto = texto.replace(".", "")
        elif "," in texto and "." in texto:
            texto = texto.replace(".", "").replace(",", ".")
        elif "," in texto:
            texto = texto.replace(",", ".")
        return Decimal(texto)
    raise TypeError(f"tipo no soportado para un valor de nomina: {type(valor).__name__}")


def redondear_pesos(valor: int | float | str | Decimal) -> int:
    """Redondea a pesos completos con el criterio comercial (medio hacia arriba).

    La DIAN y la practica de nomina redondean el medio hacia arriba. Python
    redondea al par por omision, asi que se fija ROUND_HALF_UP de forma
    explicita: 1250.5 son 1251 pesos y no 1250.
    """
    return int(a_decimal(valor).quantize(PESO, rounding=ROUND_HALF_UP))
