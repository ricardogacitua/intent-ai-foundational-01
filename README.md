# INTENT-AI — Foundational-01

## Replication package

Version 1.0.0 — anonymous peer-review candidate.

This package supports offline computational reproduction
of the experimental results reported in Foundational-01,
covering intention representation quality (ED1),
intention gap detection (ED2), and interpretative
uncertainty (ED3).

## Requirements

- Linux
- Bash
- GNU sha256sum
- Python 3.9 or later
- Tested environment: Python 3.14.4 on Linux

The offline reproduction workflow requires no external
Python packages, API credentials or new LLM requests.

## Quick start

From the repository root:

```bash
sha256sum -c integrity/SHA256SUMS

bash reproduce_foundational_01.sh \
    --output ../foundational_01_reproduction
```

The output directory must not already exist.

Expected workflow status: PASS_WITH_QUALIFICATIONS.

Expected numerical comparisons: 107 passed,
zero failed, with three explicitly documented
pending qualifications.

## Repository structure

| Directory | Purpose |
|---|---|
| benchmark/ | Historical B001 v3 benchmark |
| experiments/ | EP003, EP004 and EP005 evidence |
| reproduction/ | Offline verification programs |
| verification/ | Archived reference verification |
| execution_scripts/ | Historical execution scripts |
| environment/ | Recorded execution environments |
| project/ | Historical software snapshot |
| docs/ | Provenance and methodological documentation |
| integrity/ | Publication integrity checksums |

The canonical experimental benchmark is
`benchmark/B001/v3/`. The legacy benchmark under
`project/benchmark/` is not the experimental reference.

## Provenance and anonymisation

This publication package is a documented derivative
of the preserved private research archive.

Provider request identifiers, cookies, quota metadata
and personal filesystem paths have been sanitised.

Historical embedded hashes refer to original research
artefacts. Operational checksum manifests refer to
the distributed publication files.

See:

- docs/ANONYMISATION_MANIFEST.json
- docs/INTEGRITY_RECONCILIATION.json
- docs/BENCHMARK_PROVENANCE.md
- docs/REPRODUCIBILITY_QUALIFICATIONS.md

## Scope and limitations

Computational reproduction is not independent
semantic validation or fresh experimental replication.

The historical execution scripts are retained for
provenance; fresh provider execution is not certified.

The benchmark retains its historical validation status.
Cross-platform compatibility has not been established.

## Computational verification

The release candidate completed all eight offline
reproduction stages.

- Registered manuscript numerical comparisons: 107/107.
- Failed numerical comparisons: 0.
- Original ED3 scientific artefacts verified: 7/7.
- Byte-identical ED3 artefacts: 6/7.
- Unexpected ED3 differences: 0.
- Additional LLM inference requests: 0.

The final ED3 results permit only two documented metadata
differences: the execution timestamp and the reconciled
campaign manifest checksum.

Overall workflow status: PASS_WITH_QUALIFICATIONS.

Three pending audit items remain documented:

1. ED1 initial communication coverage.
2. ED1 independent evidence pointer resolution.
3. Final submission manuscript version binding.

## Licensing

Original software is licensed under MIT.

Original scientific research materials are licensed
under CC BY 4.0.

Third-party materials remain subject to their applicable
original terms.

See LICENSE, LICENSE-MIT and LICENSE-CC-BY-4.0.

## Citation

Anonymous INTENT-AI authors (2026).
INTENT-AI Foundational-01 Replication Package.
Version 1.0.0.

Author identities are withheld during anonymous review.
