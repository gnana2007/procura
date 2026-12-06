from pydantic import BaseModel, Field, field_validator
class RequestIn(BaseModel):
    requester: str = Field(pattern="^(greenpack|urbancart|freshbox)$"); text: str = Field(min_length=10, max_length=1000)
class AllocateIn(BaseModel):
    method: str = Field(default="shapley", pattern="^(proportional|marginal|shapley)$")
class ApprovalsIn(BaseModel):
    decisions: dict[str, bool]
    @field_validator("decisions")
    @classmethod
    def known(cls, v):
        if not set(v) <= {"greenpack", "urbancart", "freshbox"}: raise ValueError("unknown business")
        return v
class SettleIn(BaseModel): deliver: bool = True
class FederatedIn(BaseModel): rounds: int = Field(default=20, ge=1, le=100); multi_seed: bool = False
