"""Pruebas del cierre del comprobante: neto a pagar y tirilla en texto.

Las cifras son redondas a proposito, salvo las que prueban el redondeo. La
tirilla se revisa linea por linea: el ancho, el orden de los renglones y que
los renglones sumen el total.
"""

from datetime import date
from decimal import Decimal

import pytest

from nomina.comprobante import (
    ANCHO,
    comprobante_en_texto,
    neto_a_pagar,
    neto_en_pesos,
    totales_en_pesos,
)
from nomina.modelo import Comprobante, Concepto, Empleado, Periodo, TipoConcepto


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


def comprobante_vacio():
    return Comprobante(empleado=empleado_de_prueba(), periodo=Periodo.mensual(2026, 12))


def comprobante_de_prueba():
    """Salario, horas extra, cesantias y una deduccion de 76.000 pesos."""
    comprobante = comprobante_vacio()
    comprobante.agregar(
        Concepto(
            codigo="SAL",
            nombre="Salario",
            tipo=TipoConcepto.DEVENGADO,
            valor=Decimal("2400000"),
        )
    )
    comprobante.agregar(
        Concepto(
            codigo="HED",
            nombre="Horas extra diurnas",
            tipo=TipoConcepto.DEVENGADO,
            valor=Decimal("12500"),
            cantidad=Decimal("10"),
        )
    )
    comprobante.agregar(
        Concepto(
            codigo="RFTE",
            nombre="Retencion en la fuente",
            tipo=TipoConcepto.DEDUCCION,
            valor=Decimal("76000"),
        )
    )
    return comprobante


class TestNeto:
    def test_neto_es_devengado_menos_deducciones(self):
        comprobante = comprobante_de_prueba()
        # 2.400.000 + 125.000 - 76.000
        assert neto_a_pagar(comprobante) == Decimal("2449000")
        assert neto_en_pesos(comprobante) == 2449000

    def test_sin_deducciones_el_neto_es_el_devengado(self):
        comprobante = comprobante_vacio()
        comprobante.agregar(
            Concepto(
                codigo="SAL",
                nombre="Salario",
                tipo=TipoConcepto.DEVENGADO,
                valor=Decimal("1500000"),
            )
        )
        assert neto_a_pagar(comprobante) == Decimal("1500000")

    def test_el_neto_no_se_redondea(self):
        comprobante = comprobante_vacio()
        comprobante.agregar(
            Concepto(
                codigo="SAL",
                nombre="Salario",
                tipo=TipoConcepto.DEVENGADO,
                valor=Decimal("1000000.4"),
            )
        )
        assert neto_a_pagar(comprobante) == Decimal("1000000.4")
        assert neto_en_pesos(comprobante) == 1000000

    def test_un_comprobante_vacio_no_cierra(self):
        with pytest.raises(ValueError, match="no tiene conceptos"):
            neto_a_pagar(comprobante_vacio())

    def test_rechaza_lo_que_no_es_comprobante(self):
        with pytest.raises(TypeError, match="Comprobante"):
            neto_a_pagar({"empleado": "Ana"})

    def test_deducciones_mayores_que_el_devengado_se_rechazan(self):
        comprobante = comprobante_vacio()
        comprobante.agregar(
            Concepto(
                codigo="SAL",
                nombre="Salario",
                tipo=TipoConcepto.DEVENGADO,
                valor=Decimal("100000"),
            )
        )
        comprobante.agregar(
            Concepto(
                codigo="RFTE",
                nombre="Retencion en la fuente",
                tipo=TipoConcepto.DEDUCCION,
                valor=Decimal("150000"),
            )
        )
        with pytest.raises(ValueError, match="no puede ser negativo"):
            neto_a_pagar(comprobante)


class TestTotales:
    def test_suma_los_renglones_redondeados(self):
        comprobante = comprobante_de_prueba()
        totales = totales_en_pesos(comprobante)
        assert totales.devengado == 2525000
        assert totales.deducciones == 76000
        assert totales.neto == 2449000

    def test_el_neto_impreso_es_la_resta_de_lo_impreso(self):
        comprobante = comprobante_de_prueba()
        totales = totales_en_pesos(comprobante)
        assert totales.neto == totales.devengado - totales.deducciones

    def test_el_redondeo_se_hace_por_renglon(self):
        comprobante = comprobante_vacio()
        for codigo in ("SAL", "PRIMA"):
            comprobante.agregar(
                Concepto(
                    codigo=codigo,
                    nombre="Concepto de prueba",
                    tipo=TipoConcepto.DEVENGADO,
                    valor=Decimal("1000000.4"),
                )
            )
        totales = totales_en_pesos(comprobante)
        # Cada renglon se imprime como 1.000.000, no como 1.000.000,4.
        assert totales.devengado == 2000000
        # El neto exacto seria 2.000.000,8 y se redondea a 2.000.001.
        assert neto_en_pesos(comprobante) == 2000001
        assert totales.neto == 2000000


class TestTirilla:
    def comprobante_completo(self):
        """Devengados con el nombre largo, para probar el recorte."""
        comprobante = comprobante_de_prueba()
        comprobante.agregar(
            Concepto(
                codigo="HENF",
                nombre="Horas extra dominicales nocturnas del turno de la noche",
                tipo=TipoConcepto.DEVENGADO,
                valor=Decimal("25000"),
                cantidad=Decimal("2.5"),
            )
        )
        return comprobante

    def test_todas_las_lineas_caben_en_el_ancho(self):
        texto = comprobante_en_texto(self.comprobante_completo())
        assert all(len(linea) <= ANCHO for linea in texto.split("\n"))

    def test_no_termina_en_salto_de_linea(self):
        texto = comprobante_en_texto(comprobante_de_prueba())
        assert not texto.endswith("\n")

    def test_lleva_el_encabezado_y_los_totales(self):
        texto = comprobante_en_texto(self.comprobante_completo())
        assert "COMPROBANTE DE PAGO DE NOMINA" in texto
        assert "NETO A PAGAR" in texto
        assert "Total devengado" in texto
        assert "Total deducciones" in texto

    def test_imprime_el_documento_enmascarado(self):
        texto = comprobante_en_texto(comprobante_de_prueba())
        assert "1020304050" not in texto
        assert "******4050" in texto

    def test_imprime_el_periodo_y_el_nombre(self):
        texto = comprobante_en_texto(comprobante_de_prueba())
        assert "01/12/2026 a 30/12/2026" in texto
        assert "Ana Maria Restrepo" in texto
        assert "Analista de nomina" in texto

    def test_los_devengados_van_antes_que_las_deducciones(self):
        texto = comprobante_en_texto(comprobante_de_prueba())
        lineas = texto.split("\n")
        posicion_salario = next(i for i, l in enumerate(lineas) if l.startswith("SAL"))
        posicion_retencion = next(i for i, l in enumerate(lineas) if l.startswith("RFTE"))
        assert posicion_salario < posicion_retencion

    def test_imprime_las_cifras_en_pesos_con_punto_de_miles(self):
        texto = comprobante_en_texto(comprobante_de_prueba())
        assert "2.449.000" in texto
        assert "2.525.000" in texto

    def test_imprime_la_cantidad_sin_ceros_de_relleno(self):
        texto = comprobante_en_texto(self.comprobante_completo())
        assert "2.5" in texto
        assert "2.50000" not in texto

    def test_el_nombre_largo_se_recorta_sin_descuadrar(self):
        texto = comprobante_en_texto(self.comprobante_completo())
        linea = next(l for l in texto.split("\n") if l.startswith("HENF"))
        assert "turno de la noche" not in linea
        assert linea.rstrip().endswith("62.500")
        assert len(linea) <= ANCHO

    def test_un_solo_devengado_sin_deducciones(self):
        comprobante = comprobante_vacio()
        comprobante.agregar(
            Concepto(
                codigo="SAL",
                nombre="Salario",
                tipo=TipoConcepto.DEVENGADO,
                valor=Decimal("2000000"),
            )
        )
        texto = comprobante_en_texto(comprobante)
        assert "Total deducciones" in texto
        assert "2.000.000" in texto
        assert texto.count("\n") > 5

    def test_el_comprobante_vacio_no_se_imprime(self):
        with pytest.raises(ValueError, match="no tiene conceptos"):
            comprobante_en_texto(comprobante_vacio())
