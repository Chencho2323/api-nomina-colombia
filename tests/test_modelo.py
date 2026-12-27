"""Pruebas del modelo de empleado, periodo y concepto.

Lo que se prueba aqui es la validacion y la aritmetica de fechas y de dinero.
Si el modelo deja entrar un salario negativo o un periodo invertido, el
calculo posterior no tiene como defenderse.
"""

from datetime import date
from decimal import Decimal

import pytest

from nomina.modelo import (
    DIAS_MES_COMERCIAL,
    Comprobante,
    Concepto,
    Empleado,
    Periodo,
    TipoConcepto,
    TipoContrato,
)


def empleado_de_prueba(**cambios):
    datos = dict(
        documento="1020304050",
        nombre="Ana Maria Restrepo",
        cargo="Analista de nomina",
        salario_base=Decimal("2500000"),
        fecha_ingreso=date(2023, 3, 1),
    )
    datos.update(cambios)
    return Empleado(**datos)


class TestEmpleado:
    def test_empleado_valido_conserva_datos(self):
        empleado = empleado_de_prueba()
        assert empleado.nombre == "Ana Maria Restrepo"
        assert empleado.salario_base == Decimal("2500000")
        assert empleado.tipo_contrato is TipoContrato.INDEFINIDO
        assert empleado.activo is True

    def test_salario_en_texto_se_convierte_a_decimal(self):
        empleado = empleado_de_prueba(salario_base="1.750.000")
        assert empleado.salario_base == Decimal("1750000")

    def test_salario_cero_es_error(self):
        with pytest.raises(ValueError, match="mayor que cero"):
            empleado_de_prueba(salario_base=0)

    def test_salario_negativo_es_error(self):
        with pytest.raises(ValueError, match="mayor que cero"):
            empleado_de_prueba(salario_base="-1")

    def test_nombre_vacio_es_error(self):
        with pytest.raises(ValueError, match="nombre"):
            empleado_de_prueba(nombre="   ")

    def test_espacios_sobrantes_se_normalizan(self):
        empleado = empleado_de_prueba(nombre="  Ana   Maria  Restrepo ")
        assert empleado.nombre == "Ana Maria Restrepo"

    def test_documento_con_letras_es_error(self):
        with pytest.raises(ValueError, match="documento"):
            empleado_de_prueba(documento="ABC123")

    def test_documento_admite_puntos_y_guiones(self):
        empleado = empleado_de_prueba(documento="1.020.304.050")
        assert empleado.documento == "1.020.304.050"

    def test_fecha_de_ingreso_debe_ser_fecha(self):
        with pytest.raises(TypeError, match="fecha"):
            empleado_de_prueba(fecha_ingreso="2023-03-01")

    def test_tipo_de_contrato_se_lee_desde_texto(self):
        empleado = empleado_de_prueba(tipo_contrato="obra_labor")
        assert empleado.tipo_contrato is TipoContrato.OBRA_LABOR

    def test_tipo_de_contrato_desconocido_es_error(self):
        with pytest.raises(ValueError, match="tipo de contrato"):
            empleado_de_prueba(tipo_contrato="prestacion de servicios")

    def test_es_inmutable(self):
        with pytest.raises(Exception):
            empleado_de_prueba().nombre = "Otro Nombre"

    def test_salario_diario_usa_mes_comercial(self):
        empleado = empleado_de_prueba(salario_base="3000000")
        assert empleado.salario_diario == Decimal("100000")

    def test_salario_del_periodo_proporcional(self):
        empleado = empleado_de_prueba(salario_base="3000000")
        assert empleado.salario_del_periodo(15) == Decimal("1500000")

    def test_salario_del_periodo_no_pasa_del_mes(self):
        empleado = empleado_de_prueba()
        with pytest.raises(ValueError, match="fuera de rango"):
            empleado.salario_del_periodo(31)

    def test_salario_del_periodo_exige_dias(self):
        empleado = empleado_de_prueba()
        with pytest.raises(ValueError, match="mayores que cero"):
            empleado.salario_del_periodo(0)

    def test_documento_enmascarado_deja_los_ultimos_cuatro(self):
        empleado = empleado_de_prueba(documento="1020304050")
        assert empleado.documento_enmascarado.endswith("4050")
        assert empleado.documento_enmascarado == "******4050"

    def test_documento_corto_queda_todo_oculto(self):
        empleado = empleado_de_prueba(documento="1234")
        assert empleado.documento_enmascarado == "****"


class TestPeriodo:
    def test_dias_incluyen_los_dos_extremos(self):
        periodo = Periodo(date(2026, 12, 1), date(2026, 12, 30))
        assert periodo.dias == DIAS_MES_COMERCIAL

    def test_periodo_de_un_dia(self):
        periodo = Periodo(date(2026, 12, 5), date(2026, 12, 5))
        assert periodo.dias == 1

    def test_fechas_invertidas_es_error(self):
        with pytest.raises(ValueError, match="antes de la inicial"):
            Periodo(date(2026, 12, 30), date(2026, 12, 1))

    def test_fechas_deben_ser_fechas(self):
        with pytest.raises(TypeError):
            Periodo("2026-12-01", date(2026, 12, 30))

    def test_dias_liquidables_topa_en_el_mes_comercial(self):
        periodo = Periodo(date(2026, 12, 1), date(2026, 12, 31))
        assert periodo.dias == 31
        assert periodo.dias_liquidables == DIAS_MES_COMERCIAL

    def test_periodo_mensual_va_del_uno_al_treinta(self):
        periodo = Periodo.mensual(2026, 12)
        assert periodo.fecha_inicio == date(2026, 12, 1)
        assert periodo.fecha_fin == date(2026, 12, 30)
        assert periodo.dias_liquidables == 30

    def test_periodo_mensual_rechaza_mes_invalido(self):
        with pytest.raises(ValueError, match="mes"):
            Periodo.mensual(2026, 13)

    def test_contiene_un_dia_del_rango(self):
        periodo = Periodo.mensual(2026, 12)
        assert periodo.contiene(date(2026, 12, 30))
        assert not periodo.contiene(date(2026, 12, 31))

    def test_etiqueta_legible(self):
        periodo = Periodo.mensual(2026, 12)
        assert periodo.etiqueta() == "01/12/2026 a 30/12/2026"


class TestConcepto:
    def test_concepto_devengado(self):
        concepto = Concepto(
            codigo="sueldo",
            nombre="Sueldo basico",
            tipo="devengado",
            valor=Decimal("2500000"),
        )
        assert concepto.codigo == "SUELDO"
        assert concepto.es_devengado
        assert not concepto.es_deduccion
        assert concepto.valor_total == Decimal("2500000")

    def test_cantidad_multiplica_el_valor(self):
        concepto = Concepto(
            codigo="HED",
            nombre="Hora extra diurna",
            tipo="devengado",
            valor=Decimal("15000"),
            cantidad=Decimal("10"),
        )
        assert concepto.valor_total == Decimal("150000")
        assert concepto.valor_en_pesos == 150_000

    def test_el_valor_no_se_redondea_antes_de_sumar(self):
        concepto = Concepto(
            codigo="PRIMA",
            nombre="Prima de servicios",
            tipo="DEVENGADO",
            valor=Decimal("104166.666"),
            cantidad=Decimal("3"),
        )
        assert concepto.valor_total == Decimal("312499.998")
        assert concepto.valor_en_pesos == 312_500

    def test_valor_negativo_es_error(self):
        with pytest.raises(ValueError, match="negativo"):
            Concepto("SUELDO", "Sueldo", "devengado", "-1")

    def test_cantidad_cero_es_error(self):
        with pytest.raises(ValueError, match="cantidad"):
            Concepto("SUELDO", "Sueldo", "devengado", "100", cantidad=0)

    def test_codigo_con_espacios_es_error(self):
        with pytest.raises(ValueError, match="codigo"):
            Concepto("SUE LDO", "Sueldo", "devengado", "100")

    def test_tipo_desconocido_es_error(self):
        with pytest.raises(ValueError, match="tipo de concepto"):
            Concepto("SUELDO", "Sueldo", "descuento", "100")

    def test_tipo_de_concepto_desde_enum(self):
        concepto = Concepto(
            "SALUD", "Salud", TipoConcepto.DEDUCCION, "100000"
        )
        assert concepto.tipo is TipoConcepto.DEDUCCION


class TestComprobante:
    def test_agrupa_y_suma_por_lado(self):
        comprobante = Comprobante(empleado_de_prueba(), Periodo.mensual(2026, 12))
        comprobante.agregar(
            Concepto("SUELDO", "Sueldo basico", "devengado", "2500000")
        )
        comprobante.agregar(
            Concepto("AUXTRAN", "Auxilio de transporte", "devengado", "162000")
        )
        comprobante.agregar(Concepto("SALUD", "Salud", "deduccion", "100000"))

        assert comprobante.total_devengado == Decimal("2662000")
        assert comprobante.total_deducciones == Decimal("100000")
        assert not comprobante.esta_vacio()

    def test_comprobante_nuevo_esta_vacio(self):
        comprobante = Comprobante(empleado_de_prueba(), Periodo.mensual(2026, 12))
        assert comprobante.esta_vacio()
        assert comprobante.total_devengado == Decimal("0")
        assert comprobante.total_deducciones == Decimal("0")

    def test_no_admite_codigo_repetido(self):
        comprobante = Comprobante(empleado_de_prueba(), Periodo.mensual(2026, 12))
        comprobante.agregar(Concepto("SUELDO", "Sueldo", "devengado", "100"))
        with pytest.raises(ValueError, match="SUELDO"):
            comprobante.agregar(Concepto("sueldo", "Sueldo otra vez", "devengado", "100"))

    def test_no_admite_objetos_que_no_sean_concepto(self):
        comprobante = Comprobante(empleado_de_prueba(), Periodo.mensual(2026, 12))
        with pytest.raises(TypeError):
            comprobante.agregar({"codigo": "SUELDO"})

    def test_suma_sin_punto_flotante(self):
        comprobante = Comprobante(empleado_de_prueba(), Periodo.mensual(2026, 12))
        for i in range(3):
            comprobante.agregar(
                Concepto(f"C{i}", "Concepto", "devengado", "0.1")
            )
        assert comprobante.total_devengado == Decimal("0.3")
