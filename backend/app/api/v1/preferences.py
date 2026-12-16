from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User, UserPreference
from app.schemas.preferences import CURRENCY_SYMBOLS, PreferenceResponse, PreferenceUpdate

router = APIRouter(prefix="/preferences", tags=["Preferences"])


def _get_or_create_prefs(db: Session, user_id: int) -> UserPreference:
    prefs = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
    if not prefs:
        prefs = UserPreference(user_id=user_id)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return prefs


@router.get("", response_model=PreferenceResponse)
def get_preferences(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _get_or_create_prefs(db, current_user.id)


@router.patch("", response_model=PreferenceResponse)
def update_preferences(
    payload: PreferenceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    prefs = _get_or_create_prefs(db, current_user.id)
    if payload.currency is not None:
        prefs.currency = payload.currency
        prefs.currency_symbol = CURRENCY_SYMBOLS.get(payload.currency, "₹")
        if payload.locale is None:
            prefs.locale = "en-IN" if payload.currency == "INR" else "en-US"
    if payload.locale is not None:
        prefs.locale = payload.locale
    if payload.monthly_income_target is not None:
        prefs.monthly_income_target = payload.monthly_income_target
    if payload.theme is not None:
        prefs.theme = payload.theme
    if payload.alert_threshold_70 is not None:
        prefs.alert_threshold_70 = payload.alert_threshold_70
    if payload.alert_threshold_90 is not None:
        prefs.alert_threshold_90 = payload.alert_threshold_90
    if payload.alert_threshold_100 is not None:
        prefs.alert_threshold_100 = payload.alert_threshold_100

    db.commit()
    db.refresh(prefs)
    return prefs
