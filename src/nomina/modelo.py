"""Modelo de datos de la liquidacion de nomina.

Tres piezas sostienen el calculo: el empleado, el periodo que se liquida y
los conceptos que entran al comprobante. Aqui solo se guardan y se validan;
las reglas de cuanto vale cada concepto viven en los modulos de calculo.

Las fechas se manejan con `datetime.date` y los valores en `Decimal`. Un
salario en `float` es un error de dinero: 2.500.000,10 deja de ser exacto en
binario.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum

from .numeros import a_decimal, redondear_pesos

# El mes comercial colombiano es de 30 dias para efectos de salario y
# prestaciones, sin importar cuantos dias traiga el calendario.
DIAS_MES_COMERCIAL = 30


class TipoContrato(Enum):
    """Modalidades de contrato que cambian la liquidacion."""

    INDEFINIDO = "indefinido"
    FIJO = "fijo"
    OBRA_LABOR = "obra o labor"
    APRENDIZAJE = "aprendizaje"

    @classmethod
    def desde_texto(cls, valor: "TipoContrato | str") -> "TipoContrato":
        if isinstance(valor, cls):
            return valor
        if not isinstance(valor, str):
            raise TypeError(
                f"tipo de contrato no valido: {type(valor).__name__}"
            )
        # Se acepta "obra_labor", "obra o labor" y "OBRA LABOR"
        texto = " ".join(valor.strip().lower().replace("_", " ").split())
        for opcion in cls:
            if texto in (opcion.value, opcion.name.lower().replace("_", " ")):
                return opcion
        raise ValueError(
            f"tipo de contrato desconocido: {valor!r}; "
            f"se espera uno de {', '.join(o.value for o in cls)}"
        )


class TipoConcepto(Enum):
    """Lado del comprobante en el que cae el concepto."""

    DEVENGADO = "devengado"
    DEDUCCION = "deduccion"

    @classmethod
    def desde_texto(cls, valor: "TipoConcepto | str") -> "TipoConcepto":
        if isinstance(valor, cls):
            return valor
        if not isinstance(valor, str):
            raise TypeError(
                f"tipo de concepto no valido: {type(valor).__name__}"
            )
        texto = valor.strip().lower()
        for opcion in cls:
            if texto in (opcion.value, opcion.name.lower()):
                return opcion
        raise ValueError(
            f"tipo de concepto desconocido: {valor!r}; "
            f"se espera {TipoConcepto.DEVENGADO.value} o "
            f"{TipoConcepto.DEDUCCION.value}"
        )


def _texto_obligatorio(valor: str, campo: str) -> str:
    """Quita espacios y rechaza el vacio con el nombre del campo."""
    if not isinstance(valor, str):
        raise TypeError(f"{campo} debe venir en texto")
    limpio = " ".join(valor.split())
    if not limpio:
        raise ValueError(f"{campo} no puede quedar vacio")
    return limpio


@dataclass(frozen=True)
class Empleado:
    """Persona que se liquida.

    El documento identifica y no se muestra completo en los comprobantes;
    el nombre y el cargo son los que salen impresos.
    """

    documento: str
    nombre: str
    cargo: str
    salario_base: Decimal
    fecha_ingreso: date
    tipo_contrato: TipoContrato = TipoContrato.INDEFINIDO
    activo: bool = True

    def __post_init__(self) -> None:
        documento = _texto_obligatorio(self.documento, "documento")
        if not documento.replace("-", "").replace(".", "").isdigit():
            raise ValueError(
                f"documento con caracteres no permitidos: {documento!r}"
            )

        salario = a_decimal(self.salario_base)
        if salario <= 0:
            raise ValueError("el salario base debe ser mayor que cero")

        if not isinstance(self.fecha_ingreso, date):
            raise TypeError("la fecha de ingreso debe ser una fecha")
        if self.fecha_ingreso.year < 1900:
            raise ValueError("la fecha de ingreso no es creible")

        object.__setattr__(self, "documento", documento)
        object.__setattr__(self, "nombre", _texto_obligatorio(self.nombre, "nombre"))
        object.__setattr__(self, "cargo", _texto_obligatorio(self.cargo, "cargo"))
        object.__setattr__(self, "salario_base", salario)
        object.__setattr__(
            self, "tipo_contrato", TipoContrato.desde_texto(self.tipo_contrato)
        )
        object.__setattr__(self, "activo", bool(self.activo))

    @property
    def salario_diario(self) -> Decimal:
        """Salario de un dia con el mes comercial de 30 dias."""
        return self.salario_base / DIAS_MES_COMERCIAL

    def salario_del_periodo(self, dias: int) -> Decimal:
        """Salario proporcional a los dias liquidados del periodo."""
        if dias <= 0:
            raise ValueError("los dias liquidados deben ser mayores que cero")
        if dias > DIAS_MES_COMERCIAL:
            raise ValueError(
                f"dias liquidados fuera de rango: {dias}; "
                f"el mes comercial tiene {DIAS_MES_COMERCIAL}"
            )
        return self.salario_diario * dias

    @property
    def documento_enmascarado(self) -> str:
        """Documento con los ultimos cuatro digitos a la vista."""
        digitos = "".join(c for c in self.documento if c.isdigit())
        if len(digitos) <= 4:
            return "*" * len(digitos)
        return "*" * (len(digitos) - 4) + digitos[-4:]


@dataclass(frozen=True)
class Periodo:
    """Ventana de dias que se liquida.

    El rango incluye los dos extremos: del 1 al 30 son treinta dias.
    """

    fecha_inicio: date
    fecha_fin: date

    def __post_init__(self) -> None:
        if not isinstance(self.fecha_inicio, date) or not isinstance(
            self.fecha_fin, date
        ):
            raise TypeError("el periodo se define con dos fechas")
        if self.fecha_fin < self.fecha_inicio:
            raise ValueError(
                "la fecha final del periodo no puede ir antes de la inicial"
            )

    @property
    def dias(self) -> int:
        """Dias calendario del periodo, con los dos extremos incluidos."""
        return (self.fecha_fin - self.fecha_inicio).days + 1

    @property
    def dias_liquidables(self) -> int:
        """Dias que se pagan: el periodo se topa en el mes comercial."""
        return min(self.dias, DIAS_MES_COMERCIAL)

    @classmethod
    def mensual(cls, anio: int, mes: int) -> "Periodo":
        """Periodo del mes comercial: del 1 al 30."""
        if not 1 <= mes <= 12:
            raise ValueError(f"mes fuera de rango: {mes}")
        if not 1900 <= anio <= 2200:
            raise ValueError(f"anio fuera de rango: {anio}")
        return cls(date(anio, mes, 1), date(anio, mes, DIAS_MES_COMERCIAL))

    def contiene(self, dia: date) -> bool:
        return self.fecha_inicio <= dia <= self.fecha_fin

    def etiqueta(self) -> str:
        """Texto del periodo para el comprobante: '01/12/2026 a 30/12/2026'."""
        return (
            f"{self.fecha_inicio:%d/%m/%Y} a {self.fecha_fin:%d/%m/%Y}"
        )


@dataclass(frozen=True)
class Concepto:
    """Renglon del comprobante.

    Un concepto vale `valor` por `cantidad` unidades: horas extra, dias de
    vacaciones o el salario completo cuando la cantidad es uno. El valor se
    guarda sin redondear y se redondea al imprimir.
    """

    codigo: str
    nombre: str
    tipo: TipoConcepto
    valor: Decimal
    cantidad: Decimal = Decimal("1")

    def __post_init__(self) -> None:
        codigo = _texto_obligatorio(self.codigo, "codigo").upper()
        if " " in codigo:
            raise ValueError(f"el codigo no lleva espacios: {codigo!r}")

        valor = a_decimal(self.valor)
        if valor < 0:
            raise ValueError(
                "el valor del concepto no puede ser negativo; "
                "el signo lo define el tipo"
            )

        cantidad = a_decimal(self.cantidad)
        if cantidad <= 0:
            raise ValueError("la cantidad del concepto debe ser mayor que cero")

        object.__setattr__(self, "codigo", codigo)
        object.__setattr__(self, "nombre", _texto_obligatorio(self.nombre, "nombre"))
        object.__setattr__(self, "tipo", TipoConcepto.desde_texto(self.tipo))
        object.__setattr__(self, "valor", valor)
        object.__setattr__(self, "cantidad", cantidad)

    @property
    def valor_total(self) -> Decimal:
        """Valor sin redondear: el redondeo se hace al cerrar el comprobante."""
        return self.valor * self.cantidad

    @property
    def valor_en_pesos(self) -> int:
        return redondear_pesos(self.valor_total)

    @property
    def es_devengado(self) -> bool:
        return self.tipo is TipoConcepto.DEVENGADO

    @property
    def es_deduccion(self) -> bool:
        return self.tipo is TipoConcepto.DEDUCCION


@dataclass
class Comprobante:
    """Conceptos reunidos para un empleado en un periodo.

    Todavia no calcula prestaciones ni retencion: solo agrupa y suma lo que
    se le entrega, separado por lado.
    """

    empleado: Empleado
    periodo: Periodo
    conceptos: list[Concepto] = field(default_factory=list)

    def agregar(self, concepto: Concepto) -> None:
        if not isinstance(concepto, Concepto):
            raise TypeError("solo se agregan conceptos al comprobante")
        if any(c.codigo == concepto.codigo for c in self.conceptos):
            raise ValueError(
                f"el concepto {concepto.codigo} ya esta en el comprobante"
            )
        self.conceptos.append(concepto)

    def _suma(self, tipo: TipoConcepto) -> Decimal:
        return sum((c.valor_total for c in self.conceptos if c.tipo is tipo), Decimal("0"))

    @property
    def total_devengado(self) -> Decimal:
        return self._suma(TipoConcepto.DEVENGADO)

    @property
    def total_deducciones(self) -> Decimal:
        return self._suma(TipoConcepto.DEDUCCION)

    def esta_vacio(self) -> bool:
        return not self.conceptos
