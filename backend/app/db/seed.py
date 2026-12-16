from datetime import date, datetime, timedelta, timezone
import random
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.budget import Budget
from app.models.category import Category
from app.models.goal import SavingsGoal
from app.models.transaction import Transaction
from app.models.user import User, UserPreference

DEFAULT_CATEGORIES = [
    # Expense categories (Indian financial conventions)
    {"name": "Food & Dining", "slug": "food", "type": "expense", "icon": "utensils", "color": "#f97316"},
    {"name": "Transportation", "slug": "transportation", "type": "expense", "icon": "car", "color": "#3b82f6"},
    {"name": "Rent & Housing", "slug": "rent", "type": "expense", "icon": "home", "color": "#8b5cf6"},
    {"name": "Education", "slug": "education", "type": "expense", "icon": "graduation-cap", "color": "#06b6d4"},
    {"name": "Shopping", "slug": "shopping", "type": "expense", "icon": "shopping-bag", "color": "#ec4899"},
    {"name": "Healthcare", "slug": "healthcare", "type": "expense", "icon": "heart-pulse", "color": "#ef4444"},
    {"name": "Entertainment", "slug": "entertainment", "type": "expense", "icon": "film", "color": "#eab308"},
    {"name": "Utilities & Bills", "slug": "utilities", "type": "expense", "icon": "zap", "color": "#14b8a6"},
    {"name": "Subscriptions", "slug": "subscriptions", "type": "expense", "icon": "repeat", "color": "#6366f1"},
    {"name": "Groceries", "slug": "groceries", "type": "expense", "icon": "shopping-cart", "color": "#22c55e"},
    # Income categories
    {"name": "Salary", "slug": "salary", "type": "income", "icon": "briefcase", "color": "#10b981"},
    {"name": "Freelance", "slug": "freelance", "type": "income", "icon": "laptop", "color": "#0ea5e9"},
    {"name": "Investments & Dividends", "slug": "investments", "type": "income", "icon": "trending-up", "color": "#a855f7"},
    {"name": "Other Income", "slug": "other-income", "type": "income", "icon": "wallet", "color": "#64748b"},
]


def ensure_default_categories(db: Session) -> dict[tuple[str, str], Category]:
    """Ensure system-wide default categories exist in DB."""
    existing = db.query(Category).filter(Category.user_id.is_(None)).all()
    existing_map = {(c.slug, c.type): c for c in existing}

    created = False
    for item in DEFAULT_CATEGORIES:
        key = (item["slug"], item["type"])
        if key not in existing_map:
            cat = Category(
                user_id=None,
                name=item["name"],
                slug=item["slug"],
                type=item["type"],
                icon=item["icon"],
                color=item["color"],
                is_default=True,
            )
            db.add(cat)
            existing_map[key] = cat
            created = True

    if created:
        db.commit()
        for c in existing_map.values():
            db.refresh(c)
    return existing_map


def seed_demo_data(db: Session) -> User:
    """Seed a comprehensive 9-month Indian personal finance demo user."""
    cat_map = ensure_default_categories(db)
    demo_email = "aarav.sharma@finsight.in"
    user = db.query(User).filter(User.email == demo_email).first()
    if user:
        return user

    user = User(
        email=demo_email,
        full_name="Aarav Sharma",
        hashed_password=hash_password("Demo@1234"),
        is_active=True,
    )
    db.add(user)
    db.flush()

    prefs = UserPreference(
        user_id=user.id,
        currency="INR",
        currency_symbol="₹",
        locale="en-IN",
        monthly_income_target=125000.00,
        theme="dark",
    )
    db.add(prefs)

    rng = random.Random(42)
    now = datetime.now(timezone.utc)
    base_year = now.year
    base_month = now.month

    def month_offset(offset: int) -> tuple[int, int]:
        m = base_month - offset
        y = base_year
        while m <= 0:
            m += 12
            y -= 1
        return y, m

    transactions: list[Transaction] = []

    # Generate 8 historical months + current month
    for offset in range(8, -1, -1):
        y, m = month_offset(offset)
        days_limit = now.day if offset == 0 else 28

        # 1. Monthly Salary
        transactions.append(
            Transaction(
                user_id=user.id,
                category_id=cat_map[("salary", "income")].id,
                amount=115000.00,
                type="income",
                merchant="TechNova India Pvt Ltd",
                description="Monthly Salary Credit",
                transaction_at=datetime(y, m, 1, 10, 0, tzinfo=timezone.utc),
                payment_method="Bank Transfer",
                is_recurring=True,
                source="manual",
            )
        )

        # Occasional Freelance Income
        if offset % 2 == 0 and days_limit >= 12:
            transactions.append(
                Transaction(
                    user_id=user.id,
                    category_id=cat_map[("freelance", "income")].id,
                    amount=float(rng.choice([12000, 18500, 22000])),
                    type="income",
                    merchant="Razorpay Payout - Consulting",
                    description="UI/Analytics Advisory Milestone",
                    transaction_at=datetime(y, m, min(14, days_limit), 15, 30, tzinfo=timezone.utc),
                    payment_method="NetBanking",
                    is_recurring=False,
                    source="manual",
                )
            )

        # 2. Fixed Rent
        if days_limit >= 3:
            transactions.append(
                Transaction(
                    user_id=user.id,
                    category_id=cat_map[("rent", "expense")].id,
                    amount=26500.00,
                    type="expense",
                    merchant="Prestige Lakeside Residency",
                    description="Monthly Apartment Rent",
                    transaction_at=datetime(y, m, 3, 9, 15, tzinfo=timezone.utc),
                    payment_method="UPI",
                    is_recurring=True,
                    source="manual",
                )
            )

        # 3. Recurring Subscriptions
        subs_spec = [
            ("Netflix India", 649.00, 5, ("subscriptions", "expense")),
            ("Spotify Premium", 119.00, 7, ("subscriptions", "expense")),
            ("Cult.fit Elite", 1499.00, 9, ("healthcare", "expense")),
            ("Airtel Fiber Broadband", 999.00, 10, ("utilities", "expense")),
            ("Amazon Prime", 299.00, 12, ("subscriptions", "expense")),
        ]
        # Add a "forgotten" recurring subscription that didn't occur in most recent month or low interaction
        if offset >= 1:
            subs_spec.append(("LinkedIn Learning", 1650.00, 15, ("education", "expense")))

        for merch, amt, day_num, cat_key in subs_spec:
            if day_num <= days_limit:
                transactions.append(
                    Transaction(
                        user_id=user.id,
                        category_id=cat_map[cat_key].id,
                        amount=amt,
                        type="expense",
                        merchant=merch,
                        description=f"Auto-debit {merch}",
                        transaction_at=datetime(y, m, day_num, 8, 30, tzinfo=timezone.utc),
                        payment_method="Credit Card",
                        is_recurring=True,
                        source="manual",
                    )
                )

        # 4. Food & Dining (multiple realistic transactions per month)
        food_merchants = ["Swiggy", "Zomato", "Third Wave Coffee", "Haldiram's", "Barbeque Nation", "Chai Point"]
        for _ in range(rng.randint(7, 10)):
            d = rng.randint(1, days_limit)
            merch = rng.choice(food_merchants)
            amt = round(rng.uniform(220, 1150), 2)
            transactions.append(
                Transaction(
                    user_id=user.id,
                    category_id=cat_map[("food", "expense")].id,
                    amount=amt,
                    type="expense",
                    merchant=merch,
                    description=f"Order at {merch}",
                    transaction_at=datetime(y, m, d, rng.randint(12, 22), rng.randint(0, 59), tzinfo=timezone.utc),
                    payment_method=rng.choice(["UPI", "Credit Card"]),
                    source="manual",
                )
            )

        # 5. Groceries
        for _ in range(rng.randint(3, 5)):
            d = rng.randint(1, days_limit)
            merch = rng.choice(["Blinkit", "Zepto", "BigBasket", "DMart Ready"])
            amt = round(rng.uniform(650, 2400), 2)
            transactions.append(
                Transaction(
                    user_id=user.id,
                    category_id=cat_map[("groceries", "expense")].id,
                    amount=amt,
                    type="expense",
                    merchant=merch,
                    description=f"Weekly groceries via {merch}",
                    transaction_at=datetime(y, m, d, 18, 20, tzinfo=timezone.utc),
                    payment_method="UPI",
                    source="manual",
                )
            )

        # 6. Transportation
        for _ in range(rng.randint(4, 7)):
            d = rng.randint(1, days_limit)
            merch = rng.choice(["Uber India", "Ola Cabs", "Namma Metro", "IndianOil Petrol Pump"])
            amt = round(rng.uniform(140, 1800), 2)
            transactions.append(
                Transaction(
                    user_id=user.id,
                    category_id=cat_map[("transportation", "expense")].id,
                    amount=amt,
                    type="expense",
                    merchant=merch,
                    description=f"Commute - {merch}",
                    transaction_at=datetime(y, m, d, 9, 45, tzinfo=timezone.utc),
                    payment_method="UPI",
                    source="manual",
                )
            )

        # 7. Shopping & Entertainment & Utilities
        if days_limit >= 11:
            transactions.append(
                Transaction(
                    user_id=user.id,
                    category_id=cat_map[("utilities", "expense")].id,
                    amount=round(rng.uniform(1800, 3100), 2),
                    type="expense",
                    merchant="BESCOM Electricity",
                    description="Monthly Electricity Bill",
                    transaction_at=datetime(y, m, 11, 11, 0, tzinfo=timezone.utc),
                    payment_method="UPI",
                    source="manual",
                )
            )

        for _ in range(rng.randint(2, 4)):
            d = rng.randint(1, days_limit)
            merch = rng.choice(["Amazon India", "Flipkart", "Myntra", "Nykaa"])
            amt = round(rng.uniform(900, 4200), 2)
            transactions.append(
                Transaction(
                    user_id=user.id,
                    category_id=cat_map[("shopping", "expense")].id,
                    amount=amt,
                    type="expense",
                    merchant=merch,
                    description=f"Online order - {merch}",
                    transaction_at=datetime(y, m, d, 20, 15, tzinfo=timezone.utc),
                    payment_method="Credit Card",
                    source="manual",
                )
            )

        if days_limit >= 16:
            transactions.append(
                Transaction(
                    user_id=user.id,
                    category_id=cat_map[("entertainment", "expense")].id,
                    amount=round(rng.uniform(750, 2200), 2),
                    type="expense",
                    merchant=rng.choice(["PVR Cinemas", "BookMyShow", "PlayStation Store"]),
                    description="Weekend entertainment",
                    transaction_at=datetime(y, m, min(16, days_limit), 21, 0, tzinfo=timezone.utc),
                    payment_method="Credit Card",
                    source="manual",
                )
            )

        if offset % 2 == 1 and days_limit >= 18:
            transactions.append(
                Transaction(
                    user_id=user.id,
                    category_id=cat_map[("healthcare", "expense")].id,
                    amount=round(rng.uniform(600, 1950), 2),
                    type="expense",
                    merchant=rng.choice(["Apollo Pharmacy", "PharmEasy", "1mg"]),
                    description="Pharmacy & wellness",
                    transaction_at=datetime(y, m, min(18, days_limit), 14, 10, tzinfo=timezone.utc),
                    payment_method="UPI",
                    source="manual",
                )
            )

    # Inject intentional realistic anomalies in the current/recent month for ML showcase
    cur_y, cur_m = month_offset(0)
    anom_day = min(now.day, 15)
    # 1) Unusually large Shopping spike
    transactions.append(
        Transaction(
            user_id=user.id,
            category_id=cat_map[("shopping", "expense")].id,
            amount=38500.00,
            type="expense",
            merchant="Croma Electronics",
            description="Noise-cancelling headphones & monitor upgrade",
            transaction_at=datetime(cur_y, cur_m, max(1, anom_day - 2), 17, 40, tzinfo=timezone.utc),
            payment_method="Credit Card",
            notes="One-off electronics purchase",
            source="manual",
        )
    )
    # 2) Potential duplicate charge within 15 minutes
    dup_time = datetime(cur_y, cur_m, max(1, anom_day - 1), 13, 15, tzinfo=timezone.utc)
    for delta_min in (0, 8):
        transactions.append(
            Transaction(
                user_id=user.id,
                category_id=cat_map[("food", "expense")].id,
                amount=1450.00,
                type="expense",
                merchant="Zomato",
                description="Team lunch order",
                transaction_at=dup_time + timedelta(minutes=delta_min),
                payment_method="UPI",
                source="manual",
            )
        )

    db.add_all(transactions)

    # Current month Budgets
    cur_month_str = f"{cur_y:04d}-{cur_m:02d}"
    budget_specs = [
        (("food", "expense"), 8500.00),
        (("groceries", "expense"), 7000.00),
        (("transportation", "expense"), 5500.00),
        (("shopping", "expense"), 12000.00),
        (("entertainment", "expense"), 3500.00),
        (("utilities", "expense"), 4500.00),
        (("rent", "expense"), 27000.00),
    ]
    for cat_key, limit_amt in budget_specs:
        db.add(
            Budget(
                user_id=user.id,
                category_id=cat_map[cat_key].id,
                month=cur_month_str,
                limit_amount=limit_amt,
                is_recommended=False,
            )
        )

    # Savings Goals
    today = date.today()
    db.add_all(
        [
            SavingsGoal(
                user_id=user.id,
                name="Emergency Fund (6 Months)",
                target_amount=400000.00,
                current_amount=245000.00,
                target_date=today + timedelta(days=270),
                priority="high",
                status="active",
                notes="Liquid high-yield savings buffer",
            ),
            SavingsGoal(
                user_id=user.id,
                name="MacBook Pro Upgrade",
                target_amount=185000.00,
                current_amount=92000.00,
                target_date=today + timedelta(days=150),
                priority="medium",
                status="active",
                notes="Workstation refresh",
            ),
            SavingsGoal(
                user_id=user.id,
                name="Ladakh Bike & Road Trip",
                target_amount=95000.00,
                current_amount=34000.00,
                target_date=today + timedelta(days=180),
                priority="low",
                status="active",
                notes="Summer vacation fund",
            ),
        ]
    )

    db.commit()
    db.refresh(user)
    return user
