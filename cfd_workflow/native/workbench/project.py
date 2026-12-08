# Workbench supplies the global project API in this IronPython journal.
# Build the baseline CAD and mesh before Fluent reads the exported grid.
import os


def build(request):
    Reset()
    # The FLUENT component template has no Geometry or Mesh cells.
    system = GetTemplate(TemplateName="Fluid Flow").CreateSystem()
    geometry = system.GetContainer(ComponentName="Geometry")
    geometry.SetFile(FilePath=request["cad"])
    properties = geometry.GetGeometryProperties()
    is_3d = request["dimension"] == 3
    properties.GeometryImportAnalysisType = "AnalysisType_3D" if is_3d else "AnalysisType_2D"
    properties.GeometryImportCadAssociativity = True
    # In pseudo-reader mode, Ansys stores associativity on the SolidWorks copy.
    properties.GeometryImportSavePartFile = True
    properties.GeometryImportParameters = (
        "CADImportParameterType_All" if request["cad_parameters"] else "CADImportParameterType_None"
    )
    properties.GeometryImportParametersFilter = request["cad_parameter_prefix"]
    properties.GeometryImportNamedSelections = True
    properties.GeometryImportNamedSelectionsFilter = request["named_selection_prefix"]
    properties.GeometryImportSolidBodies = is_3d
    properties.GeometryImportSurfaceBodies = True
    properties.GeometryImportLineBodies = False

    # Save before sending commands so Workbench owns the Meshing database and
    # its linked files. Later design points refresh the same native model.
    Save(FilePath=request["project"], Overwrite=True)
    system.GetComponent(Name="Geometry").Update(AllDependencies=True)
    # A Geometry cell update marks the upstream source for consumption. The
    # native Meshing editor attaches the CAD and publishes its independent inputs.
    mesh_component = system.GetComponent(Name="Mesh")
    mesh = system.GetContainer(ComponentName="Mesh")
    with open(request["mesh_script"]) as stream:
        command = stream.read()
    # Edit explicitly attaches CAD. Exit saves the native control database for
    # later Workbench design points. The editor can run without a window.
    mesh.Edit(Interactive=False)
    try:
        mesh.SendCommand(Language="Python", Command=command)
    finally:
        mesh.Exit(SaveDatabase=True)
    if not os.path.isfile(request["mesh_receipt"]):
        if os.path.isfile(request["mesh_error"]):
            with open(request["mesh_error"]) as stream:
                raise RuntimeError(stream.read())
        raise RuntimeError("Ansys Meshing did not finish the native mesh journal.")
    mesh_component.Update(AllDependencies=True)
    # The first attach can publish entity scopes before synchronizing its CAD
    # parameters. Ask Workbench to read the current CAD values explicitly.
    if request["cad_parameters"] and not list(Parameters.GetAllParameters()):
        geometry.UpdateCAD()
    Save(Overwrite=True)
    cad_parameters = parameter_bindings(request["cad_parameters"])
    baseline = Parameters.GetDesignPoint(Name="0")
    for role, parameter in cad_parameters.items():
        baseline.SetParameterExpression(Parameter=parameter, Expression=request["baseline"][role])
    if cad_parameters:
        mesh_component.Update(AllDependencies=True)
    launcher = system.GetContainer(ComponentName="Setup").GetFluentLauncherSettings()
    launcher.Precision = "Double"
    launcher.RunParallel = request["processors"] > 1
    launcher.NumberOfProcessors = request["processors"]
    solution = system.GetContainer(ComponentName="Solution")
    solution.GetFluentSolutionProperties().EnableSolutionMonitoring = request["residuals"]
    Save(Overwrite=True)
    return {"system": system.Name}
