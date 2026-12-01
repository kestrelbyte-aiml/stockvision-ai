"""Risk management rules and emergency kill-switch routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_active_account
from app.db.models import TradingAccount
from app.db.session import get_db_session
from app.schemas.trading import RiskRuleResponse, RiskRuleUpdateRequest
from app.services.trading.risk_service import (
    get_or_create_risk_rule,
    update_risk_rule,
)

router = APIRouter(prefix="/risk", tags=["Risk Management"])


@router.get("/rules", response_model=RiskRuleResponse)
async def read_risk_rules(
    active_account: TradingAccount = Depends(get_active_account),
    db: AsyncSession = Depends(get_db_session),
) -> RiskRuleResponse:
    """Read risk limits for the currently active DEMO or LIVE account."""
    rule = await get_or_create_risk_rule(db, active_account)
    return RiskRuleResponse.model_validate(rule)


@router.put("/rules", response_model=RiskRuleResponse)
async def modify_risk_rules(
    payload: RiskRuleUpdateRequest,
    active_account: TradingAccount = Depends(get_active_account),
    db: AsyncSession = Depends(get_db_session),
) -> RiskRuleResponse:
    """Update pre-trade risk thresholds or toggle the Emergency Kill Switch."""
    rule = await update_risk_rule(db, active_account, payload)
    return RiskRuleResponse.model_validate(rule)
