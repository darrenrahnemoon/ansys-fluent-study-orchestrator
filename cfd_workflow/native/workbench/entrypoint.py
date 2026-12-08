# Render one host action and send a machine-readable receipt back to PyWorkbench.
# Keep vendor messages beside the request and journal when the action fails.
import json


def write_response(path, value):
    with open(path, "w") as stream:
        json.dump(value, stream, indent=2)


def dispatch(request):
    action = request["action"]
    if action == "build":
        return build(request)
    if action == "open":
        Open(FilePath=request["project"])
        return {}
    if action == "reset":
        Reset()
        return {}
    if action == "apply_fluent_settings":
        system = GetSystem(Name=request["system"])
        setup = system.GetContainer(ComponentName="Setup")
        setup.Edit(Interactive=False)
        try:
            setup.SendCommand(Command='/file/read-settings "{0}"'.format(request["settings"]))
            # Transfer Fluent's parameters back to the Workbench Parameter Set.
            setup.SendCommand(Command="/file/sync-workbench")
        finally:
            setup.Exit()
        Save(Overwrite=True)
        return {}
    if action in ("register", "update"):
        pairs = design_points(request)
        Save(Overwrite=True)
        if action == "update":
            pending = [
                dp
                for point, dp in pairs
                if not dp.IsUpToDate or (not dp.HasValidRetainedData and str(dp.Name) != "0")
            ]
            try:
                if pending:
                    if request["parameters"]:
                        # A Workbench batch can launch more than one Fluent job.
                        # Submit points serially so a local run needs one solver
                        # license at a time and saves completed work on failure.
                        failures = []
                        for dp in pending:
                            try:
                                UpdateAllDesignPoints(DesignPoints=[dp], ReupdateInterrupted=True)
                            except Exception as error:
                                failures.append("DP {0}: {1}".format(dp.Name, error))
                            finally:
                                Save(Overwrite=True)
                                write_response(request["response"], point_state(pairs))
                        if failures:
                            raise RuntimeError(" | ".join(failures))
                    else:
                        GetSystem(Name=request["system"]).GetComponent(Name="Solution").Update(
                            AllDependencies=True
                        )
            finally:
                # Preserve completed points even if an individual design fails.
                Save(Overwrite=True)
                write_response(request["response"], point_state(pairs))
                if request["parameters"]:
                    Parameters.ExportAllDesignPointsData(FilePath=request["parameter_table"])
        return point_state(pairs)
    raise ValueError("Unknown Workbench action: " + action)


with open(request_path) as request_file:
    request = json.load(request_file)
try:
    write_response(request["response"], dispatch(request))
except Exception as error:
    # Workbench sometimes reports CAD or Meshing details in the Messages pane
    # while its script exception only describes the failed dispatch.
    messages = ["{0}: {1}".format(m.MessageType, m.Summary) for m in GetMessages()]
    wb_script_result = json.dumps({"completed": False, "error": str(error), "messages": messages})
else:
    wb_script_result = json.dumps({"completed": True})
