"""Pruebas del servicio HTTP.

Se ejercita la aplicacion completa con el cliente de pruebas de Starlette:
la entrada JSON, los codigos de estado y la forma de la respuesta. Las
cifras que se comparan salen de las funciones de calculo, no de copiar el
resultado que devolvio el servicio: una prueba que repite la salida solo
confirma que el codigo hace lo que hace.
"""

from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient

from nomina.api import app, periodo_del_mes
from nomina.retencion import retencion_en_pesos

CLIENTE = TestClient(app)


def liquidacion(**cambios) -> dict:
    """Cuerpo de una liquidacion valida de diciembre de 2026."""
    cuerpo = {
        "documento": "1020304050",
        "nombre": "Ana Maria Restrepo",
        "cargo": "Analista de nomina",
        "salario_base": "2400000",
        "fecha_ingreso": "2023-03-01",
        "anio": 2026,
        "mes": 12,
    }
    cuerpo.update(cambios)
    return cuerpo


def codigos(respuesta) -> list[str]:
    return [concepto["codigo"] for concepto in respuesta.json()["conceptos"]]


def test_salud_responde_estado_y_version():
    respuesta = CLIENTE.get("/salud")

    assert respuesta.status_code == 200
    assert respuesta.json()["estado"] == "ok"
    assert respuesta.json()["version"]


def test_liquidacion_sin_horas_extra_trae_salario_prima_y_cesantias():
    respuesta = CLIENTE.post("/liquidacion", json=liquidacion())

    assert respuesta.status_code == 200
    assert codigos(respuesta) == ["SAL", "PRIMA", "CES", "ICES"]
    assert respuesta.json()["empleado"]["documento"] == "******4050"
    assert respuesta.json()["periodo"]["etiqueta"] == "01/12/2026 a 30/12/2026"


def test_los_totales_suman_lo_devengado_menos_lo_deducido():
    respuesta = CLIENTE.post("/liquidacion", json=liquidacion())

    totales = respuesta.json()["totales"]
    # Salario 2.400.000, prima 200.000, cesantias 200.000 e interes 2.000.
    assert totales["devengado"] == 2802000
    assert totales["deducciones"] == 0
    assert totales["neto"] == totales["devengado"] - totales["deducciones"]
    assert Decimal(totales["neto_exacto"]) == Decimal("2802000")


def test_las_horas_extra_entran_con_su_recargo():
    respuesta = CLIENTE.post(
        "/liquidacion", json=liquidacion(horas_extra={"diurna": "10"})
    )

    assert respuesta.status_code == 200
    assert "HED" in codigos(respuesta)
    hed = next(c for c in respuesta.json()["conceptos"] if c["codigo"] == "HED")
    # La hora ordinaria son 10.000 pesos; con el 25% de recargo, 12.500.
    assert Decimal(hed["valor_unitario"]) == Decimal("12500")
    assert hed["valor_en_pesos"] == 125000


def test_la_retencion_entra_cuando_se_pasa_base_depurada():
    respuesta = CLIENTE.post(
        "/liquidacion", json=liquidacion(base_retencion="10000000")
    )

    assert respuesta.status_code == 200
    assert "RFTE" in codigos(respuesta)
    retenido = next(c for c in respuesta.json()["conceptos"] if c["codigo"] == "RFTE")
    assert retenido["valor_en_pesos"] == retencion_en_pesos(Decimal("10000000"))
    assert respuesta.json()["totales"]["deducciones"] == retenido["valor_en_pesos"]


def test_una_base_baja_no_genera_renglon_de_retencion():
    respuesta = CLIENTE.post("/liquidacion", json=liquidacion(base_retencion="1000000"))

    assert respuesta.status_code == 200
    assert "RFTE" not in codigos(respuesta)


def test_el_comprobante_en_texto_trae_el_neto_a_pagar():
    respuesta = CLIENTE.post("/liquidacion", json=liquidacion())

    tirilla = respuesta.json()["comprobante"]
    neto = respuesta.json()["totales"]["neto"]
    assert "NETO A PAGAR" in tirilla
    assert f"{neto:,}".replace(",", ".") in tirilla


def test_las_cesantias_se_pueden_dejar_fuera():
    respuesta = CLIENTE.post(
        "/liquidacion", json=liquidacion(incluir_cesantias=False)
    )

    assert respuesta.status_code == 200
    assert codigos(respuesta) == ["SAL", "PRIMA"]


def test_un_salario_de_cero_se_rechaza_con_el_motivo():
    respuesta = CLIENTE.post("/liquidacion", json=liquidacion(salario_base="0"))

    # Pydantic lo rechaza antes de llegar al calculo.
    assert respuesta.status_code == 422


def test_un_periodo_anterior_al_ingreso_responde_400():
    respuesta = CLIENTE.post(
        "/liquidacion", json=liquidacion(fecha_ingreso="2027-06-01")
    )

    assert respuesta.status_code == 400
    assert "periodo" in respuesta.json()["detail"]


def test_un_tipo_de_hora_extra_desconocido_responde_400():
    respuesta = CLIENTE.post(
        "/liquidacion", json=liquidacion(horas_extra={"nocturna doble": "3"})
    )

    assert respuesta.status_code == 400
    assert "hora extra" in respuesta.json()["detail"]


def test_un_mes_fuera_de_rango_lo_rechaza_la_validacion():
    respuesta = CLIENTE.post("/liquidacion", json=liquidacion(mes=13))

    assert respuesta.status_code == 422


def test_periodo_del_mes_topa_los_dias_en_el_mes_comercial():
    assert periodo_del_mes(2026, 12).dias_liquidables == 30
    # Febrero no trae dia 30: el cierre baja al ultimo dia real.
    assert periodo_del_mes(2026, 2).fecha_fin == date(2026, 2, 28)


def test_la_respuesta_declara_las_dos_caras_del_comprobante():
    respuesta = CLIENTE.post(
        "/liquidacion",
        json=liquidacion(
            horas_extra={"diurna": "10"},
            base_retencion="10000000",
        ),
    )

    tipos = {c["tipo"] for c in respuesta.json()["conceptos"]}
    assert tipos == {"devengado", "deduccion"}
