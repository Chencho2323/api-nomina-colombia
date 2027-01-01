"""Servicio HTTP de la liquidacion de nomina.

La aplicacion envuelve el calculo que ya vive en los modulos del paquete y lo
expone por HTTP. Aqui no se calcula nada: se valida la entrada, se llama a las
reglas y se devuelve el resultado con la tirilla en texto.

Los valores de dinero salen en pesos completos, que es como se paga y como se
imprime. La cifra exacta, con decimales, viaja en texto para que no pierda
precision al pasar por JSON.
"""

from calendar import monthrange
from datetime import date
from decimal import Decimal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator

from . import __version__
from .comprobante import (
    comprobante_en_texto,
    neto_a_pagar,
    neto_en_pesos,
    totales_en_pesos,
)
from .devengado import liquidar_devengado
from .modelo import Concepto, Empleado, Periodo, TipoContrato
from .numeros import a_decimal
from .prestaciones import agregar_cesantias
from .retencion import UVT_REFERENCIA, agregar_retencion

DIAS_MES_COMERCIAL = 30


class ConceptoSalida(BaseModel):
    """Renglon del comprobante tal como se devuelve por HTTP."""

    codigo: str
    nombre: str
    tipo: str
    cantidad: str
    valor_unitario: str
    valor_total: str
    valor_en_pesos: int


class TotalesSalida(BaseModel):
    """Totales del comprobante, en pesos completos."""

    devengado: int
    deducciones: int
    neto: int
    neto_exacto: str


class PeriodoSalida(BaseModel):
    inicio: date
    fin: date
    dias: int
    etiqueta: str


class LiquidacionEntrada(BaseModel):
    """Datos que llegan para liquidar un mes."""

    documento: str = Field(description="Documento del empleado, solo digitos")
    nombre: str
    cargo: str
    salario_base: Decimal = Field(gt=0, description="Salario mensual en pesos")
    fecha_ingreso: date
    tipo_contrato: TipoContrato = TipoContrato.INDEFINIDO
    anio: int = Field(ge=1900, le=2200)
    mes: int = Field(ge=1, le=12)
    horas_extra: dict[str, Decimal] = Field(default_factory=dict)
    dias_vacaciones: Decimal = Field(default=Decimal("0"), ge=0)
    incluir_prima: bool = True
    incluir_cesantias: bool = True
    base_retencion: Decimal | None = Field(
        default=None,
        description="Base depurada para la retencion; por defecto el devengado",
    )
    uvt: Decimal = Field(default=UVT_REFERENCIA, gt=0)

    @field_validator("horas_extra")
    @classmethod
    def _horas_no_negativas(cls, valor: dict[str, Decimal]) -> dict[str, Decimal]:
        for tipo, cantidad in valor.items():
            if cantidad < 0:
                raise ValueError(f"las horas extra de {tipo} no pueden ser negativas")
        return valor


class LiquidacionSalida(BaseModel):
    empleado: dict[str, str]
    periodo: PeriodoSalida
    conceptos: list[ConceptoSalida]
    totales: TotalesSalida
    comprobante: str


def periodo_del_mes(anio: int, mes: int) -> Periodo:
    """Periodo del mes comercial: del 1 al ultimo dia, topado en 30.

    Febrero no tiene dia 30, asi que el cierre baja al ultimo dia real del
    mes. El resto de meses cierra el 30, que es el mes comercial colombiano.
    """
    ultimo = min(DIAS_MES_COMERCIAL, monthrange(anio, mes)[1])
    return Periodo(date(anio, mes, 1), date(anio, mes, ultimo))


def _concepto_salida(concepto: Concepto) -> ConceptoSalida:
    return ConceptoSalida(
        codigo=concepto.codigo,
        nombre=concepto.nombre,
        tipo=concepto.tipo.value,
        cantidad=str(concepto.cantidad),
        valor_unitario=str(concepto.valor),
        valor_total=str(concepto.valor_total),
        valor_en_pesos=concepto.valor_en_pesos,
    )


def _empleado(entrada: LiquidacionEntrada) -> Empleado:
    return Empleado(
        documento=entrada.documento,
        nombre=entrada.nombre,
        cargo=entrada.cargo,
        salario_base=entrada.salario_base,
        fecha_ingreso=entrada.fecha_ingreso,
        tipo_contrato=entrada.tipo_contrato,
    )


def liquidar(entrada: LiquidacionEntrada) -> LiquidacionSalida:
    """Corre la liquidacion completa y devuelve el comprobante cerrado.

    Los errores de los datos se traducen a un 400 con el motivo: un salario
    de cero o un periodo anterior al ingreso son cosas que el que llama
    puede corregir, no fallas del servicio.
    """
    try:
        empleado = _empleado(entrada)
        periodo = periodo_del_mes(entrada.anio, entrada.mes)

        comprobante = liquidar_devengado(
            empleado,
            periodo,
            horas_extra=entrada.horas_extra,
            dias_vacaciones=entrada.dias_vacaciones,
            incluir_prima=entrada.incluir_prima,
        )

        if entrada.incluir_cesantias:
            agregar_cesantias(comprobante, empleado)

        if entrada.base_retencion is not None:
            agregar_retencion(
                comprobante,
                uvt=entrada.uvt,
                base=a_decimal(entrada.base_retencion),
                empleado=empleado,
            )

        totales = totales_en_pesos(comprobante)
        neto = neto_a_pagar(comprobante)
    except (ValueError, TypeError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    return LiquidacionSalida(
        empleado={
            "nombre": empleado.nombre,
            "cargo": empleado.cargo,
            "documento": empleado.documento_enmascarado,
            "tipo_contrato": empleado.tipo_contrato.value,
        },
        periodo=PeriodoSalida(
            inicio=periodo.fecha_inicio,
            fin=periodo.fecha_fin,
            dias=periodo.dias_liquidables,
            etiqueta=periodo.etiqueta(),
        ),
        conceptos=[_concepto_salida(c) for c in comprobante.conceptos],
        totales=TotalesSalida(
            devengado=totales.devengado,
            deducciones=totales.deducciones,
            neto=totales.neto,
            neto_exacto=str(neto),
        ),
        comprobante=comprobante_en_texto(comprobante),
    )


def crear_app() -> FastAPI:
    """Arma la aplicacion con sus rutas."""
    app = FastAPI(
        title="Liquidacion de nomina colombiana",
        version=__version__,
        description=(
            "Calcula salario, horas extra, prima, cesantias, interes, "
            "vacaciones y retencion de un mes de nomina."
        ),
    )

    @app.get("/salud")
    def salud() -> dict[str, str]:
        """Estado del servicio y version desplegada."""
        return {"estado": "ok", "version": __version__}

    @app.post("/liquidacion", response_model=LiquidacionSalida, response_model_exclude_none=True)
    def post_liquidacion(entrada: LiquidacionEntrada) -> LiquidacionSalida:
        """Liquida un mes y devuelve renglones, totales y tirilla."""
        return liquidar(entrada)

    return app


app = crear_app()
