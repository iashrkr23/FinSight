# FinSight – Database Schema Documentation

## Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--|| USER_PREFERENCES : has
    USERS ||--o{ CATEGORIES : owns
    USERS ||--o{ TRANSACTIONS : records
    USERS ||--o{ BUDGETS : sets
    USERS ||--o{ SAVINGS_GOALS : tracks
    USERS ||--o{ SUBSCRIPTIONS : holds
    USERS ||--o{ RECURRING_PAYMENTS : schedules
    USERS ||--o{ FINANCIAL_INSIGHTS : receives
    USERS ||--o{ RECEIPT_UPLOADS : uploads

    CATEGORIES ||--o{ TRANSACTIONS : categorizes
    CATEGORIES ||--o{ BUDGETS : limits
    CATEGORIES ||--o{ SUBSCRIPTIONS : classifies
    SUBSCRIPTIONS ||--o{ TRANSACTIONS : links
    SUBSCRIPTIONS ||--o{ RECURRING_PAYMENTS : generates
    RECEIPT_UPLOADS ||--o| TRANSACTIONS : creates
    TRANSACTIONS ||--o{ FINANCIAL_INSIGHTS : triggers
```

## Table Specifications

### 1. `users`
- `id`: Integer PK (autoincrement)
- `email`: String(255), Unique, Not Null, Indexed
- `full_name`: String(120), Not Null
- `hashed_password`: String(255), Not Null (bcrypt/pbkdf2)
- `is_active`: Boolean, Default `true`
- `created_at`, `updated_at`: DateTime(timezone=True)

### 2. `user_preferences`
- `id`: Integer PK
- `user_id`: Integer FK (`users.id`, CASCADE), Unique, Not Null
- `currency`: String(10), Default `'INR'`
- `currency_symbol`: String(5), Default `'₹'`
- `locale`: String(16), Default `'en-IN'`
- `monthly_income_target`: Numeric(14, 2), Nullable
- `theme`: String(16), Default `'dark'`
- `alert_threshold_70`, `alert_threshold_90`, `alert_threshold_100`: Boolean, Default `true`
- `updated_at`: DateTime(timezone=True)

### 3. `categories`
- `id`: Integer PK
- `user_id`: Integer FK (`users.id`, CASCADE), Nullable (NULL = system default category)
- `name`: String(80), Not Null
- `slug`: String(80), Not Null, Indexed
- `type`: String(16), Not Null (`income` | `expense`)
- `icon`: String(40), Default `'tag'`
- `color`: String(16), Default `'#6366f1'`
- `is_default`: Boolean, Default `false`
- `created_at`: DateTime(timezone=True)
- Unique constraint: `(user_id, slug, type)`

### 4. `transactions`
- `id`: Integer PK
- `user_id`: Integer FK (`users.id`, CASCADE), Not Null, Indexed
- `category_id`: Integer FK (`categories.id`, RESTRICT), Not Null, Indexed
- `amount`: Numeric(14, 2), Not Null, Check (`amount > 0`)
- `type`: String(16), Not Null, Check (`type IN ('income', 'expense')`), Indexed
- `merchant`: String(160), Not Null
- `description`: String(300), Nullable
- `transaction_at`: DateTime(timezone=True), Not Null, Indexed
- `payment_method`: String(40), Not Null, Default `'UPI'`
- `notes`: Text, Nullable
- `is_recurring`: Boolean, Default `false`
- `subscription_id`: Integer FK (`subscriptions.id`, SET NULL), Nullable
- `receipt_id`: Integer FK (`receipt_uploads.id`, SET NULL), Nullable
- `source`: String(24), Default `'manual'` (`manual` | `csv` | `receipt`)
- `created_at`, `updated_at`: DateTime(timezone=True)
- Composite Index: `ix_transactions_user_date (user_id, transaction_at)`
- Composite Index: `ix_transactions_user_cat_type (user_id, category_id, type)`

### 5. `budgets`
- `id`: Integer PK
- `user_id`: Integer FK (`users.id`, CASCADE), Not Null, Indexed
- `category_id`: Integer FK (`categories.id`, CASCADE), Not Null
- `month`: String(7), Not Null (`YYYY-MM`), Indexed
- `limit_amount`: Numeric(14, 2), Not Null, Check (`limit_amount > 0`)
- `is_recommended`: Boolean, Default `false`
- `created_at`, `updated_at`: DateTime(timezone=True)
- Unique constraint: `uq_budget_user_cat_month (user_id, category_id, month)`

### 6. `savings_goals`
- `id`: Integer PK
- `user_id`: Integer FK (`users.id`, CASCADE), Not Null, Indexed
- `name`: String(160), Not Null
- `target_amount`: Numeric(14, 2), Not Null, Check (`target_amount > 0`)
- `current_amount`: Numeric(14, 2), Not Null, Default `0`, Check (`current_amount >= 0`)
- `target_date`: Date, Not Null
- `priority`: String(16), Default `'medium'` (`low` | `medium` | `high`)
- `status`: String(16), Default `'active'` (`active` | `completed` | `paused`)
- `notes`: Text, Nullable
- `created_at`, `updated_at`: DateTime(timezone=True)

### 7. `subscriptions`
- `id`: Integer PK
- `user_id`: Integer FK (`users.id`, CASCADE), Not Null, Indexed
- `merchant`: String(160), Not Null
- `normalized_merchant`: String(160), Not Null, Indexed
- `category_id`: Integer FK (`categories.id`, SET NULL), Nullable
- `amount`: Numeric(14, 2), Not Null
- `billing_cycle`: String(24), Default `'monthly'` (`weekly` | `monthly` | `quarterly` | `yearly`)
- `next_billing_date`: Date, Nullable
- `last_charged_date`: Date, Nullable
- `confidence_score`: Float, Default `0.0`
- `status`: String(24), Default `'active'` (`detected` | `active` | `paused` | `cancelled` | `dismissed`)
- `is_potentially_forgotten`: Boolean, Default `false`
- `detected_automatically`: Boolean, Default `true`
- `created_at`, `updated_at`: DateTime(timezone=True)

### 8. `recurring_payments`
- `id`: Integer PK
- `user_id`: Integer FK (`users.id`, CASCADE), Not Null, Indexed
- `subscription_id`: Integer FK (`subscriptions.id`, CASCADE), Not Null
- `transaction_id`: Integer FK (`transactions.id`, SET NULL), Nullable
- `expected_date`: Date, Not Null
- `paid_date`: Date, Nullable
- `expected_amount`: Numeric(14, 2), Not Null
- `actual_amount`: Numeric(14, 2), Nullable
- `status`: String(20), Default `'upcoming'` (`upcoming` | `paid` | `missed`)
- `created_at`: DateTime(timezone=True)

### 9. `financial_insights`
- `id`: Integer PK
- `user_id`: Integer FK (`users.id`, CASCADE), NotNull, Indexed
- `insight_type`: String(32), Not Null (`anomaly` | `budget_alert` | `forecast` | `subscription` | `savings_tip`)
- `severity`: String(16), Default `'info'` (`info` | `warning` | `critical`)
- `title`: String(200), Not Null
- `description`: Text, Not Null
- `metric_value`: Float, Nullable
- `anomaly_score`: Float, Nullable
- `metadata_json`: JSON, Nullable
- `related_transaction_id`: Integer FK (`transactions.id`, CASCADE), Nullable
- `status`: String(20), Default `'active'` (`active` | `confirmed` | `dismissed`)
- `created_at`, `updated_at`: DateTime(timezone=True)

### 10. `receipt_uploads`
- `id`: Integer PK
- `user_id`: Integer FK (`users.id`, CASCADE), Not Null, Indexed
- `filename`: String(255), Not Null
- `stored_path`: String(500), Not Null
- `mime_type`: String(80), Not Null
- `file_size_bytes`: Integer, Not Null
- `ocr_engine`: String(40), Not Null
- `raw_text`: Text, Nullable
- `extracted_merchant`: String(160), Nullable
- `extracted_date`: String(32), Nullable
- `extracted_total`: Numeric(14, 2), Nullable
- `extracted_items_json`: JSON, Nullable
- `suggested_category`: String(80), Nullable
- `confidence`: Float, Default `0.0`
- `status`: String(24), Default `'pending_review'` (`pending_review` | `saved` | `discarded`)
- `created_at`: DateTime(timezone=True)

### 11. `transaction_splits`
- `id`: Integer PK
- `transaction_id`: Integer FK (`transactions.id`, CASCADE), Not Null, Indexed
- `user_id`: Integer FK (`users.id`, CASCADE), Not Null, Indexed
- `category_id`: Integer FK (`categories.id`, RESTRICT), Not Null, Indexed
- `amount`: Numeric(14, 2), Not Null, Check (`amount > 0`)
- `notes`: Text, Nullable
- `created_at`: DateTime(timezone=True)
- Composite Index: `ix_transaction_splits_user_cat (user_id, category_id)`

### 12. `category_rules`
- `id`: Integer PK
- `user_id`: Integer FK (`users.id`, CASCADE), Not Null, Indexed
- `pattern`: String(160), Not Null, Indexed
- `match_type`: String(24), Default `'merchant'`
- `category_id`: Integer FK (`categories.id`, CASCADE), Not Null
- `type`: String(16), Not Null (`income` | `expense`)
- `hit_count`: Integer, Default `1`
- `created_at`, `updated_at`: DateTime(timezone=True)
- Unique constraint: `uq_category_rule_user_pattern_type (user_id, pattern, type)`

### 13. `notifications`
- `id`: Integer PK
- `user_id`: Integer FK (`users.id`, CASCADE), Not Null, Indexed
- `notification_type`: String(32), Not Null, Indexed (`budget_alert` | `upcoming_recurring` | `anomaly` | `goal_reminder`)
- `severity`: String(16), Default `'info'`
- `title`: String(200), Not Null
- `message`: Text, Not Null
- `action_url`: String(120), Nullable
- `dedup_key`: String(120), Not Null, Indexed
- `is_read`: Boolean, Default `false`
- `is_dismissed`: Boolean, Default `false`
- `created_at`: DateTime(timezone=True)
- Unique constraint: `uq_notifications_user_dedup (user_id, dedup_key)`
