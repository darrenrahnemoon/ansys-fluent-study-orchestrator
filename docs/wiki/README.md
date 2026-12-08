# CFD workflow wiki

Use this guide to author a Python study, build inspectable Workbench projects, run design points, and collect results from retained Fluent solutions. The current workflow takes a SolidWorks part through Ansys Workbench, Ansys Meshing, and Fluent.

## Start here

| If you want to | Read |
| --- | --- |
| Install the Python dependencies and run the supplied example | [Getting started](getting-started.md) |
| Set up a study from scratch | [Create a study](study/README.md) |
| Inspect a working example with several CFD output types | [Nosecone example](examples/nosecone.md) |

## Study setup

1. [Prepare the CAD and named selections](study/geometry.md)
2. [Declare parameters, units, and sweeps](study/parameters.md)
3. [Size and refine the mesh](study/mesh.md)
4. [Set up Fluent and write study hooks](study/fluent.md)
5. [Choose plots, tables, and reports](study/outputs.md)

## Running and reviewing

- [Plan, build, solve, resume, and collect](runs/README.md)
- [Find projects, logs, and results](runs/artifacts.md)
- [Troubleshoot a failed run](runs/troubleshooting.md)

## Development

- [Find the code and run the checks](development.md)

## Terms used in this wiki

| Term | Meaning |
| --- | --- |
| Study | The Python definition and its CAD and hook inputs. |
| Mesh recipe | A named set of native meshing controls. Each selected recipe gets its own cases. |
| Design point | One set of input values. A point has a workflow ID such as `point-0001` and a separate native Workbench name. |
| Case | The group of points that share one Workbench project and mesh recipe. Depending on the CAD driver and mesh policy, a case can include several CAD states. |
| Attempt | One build of a case. The case manifest selects the successful native attempt used by later commands. |
| Collection | One pass over the retained solutions that writes plots, reports, and result records. |

[Repository README](../../README.md)
