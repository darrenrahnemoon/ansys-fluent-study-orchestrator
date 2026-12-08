# Development guide

[Wiki home](README.md) · [Getting started](getting-started.md)

## Find the code for a stage

| Location | Responsibility |
| --- | --- |
| [Study model](../../cfd_workflow/model/) | Defines the study objects and validates references across geometry, parameters, mesh, solver settings, and results. |
| [Study planning](../../cfd_workflow/spec/) | Loads definitions and archives, resolves mesh controls, groups points, and prepares payloads for native tools. |
| [Workflow](../../cfd_workflow/workflow/) | Archives the inputs, runs cases and attempts, and indexes retained results. |
| [Workbench client](../../cfd_workflow/workbench/) | Connects to Workbench, generates replay journals, and submits design-point updates. |
| [Native journals](../../cfd_workflow/native/) | Runs scripts in the Workbench and Meshing hosts. The driver combines Workbench fragments into one `.wbjn` per action. |
| [Fluent integration](../../cfd_workflow/fluent/) | Binds zones and expressions, loads study hooks, selects retained solutions, and exports plots and tables. |
| [SolidWorks integration](../../cfd_workflow/solidworks.py) | Rebuilds linked CAD copies through the Equation Manager. |
| [Example study](../../studies/nosecone/) | Shows how to compose the study, mesh policy, conditions, and result plan. |

## Run the development checks

~~~powershell
uv sync --locked --no-install-project
uv run --no-sync python -m unittest discover -s tests -v
uv run --no-sync ruff check cfd_workflow studies tests
uv run --no-sync ruff format --check cfd_workflow studies tests
~~~

For a native smoke run, follow [Getting started](getting-started.md#prepare-a-native-run). Put scratch files and developer verification runs under the ignored `work/` directory.
