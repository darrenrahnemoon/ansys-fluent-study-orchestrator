"""Regenerate linked part copies through the SolidWorks Equation Manager API."""

import math
import re
from pathlib import Path

from .spec import OperatingPoint, ParameterConfig


def rebuild_part(
    path: Path, parameters: dict[str, ParameterConfig], values: OperatingPoint
) -> None:
    """Set independent globals on the exact linked copy and save the rebuilt part."""
    import pythoncom
    import winerror
    from pywintypes import com_error
    from win32com.client import VARIANT, Dispatch, GetActiveObject

    if not parameters:
        return
    # Reuse a running SolidWorks session when one is registered. COM can start
    # SolidWorks on demand after the user has closed the desktop application.
    try:
        app = GetActiveObject("SldWorks.Application")
    except com_error as error:
        # pywin32 also exposes the HRESULT as the first exception argument.
        # Only a missing registered application warrants starting a new one.
        if error.args[0] != winerror.MK_E_UNAVAILABLE:
            raise
        app = Dispatch("SldWorks.Application")
    # OpenDoc7 addresses the actual linked file without relying on selection.
    spec = app.GetOpenDocSpec(str(path))
    spec.Silent = True
    doc = app.OpenDoc7(spec)
    if doc is None or Path(doc.GetPathName).resolve() != path.resolve():
        raise RuntimeError(f"SolidWorks did not open the linked CAD copy: {path}")
    try:
        equations = doc.GetEquationMgr
        # Use the public indexed equation property. COM needs PROPERTYPUT with
        # the equation index because the property has no standalone setter.
        property_id = equations._oleobj_.GetIDsOfNames("Equation")
        indexes = {}
        for index in range(equations.GetCount):
            if equations.GlobalVariable(index):
                equation = equations.Equation(index)
                if name := re.match(r'\s*"([^"]+)"\s*=', equation):
                    indexes[name[1].casefold()] = (
                        index,
                        name[1],
                        equation.split("=", 1)[1].strip(),
                    )
        for role, parameter in parameters.items():
            # Resolve the current equation index from each allowed name.
            # Rebuilding through the CAD model keeps dependent equations and
            # named selections managed by SolidWorks.
            names = [parameter["name"], *parameter.get("aliases", [])]
            matches = {indexes[name.casefold()] for name in names if name.casefold() in indexes}
            if len(matches) != 1:
                raise RuntimeError(
                    f"Expected one SolidWorks global for {role}: {names}. Available: {list(indexes)}"
                )
            index, name, previous = matches.pop()
            try:
                numeric = float(previous)
            except ValueError as error:
                raise RuntimeError(
                    f"SolidWorks global {name} must contain an independent unitless number."
                ) from error
            if not math.isfinite(numeric):
                raise RuntimeError(f"SolidWorks global {name} must begin with a finite number.")
            new_equation = f'"{name}" = {values[role]!r}'
            equations._oleobj_.Invoke(
                property_id, 0, pythoncom.DISPATCH_PROPERTYPUT, False, index, new_equation
            )
            if not math.isclose(equations.Value(index), values[role], rel_tol=1e-12, abs_tol=1e-12):
                raise RuntimeError(f"SolidWorks did not apply {new_equation}.")
        equations.EvaluateAll
        if not doc.ForceRebuild3(False):
            raise RuntimeError(f"SolidWorks reported a rebuild failure for {path.name}.")
        errors = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
        warnings = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
        if not doc.Save3(1, errors, warnings):  # swSaveAsOptions_Silent
            raise RuntimeError(f"SolidWorks could not save {path.name}. Error mask {errors.value}.")
    finally:
        app.CloseDoc(doc.GetTitle)
