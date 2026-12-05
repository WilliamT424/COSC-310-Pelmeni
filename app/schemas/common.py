from typing import Annotated

from pydantic import BaseModel, StringConstraints, model_validator

# A deliberately simple shape check: something@domain.tld, with no spaces
Email = Annotated[str, StringConstraints(strip_whitespace=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]


class PartialUpdate(BaseModel):
    """Base for PATCH bodies: omitted fields are left unchanged, but a provided field may not be null."""

    @model_validator(mode="after")
    def provided_fields_must_not_be_null(self):
        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self
