"""Inputs for the axisymmetric nosecone study, with engineering units at declaration."""

from ansys.units import Quantity

from cfd_workflow.spec import StudyDefinition, SweepValue

from .mesh_policy import make_mesh_plan

# The SolidWorks part contains this nominal diameter. The angle sweep changes
# its cone equation while leaving this dimension common to all geometries.
DIAMETER = Quantity(127, "mm")
MEDIUM_FIRST_HEIGHT = Quantity(0.8, "um")
FREESTREAM_PRESSURE = Quantity(101325, "Pa")
FREESTREAM_TEMPERATURE = Quantity(288.15, "K")


def define_study() -> StudyDefinition:
    mesh = make_mesh_plan(DIAMETER, MEDIUM_FIRST_HEIGHT)
    # SolidWorks' Equation Manager expects numeric degrees for this global.
    # The study deliberately uses an integer degree sweep to retain its native
    # parameter expression spelling. The Mach sweep is dimensionless.
    angles: list[SweepValue] = [
        round(float(Quantity(value, "degree").to("degree").value)) for value in (15, 20, 25)
    ]
    mach: list[SweepValue] = [
        0.05,
        0.3,
        0.6,
        0.8,
        0.9,
        0.95,
        1.0,
        1.05,
        1.1,
        1.2,
        1.5,
        2.0,
        2.35,
        3.0,
    ]
    return StudyDefinition(
        config={
            "project": {
                "name": "nosecone",
                "release": "261",
                "cad": "geometry/Nosecone CFD XY.SLDPRT",
                "fluent_setup": "fluent_setup/__init__.py",
                "dimension": "axisymmetric",
                "processors": 8,
                "cad_driver": "solidworks",
                "named_selection_prefix": "NS_",
                "cad_parameter_prefix": "DS_",
            },
            "parameters": {
                "angle": {
                    "source": "cad",
                    "name": "DS_nosecone_angle",
                    "aliases": ["DS_nosecone_angle@Equations", "nosecone_angle"],
                    "min": min(angles),
                    "max": max(angles),
                },
                "mach": {"source": "fluent", "name": "M_inf", "min": min(mach), "max": max(mach)},
            },
            "matrix": {"angle": angles, "mach": mach},
            # Two operating points on one geometry, then a second geometry.
            "smoke": [
                {"angle": 20, "mach": 0.3},
                {"angle": 20, "mach": 2.0},
                {"angle": 25, "mach": 2.0},
            ],
            "selections": {
                "air": {"kind": "face", "names": ["NS_AIR"], "fluent_type": "fluid"},
                "inlet": {
                    "kind": "edge",
                    "names": ["NS_INLET"],
                    "fluent_type": "pressure-far-field",
                },
                "farfield": {
                    "kind": "edge",
                    "names": ["NS_FARFIELD"],
                    "fluent_type": "pressure-far-field",
                },
                "outlet": {
                    "kind": "edge",
                    "names": ["NS_OUTLET"],
                    "fluent_type": "pressure-outlet",
                },
                "axis": {"kind": "edge", "names": ["NS_SYMMETRY"], "fluent_type": "axis"},
                "cone": {"kind": "edge", "names": ["NS_WALL_NOSECONE"], "fluent_type": "wall"},
                "body": {"kind": "edge", "names": ["NS_WALL_BODY"], "fluent_type": "wall"},
            },
            "mesh": mesh["recipes"],
            "physics": {
                "pressure_pa": float(FREESTREAM_PRESSURE.to("Pa").value),
                "temperature_k": float(FREESTREAM_TEMPERATURE.to("K").value),
                "diameter_m": float(DIAMETER.to("m").value),
                "turbulence_intensity_percent": 1.0,
                "turbulent_viscosity_ratio": 10.0,
                "max_iterations": 2500,
                "sample_every": 50,
                "residual_limit": 1e-4,
                "energy_residual_limit": 1e-6,
            },
            "results": {"residuals": True, "image_size": [1600, 900]},
            "outputs": [
                {
                    "name": "velocity-magnitude",
                    "kind": "contour",
                    "field": "velocity-magnitude",
                    "surfaces": ["flow-section"],
                },
                {
                    "name": "static-pressure",
                    "kind": "contour",
                    "field": "pressure",
                    "surfaces": ["flow-section"],
                },
                {
                    "name": "mach-number",
                    "kind": "contour",
                    "field": "Mach Number",
                    "surfaces": ["flow-section"],
                },
                {
                    "name": "velocity-vectors",
                    "kind": "vector",
                    "field": "velocity-magnitude",
                    "surfaces": ["flow-section"],
                    "skip": 6,
                },
                {
                    "name": "wall-pressure",
                    "kind": "wall_table",
                    "surfaces": ["@cone", "@body"],
                    "fields": {
                        "gauge_pressure_pa": "pressure",
                        "cp": "pressure-coefficient",
                        "y_plus": "Wall Yplus",
                    },
                },
            ],
        },
        calculations=mesh["calculations"],
    )
