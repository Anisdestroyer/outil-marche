#!/bin/zsh
cd "$(dirname "$0")"
git pull -q --ff-only 2>/dev/null || echo "Carnet en ligne non récupéré : j'utilise la copie du Mac."
.venv/bin/python outil.py && open rapport.html
