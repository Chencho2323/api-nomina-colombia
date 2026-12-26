#!/bin/sh
# Verificacion local del proyecto Python.
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

if [ ! -f pyproject.toml ]; then
  echo "SIN_SUITE: todavia no hay pyproject.toml (tarea de estructura pendiente)."
  exit 0
fi

if [ ! -x .venv/bin/python ]; then
  echo "Preparando el entorno virtual..."
  if command -v uv > /dev/null 2>&1; then
    uv venv .venv
    uv pip install --python .venv/bin/python -e ".[dev]"
  else
    python3 -m venv .venv
    .venv/bin/pip install -e ".[dev]"
  fi
fi

if ! .venv/bin/python -c "import pytest" > /dev/null 2>&1; then
  echo "SIN_SUITE: pytest todavia no esta instalado (tarea de estructura pendiente)."
  exit 0
fi

echo "Corriendo pruebas..."
.venv/bin/python -m pytest -q
