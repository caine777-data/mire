#!/usr/bin/env bash
# Capture d'un écran de Mire sur des données d'essai, sans toucher aux données d'origine.
#
#   VAR=... bash essais/capture_ecran.sh <étiquette> <dossier de données> <canape oui|non> <délai ms> [sortie]
#
# Les variables MIRE_* passées devant (MIRE_VUE, MIRE_GESTES, MIRE_LIRE...) sont transmises
# telles quelles. Les données sont recopiées dans <sortie>/cap_d (la copie est jetée à chaque
# appel), la capture est écrite dans <sortie>/cap_<étiquette>.png puis réduite en .jpg, et les
# avertissements QML sont affichés. Sortie par défaut : le dossier temporaire de la session.
# Rangé dans le dépôt parce que le dossier temporaire a été vidé trois fois en cours de travail.
set -u
ETIQ="$1"; DONNEES="$2"; CANAPE="$3"; DELAI="$4"
SORTIE="${5:-${TMPDIR:-/tmp}}"
RACINE="$(cd "$(dirname "$0")/.." && pwd)"
PY="$RACINE/banc_qml/.venv/Scripts/python.exe"

rm -rf "$SORTIE/cap_d"
cp -r "$DONNEES" "$SORTIE/cap_d"
# Le mode Canapé est un réglage général gardé dans reglages.json.
"$PY" - "$SORTIE/cap_d/reglages.json" "$CANAPE" <<'EOF'
import json, sys, pathlib
p = pathlib.Path(sys.argv[1])
r = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
r.setdefault("general", {})["canape"] = sys.argv[2]
p.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
EOF

PNG="$SORTIE/cap_$ETIQ.png"
rm -f "$PNG"
PATH="$RACINE/banc_qml/libmpv:$PATH" \
MIRE_DONNEES="$(cygpath -w "$SORTIE/cap_d" 2>/dev/null || echo "$SORTIE/cap_d")" \
MIRE_CAPTURE="$(cygpath -w "$PNG" 2>/dev/null || echo "$PNG")" \
MIRE_DELAI_CAPTURE="$DELAI" MIRE_QUITTER=1 MIRE_OUVERTURE=aucune \
QT_FORCE_STDERR_LOGGING=1 \
timeout 120 "$PY" "$RACINE/appli/lancer.py" > "$SORTIE/cap_$ETIQ.log" 2>&1
echo "code de sortie : $?"
grep -iE "qml|warning|error|TypeError|ReferenceError" "$SORTIE/cap_$ETIQ.log" | grep -v "^$" | head -20

if [ -f "$PNG" ]; then
  "$PY" - "$PNG" <<'EOF'
import sys
from PySide6.QtGui import QImage
from PySide6.QtCore import Qt
i = QImage(sys.argv[1])
i.scaledToWidth(min(1200, i.width()), Qt.SmoothTransformation).save(sys.argv[1][:-4] + ".jpg", "JPG", 80)
print("capture :", sys.argv[1][:-4] + ".jpg")
EOF
else
  echo "pas de capture"
fi
