(
set -euo pipefail

BASE="$HOME/intent-ai-experiments"
SOURCE="$BASE/EP002/benchmarks/B001/v3"
TARGET="$BASE/EP003"

echo "=================================================="
echo "INTENT-AI — EP003.2"
echo "Experimental infrastructure initialisation"
echo "=================================================="

# Verify the existing benchmark.

if [ ! -d "$SOURCE" ]; then
	echo "ERROR: B001 v3 benchmark not found."
	exit 1
fi

# Create the EP003 infrastructure.

mkdir -p "$TARGET"/{benchmarks,experimental_protocol,treatments,detection,evaluation,orchestration,campaigns,analysis,documentation}

echo
echo "1. EP003 directory structure"
echo "--------------------------------------------------"

find "$TARGET" -maxdepth 1 -type d | sort

echo
echo "2. Existing benchmark JSON artefacts"
echo "--------------------------------------------------"

find "$SOURCE" -type f -name '*.json' | sort

echo
echo "3. Reference gap and consequence catalogues"
echo "--------------------------------------------------"

find "$SOURCE" -type f \
	\( -iname '*gap*.json' \
	-o -iname '*consequence*.json' \) \
	-print0 |
while IFS= read -r -d '' FILE; do
	echo
	echo "FILE: $FILE"
	sha256sum "$FILE"
	python3 -m json.tool "$FILE"
done

echo
echo "=================================================="
echo "EP003.2 — COMPLETED"
echo "EP003 infrastructure created."
echo "Original EP002 evidence unchanged."
echo "New API calls: 0"
echo "Experiments executed: 0"
echo "=================================================="
)