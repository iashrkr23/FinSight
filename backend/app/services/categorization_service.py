import re
from collections import Counter
from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.models.categorization import CategoryRule
from app.models.category import Category
from app.models.transaction import Transaction
from app.schemas.transaction import CategoryRuleResponse, CategorySuggestResponse

KEYWORD_SLUGS: list[tuple[str, str, list[str]]] = [
    ("expense", "food", ["swiggy", "zomato", "restaurant", "cafe", "coffee", "chai", "pizza", "biryani", "dining", "barbeque", "haldiram", "hotel", "bakery"]),
    ("expense", "groceries", ["blinkit", "zepto", "bigbasket", "dmart", "instamart", "supermarket", "grocery", "kirana", "fresh", "vegetables", "milk"]),
    ("expense", "transportation", ["uber", "ola", "rapido", "metro", "petrol", "diesel", "fuel", "indianoil", "hpcl", "bpcl", "shell", "irctc", "flight", "indigo", "cab", "parking", "fastag"]),
    ("expense", "rent", ["rent", "landlord", "nobroker", "society", "maintenance", "housing", "prestige", "residency", "apartment"]),
    ("expense", "subscriptions", ["netflix", "spotify", "amazon prime", "hotstar", "youtube", "icloud", "apple", "chatgpt", "notion", "prime video"]),
    ("expense", "utilities", ["bescom", "electricity", "airtel", "jio", "vodafone", "broadband", "fiber", "gas", "water", "recharge", "bill", "postpaid"]),
    ("expense", "shopping", ["amazon", "flipkart", "myntra", "nykaa", "ajio", "croma", "reliance digital", "decathlon", "zara", "uniqlo", "mall", "electronics"]),
    ("expense", "healthcare", ["apollo", "pharmeasy", "1mg", "medplus", "cult.fit", "cultfit", "pharmacy", "hospital", "clinic", "doctor", "dental", "diagnostic", "gym"]),
    ("expense", "entertainment", ["pvr", "inox", "bookmyshow", "cinema", "movie", "playstation", "steam", "concert", "theatre"]),
    ("expense", "education", ["udemy", "coursera", "linkedin learning", "tuition", "school", "college", "books", "stationery", "exam", "course"]),
    ("income", "salary", ["salary", "payroll", "stipend", "technova", "employer", "wages"]),
    ("income", "freelance", ["freelance", "consulting", "razorpay", "stripe", "payout", "invoice", "upwork", "client"]),
    ("income", "investments", ["dividend", "interest", "zerodha", "groww", "mutual fund", "fd ", "maturity", "kuvera"]),
]


def _normalize_pattern(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9\s]", " ", (text or "").lower())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:160]


def suggest_category(
    db: Session,
    user_id: int,
    merchant: str,
    description: Optional[str] = None,
    tx_type: str = "expense",
) -> CategorySuggestResponse:
    """Suggest a category from learned user rules, past transactions, and Indian merchant heuristics."""
    norm_merchant = _normalize_pattern(merchant)
    combined = _normalize_pattern(f"{merchant} {description or ''}")

    categories = (
        db.query(Category)
        .filter(
            Category.type == tx_type,
            or_(Category.user_id.is_(None), Category.user_id == user_id),
        )
        .all()
    )
    cat_by_id = {c.id: c for c in categories}
    cat_by_slug = {c.slug: c for c in categories}

    # 1. Exact or substring match in user's learned CategoryRule table
    rules = (
        db.query(CategoryRule)
        .filter(CategoryRule.user_id == user_id, CategoryRule.type == tx_type)
        .order_by(CategoryRule.hit_count.desc(), CategoryRule.updated_at.desc())
        .all()
    )
    if norm_merchant:
        for rule in rules:
            if rule.pattern == norm_merchant and rule.category_id in cat_by_id:
                cat = cat_by_id[rule.category_id]
                return CategorySuggestResponse(
                    category_id=cat.id,
                    category_name=cat.name,
                    confidence=0.96,
                    source="learned_rule",
                    matched_pattern=rule.pattern,
                )
        for rule in rules:
            if (rule.pattern in combined or norm_merchant in rule.pattern) and rule.category_id in cat_by_id:
                cat = cat_by_id[rule.category_id]
                return CategorySuggestResponse(
                    category_id=cat.id,
                    category_name=cat.name,
                    confidence=0.88,
                    source="learned_rule",
                    matched_pattern=rule.pattern,
                )

    # 2. User historical transactions for the same merchant
    if norm_merchant:
        hist_txs = (
            db.query(Transaction)
            .filter(Transaction.user_id == user_id, Transaction.type == tx_type)
            .order_by(Transaction.transaction_at.desc())
            .limit(200)
            .all()
        )
        counts: Counter[int] = Counter()
        for t in hist_txs:
            if _normalize_pattern(t.merchant) == norm_merchant and t.category_id in cat_by_id:
                counts[t.category_id] += 1
        if counts:
            best_cat_id, freq = counts.most_common(1)[0]
            cat = cat_by_id[best_cat_id]
            return CategorySuggestResponse(
                category_id=cat.id,
                category_name=cat.name,
                confidence=min(0.92, 0.72 + freq * 0.05),
                source="user_history",
                matched_pattern=norm_merchant,
            )

    # 3. Indian merchant & keyword heuristics
    for r_type, slug, keywords in KEYWORD_SLUGS:
        if r_type != tx_type:
            continue
        for kw in keywords:
            if kw in combined and slug in cat_by_slug:
                cat = cat_by_slug[slug]
                return CategorySuggestResponse(
                    category_id=cat.id,
                    category_name=cat.name,
                    confidence=0.80,
                    source="keyword_heuristic",
                    matched_pattern=kw,
                )

    # 4. Fallback
    fallback = categories[0] if categories else None
    return CategorySuggestResponse(
        category_id=fallback.id if fallback else None,
        category_name=fallback.name if fallback else None,
        confidence=0.25,
        source="fallback",
        matched_pattern=None,
    )


def learn_category_rule(
    db: Session,
    user_id: int,
    merchant: str,
    category_id: int,
    tx_type: str,
    commit: bool = True,
) -> Optional[CategoryRule]:
    """Persist or update a user-specific merchant->category rule from user feedback or transactions."""
    pattern = _normalize_pattern(merchant)
    if len(pattern) < 2:
        return None

    rule = (
        db.query(CategoryRule)
        .filter(
            CategoryRule.user_id == user_id,
            CategoryRule.pattern == pattern,
            CategoryRule.type == tx_type,
        )
        .first()
    )
    if rule:
        rule.category_id = category_id
        rule.hit_count += 1
    else:
        rule = CategoryRule(
            user_id=user_id,
            pattern=pattern,
            match_type="merchant",
            category_id=category_id,
            type=tx_type,
            hit_count=1,
        )
        db.add(rule)

    if commit:
        db.commit()
        db.refresh(rule)
    return rule


def list_category_rules(db: Session, user_id: int) -> list[CategoryRuleResponse]:
    rules = (
        db.query(CategoryRule)
        .options(joinedload(CategoryRule.category))
        .filter(CategoryRule.user_id == user_id)
        .order_by(CategoryRule.hit_count.desc(), CategoryRule.updated_at.desc())
        .all()
    )
    return [
        CategoryRuleResponse(
            id=r.id,
            pattern=r.pattern,
            match_type=r.match_type,
            category_id=r.category_id,
            category_name=r.category.name if r.category else None,
            type=r.type,
            hit_count=r.hit_count,
        )
        for r in rules
    ]
