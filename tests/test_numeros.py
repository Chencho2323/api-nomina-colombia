"""Pruebas de las utilidades numericas.

El objeto de estas pruebas es el redondeo y la conversion de texto: si eso
queda mal, todos los calculos de nomina arrastran el error.
"""

from decimal import Decimal

import pytest

from nomina.numeros import a_decimal, redondear_pesos


class TestConversion:
    def test_entero_se_convierte_sin_perder_valor(self):
        assert a_decimal(2_500_000) == Decimal("2500000")

    def test_float_no_arrastra_el_error_del_punto_flotante(self):
        # 0.1 + 0.2 en binario no da 0.3; pasando por texto si.
        assert a_decimal(0.1) + a_decimal(0.2) == Decimal("0.3")

    def test_texto_con_punto_de_miles_colombiano(self):
        assert a_decimal("1.234.567") == Decimal("1234567")

    def test_texto_con_coma_decimal(self):
        assert a_decimal("1.234.567,89") == Decimal("1234567.89")

    def test_texto_con_espacios_sobrantes(self):
        assert a_decimal("  875000  ") == Decimal("875000")

    def test_texto_vacio_es_error(self):
        with pytest.raises(ValueError):
            a_decimal("   ")

    def test_booleano_no_es_un_valor_de_nomina(self):
        with pytest.raises(TypeError):
            a_decimal(True)

    def test_tipo_no_soportado_es_error(self):
        with pytest.raises(TypeError):
            a_decimal([1, 2, 3])


class TestRedondeo:
    def test_medio_hacia_arriba(self):
        # Python redondea al par por omision; en nomina el medio sube.
        assert redondear_pesos("1250.5") == 1251

    def test_medio_hacia_arriba_con_par_anterior(self):
        assert redondear_pesos("1251.5") == 1252

    def test_por_debajo_del_medio_baja(self):
        assert redondear_pesos("1250.49") == 1250

    def test_valor_ya_entero_queda_igual(self):
        assert redondear_pesos(Decimal("2500000")) == 2_500_000

    def test_devuelve_entero_no_decimal(self):
        assert isinstance(redondear_pesos("1000.7"), int)
