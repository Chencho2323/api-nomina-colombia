"""Liquidacion de nomina colombiana.

El paquete agrupa el modelo de datos, el calculo de devengados y
deducciones, y la exposicion por HTTP. Las reglas de calculo viven en
modulos separados para poder probarlas sin levantar el servidor.
"""

from .comprobante import (
    Totales,
    comprobante_en_texto,
    neto_a_pagar,
    neto_en_pesos,
    totales_en_pesos,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "Totales",
    "comprobante_en_texto",
    "neto_a_pagar",
    "neto_en_pesos",
    "totales_en_pesos",
]
