#!/usr/bin/env bash
# Instala en la Raspberry el envío automático de NOTAM de la ANAC al puente de la app Plan de vuelo.
# Uso:  curl -fsSL https://audiofive22-hash.github.io/plan-de-vuelo/raspberry/instalar.sh | bash -s -- CLAVE
set -euo pipefail

CLAVE="${1:-}"
URL="${2:-https://notam-plan-de-vuelo.audiofive22.workers.dev}"
DIR="$HOME/notam-anac"
ORIGEN="https://audiofive22-hash.github.io/plan-de-vuelo/raspberry"

if [ -z "$CLAVE" ]; then echo "Falta la clave. Uso: ... | bash -s -- CLAVE"; exit 1; fi
command -v python3 >/dev/null || { echo "Falta python3 (sudo apt install python3)"; exit 1; }
command -v crontab >/dev/null || { echo "Falta cron (sudo apt install cron)"; exit 1; }

mkdir -p "$DIR"
curl -fsSL "$ORIGEN/notam_anac.py" -o "$DIR/notam_anac.py"
umask 077
printf '{"url": "%s", "clave": "%s"}\n' "$URL" "$CLAVE" > "$DIR/config.json"
chmod 600 "$DIR/config.json"

echo "Primera consulta a la ANAC: va despacio para no saturarla, tarda unos 8 minutos..."
python3 "$DIR/notam_anac.py" --forzar

LINEA="*/15 * * * * /usr/bin/env python3 $DIR/notam_anac.py >> $DIR/registro.log 2>&1; tail -n 400 $DIR/registro.log > $DIR/registro.tmp && mv $DIR/registro.tmp $DIR/registro.log"
( crontab -l 2>/dev/null | grep -v 'notam_anac.py' || true; echo "$LINEA" ) | crontab -
echo
echo "Listo: la Raspberry va a mandar los NOTAM de la ANAC cada 15 minutos."
echo "Registro: $DIR/registro.log"
