# API de liquidacion de nomina colombiana

Calcula la liquidacion mensual: salario, horas extra, prima, cesantias, interes sobre cesantias, indemnizaciones y retencion, con datos sinteticos y pruebas.

![CI](https://github.com/Chencho2323/api-nomina-colombia/actions/workflows/ci.yml/badge.svg)
![Licencia](https://img.shields.io/badge/licencia-MIT-03A8FA?style=flat-square)

**Stack:** Python 3.11 · FastAPI · pytest

## Que resuelve

Este repositorio es parte del portafolio publico de
[InheritDevs](https://inheritdevs.com/): software empresarial que funciona en
produccion. El codigo esta aqui para que se pueda leer, ejecutar y auditar.

- Codigo completo, no un ejemplo recortado.
- Pruebas que corren en cada push (`npm test`, `phpunit` o `pytest`, segun el
  stack) y en cada pull request.
- Sin dependencias ocultas: lo que dice el README es lo que hace falta.

## Instalacion

```bash
git clone https://github.com/Chencho2323/api-nomina-colombia.git
cd api-nomina-colombia
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

Con `uv` instalado, `./verificar.sh` prepara el entorno solo.

## Uso

El paquete se puede importar como libreria o levantar como servicio HTTP.

```bash
.venv/bin/uvicorn nomina.api:app --reload
```

El servicio escucha en `http://127.0.0.1:8000` y publica su documentacion en
`/docs`. `GET /salud` responde estado y version. `POST /liquidacion` liquida un
mes:

```bash
curl -X POST http://127.0.0.1:8000/liquidacion \
  -H 'Content-Type: application/json' \
  -d '{
    "documento": "1020304050",
    "nombre": "Ana Maria Restrepo",
    "cargo": "Analista de nomina",
    "salario_base": "2400000",
    "fecha_ingreso": "2023-03-01",
    "anio": 2026,
    "mes": 12,
    "horas_extra": {"diurna": "10"},
    "base_retencion": "10000000"
  }'
```

La respuesta trae los renglones del comprobante, los totales en pesos
completos, el neto exacto en texto y la tirilla lista para imprimir. El
periodo es el mes comercial: del 1 al 30, o al ultimo dia real en febrero.

Los datos que no cuadran (un salario de cero, un periodo anterior al ingreso,
un tipo de hora extra desconocido) responden 400 con el motivo en `detail`.

## Pruebas

```bash
# el comando exacto lo declara el proyecto en verificar.sh
./verificar.sh
```

## Estructura

```
src/nomina/     calculo, modelo y servicio HTTP
test(s)/        pruebas automaticas
docs/           documentacion de uso
```

## Licencia

MIT. Ver `LICENSE`.
