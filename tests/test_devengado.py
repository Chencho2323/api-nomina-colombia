"""Pruebas del calculo del salario devengado.

Se cubre el valor de la hora, los cuatro recargos de hora extra, la prima de
servicios con sus dias causados y las vacaciones. Las cifras estan elegidas
con salarios redondos para que el resultado se pueda revisar a mano.
"""

from datetime import date
from decimal import Decimal

import pytest

from nomina.devengado import (
    DIAS_ANIO,
    HORAS_MES,
    TipoHoraExtra,
    concepto_horas_extra,
    concepto_prima,
    concepto_salario,
    concepto_vacaciones,
    dias_causados,
    esta_dentro_del_periodo,
    liquidar_devengado,
    prima_de_servicios,
    vacaciones,
    valor_hora_extra,
    valor_hora_ordinaria,
)
from nomina.modelo import Concepto, Empleado, Periodo, TipoConcepto


def empleado_de_prueba(**cambios):
    datos = dict(
        documento="1020304050",
        nombre="Ana Maria Restrepo",
        cargo="Analista de nomina",
        salario_base=Decimal("2400000"),
        fecha_ingreso=date(2023, 3, 1),
    )
    datos.update(cambios)
    return Empleado(**datos)


def periodo_de_prueba():
    return Periodo.mensual(2026, 12)


class TestValorHora:
    def test_hora_ordinaria_dividida_en_240(self):
        # 2.400.000 sobre 240 horas son 10.000 la hora
        assert valor_hora_ordinaria(Decimal("2400000")) == Decimal("10000")

    def test_horas_mes_es_240(self):
        assert HORAS_MES == 240

    @pytest.mark.parametrize(
        "tipo, esperado",
        [
            (TipoHoraExtra.DIURNA, Decimal("12500")),
            (TipoHoraExtra.NOCTURNA, Decimal("17500")),
            (TipoHoraExtra.DOMINICAL_DIURNA, Decimal("20000")),
            (TipoHoraExtra.DOMINICAL_NOCTURNA, Decimal("25000")),
        ],
    )
    def test_recargos_de_hora_extra(self, tipo, esperado):
        assert valor_hora_extra(Decimal("2400000"), tipo) == esperado

    def test_tipo_de_hora_extra_desde_texto(self):
        assert TipoHoraExtra.desde_texto("dominical_nocturna") is (
            TipoHoraExtra.DOMINICAL_NOCTURNA
        )
        assert TipoHoraExtra.desde_texto("Hora extra nocturna") is (
            TipoHoraExtra.NOCTURNA
        )

    def test_tipo_de_hora_extra_desconocido_es_error(self):
        with pytest.raises(ValueError, match="hora extra desconocido"):
            TipoHoraExtra.desde_texto("festiva sabatina")

    def test_salario_cero_no_tiene_hora(self):
        with pytest.raises(ValueError, match="mayor que cero"):
            valor_hora_ordinaria(Decimal("0"))


class TestHorasExtra:
    def test_concepto_lleva_cantidad_y_valor_de_la_hora(self):
        concepto = concepto_horas_extra(empleado_de_prueba(), 4, TipoHoraExtra.NOCTURNA)
        assert concepto.codigo == "HEN"
        assert concepto.tipo is TipoConcepto.DEVENGADO
        assert concepto.cantidad == Decimal("4")
        assert concepto.valor_total == Decimal("70000")

    def test_codigos_del_comprobante(self):
        assert concepto_horas_extra(empleado_de_prueba(), 1, "diurna").codigo == "HED"
        assert concepto_horas_extra(empleado_de_prueba(), 1, "diurna").nombre == (
            "Horas extra diurnas"
        )

    def test_cero_horas_no_genera_concepto(self):
        with pytest.raises(ValueError, match="cero horas"):
            concepto_horas_extra(empleado_de_prueba(), 0)

    def test_horas_negativas_son_error(self):
        with pytest.raises(ValueError, match="negativas"):
            concepto_horas_extra(empleado_de_prueba(), -2)

    def test_horas_fuera_de_rango_son_error(self):
        with pytest.raises(ValueError, match="fuera de rango"):
            concepto_horas_extra(empleado_de_prueba(), 241)


class TestSalarioDelPeriodo:
    def test_mes_completo_paga_el_salario_base(self):
        concepto = concepto_salario(empleado_de_prueba(), periodo_de_prueba())
        assert concepto.codigo == "SAL"
        assert concepto.valor_total == Decimal("2400000")

    def test_periodo_parcial_paga_proporcional(self):
        periodo = Periodo(date(2026, 12, 1), date(2026, 12, 15))
        concepto = concepto_salario(empleado_de_prueba(), periodo)
        assert concepto.valor_total == Decimal("1200000")

    def test_periodo_mas_largo_que_el_mes_se_topa(self):
        periodo = Periodo(date(2026, 12, 1), date(2027, 1, 10))
        assert concepto_salario(empleado_de_prueba(), periodo).valor_total == (
            Decimal("2400000")
        )


class TestPrima:
    def test_ano_completo_equivale_a_un_mes(self):
        assert prima_de_servicios(empleado_de_prueba(), DIAS_ANIO) == Decimal("2400000")

    def test_medio_ano_equivale_a_medio_mes(self):
        assert prima_de_servicios(empleado_de_prueba(), 180) == Decimal("1200000")

    def test_mes_comercial_equivale_a_un_doceavo(self):
        assert prima_de_servicios(empleado_de_prueba(), 30) == Decimal("200000")

    def test_concepto_tiene_codigo_y_nombre(self):
        concepto = concepto_prima(empleado_de_prueba(), 30)
        assert concepto.codigo == "PRIMA"
        assert concepto.nombre == "Prima de servicios"
        assert concepto.es_devengado

    def test_dias_negativos_son_error(self):
        with pytest.raises(ValueError, match="negativos"):
            prima_de_servicios(empleado_de_prueba(), -1)

    def test_dias_mas_alla_del_ano_son_error(self):
        with pytest.raises(ValueError, match="fuera de rango"):
            prima_de_servicios(empleado_de_prueba(), 400)


class TestVacaciones:
    def test_ano_completo_da_quince_dias_de_salario(self):
        # 15 dias de 80.000 son 1.200.000, medio salario
        assert vacaciones(empleado_de_prueba(), 360) == Decimal("1200000")

    def test_un_dia_de_salario_por_cada_24_dias(self):
        assert vacaciones(empleado_de_prueba(), 24) == Decimal("80000")

    def test_concepto_paga_dias_solicitados(self):
        concepto = concepto_vacaciones(empleado_de_prueba(), 5)
        assert concepto.codigo == "VAC"
        assert concepto.valor_total == Decimal("400000")

    def test_cero_dias_de_vacaciones_es_error(self):
        with pytest.raises(ValueError, match="mayores que cero"):
            concepto_vacaciones(empleado_de_prueba(), 0)

    def test_mas_de_un_mes_de_vacaciones_es_error(self):
        with pytest.raises(ValueError, match="fuera de rango"):
            concepto_vacaciones(empleado_de_prueba(), 31)


class TestDiasCausados:
    def test_empleado_antiguo_causa_el_periodo_completo(self):
        assert dias_causados(empleado_de_prueba(), periodo_de_prueba()) == 30

    def test_ingreso_a_mitad_del_periodo_causa_solo_lo_posterior(self):
        empleado = empleado_de_prueba(fecha_ingreso=date(2026, 12, 16))
        assert dias_causados(empleado, periodo_de_prueba()) == 15

    def test_ingreso_despues_del_cierre_es_error(self):
        empleado = empleado_de_prueba(fecha_ingreso=date(2027, 1, 5))
        assert esta_dentro_del_periodo(empleado, periodo_de_prueba()) is False
        with pytest.raises(ValueError, match="despues del cierre"):
            dias_causados(empleado, periodo_de_prueba())


class TestLiquidarDevengado:
    def test_comprobante_por_defecto_trae_salario_y_prima(self):
        comprobante = liquidar_devengado(empleado_de_prueba(), periodo_de_prueba())
        codigos = [c.codigo for c in comprobante.conceptos]
        assert codigos == ["SAL", "PRIMA"]
        assert comprobante.total_devengado == Decimal("2600000")
        assert comprobante.total_deducciones == Decimal("0")

    def test_horas_extra_entran_al_total(self):
        comprobante = liquidar_devengado(
            empleado_de_prueba(),
            periodo_de_prueba(),
            horas_extra={TipoHoraExtra.DIURNA: 8},
        )
        assert [c.codigo for c in comprobante.conceptos] == ["SAL", "HED", "PRIMA"]
        # 8 horas diurnas a 12.500 son 100.000
        assert comprobante.total_devengado == Decimal("2700000")

    def test_horas_extra_de_varios_tipos(self):
        comprobante = liquidar_devengado(
            empleado_de_prueba(),
            periodo_de_prueba(),
            horas_extra={"diurna": 2, "nocturna": 4},
        )
        # 2 diurnas a 12.500 dan 25.000 y 4 nocturnas a 17.500 dan 70.000
        assert comprobante.total_devengado == Decimal("2695000")

    def test_horas_extra_en_cero_se_ignoran(self):
        comprobante = liquidar_devengado(
            empleado_de_prueba(),
            periodo_de_prueba(),
            horas_extra={TipoHoraExtra.DIURNA: 0},
        )
        assert [c.codigo for c in comprobante.conceptos] == ["SAL", "PRIMA"]

    def test_sin_prima_solo_queda_el_salario(self):
        comprobante = liquidar_devengado(
            empleado_de_prueba(), periodo_de_prueba(), incluir_prima=False
        )
        assert [c.codigo for c in comprobante.conceptos] == ["SAL"]

    def test_vacaciones_se_suman_al_comprobante(self):
        comprobante = liquidar_devengado(
            empleado_de_prueba(), periodo_de_prueba(), dias_vacaciones=5
        )
        assert [c.codigo for c in comprobante.conceptos] == ["SAL", "PRIMA", "VAC"]
        assert comprobante.total_devengado == Decimal("3000000")

    def test_periodo_anterior_al_ingreso_no_se_liquida(self):
        empleado = empleado_de_prueba(fecha_ingreso=date(2027, 2, 1))
        with pytest.raises(ValueError, match="nada que liquidar"):
            liquidar_devengado(empleado, periodo_de_prueba())

    def test_periodo_debe_ser_un_periodo(self):
        with pytest.raises(TypeError):
            liquidar_devengado(empleado_de_prueba(), "diciembre")

    def test_comprobante_guarda_empleado_y_periodo(self):
        empleado = empleado_de_prueba()
        periodo = periodo_de_prueba()
        comprobante = liquidar_devengado(empleado, periodo)
        assert comprobante.empleado is empleado
        assert comprobante.periodo is periodo
        assert comprobante.esta_vacio() is False

    def test_conceptos_son_del_tipo_concepto(self):
        comprobante = liquidar_devengado(empleado_de_prueba(), periodo_de_prueba())
        assert all(isinstance(c, Concepto) for c in comprobante.conceptos)

    def test_orden_de_llamada_no_altera_los_totales(self):
        a = liquidar_devengado(
            empleado_de_prueba(),
            periodo_de_prueba(),
            horas_extra={"nocturna": 3},
            dias_vacaciones=2,
        )
        b = liquidar_devengado(
            empleado_de_prueba(fecha_ingreso=date(2020, 1, 1)),
            periodo_de_prueba(),
            horas_extra={"nocturna": 3},
            dias_vacaciones=2,
        )
        assert a.total_devengado == b.total_devengado
