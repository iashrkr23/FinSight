import re
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.category import Category
from app.models.user import User
from app.schemas.transaction import (
    CategoryCreate,
    CategoryLearnRequest,
    CategoryResponse,
    CategoryRuleResponse,
    CategorySuggestRequest,
    CategorySuggestResponse,
)
from app.services.categorization_service import learn_category_rule, list_category_rules, suggest_category
from app.services.transaction_service import get_accessible_category, list_categories

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.get("", response_model=list[CategoryResponse])
def get_categories(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_categories(db, current_user.id)


@router.post("/suggest", response_model=CategorySuggestResponse)
def suggest_transaction_category(
    payload: CategorySuggestRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return suggest_category(
        db=db,
        user_id=current_user.id,
        merchant=payload.merchant,
        description=payload.description,
        tx_type=payload.type,
    )


@router.post("/learn", response_model=CategoryRuleResponse)
def learn_transaction_category(
    payload: CategoryLearnRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cat = get_accessible_category(db, current_user.id, payload.category_id)
    if cat.type != payload.type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Category '{cat.name}' is for {cat.type}, not {payload.type}.",
        )
    rule = learn_category_rule(
        db=db,
        user_id=current_user.id,
        merchant=payload.merchant,
        category_id=cat.id,
        tx_type=payload.type,
        commit=True,
    )
    if not rule:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Merchant pattern too short.")
    return CategoryRuleResponse(
        id=rule.id,
        pattern=rule.pattern,
        match_type=rule.match_type,
        category_id=rule.category_id,
        category_name=cat.name,
        type=rule.type,
        hit_count=rule.hit_count,
    )


@router.get("/rules", response_model=list[CategoryRuleResponse])
def get_learned_rules(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_category_rules(db, current_user.id)


@router.post("", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    slug = re.sub(r"[^a-z0-9]+", "-", payload.name.lower()).strip("-") or "custom"
    existing = (
        db.query(Category)
        .filter(
            Category.user_id == current_user.id,
            Category.slug == slug,
            Category.type == payload.type,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Category already exists")

    cat = Category(
        user_id=current_user.id,
        name=payload.name.strip(),
        slug=slug,
        type=payload.type,
        icon=payload.icon,
        color=payload.color,
        is_default=False,
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return cat


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    category_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cat = (
        db.query(Category)
        .filter(Category.id == category_id, Category.user_id == current_user.id)
        .first()
    )
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Custom category not found")
    db.delete(cat)
    db.commit()
