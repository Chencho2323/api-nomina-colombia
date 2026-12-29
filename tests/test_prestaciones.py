"""Pruebas del auxilio de cesantias y del interes sobre cesantias.

Las cifras usan un salario de 2.400.000 para que el dia valga 80.000 y el
resultado se pueda revisar a mano: 30 dias de cesantias son la doceava
parte del salario y el interes del 12% anual sobre ese saldo es la decima
parte, o sea 2.000 pesos.
"""

from datetime import date
from decimal import Decimal

import pytest

from nomina.devengado import liquidar_devengado
from nomina.modelo import Empleado, Periodo
from nomina.prestaciones import (
    CODIGO_CESANTIAS,
    CODIGO_INTERES_CESANTIAS,
    DIAS_CESANTIAS_AL_ANIO,
    TASA_INTERES_CESANTIAS,
    agregar_cesantias,
    cesantias,
    concepto_cesantias,
    concepto_interes_cesantias,
    interes_cesantias,
)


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


class TestConstantes:
    def test_cesantias_son_un_mes_de_salario_al_ano(self):
        assert DIAS_CESANTIAS_AL_ANIO == Decimal("30")

    def test_tasa_de_interes_es_del_doce_por_ciento(self):
        assert TASA_INTERES_CESANTIAS == Decimal("0.12")

    def test_codigos_del_comprobante(self):
        assert CODIGO_CESANTIAS == "CES"
        assert CODIGO_INTERES_CESANTIAS == "ICES"


class TestCesantias:
    def test_mes_comercial_es_la_doceava_parte_del_salario(self):
        # 2.400.000 / 12 = 200.000
        assert cesantias(empleado_de_prueba(), 30) == Decimal("200000")

    def test_ano_completo_es_un_salario_mensual(self):
        assert cesantias(empleado_de_prueba(), 360) == Decimal("2400000")

    def test_medio_ano_es_medio_salario(self):
        assert cesantias(empleado_de_prueba(), 180) == Decimal("1200000")

    def test_quince_dias_son_la_mitad_del_mes(self):
        assert cesantias(empleado_de_prueba(), 15) == Decimal("100000")

    def test_sin_dias_no_hay_cesantias(self):
        assert cesantias(empleado_de_prueba(), 0) == Decimal("0")

    def test_no_redondea_el_resultado(self):
        # Un dia de salario son 80.000; siete doceavas partes dan 46.666,66...
        valor = cesantias(empleado_de_prueba(), 7)
        assert valor == Decimal("80000") * 30 * 7 / 360
        assert valor != valor.to_integral_value()

    @pytest.mark.parametrize("dias", [-1, -30])
    def test_dias_negativos_no_se_aceptan(self, dias):
        with pytest.raises(ValueError):
            cesantias(empleado_de_prueba(), dias)

    def test_mas_de_un_ano_no_se_acepta(self):
        with pytest.raises(ValueError):
            cesantias(empleado_de_prueba(), 361)

    def test_salario_mas_alto_da_mas_cesantias(self):
        base = cesantias(empleado_de_prueba(), 30)
        alto = cesantias(
            empleado_de_prueba(salario_base=Decimal("4800000")), 30
        )
        assert alto == base * 2


class TestInteresCesantias:
    def test_interes_del_mes_sobre_las_cesantias_del_mes(self):
        # 200.000 al 12% anual por un mes comercial son 2.000
        assert interes_cesantias(empleado_de_prueba(), 30) == Decimal("2000")

    def test_interes_del_ano_completo_es_el_doce_por_ciento(self):
        assert interes_cesantias(empleado_de_prueba(), 360) == Decimal("288000")

    def test_interes_proporcional_a_los_dias(self):
        # Medio ano causa 1.200.000 y el 12% de ese saldo son 144.000 al ano,
        # pero el interes corre solo por los 180 dias: la mitad, 72.000
        assert interes_cesantias(empleado_de_prueba(), 180) == Decimal("72000")

    def test_interes_sobre_un_saldo_anterior(self):
        # El saldo manda: 1.200.000 al 12% por un mes son 12.000
        assert interes_cesantias(
            empleado_de_prueba(), 30, base=Decimal("1200000")
        ) == Decimal("12000")

    def test_saldo_cero_no_genera_interes(self):
        assert interes_cesantias(
            empleado_de_prueba(), 30, base=Decimal("0")
        ) == Decimal("0")

    def test_saldo_negativo_no_se_acepta(self):
        with pytest.raises(ValueError):
            interes_cesantias(empleado_de_prueba(), 30, base=Decimal("-1"))

    def test_sin_dias_no_hay_interes(self):
        assert interes_cesantias(empleado_de_prueba(), 0) == Decimal("0")

    def test_el_interes_no_alcanza_las_cesantias(self):
        # El interes de un ano es el 12% del saldo, nunca el saldo completo
        for dias in (30, 90, 180, 360):
            saldo = cesantias(empleado_de_prueba(), dias)
            interes = interes_cesantias(empleado_de_prueba(), dias)
            assert interes < saldo


class TestConceptos:
    def test_concepto_de_cesantias_es_devengado(self):
        concepto = concepto_cesantias(empleado_de_prueba(), 30)
        assert concepto.codigo == CODIGO_CESANTIAS
        assert concepto.nombre == "Auxilio de cesantias"
        assert concepto.es_devengado
        assert concepto.valor_en_pesos == 200000

    def test_concepto_de_interes_es_devengado(self):
        concepto = concepto_interes_cesantias(empleado_de_prueba(), 30)
        assert concepto.codigo == CODIGO_INTERES_CESANTIAS
        assert concepto.nombre == "Interes sobre cesantias"
        assert concepto.es_devengado
        assert concepto.valor_en_pesos == 2000

    def test_el_concepto_redondea_a_pesos_completos(self):
        # 7 dias dan 46.666,66 de cesantias; el comprobante lo lleva a 46.667
        concepto = concepto_cesantias(empleado_de_prueba(), 7)
        assert concepto.valor_en_pesos == 46667

    def test_cesantias_de_cero_pesos_no_son_concepto(self):
        with pytest.raises(ValueError):
            concepto_cesantias(empleado_de_prueba(), 0)


class TestAgregarAlComprobante:
    def test_agrega_las_dos_lineas_al_comprobante(self):
        empleado = empleado_de_prueba()
        periodo = Periodo.mensual(2026, 12)
        comprobante = liquidar_devengado(empleado, periodo)
        antes = comprobante.total_devengado

        agregar_cesantias(comprobante, empleado)

        codigos = [c.codigo for c in comprobante.conceptos]
        assert CODIGO_CESANTIAS in codigos
        assert CODIGO_INTERES_CESANTIAS in codigos
        assert comprobante.total_devengado == antes + Decimal("202000")

    def test_sin_interes_solo_entra_la_cesantia(self):
        empleado = empleado_de_prueba()
        comprobante = liquidar_devengado(empleado, Periodo.mensual(2026, 12))
        agregar_cesantias(comprobante, empleado, incluir_interes=False)
        codigos = [c.codigo for c in comprobante.conceptos]
        assert CODIGO_CESANTIAS in codigos
        assert CODIGO_INTERES_CESANTIAS not in codigos

    def test_toma_los_dias_del_periodo_si_no_se_dicen(self):
        empleado = empleado_de_prueba()
        comprobante = liquidar_devengado(empleado, Periodo.mensual(2026, 12))
        agregar_cesantias(comprobante, empleado)
        cesantia = next(
            c for c in comprobante.conceptos if c.codigo == CODIGO_CESANTIAS
        )
        assert cesantia.valor == Decimal("200000")

    def test_acepta_dias_explicitos(self):
        empleado = empleado_de_prueba()
        comprobante = liquidar_devengado(empleado, Periodo.mensual(2026, 12))
        agregar_cesantias(comprobante, empleado, dias=15)
        cesantia = next(
            c for c in comprobante.conceptos if c.codigo == CODIGO_CESANTIAS
        )
        assert cesantia.valor_en_pesos == 100000

    def test_con_saldo_anterior_el_interes_va_sobre_el_saldo(self):
        empleado = empleado_de_prueba()
        comprobante = liquidar_devengado(empleado, Periodo.mensual(2026, 12))
        agregar_cesantias(
            comprobante, empleado, dias=30, base=Decimal("1200000")
        )
        interes = next(
            c for c in comprobante.conceptos
            if c.codigo == CODIGO_INTERES_CESANTIAS
        )
        assert interes.valor_en_pesos == 12000

    def test_no_duplica_renglones_si_se_llama_dos_veces(self):
        empleado = empleado_de_prueba()
        comprobante = liquidar_devengado(empleado, Periodo.mensual(2026, 12))
        agregar_cesantias(comprobante, empleado)
        with pytest.raises(ValueError):
            agregar_cesantias(comprobante, empleado)

    def test_devuelve_el_mismo_comprobante(self):
        empleado = empleado_de_prueba()
        comprobante = liquidar_devengado(empleado, Periodo.mensual(2026, 12))
        assert agregar_cesantias(comprobante, empleado) is comprobante

    def test_exige_un_comprobante(self):
        with pytest.raises(TypeError):
            agregar_cesantias(object(), empleado_de_prueba())

    def test_cero_dias_deja_el_comprobante_como_estaba(self):
        empleado = empleado_de_prueba()
        comprobante = liquidar_devengado(empleado, Periodo.mensual(2026, 12))
        antes = len(comprobante.conceptos)
        agregar_cesantias(comprobante, empleado, dias=0)
        assert len(comprobante.conceptos) == antes
