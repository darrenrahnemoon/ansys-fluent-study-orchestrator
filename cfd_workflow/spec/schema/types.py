"""Reusable constraints for values passing through the wire schema."""

from typing import Annotated

from pydantic import Field, StringConstraints

type Identifier = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]*$")]
type NonBlank = Annotated[str, StringConstraints(pattern=r"\S")]
type PositiveLength = Annotated[float, Field(gt=0, allow_inf_nan=False)]
