from typing import Literal

from pydantic import BaseModel, Field


class XMLCheckRequest(BaseModel):
    xml: str = Field(min_length=1)
    revocation_check: list[Literal["OCSP", "CRL"]] | None = None
