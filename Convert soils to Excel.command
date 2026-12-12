#!/bin/bash
# Double-click (Mac). Converts every .soil, .xml or .xlsx soil file in the "data" folder beside
# this file; results go to data/converted. If "data" holds no soil files, it asks
# for a folder instead.
cd "$(dirname "$0")" || exit 1
FOLDER="$1"
if [ -z "$FOLDER" ]; then
  if ls data/*.soil >/dev/null 2>&1 || ls data/*.xml >/dev/null 2>&1 || ls data/*.xlsx >/dev/null 2>&1; then
    FOLDER="$(pwd)/data"
  else
    FOLDER=$(osascript -e 'try' -e 'POSIX path of (choose folder with prompt "No soil files in the data folder. Choose a folder of soil files")' -e 'end try')
  fi
fi
if [ -z "$FOLDER" ]; then
  echo "No folder chosen. Nothing done."; read -n 1 -s -r -p "Press any key to close."; exit 0
fi
if ! python3 -c "import openpyxl" 2>/dev/null; then
  echo "Installing openpyxl (one-off)..."; python3 -m pip install --user openpyxl
fi
OUT="${FOLDER%/}/converted"
echo "Converting soils in: $FOLDER"; echo
python3 soil_to_xlsx.py "$FOLDER" -o "$OUT"
STATUS=$?
echo
if [ $STATUS -eq 0 ]; then
  echo "Done. Results are in: $OUT"
  [ "$(uname)" = "Darwin" ] && open "$OUT"
else
  echo "Something went wrong (see the messages above)."
fi
read -n 1 -s -r -p "Press any key to close."; echo
