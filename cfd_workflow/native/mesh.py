# Executed by Workbench Meshing, which supplies ExtAPI, Quantity and ACT enums.
# Scope controls to native named selections. Their geometry can change as the
# CAD input is rebuilt, so no edge coordinates or mesh indices are frozen here.
import json

config = json.loads(mesh_request)
model = ExtAPI.DataModel.Project.Model
mesh = model.Mesh
mesh.PhysicsPreference = MeshPhysicsPreferenceType.CFD
mesh.SolverPreference = MeshSolverPreferenceType.Fluent
# Global size sets the background spacing. The local controls below refine
# the selected geometry where the recipe needs more resolution.
mesh.ElementSize = Quantity("{0} [m]".format(config["recipe"]["size_m"]))
names = list(ExtAPI.DataModel.GetObjectsByType(DataModelObjectCategory.NamedSelection))
geometry = ExtAPI.DataModel.GeoData
resolved = {}
for role, selection in config["selections"].items():
    accepted = [name.lower() for name in selection["names"]]
    candidates = [entry for entry in names if entry.Name.lower() in accepted]
    if len(candidates) != 1 or not candidates[0].Location.Ids:
        raise RuntimeError(
            "Expected one nonempty CAD selection for {0}; imported {1}.".format(
                role, [entry.Name for entry in names]
            )
        )
    expected = "Geo" + selection["kind"].title()
    for entity_id in candidates[0].Location.Ids:
        actual = str(geometry.GeoEntityById(entity_id).Type)
        if actual.lower() not in (expected.lower(), selection["kind"].lower()):
            raise RuntimeError("{0} requires {1} geometry, got {2}.".format(role, expected, actual))
    resolved[role] = candidates[0]

for role, element_size in config["recipe"].get("sizing_m", {}).items():
    # Apply the requested spacing to the geometry selection. Its entity IDs
    # come from the current CAD import and may differ at the next design point.
    sizing = mesh.AddSizing()
    sizing.Name = "Sizing - " + role
    sizing.Location = resolved[role]
    sizing.ElementSize = Quantity("{0} [m]".format(element_size))

layer = config["recipe"].get("inflation")
if layer:
    # Group the requested wall entities for a single inflation control while
    # retaining each original boundary name for Fluent and its reports.
    wall_ids = sorted(
        set(entity_id for role in layer["walls"] for entity_id in resolved[role].Location.Ids)
    )
    walls = ExtAPI.SelectionManager.CreateSelectionInfo(SelectionTypeEnum.GeometryEntities)
    walls.Ids = wall_ids
    wall_group = model.AddNamedSelection()
    wall_group.Name = "CFD workflow inflation scope"
    wall_group.Location = walls
    wall_group.SendToSolver = False
    inflation = mesh.AddInflation()
    inflation.Location = resolved[layer["domain"]]
    inflation.BoundaryNamedSelection = wall_group
    # ACT exposes this property as an integer. The installed Ansys 26.1
    # CustomPhysicsPreference.xml defines 1 as First Layer Thickness.
    inflation.InflationOption = 1
    # For N full layers with first height h and growth g, the requested
    # thickness is h * (g**N - 1) / (g - 1). Meshing can limit the stack to
    # preserve quality or fit near a corner. Inspect the generated layers when
    # comparing refinements. The study notes link the vendor Meshing guide.
    inflation.FirstLayerHeight = Quantity("{0} [m]".format(layer["height_m"]))
    inflation.MaximumLayers = layer["layers"]
    inflation.GrowthRate = layer["growth"]

mesh.GenerateMesh()
if not mesh.Nodes or not mesh.Elements:
    raise RuntimeError("Ansys Meshing did not generate any nodes or elements.")
with open(config["receipt"], "w") as stream:
    json.dump(
        {
            "selections": {role: entry.Name for role, entry in resolved.items()},
            "nodes": mesh.Nodes,
            "elements": mesh.Elements,
        },
        stream,
        indent=2,
    )
