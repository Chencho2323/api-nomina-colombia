"""Pruebas de la retencion en la fuente por rango.

Las cifras usan una UVT de 20.000 pesos para que la base se lea en UVT sin
calculadora: cinco millones son 250 UVT y el impuesto de cada tramo se puede
revisar a mano. Al final hay una prueba con la UVT de referencia.

Tabla del articulo 383 del Estatuto Tributario, Ley 2277 de 2022:

  rango en UVT     tarifa   impuesto base en UVT
  0 a 95           0%       0
  95 a 150         19%      0
  150 a 360        28%      10
  360 a 640        33%      69
  640 a 945        35%      162
  945 a 2300       37%      268
  2300 en adelante 39%      770
"""

from datetime import date
from decimal import Decimal

import pytest

from nomina.modelo import Comprobante, Concepto, Empleado, Periodo, TipoConcepto
from nomina.retencion import (
    CODIGO_RETENCION,
    TABLA_RETENCION,
    UVT_REFERENCIA,
    agregar_retencion,
    base_en_uvt,
    concepto_retencion,
    retencion,
    retencion_en_pesos,
    retencion_en_uvt,
    tramo_para,
)

UVT = Decimal("20000")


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


def comprobante_de_prueba():
    empleado = empleado_de_prueba()
    periodo = Periodo.mensual(2026, 12)
    comprobante = Comprobante(empleado=empleado, periodo=periodo)
    comprobante.agregar(
        Concepto(
            codigo="SAL",
            nombre="Salario",
            tipo=TipoConcepto.DEVENGADO,
            valor=Decimal("5000000"),
        )
    )
    return comprobante


class TestBaseEnUvt:
    def test_convierte_pesos_a_uvt(self):
        assert base_en_uvt(Decimal("5000000"), UVT) == Decimal("250")

    def test_la_base_cero_no_falla(self):
        assert base_en_uvt(0, UVT) == Decimal("0")

    def test_base_negativa_se_rechaza(self):
        with pytest.raises(ValueError, match="no puede ser negativa"):
            base_en_uvt(Decimal("-1"), UVT)

    def test_uvt_en_cero_se_rechaza(self):
        with pytest.raises(ValueError, match="mayor que cero"):
            base_en_uvt(Decimal("1000000"), 0)


class TestTramos:
    def test_la_tabla_tiene_siete_rangos(self):
        assert len(TABLA_RETENCION) == 7

    @pytest.mark.parametrize(
        "base_uvt, desde",
        [
            ("0", "0"),
            ("95", "0"),
            ("96", "95"),
            ("150", "95"),
            ("151", "150"),
            ("360", "150"),
            ("361", "360"),
            ("640", "360"),
            ("945", "640"),
            ("2300", "945"),
            ("5000", "2300"),
        ],
    )
    def test_cada_base_cae_en_su_tramo(self, base_uvt, desde):
        rango = tramo_para(Decimal(base_uvt))
        assert rango.desde_uvt == Decimal(desde)

    def test_el_ultimo_tramo_no_tiene_techo(self):
        assert TABLA_RETENCION[-1].hasta_uvt is None


class TestCalculo:
    def test_base_bajo_la_primera_uvt_sin_retencion(self):
        # 95 UVT es justo el techo del primer tramo: no cobra nada.
        assert retencion(UVT * 95, UVT) == Decimal("0")

    def test_tramo_del_19_por_ciento(self):
        # 100 UVT son 5 UVT en el tramo del 19%.
        assert retencion_en_uvt(UVT * 100, UVT) == Decimal("0.95")
        assert retencion(UVT * 100, UVT) == Decimal("19000")

    def test_tramo_del_28_por_ciento_suma_la_base_acumulada(self):
        # 250 UVT: 10 UVT acumuladas mas 28% de 100 UVT = 38 UVT.
        assert retencion_en_uvt(UVT * 250, UVT) == Decimal("38")
        assert retencion(UVT * 250, UVT) == Decimal("760000")

    def test_tramo_del_33_por_ciento(self):
        # 400 UVT: 69 UVT acumuladas mas 33% de 40 UVT = 82,2 UVT.
        assert retencion_en_uvt(UVT * 400, UVT) == Decimal("82.2")
        assert retencion(UVT * 400, UVT) == Decimal("1644000")

    def test_tramo_del_35_por_ciento(self):
        # 800 UVT: 162 UVT mas 35% de 160 UVT = 218 UVT.
        assert retencion_en_uvt(UVT * 800, UVT) == Decimal("218")

    def test_tramo_del_37_por_ciento(self):
        # 1000 UVT: 268 UVT mas 37% de 55 UVT = 288,35 UVT.
        assert retencion_en_uvt(UVT * 1000, UVT) == Decimal("288.35")

    def test_tramo_del_39_por_ciento(self):
        # 2400 UVT: 770 UVT mas 39% de 100 UVT = 809 UVT.
        assert retencion_en_uvt(UVT * 2400, UVT) == Decimal("809")
        assert retencion(UVT * 2400, UVT) == Decimal("16180000")

    def test_la_funcion_no_redondea(self):
        # 100,5 UVT: 0,19 x 5,5 = 1,045 UVT, que son 20.900 pesos exactos.
        assert retencion_en_uvt(UVT * Decimal("100.5"), UVT) == Decimal("1.045")
        assert retencion(UVT * Decimal("100.5"), UVT) == Decimal("20900.0")
        assert isinstance(retencion(UVT * Decimal("100.5"), UVT), Decimal)

    def test_retencion_en_pesos_redondea_a_pesos_completos(self):
        # 3 pesos sobre el piso del tramo dan 0,57 pesos de impuesto, que se
        # imprimen como 1 peso.
        assert retencion(Decimal("1900003"), UVT) == Decimal("0.57")
        assert retencion_en_pesos(Decimal("1900003"), UVT) == 1
        # Y un impuesto exacto no se mueve.
        assert retencion_en_pesos(UVT * 250, UVT) == 760000

    def test_usa_la_uvt_de_referencia_por_omision(self):
        # 100 UVT con la UVT de referencia son 4.979.900 pesos, y el
        # impuesto son 5 UVT al 19%, o sea 0,95 UVT.
        base = UVT_REFERENCIA * 100
        assert base == Decimal("4979900")
        assert retencion_en_uvt(base) == Decimal("0.95")
        assert retencion(base) == Decimal("0.95") * UVT_REFERENCIA
        assert retencion_en_pesos(base) == 47309

    def test_la_tabla_crece_sin_saltos(self):
        for anterior, siguiente in zip(TABLA_RETENCION, TABLA_RETENCION[1:]):
            assert anterior.hasta_uvt == siguiente.desde_uvt

    def test_las_tarifas_suben(self):
        tarifas = [r.tarifa for r in TABLA_RETENCION]
        assert tarifas == sorted(tarifas)


class TestConceptoYComprobante:
    def test_el_concepto_es_una_deduccion(self):
        concepto = concepto_retencion(UVT * 250, UVT)
        assert concepto.tipo is TipoConcepto.DEDUCCION
        assert concepto.codigo == CODIGO_RETENCION
        assert concepto.valor_en_pesos == 760000

    def test_sin_base_gravable_no_hay_concepto(self):
        with pytest.raises(ValueError, match="vale cero pesos"):
            concepto_retencion(UVT * 50, UVT)

    def test_agrega_al_comprobante_sobre_el_devengado(self):
        comprobante = comprobante_de_prueba()
        agregar_retencion(comprobante, UVT)
        assert CODIGO_RETENCION in [c.codigo for c in comprobante.conceptos]
        assert comprobante.total_deducciones == Decimal("760000")

    def test_no_agrega_renglon_de_cero_pesos(self):
        comprobante = comprobante_de_prueba()
        agregar_retencion(comprobante, UVT, base=UVT * 50)
        assert comprobante.conceptos == [
            c for c in comprobante.conceptos if c.codigo != CODIGO_RETENCION
        ]

    def test_acepta_una_base_depurada(self):
        comprobante = comprobante_de_prueba()
        agregar_retencion(comprobante, UVT, base=UVT * 250)
        assert comprobante.total_deducciones == Decimal("760000")

    def test_rechaza_otro_empleado(self):
        comprobante = comprobante_de_prueba()
        ajeno = empleado_de_prueba(documento="99887766", nombre="Otro Empleado")
        with pytest.raises(ValueError, match="otra persona"):
            agregar_retencion(comprobante, UVT, empleado=ajeno)

    def test_acepta_al_mismo_empleado(self):
        comprobante = comprobante_de_prueba()
        agregar_retencion(comprobante, UVT, empleado=comprobante.empleado)
        assert comprobante.total_deducciones > 0
