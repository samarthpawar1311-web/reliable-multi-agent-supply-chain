from pydantic import BaseModel, Field


class OrderAnalysisRequest(BaseModel):
    product_id: int = Field(..., gt=0)
    quantity: int = Field(..., gt=0)
    required_delivery_days: int = Field(..., gt=0)


class OrderAnalysisResponse(BaseModel):
    status: str
    product_id: int
    quantity: int
    required_delivery_days: int

    decision: str
    delivery_risk_probability: float | None = None
    delivery_risk_level: str | None = None
    combined_risk: float | None = None

    selected_supplier: dict | None = None
    supplier_assessments: list = []
    top_recommended_suppliers: list = []

    negotiation_required: bool
    negotiation_result: dict | None = None

    demand_forecast: dict | None = None
    inventory_status: dict | None = None

    message: str
