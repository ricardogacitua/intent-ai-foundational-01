python3 - <<'PY'
import json
import hashlib
from pathlib import Path

source = (
	Path.home()
	/ "intent-ai-experiments/EP002/benchmarks/B001/v3/public"
)

assert source.is_dir(), "Public benchmark directory not found."

print("=" * 60)
print("EP003.7.3 — PUBLIC INPUT INSPECTION")
print("=" * 60)

files = sorted(p for p in source.rglob("*") if p.is_file())

for path in files:
	print()
	print("FILE:", path.relative_to(source))
	print("SHA-256:", hashlib.sha256(path.read_bytes()).hexdigest())
	print("-" * 60)

	if path.suffix == ".json":
		print(json.dumps(
			json.loads(path.read_text()),
			indent=2,
			ensure_ascii=False
		))
	elif path.suffix in {".py", ".txt", ".md", ".yaml", ".yml"}:
		print(path.read_text())
	else:
		print("Content not displayed.")

print()
print("=" * 60)
print("Public artefacts:", len(files))
print("Files modified: 0")
print("New API calls: 0")
print("Experiments executed: 0")
print("=" * 60)
PY