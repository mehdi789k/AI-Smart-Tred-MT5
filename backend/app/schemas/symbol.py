from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, computed_field


class SymbolCreate(BaseModel):
    symbol: str = Field(min_length=1, max_length=128)


class SymbolResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    mt5_symbol: str = Field(exclude=True)
    display_name: str | None
    is_tradeable: bool
    is_whitelist: bool

    @computed_field
    @property
    def symbol(self) -> str:
        return self.mt5_symbol