import pandas as pd
import numpy as np
import datetime
import os
import joblib
from django.conf import settings
from .models import Customer, Product, Order, Sale

try:
    from textblob import TextBlob
except Exception:
    TextBlob = None


def preprocess_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    # Basic cleanup adapted from data_analysis.py
    df = df.copy()
    df = df.dropna(subset=['order_id', 'customer_id', 'order_date', 'product_id'])
    df['product_name'] = df.get('product_name').fillna('Unknown')
    df['brand'] = df.get('brand').fillna('Unknown')
    df['category'] = df.get('category').fillna('Unknown')
    if 'age' in df.columns:
        df['age'] = df['age'].fillna(df['age'].median())
    else:
        df['age'] = np.nan
    df['gender'] = df.get('gender').fillna('Unknown')
    df['city'] = df.get('city').fillna('Unknown')
    df['country'] = df.get('country').fillna('Unknown')
    df['purchase_quantity'] = df.get('purchase_quantity').fillna(1)
    # compute per_product_price or fill
    if 'per_product_price' in df.columns:
        df['per_product_price'] = df['per_product_price'].fillna(df.get('subtotal_price', 0) / df['purchase_quantity'])
    else:
        df['per_product_price'] = df.get('subtotal_price', 0) / df['purchase_quantity']
    df['subtotal_price'] = df.get('subtotal_price', df['purchase_quantity'] * df['per_product_price'])
    df['review_id'] = df.get('review_id').fillna('NoReview')
    df['rating'] = df.get('rating').fillna(0)
    df['review_text'] = df.get('review_text').fillna('')

    df = df.drop_duplicates()
    df['order_date'] = pd.to_datetime(df['order_date'], errors='coerce')
    df = df.sort_values('order_date')
    numeric_cols = [c for c in ['purchase_quantity', 'per_product_price', 'subtotal_price', 'rating', 'age'] if c in df.columns]
    df[numeric_cols] = df[numeric_cols].apply(pd.to_numeric, errors='coerce')
    df['year'] = df['order_date'].dt.year
    df['month'] = df['order_date'].dt.month
    # week using isocalendar
    df['week'] = df['order_date'].dt.isocalendar().week
    df['day'] = df['order_date'].dt.day

    def get_season(month):
        if month in [12, 1, 2]:
            return 'Winter'
        elif month in [3, 4, 5]:
            return 'Spring'
        elif month in [6, 7, 8]:
            return 'Summer'
        else:
            return 'Fall'

    df['season'] = df['month'].apply(lambda m: get_season(m) if not pd.isna(m) else None)
    df['profit'] = df['subtotal_price'] - (df['per_product_price'] * df['purchase_quantity'])

    # Age group
    bins = [0, 18, 30, 40, 50, 60, 200]
    labels = ['<18', '18-30', '30-40', '40-50', '50-60', '60+']
    df['age_group'] = pd.cut(df['age'], bins=bins, labels=labels)

    # sentiment if textblob available
    if TextBlob is not None:
        df['sentiment_score'] = df['review_text'].apply(lambda t: TextBlob(t).sentiment.polarity if isinstance(t, str) and t.strip() else 0.0)
        def label_sentiment(score):
            if score > 0.1:
                return 'Positive'
            elif score < -0.1:
                return 'Negative'
            else:
                return 'Neutral'
        df['sentiment_label'] = df['sentiment_score'].apply(label_sentiment)
    else:
        df['sentiment_score'] = 0.0
        df['sentiment_label'] = 'Neutral'

    # first purchase date and customer type
    first_purchase = df.groupby('customer_id')['order_date'].min().reset_index().rename(columns={'order_date': 'first_order_date'})
    df = df.merge(first_purchase, on='customer_id', how='left')
    df['customer_type'] = np.where(df['order_date'] == df['first_order_date'], 'New', 'Repeat')

    return df


def compute_metrics(df: pd.DataFrame) -> dict:
    if df is None or df.empty:
        return {}
    metrics = {}
    metrics['total_revenue'] = float(df['subtotal_price'].sum())
    metrics['unique_customers'] = int(df['customer_id'].nunique())
    metrics['new_customers'] = int(df[df['customer_type'] == 'New']['customer_id'].nunique())
    metrics['repeat_customers'] = int(df[df['customer_type'] == 'Repeat']['customer_id'].nunique())

    # Sales trend
    try:
        weekly = df.groupby('week')['subtotal_price'].sum().reset_index().to_dict(orient='records')
        
        # Monthly aggregation with order count and other metrics
        monthly_agg = df.groupby(df['order_date'].dt.to_period('M')).agg(
            total_sales=('subtotal_price', 'sum'),
            order_count=('order_id', 'nunique'),
            total_quantity=('purchase_quantity', 'sum'),
            total_profit=('profit', 'sum')
        ).reset_index()
        monthly_agg['year_month'] = monthly_agg['order_date'].astype(str)
        
        # Calculate growth rate
        monthly_agg['growth_rate'] = monthly_agg['total_sales'].pct_change().fillna(0).mul(100).round(2)
        
        # Convert to list of dicts
        monthly = monthly_agg[['year_month', 'total_sales', 'order_count', 'total_quantity', 'total_profit', 'growth_rate']].to_dict(orient='records')
    except Exception:
        weekly = []
        monthly = []
    
    yearly = df.groupby('year')['subtotal_price'].sum().reset_index().to_dict(orient='records')
    total_sales = sum([y['subtotal_price'] for y in yearly]) if yearly else 0
    yearly_pct = []
    for y in yearly:
        pct = (y['subtotal_price'] / total_sales * 100) if total_sales else 0
        yearly_pct.append({'year': y['year'], 'percentage': pct})
    seasonal = df.groupby('season')['subtotal_price'].sum().reset_index().to_dict(orient='records')

    metrics['sales_trend'] = {
        'weekly': weekly,
        'monthly': monthly,
        'yearly': yearly,
        'yearly_percentage': yearly_pct,
        'seasonal': seasonal,
    }

    # Product performance
    prod = df.groupby(['product_id', 'product_name']).agg(
        total_revenue=('subtotal_price', 'sum'),
        total_quantity=('purchase_quantity', 'sum')
    ).reset_index()
    best_by_revenue = prod.sort_values('total_revenue', ascending=False).head(10).to_dict(orient='records')
    worst_by_revenue = prod.sort_values('total_revenue', ascending=True).head(10).to_dict(orient='records')
    best_by_quantity = prod.sort_values('total_quantity', ascending=False).head(10).to_dict(orient='records')

    category_quantity = df.groupby('category').agg(total_quantity=('purchase_quantity', 'sum')).reset_index().sort_values('total_quantity', ascending=False).to_dict(orient='records')
    avg_revenue_per_product = prod.assign(avg_revenue=lambda x: x['total_revenue'] / (x['total_quantity'].replace(0, 1))).to_dict(orient='records')
    revenue_per_category = df.groupby('category').agg(total_revenue=('subtotal_price', 'sum')).reset_index().sort_values('total_revenue', ascending=False).to_dict(orient='records')
    profit_category = df.groupby('category').agg(total_profit=('profit', 'sum')).reset_index().sort_values('total_profit', ascending=False).to_dict(orient='records')

    metrics['product_performance'] = {
        'best_by_revenue': best_by_revenue,
        'worst_by_revenue': worst_by_revenue,
        'best_by_quantity': best_by_quantity,
        'best_by_brand_category': df.groupby(['brand', 'category'])['purchase_quantity'].sum().reset_index().sort_values('purchase_quantity', ascending=False).head(10).to_dict(orient='records'),
        'avg_revenue_per_product': avg_revenue_per_product,
        'revenue_per_category': revenue_per_category,
        'profit_category': profit_category,
    }

    # Demographics
    age_dist = df['age_group'].value_counts().to_dict()
    gender_dist = df['gender'].value_counts().to_dict()
    gender_age = df.groupby(['age_group', 'gender']).size().unstack(fill_value=0).to_dict()
    sales_by_age = df.groupby('age_group')['subtotal_price'].sum().to_dict()
    sales_by_gender_age = df.groupby(['gender', 'age_group'])['subtotal_price'].sum().unstack(fill_value=0).to_dict()

    metrics['demographics'] = {
        'age_distribution': age_dist,
        'gender_distribution': gender_dist,
        'gender_by_age': gender_age,
        'sales_by_age_group': sales_by_age,
        'sales_by_gender_and_age': sales_by_gender_age,
    }

    # Geographical
    city_customers = df['city'].value_counts().to_dict()
    city_profit = df.groupby('city')['subtotal_price'].sum().to_dict()
    metrics['geographical'] = {
        'customers_by_city': city_customers,
        'profit_by_city': city_profit,
    }

    # Customer behavior
    # Items bought together: naive co-occurrence by order
    items_by_order = df.groupby('order_id')['product_id'].apply(list)
    cooccurrence = {}
    for items in items_by_order:
        for i in range(len(items)):
            for j in range(i+1, len(items)):
                pair = tuple(sorted([items[i], items[j]]))
                cooccurrence[pair] = cooccurrence.get(pair, 0) + 1
    cooccency_sorted = sorted([{'pair': list(k), 'count': v} for k, v in cooccurrence.items()], key=lambda x: x['count'], reverse=True)[:20]

    metrics['customer_behavior'] = {
        'items_bought_together': cooccency_sorted,
        'average_review_score': float(df['rating'].mean()),
        'review_by_gender': df.groupby('gender')['rating'].mean().to_dict(),
        'review_by_product': df.groupby('product_name')['rating'].mean().head(20).to_dict(),
        'review_by_category': df.groupby('category')['rating'].mean().to_dict(),
        'sentiment_counts': df['sentiment_label'].value_counts().to_dict(),
    }

    return metrics


def save_dataframe_to_db(df: pd.DataFrame, uploaded_file=None) -> dict:
    """Save rows into Customer, Product, Order, Sale tables using bulk operations.
    uploaded_file: UploadedFile instance to track source of data.
    Returns counts saved.
    """
    saved = {'customers': 0, 'products': 0, 'orders': 0, 'sales': 0}
    if df is None or df.empty:
        return saved

    # Get existing IDs to avoid duplicates - scoped to the uploaded file
    # Since we now have unique_together constraints with source_file, 
    # we can allow the same IDs across different files
    if uploaded_file:
        existing_customer_ids = set(Customer.objects.filter(source_file=uploaded_file).values_list('customer_id', flat=True))
        existing_product_ids = set(Product.objects.filter(source_file=uploaded_file).values_list('product_id', flat=True))
        existing_order_ids = set(Order.objects.filter(source_file=uploaded_file).values_list('order_id', flat=True))
    else:
        existing_customer_ids = set()
        existing_product_ids = set()
        existing_order_ids = set()

    # Bulk create customers
    customer_df = df[['customer_id', 'age', 'gender', 'city', 'country']].drop_duplicates('customer_id')
    new_customers = []
    for _, row in customer_df.iterrows():
        customer_id = str(row['customer_id'])
        if customer_id not in existing_customer_ids:
            new_customers.append(Customer(
                customer_id=customer_id,
                age=float(row.get('age')) if not pd.isna(row.get('age')) else None,
                gender=row.get('gender'),
                city=row.get('city'),
                country=row.get('country'),
                source_file=uploaded_file
            ))
            existing_customer_ids.add(customer_id)  # Add to set to avoid re-adding
    if new_customers:
        Customer.objects.bulk_create(new_customers, batch_size=1000, ignore_conflicts=True)
        saved['customers'] = len(new_customers)

    # Bulk create products
    product_df = df[['product_id', 'product_name', 'brand', 'category', 'per_product_price']].drop_duplicates('product_id')
    new_products = []
    for _, row in product_df.iterrows():
        product_id = str(row['product_id'])
        if product_id not in existing_product_ids:
            new_products.append(Product(
                product_id=product_id,
                product_name=row.get('product_name'),
                brand=row.get('brand'),
                category=row.get('category'),
                per_product_price=float(row.get('per_product_price')) if not pd.isna(row.get('per_product_price')) else None,
                source_file=uploaded_file
            ))
            existing_product_ids.add(product_id)
    if new_products:
        Product.objects.bulk_create(new_products, batch_size=1000, ignore_conflicts=True)
        saved['products'] = len(new_products)

    # Create lookup dictionaries for foreign keys - must be after bulk_create to include new records
    if uploaded_file:
        customer_lookup = {c.customer_id: c for c in Customer.objects.filter(source_file=uploaded_file).only('id', 'customer_id')}
        product_lookup = {p.product_id: p for p in Product.objects.filter(source_file=uploaded_file).only('id', 'product_id')}
    else:
        customer_lookup = {c.customer_id: c for c in Customer.objects.only('id', 'customer_id')}
        product_lookup = {p.product_id: p for p in Product.objects.only('id', 'product_id')}

    # Bulk create orders
    order_df = df[['order_id', 'customer_id', 'order_date', 'subtotal_price']].drop_duplicates('order_id')
    new_orders = []
    for _, row in order_df.iterrows():
        order_id = str(row['order_id'])
        if order_id not in existing_order_ids:
            customer_id = str(row['customer_id'])
            customer = customer_lookup.get(customer_id)
            if customer:
                new_orders.append(Order(
                    order_id=order_id,
                    customer=customer,
                    order_date=row.get('order_date'),
                    subtotal_price=float(row.get('subtotal_price')) if not pd.isna(row.get('subtotal_price')) else None,
                    source_file=uploaded_file
                ))
                existing_order_ids.add(order_id)
    if new_orders:
        Order.objects.bulk_create(new_orders, batch_size=1000, ignore_conflicts=True)
        saved['orders'] = len(new_orders)

    # Create order lookup - must be after bulk_create to include new records
    if uploaded_file:
        order_lookup = {o.order_id: o for o in Order.objects.filter(source_file=uploaded_file).only('id', 'order_id')}
    else:
        order_lookup = {o.order_id: o for o in Order.objects.only('id', 'order_id')}

    # Bulk create sales - use ignore_conflicts with unique_together constraint
    new_sales = []
    for _, row in df.iterrows():
        order_id = str(row['order_id'])
        product_id = str(row['product_id'])
        
        order = order_lookup.get(order_id)
        product = product_lookup.get(product_id)
        
        if order and product:
            new_sales.append(Sale(
                order=order,
                product=product,
                purchase_quantity=int(row.get('purchase_quantity', 1)),
                per_product_price=float(row.get('per_product_price')) if not pd.isna(row.get('per_product_price')) else None,
                subtotal_price=float(row.get('subtotal_price')) if not pd.isna(row.get('subtotal_price')) else None,
                rating=float(row.get('rating')) if not pd.isna(row.get('rating')) else None,
                review_text=row.get('review_text'),
                profit=float(row.get('profit')) if not pd.isna(row.get('profit')) else None,
                source_file=uploaded_file
            ))
    if new_sales:
        Sale.objects.bulk_create(new_sales, batch_size=1000, ignore_conflicts=True)
        saved['sales'] = len(new_sales)

    return saved


def load_sarima_model(path=None):
    path = path or os.path.join(settings.BASE_DIR, 'dash_analytics', 'sarima_model.pkl')
    if not os.path.exists(path):
        return None
    try:
        model = joblib.load(path)
        return model
    except Exception:
        try:
            import pickle
            with open(path, 'rb') as f:
                return pickle.load(f)
        except Exception:
            return None


def load_gb_model(path=None):
    path = path or os.path.join(settings.BASE_DIR, 'dash_analytics', 'gradient_boosting.pkl')
    if not os.path.exists(path):
        return None
    try:
        model = joblib.load(path)
        return model
    except Exception:
        try:
            import pickle
            with open(path, 'rb') as f:
                return pickle.load(f)
        except Exception:
            return None


def forecast_next_month_sales(model, history_series):
    """Given a loaded sarima model and historical time series (pd.Series indexed by period), forecast next month total sales."""
    if model is None:
        return None
    try:
        # many SARIMA pickles include methods like predict/forecast
        pred = model.forecast(steps=1)
        return float(pred[0]) if hasattr(pred, '__len__') else float(pred)
    except Exception:
        try:
            # fallback to sklearn-like predict
            pred = model.predict([[len(history_series)]])
            return float(pred[0])
        except Exception:
            return None


def predict_top_product(model, X_features):
    if model is None:
        return None
    try:
        pred = model.predict(X_features)
        return pred
    except Exception:
        return None
