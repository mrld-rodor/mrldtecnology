#!/usr/bin/env bash
# Gera os ficheiros minificados usados em produção.
# Corra antes de cada deploy (ou sempre que alterar static/js/script.js ou os templates/CSS).
set -e
npx @tailwindcss/cli -i static/css/input.css -o static/css/style.css --minify
npx esbuild static/js/script.js --minify --outfile=static/js/script.min.js
