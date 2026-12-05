python3 - <<'PY'
import json
import hashlib
from pathlib import Path

base = Path.home() / "intent-ai-experiments"
source = base / "EP002/benchmarks/B001/v3"
target = base / "EP003/analysis/EP003_reference_catalogues.json"

files = sorted(
	p for p in source.rglob("*.json")
	if "gap" in p.name.lower()
	or "consequence" in p.name.lower()
)

assert len(files) == 2, "Unexpected catalogue count"

catalogues = {}

for p in files:
	catalogues[str(p.relative_to(source))] = {
		"sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
		"content": json.loads(p.read_text())
	}

result = {
	"experiment": "EP003",
	"benchmark": "B001_v3",
	"purpose": "Prospective intention gap detection",
	"catalogue_count": len(catalogues),
	"validation_status": "PENDING_REVIEW",
	"catalogues": catalogues
}

target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(
	json.dumps(result, indent=2, ensure_ascii=False),
	encoding="utf-8"
)

print("=" * 60)
print("EP003.4 — COMPLETED")
print("=" * 60)
print("Exported catalogues:", len(catalogues))
for name in catalogues:
	print(" -", name)
print("Output:", target)
print("Size:", target.stat().st_size, "bytes")
print("Original EP002 files modified: 0")
print("New API calls: 0")
print("=" * 60)
PY