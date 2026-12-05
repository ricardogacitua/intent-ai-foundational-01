# Intention-Aware Requirements Engineering

## Overview

A research prototype for investigating the human-AI
intention gap in AI-driven software development.

The framework implements the Intention-Centric
Information Model (ICIM), uncertainty-aware reasoning,
consequence-aware clarification, and independent
intention fidelity evaluation.

## Research objectives

- Explicit representation of stakeholder intentions.
- Identification of intention-related knowledge gaps.
- Estimation of interpretive uncertainty.
- Estimation of decision consequences.
- Prioritization of stakeholder clarification.
- Preservation of intentions during software generation.
- Independent evaluation of generated software.

## Requirements

- Python 3.11 or later
- Docker
- Access to a compatible LLM API

## Installation

Create a virtual environment:

```bash
python -m venv .venv
```

Activate the environment and install dependencies:

```bash
pip install -r requirements.txt
```

Retrieve the evaluation container:

```bash
docker pull python:3.11-slim
```

## Configuration

Create a local .env file:

```text
OPENAI_API_KEY=your_api_key
OPENAI_MODEL=your_selected_model
```

Never commit API credentials to version control.

Configure experimental parameters in:

	configuration/experiment.yaml

## Benchmark construction

Generate the initial benchmark:

```bash
python -m benchmark.builder
```

Characterize the benchmark:

```bash
python -m analysis.data_characterization
```

Validate the mathematical foundations:

```bash
python main.py
```

Run unit tests:

```bash
python -m pytest tests/ -v
```

## Experimental treatments

- T0: Direct software generation.
- T1: Generic requirements clarification.
- T2: Adapted disagreement-based clarification.
- T3: Explicit intention representation with
  unprioritized clarification.
- T4: Uncertainty-aware clarification.
- T5: Consequence-aware clarification.

## Running experiments

```bash
python run_experiments.py
```

## Statistical analysis

```bash
python -m analysis.statistical_analysis
```

## Outputs

The results directory contains:

- Initial intention models
- Refined intention models
- Generated specifications
- Generated Python implementations
- Clarification histories
- Implementation decision traces
- Acceptance test results
- Intention fidelity measurements
- Constraint compliance measurements
- Computational resource measurements
- Statistical summaries

## Research integrity

Private reference intentions must not be provided
to development agents.

Acceptance tests must be constructed independently
of generated software.

Estimated consequence matrices must not be obtained
from private reference consequence matrices.

Experimental failures must be recorded and reported.

Generated software must be executed in an isolated
environment.

## Current status

Experimental research prototype.

The initial benchmark is synthetic and requires
independent validation.

The implementation requires integration testing,
semantic evaluator calibration, baseline validation,
and stronger execution isolation before use in a
confirmatory empirical study.

## License

To be determined by the research team.