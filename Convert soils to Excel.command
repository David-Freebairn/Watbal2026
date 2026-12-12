#!/bin/bash
# Double-click this file (Mac). It asks for a folder of .soil / .xml files and
# writes Excel versions plus soil_summary.xlsx into a "converted" folder inside it.
# Keep this file in the Watbal2026 folder, beside soil_to_xlsx.py.

cd "$(dirname "$0")" || exit 1

FOLDER="$1"
if [ -z "$FOLDER" ]; then
  FOLDER=$(osascript -e 'try' -e 'POSIX path of (choose folder with prompt "Choose the folder that holds your .soil files")' -e 'end try')
fi
if [ -z "$FOLDER" ]; then
  echo "No folder chosen. Nothing done."
  read -n 1 -s -r -p "Press any key to close."; exit 0
fi

if ! python3 -c "import openpyxl" 2>/dev/null; then
  echo "Installing openpyxl (one-off)..."
  python3 -m pip install --user openpyxl
fi

OUT="${FOLDER%/}/converted"
echo "Converting soils in: $FOLDER"
echo
python3 soil_to_xlsx.py "$FOLDER" -o "$OUT"
STATUS=$?
echo
if [ $STATUS -eq 0 ]; then
  echo "Done. Results are in: $OUT"
  [ "$(uname)" = "Darwin" ] && open "$OUT"
else
  echo "Something went wrong (see the messages above)."
fi
read -n 1 -s -r -p "Press any key to close."
echo
