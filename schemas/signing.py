from pydantic import BaseModel, Field


class XMLSignRequest(BaseModel):
    xml: str = Field(min_length=1)
    key: str = Field(min_length=1, max_length=100)


class XMLSignResponse(BaseModel):
    data: str
