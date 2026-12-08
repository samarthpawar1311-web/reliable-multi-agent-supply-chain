from pydantic import BaseModel, Field

class LoginRequest(BaseModel):
    email: str
    password: str

class ProcurementRequest(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0)
    required_delivery_days: int = Field(gt=0)
    supplier_id: int | None = None
    initial_offer_price: float | None = None

class OfferAction(BaseModel):
    action: str
    unit_price: float | None = Field(default=None, gt=0)
    delivery_days: int | None = Field(default=None, gt=0)
    quantity: int | None = Field(default=None, gt=0)
    reason: str | None = None

class DirectAnalysis(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0)
    required_delivery_days: int = Field(gt=0)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: str | None = Field(default=None, max_length=120)


class ChatClearRequest(BaseModel):
    session_id: str | None = Field(default=None, max_length=120)


class DealConfirmRequest(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0)
    required_delivery_days: int = Field(gt=0)
    supplier_id: int | None = Field(default=None, gt=0)
    initial_offer_price: float | None = Field(default=None, gt=0)
    session_id: str | None = Field(default=None, max_length=120)
