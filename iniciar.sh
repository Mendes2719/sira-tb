#!/bin/sh
# Sobe o SIRA-TB: instala o que faltar, prepara o banco e abre o sistema.
# O trabalho todo esta em iniciar.py.
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1; then exec python3 iniciar.py "$@"; fi
if command -v python >/dev/null 2>&1; then exec python iniciar.py "$@"; fi
echo "Python nao encontrado. Instale o Python 3.12: https://www.python.org/downloads/"
exit 1
