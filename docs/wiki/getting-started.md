# Getting started

[Wiki home](README.md) · [Create a study](study/README.md) · [Run commands](runs/README.md)

Run commands from the repository root. The examples use PowerShell on Windows.

## Install the Python environment

Install `uv` and use Python 3.12, 3.13, or 3.14. The project declares the Python range and pins the Ansys automation clients in the lockfile. [uv installation](https://docs.astral.sh/uv/getting-started/installation/) · [Project dependencies](../../pyproject.toml)

For authoring, validation, and planning, install the base dependencies. These commands can read the study definition and CAD file on a machine without SolidWorks or Ansys installed.

~~~powershell
uv sync --locked --no-install-project
uv run --no-sync python -m cfd_workflow validate
uv run --no-sync python -m cfd_workflow plan --smoke --show-calculations
~~~

## Prepare a native run

1. Use a Windows desktop session with SolidWorks, Ansys Workbench, Ansys Meshing, and Fluent installed. The supplied study targets Ansys **2026 R1**, represented as `release="261"`. Make sure the required licenses are available.
2. Enable the **SolidWorks Associative Geometry Interface** in Ansys CAD Configuration Manager and load the Ansys add-in in SolidWorks. Open the source part and verify that its named selections appear in the add-in. If you plan to drive geometry from Workbench, verify that the target CAD inputs appear in the Workbench Parameter Set as well. [Ansys CAD integration](https://ansyshelp.ansys.com/public/Views/Secured/corp/v261/en/ref_cad/cadOverview.html)
3. From a desktop PowerShell running under the account that owns the SolidWorks session, install the automation clients and build the smoke cases. Add `--show-gui` if you want to see a newly launched Workbench session.

~~~powershell
uv sync --locked --extra ansys --no-install-project
uv run --no-sync python -m cfd_workflow build --smoke
uv run --no-sync python -m cfd_workflow run --smoke
~~~

The default study is `studies/nosecone/study.py`. Its smoke plan uses the first mesh recipe, `coarse`, with three points across two native projects. The build command prints the saved `.wbpj` paths. You can inspect a project after the build finishes. Close it before starting the run so Workbench can open and update it. `run` can also build and solve in one command.

## Find your first results

Copy the value of `root` from the plan. In that folder, open `run.json` to see the planned cases. After a run, open `cases/<case-id>/results/index.json` to find each point's retained solution, plots, reports, and export errors. [Artifact guide](runs/artifacts.md)

To regenerate a saved run's plots and reports, use the exact directory containing its `run.json`.

~~~powershell
uv run --no-sync python -m cfd_workflow collect --run-root "<path from plan>"
~~~

For a different physics problem, start with the [channel tutorial](study/README.md). For the supplied example's dimensions, assumptions, and recommendations for inspecting the result, see the [nosecone walkthrough](examples/nosecone.md).
