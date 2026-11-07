"""Validated controls shared by standalone enhancement and the audio queue."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class EnhanceOptions(BaseModel):
    model_config = ConfigDict(extra='forbid')
    enhance_method: Literal['enhance','denoise'] = 'enhance'
    enhance_strength: float = Field(default=1, ge=0, le=1)
    enhance_denoise: float = Field(default=.1, ge=0, le=1)
    enhance_steps: Literal[32,64,128] = 32
    enhance_gain: float = Field(default=1, ge=.25, le=2)


def options(spec):
    return EnhanceOptions(**{k:v for k,v in spec.items() if k in EnhanceOptions.model_fields})
