# Replication Guide

## Objective

Reproduce the empirical results reported in Foundational-01
without requiring additional model inference wherever possible.

## Step 1. Verify artefact integrity

    sha256sum -c integrity/SHA256SUMS

## Step 2. Prepare the Python environment

Inspect project/requirements.txt before installing dependencies.

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r project/requirements.txt

## Step 3. Reproduce ED1

Locate the original EP004 assessment registers and analysis
scripts.

Recalculate the intention representation quality metrics
from the preserved assessment records.

## Step 4. Reproduce ED2

Locate the EP003 execution records, original model responses,
gap assessments and analysis scripts.

Preserve structurally invalid executions in the execution
inventory.

Recalculate the reported gap detection metrics using the
original matching configuration.

## Step 5. Reproduce ED3

Locate the EP005 repeated interpretation records.

Recalculate interpretation frequencies, uncertainty estimates
and the reported probability assessment metrics using the
original experimental parameters.

## Step 6. Verify published results

Compare recalculated metrics against the numerical values
reported in Foundational-01.

## Status

Exact commands and expected outputs remain to be documented
after inspection and testing of the collected scripts.
