from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.db.models import Count, Sum, Avg, F
import pandas as pd
import numpy as np
from . import data_processor
from .models import UploadedFile, Customer, Product, Order, Sale
import io
import hashlib
from django.views.decorators.http import require_GET


def index(request):
    """
    Landing page view - shows sign-in/sign-up options
    """
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'core/index.html')


def signin(request):
    """
    Sign-in page view
    """
    if request.user.is_authenticated:
        return redirect('dashboard')
        
    if request.method == 'POST':
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'Welcome back, {user.username}!')
            return redirect('dashboard')
        else:
            messages.error(request, 'Invalid username or password.')
    else:
        form = AuthenticationForm()
    
    return render(request, 'core/signin.html', {'form': form})


def signup(request):
    """
    Sign-up page view
    """
    if request.user.is_authenticated:
        return redirect('dashboard')
        
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Account created successfully! Welcome, {user.username}!')
            return redirect('dashboard')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = UserCreationForm()
    
    return render(request, 'core/signup.html', {'form': form})


@login_required
def logout_view(request):
    """
    Logout view
    """
    logout(request)
    messages.success(request, 'You have been logged out successfully.')
    return redirect('index')


@login_required
def dashboard(request):
    """
    Main dashboard view - shows after login with sidebar
    """
    # Get file filter from request
    file_id = request.GET.get('file_id', 'all')
    
    # Get user's uploaded files
    user_files = UploadedFile.objects.filter(uploaded_by=request.user).values_list('id', flat=True)
    
    # Check if we have any data uploaded
    if file_id != 'all':
        # Verify the file belongs to the current user
        if user_files and int(file_id) not in user_files:
            # Redirect to dashboard without file filter
            return redirect('dashboard')
        has_data = Sale.objects.filter(source_file_id=file_id).exists()
    else:
        # Show only data from user's files
        has_data = Sale.objects.filter(source_file_id__in=user_files).exists() if user_files else False
    
    if has_data:
        # Get real-time metrics from database
        # Base query
        if file_id != 'all':
            customer_query = Customer.objects.filter(source_file_id=file_id)
            product_query = Product.objects.filter(source_file_id=file_id)
            order_query = Order.objects.filter(source_file_id=file_id)
            sale_query = Sale.objects.filter(source_file_id=file_id)
        else:
            # Show only data from user's files
            customer_query = Customer.objects.filter(source_file_id__in=user_files)
            product_query = Product.objects.filter(source_file_id__in=user_files)
            order_query = Order.objects.filter(source_file_id__in=user_files)
            sale_query = Sale.objects.filter(source_file_id__in=user_files)
        
        # Total unique customers
        unique_customers = customer_query.count()
        
        # Total products
        total_products = product_query.count()
        
        # Total orders
        total_orders = order_query.count()
        
        # Total revenue
        total_revenue = sale_query.aggregate(
            total=Sum(F('purchase_quantity') * F('per_product_price'))
        )['total'] or 0
        
        context = {
            'title': 'Dashboard',
            'active_page': 'dashboard',
            'has_data': has_data,
            'unique_customers': unique_customers,
            'total_products': total_products,
            'total_orders': total_orders,
            'total_revenue': total_revenue,
        }
    else:
        context = {
            'title': 'Dashboard',
            'active_page': 'dashboard',
            'has_data': False,
        }
    
    return render(request, 'core/dashboard.html', context)


@login_required
def sales_trend(request):
    """
    Sales analytics view
    """
    context = {
        'title': 'Sales Analytics',
        'active_page': 'sales_trend',
    }
    return render(request, 'core/sales_trend.html', context)


@login_required
def customer_behavior(request):
    """
    Customer analytics view
    """
    context = {
        'title': 'Customer Analytics',
        'active_page': 'customer_behavior',
    }
    return render(request, 'core/customer_behavior.html', context)


@login_required
def product_performance(request):
    """
    Product analytics view
    """
    context = {
        'title': 'Product Analytics',
        'active_page': 'product_performance',
    }
    return render(request, 'core/product_performance.html', context)


@login_required
def geographical_insights(request):
    """
    Geographical analytics view
    """
    context = {
        'title': 'Geographical Analytics',
        'active_page': 'geographical_insights',
    }
    return render(request, 'core/geographical_insights.html', context)


@login_required
def prediction(request):
    """
    Predictions analytics view
    """
    context = {
        'title': 'Predictive Analytics',
        'active_page': 'prediction',
    }
    return render(request, 'core/prediction.html', context)


@login_required
def demographics(request):
    """
    Demographics analytics view
    """
    context = {
        'title': 'Demographics',
        'active_page': 'demographics',
    }
    return render(request, 'core/demographics.html', context)


@login_required
def data_upload(request):
    """
    Data upload view for CSV/Excel file uploads
    """
    context = {
        'title': 'Data Upload',
        'active_page': 'data_upload'
    }
    
    # Helper to check if request is AJAX (case-insensitive)
    def is_ajax():
        return request.headers.get('X-Requested-With', '').lower() == 'xmlhttprequest'

    if request.method == 'POST':
        try:
            # Expect a file input named 'file'
            upload = request.FILES.get('file')
            if not upload:
                # Return JSON for AJAX uploads, otherwise render template with message
                if is_ajax():
                    return JsonResponse({'error': 'No file uploaded.'}, status=400)
                from django.contrib import messages
                messages.error(request, 'No file uploaded.')
                return render(request, 'core/data_upload.html', context)

            # Read into pandas
            try:
                content = upload.read()
                
                # Check for duplicate file using hash - only for the current user
                file_hash = hashlib.sha256(content).hexdigest()
                existing_upload = UploadedFile.objects.filter(
                    file_hash=file_hash,
                    uploaded_by=request.user
                ).first()
                if existing_upload:
                    error_msg = f'You have already uploaded this file on {existing_upload.uploaded_at.strftime("%Y-%m-%d %H:%M")}'
                    if is_ajax():
                        return JsonResponse({'error': error_msg}, status=409)
                    messages.error(request, error_msg)
                    return render(request, 'core/data_upload.html', context)
                
                # try CSV first
                df = pd.read_csv(io.BytesIO(content))
            except Exception:
                try:
                    df = pd.read_excel(io.BytesIO(content))
                except Exception:
                    if is_ajax():
                        return JsonResponse({'error': 'Uploaded file is not a valid CSV or Excel file.'}, status=400)
                    from django.contrib import messages
                    messages.error(request, 'Uploaded file is not a valid CSV or Excel file.')
                    return render(request, 'core/data_upload.html', context)

            # Preprocess
            df_clean = data_processor.preprocess_dataframe(df)

            # Compute metrics
            metrics = data_processor.compute_metrics(df_clean)

            # Predictions: forecast next month sales using sarima and predict top products using gradient boosting
            try:
                sarima = data_processor.load_sarima_model()
                # prepare monthly history
                monthly_series = df_clean.groupby(df_clean['order_date'].dt.to_period('M'))['subtotal_price'].sum()
                next_month = data_processor.forecast_next_month_sales(sarima, monthly_series)
                metrics.setdefault('predictions', {})['next_month_sales'] = next_month
            except Exception:
                metrics.setdefault('predictions', {})['next_month_sales'] = None

            try:
                gb = data_processor.load_gb_model()
                # Build simple product-level features as fallback
                prod_feat = df_clean.groupby(['product_id', 'product_name']).agg(total_revenue=('subtotal_price', 'sum'), total_quantity=('purchase_quantity', 'sum')).reset_index()
                top_product_pred = None
                if gb is not None:
                    # Attempt to call predict or predict_proba
                    features = prod_feat[['total_revenue', 'total_quantity']].fillna(0)
                    try:
                        scores = None
                        if hasattr(gb, 'predict_proba'):
                            scores = gb.predict_proba(features)[:, -1]
                        else:
                            scores = gb.predict(features)
                        prod_feat['score'] = scores
                        top_product_pred = prod_feat.sort_values('score', ascending=False).head(1).to_dict(orient='records')[0]
                    except Exception:
                        top_product_pred = prod_feat.sort_values('total_revenue', ascending=False).head(1).to_dict(orient='records')[0]
                else:
                    top_product_pred = prod_feat.sort_values('total_revenue', ascending=False).head(1).to_dict(orient='records')[0]
                metrics.setdefault('predictions', {})['top_product'] = top_product_pred
            except Exception:
                metrics.setdefault('predictions', {})['top_product'] = None
            # Track the uploaded file first
            uploaded_file = UploadedFile.objects.create(
                uploaded_by=request.user,
                file_name=upload.name,
                file_hash=file_hash,
                file_size=len(content),
                records_processed=0  # Will be updated after save
            )
            
            # Save raw rows to DB (customers, products, orders, sales) with source file tracking
            saved_counts = data_processor.save_dataframe_to_db(df_clean, uploaded_file)
            
            # Update records processed count
            uploaded_file.records_processed = saved_counts.get('sales', 0)
            uploaded_file.save()

            # If this was an AJAX/fetch upload, return JSON so the frontend JS can process it
            if is_ajax():
                return JsonResponse({'message': 'File processed successfully', 'successful_records': saved_counts.get('sales', 0), 'saved_counts': saved_counts})

            from django.contrib import messages
            messages.success(request, f'File processed. Saved: {saved_counts}')
            return render(request, 'core/data_upload.html', {**context, 'metrics': metrics, 'saved_counts': saved_counts})
        except Exception as e:
            # Catch any processing errors and return JSON for AJAX
            import traceback
            error_msg = str(e)
            traceback.print_exc()
            if is_ajax():
                return JsonResponse({'error': f'Error processing file: {error_msg}'}, status=500)
            from django.contrib import messages
            messages.error(request, f'Error processing file: {error_msg}')
            return render(request, 'core/data_upload.html', context)

    return render(request, 'core/data_upload.html', context)



@login_required
@require_GET
def analytics_sales_trend(request):
    """Return a list of time-period buckets for sales trend charts.
    This endpoint mirrors the frontend's expected shape for charts.
    """
    from django.db.models import Sum, Count, F
    from django.db.models.functions import TruncMonth
    from datetime import datetime
    
    # Import models
    from .models import Sale, Order
    
    # Get file filter parameter
    file_id = request.GET.get('file_id', 'all')
    
    # Debug logging
    print(f"[SALES_TREND] Received request with file_id: {file_id}")
    
    # Get user's uploaded files
    user_files = UploadedFile.objects.filter(uploaded_by=request.user).values_list('id', flat=True)
    
    # Set up queries based on file filter
    if file_id != 'all':
        # Verify the file belongs to the current user
        if int(file_id) not in user_files:
            return JsonResponse({'error': 'Access denied to the selected file.'}, status=403)
        sale_query = Sale.objects.filter(source_file_id=file_id)
        print(f"[SALES_TREND] Filtering by file_id={file_id}, found {sale_query.count()} sales records")
        if not sale_query.exists():
            return JsonResponse({'error': 'No data available for the selected file.'}, status=404)
    else:
        # Show only data from user's files
        sale_query = Sale.objects.filter(source_file_id__in=user_files)
        print(f"[SALES_TREND] Using user's files, found {sale_query.count()} sales records")
        if not sale_query.exists():
            return JsonResponse({'error': 'No data available. Please upload a CSV file first.'}, status=404)

    # Get date range filters from request
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    
    # Build query with date filters
    sales_qs = sale_query.select_related('order')
    
    if date_from:
        try:
            date_from_obj = datetime.strptime(date_from, '%Y-%m-%d').date()
            sales_qs = sales_qs.filter(order__order_date__gte=date_from_obj)
            print(f"[SALES_TREND] Filtering from date: {date_from_obj}")
        except ValueError:
            pass
    
    if date_to:
        try:
            date_to_obj = datetime.strptime(date_to, '%Y-%m-%d').date()
            sales_qs = sales_qs.filter(order__order_date__lte=date_to_obj)
            print(f"[SALES_TREND] Filtering to date: {date_to_obj}")
        except ValueError:
            pass
    
    # Check if we still have data after date filtering
    print(f"[SALES_TREND] After date filtering: {sales_qs.count()} records")
    
    if not sales_qs.exists():
        # Get the actual date range of the data
        first_sale = sale_query.select_related('order').order_by('order__order_date').first()
        last_sale = sale_query.select_related('order').order_by('-order__order_date').first()
        
        if first_sale and last_sale:
            data_range = f"Data available from {first_sale.order.order_date} to {last_sale.order.order_date}"
            return JsonResponse({
                'error': f'No data found for the selected date range ({date_from} to {date_to}). {data_range}'
            }, status=404)
        else:
            return JsonResponse({'error': 'No data found for the selected date range.'}, status=404)
    
    # Group by month and aggregate
    monthly_data = sales_qs.annotate(
        month=TruncMonth('order__order_date')
    ).values('month').annotate(
        total_sales=Sum(F('purchase_quantity') * F('per_product_price')),
        order_count=Count('order_id', distinct=True),
        total_profit=Sum('profit'),
        total_quantity=Sum('purchase_quantity')
    ).order_by('month')
    
    if not monthly_data:
        return JsonResponse({'error': 'No data found for the selected date range.'}, status=404)
    
    # Get sales by category (using the same date filtered queryset)
    category_sales = sales_qs.select_related('product').values('product__category').annotate(
        total_revenue=Sum(F('purchase_quantity') * F('per_product_price'))
    ).order_by('-total_revenue')
    
    category_sales_dict = {
        item['product__category'] or 'Unknown': float(item['total_revenue'] or 0)
        for item in category_sales
    }
    
    # Get sales by region (using customer's city through order relationship)
    region_sales = sales_qs.select_related('order__customer').values('order__customer__city').annotate(
        total_profit=Sum('profit')
    ).order_by('-total_profit')
    
    region_sales_dict = {
        item['order__customer__city'] or 'Unknown': float(item['total_profit'] or 0)
        for item in region_sales
    }
    
    # Calculate growth rates and format response
    items = []
    prev_sales = None
    
    for entry in monthly_data:
        if entry['month'] is None:
            continue
            
        total_sales = float(entry['total_sales'] or 0)
        
        # Calculate growth rate
        if prev_sales is not None and prev_sales > 0:
            growth_rate = ((total_sales - prev_sales) / prev_sales) * 100
        else:
            growth_rate = 0
        
        items.append({
            'period': entry['month'].strftime('%Y-%m'),
            'total_sales': total_sales,
            'order_count': int(entry['order_count'] or 0),
            'total_profit': float(entry['total_profit'] or 0),
            'total_quantity': int(entry['total_quantity'] or 0),
            'growth_rate': round(growth_rate, 2),
            'category_sales': category_sales_dict,
            'region_sales': region_sales_dict,
        })
        
        prev_sales = total_sales
    
    if not items:
        return JsonResponse({'error': 'No data found for the selected date range.'}, status=404)

    return JsonResponse(items, safe=False)


def analytics_demographics(request):
    """Return demographics data for charts."""
    from django.db.models import Count, Sum, F, Q
    from collections import defaultdict
    
    # Import models
    from .models import Customer, Sale
    
    # Get file filter parameter
    file_id = request.GET.get('file_id', 'all')
    
    # Get user's uploaded files
    user_files = UploadedFile.objects.filter(uploaded_by=request.user).values_list('id', flat=True)
    
    # Set up queries based on file filter
    if file_id != 'all':
        # Verify the file belongs to the current user
        if int(file_id) not in user_files:
            return JsonResponse({'error': 'Access denied to the selected file.'}, status=403)
        customer_query = Customer.objects.filter(source_file_id=file_id)
        sale_query = Sale.objects.filter(source_file_id=file_id)
        if not customer_query.exists():
            return JsonResponse({'error': 'No data available for the selected file.'}, status=404)
    else:
        # Show only data from user's files
        customer_query = Customer.objects.filter(source_file_id__in=user_files)
        sale_query = Sale.objects.filter(source_file_id__in=user_files)
        if not customer_query.exists():
            return JsonResponse({'error': 'No data available. Please upload a CSV file first.'}, status=404)
    
    # 1. Age Distribution
    age_distribution = customer_query.values('age').annotate(count=Count('customer_id'))
    age_dist_dict = defaultdict(int)
    for entry in age_distribution:
        age = entry['age']
        if age:
            # Group ages into ranges
            if age < 18:
                age_group = 'Under 18'
            elif age < 25:
                age_group = '18-24'
            elif age < 35:
                age_group = '25-34'
            elif age < 45:
                age_group = '35-44'
            elif age < 55:
                age_group = '45-54'
            elif age < 65:
                age_group = '55-64'
            else:
                age_group = '65+'
            age_dist_dict[age_group] += entry['count']
    
    age_dist_formatted = {
        'labels': list(age_dist_dict.keys()),
        'values': list(age_dist_dict.values())
    }
    
    # 2. Gender Distribution
    gender_distribution = customer_query.values('gender').annotate(count=Count('customer_id'))
    total_male = 0
    total_female = 0
    for entry in gender_distribution:
        gender = (entry['gender'] or '').lower()
        if gender in ['male', 'm']:
            total_male += entry['count']
        elif gender in ['female', 'f']:
            total_female += entry['count']
    
    gender_dist_formatted = {
        'male': total_male,
        'female': total_female
    }
    
    # 3. Gender by Age Distribution
    gender_age_data = customer_query.exclude(age__isnull=True).exclude(gender__isnull=True)
    
    male_by_age = defaultdict(int)
    female_by_age = defaultdict(int)
    
    for customer in gender_age_data:
        age = customer.age
        gender = (customer.gender or '').lower()
        
        # Group ages
        if age < 18:
            age_group = 'Under 18'
        elif age < 25:
            age_group = '18-24'
        elif age < 35:
            age_group = '25-34'
        elif age < 45:
            age_group = '35-44'
        elif age < 55:
            age_group = '45-54'
        elif age < 65:
            age_group = '55-64'
        else:
            age_group = '65+'
        
        if gender in ['male', 'm']:
            male_by_age[age_group] += 1
        elif gender in ['female', 'f']:
            female_by_age[age_group] += 1
    
    age_groups_list = ['Under 18', '18-24', '25-34', '35-44', '45-54', '55-64', '65+']
    
    gender_age_formatted = {
        'age_groups': age_groups_list,
        'male': [male_by_age.get(ag, 0) for ag in age_groups_list],
        'female': [female_by_age.get(ag, 0) for ag in age_groups_list]
    }
    
    # 4. Sales by Age Group
    sales_by_age = defaultdict(float)
    
    customers_with_sales = sale_query.select_related('order__customer').exclude(
        order__customer__age__isnull=True
    )
    
    for sale in customers_with_sales:
        age = sale.order.customer.age
        if age:
            # Group ages
            if age < 18:
                age_group = 'Under 18'
            elif age < 25:
                age_group = '18-24'
            elif age < 35:
                age_group = '25-34'
            elif age < 45:
                age_group = '35-44'
            elif age < 55:
                age_group = '45-54'
            elif age < 65:
                age_group = '55-64'
            else:
                age_group = '65+'
            
            sales_by_age[age_group] += float(sale.purchase_quantity * sale.per_product_price)
    
    age_sales_formatted = {
        'age_groups': age_groups_list,
        'sales': [sales_by_age.get(ag, 0) for ag in age_groups_list]
    }
    
    # 5. Sales by Gender and Age
    male_sales = defaultdict(float)
    female_sales = defaultdict(float)
    
    for sale in customers_with_sales:
        customer = sale.order.customer
        age = customer.age
        gender = (customer.gender or '').lower()
        
        if age and gender:
            # Group ages
            if age < 18:
                age_group = 'Under 18'
            elif age < 25:
                age_group = '18-24'
            elif age < 35:
                age_group = '25-34'
            elif age < 45:
                age_group = '35-44'
            elif age < 55:
                age_group = '45-54'
            elif age < 65:
                age_group = '55-64'
            else:
                age_group = '65+'
            
            sales_amount = float(sale.purchase_quantity * sale.per_product_price)
            
            if gender in ['male', 'm']:
                male_sales[age_group] += sales_amount
            elif gender in ['female', 'f']:
                female_sales[age_group] += sales_amount
    
    gender_age_sales_formatted = {
        'age_groups': age_groups_list,
        'male_sales': [male_sales.get(ag, 0) for ag in age_groups_list],
        'female_sales': [female_sales.get(ag, 0) for ag in age_groups_list]
    }
    
    # 6. Detailed Demographics Table
    detailed_demographics = []
    for age_group in age_groups_list:
        detailed_demographics.append({
            'age_group': age_group,
            'male_count': male_by_age.get(age_group, 0),
            'female_count': female_by_age.get(age_group, 0),
            'male_sales': male_sales.get(age_group, 0),
            'female_sales': female_sales.get(age_group, 0),
            'total_sales': sales_by_age.get(age_group, 0)
        })
    
    # Calculate additional metrics
    gender_ratio = total_male / total_female if total_female > 0 else 0
    
    # Find most active age group (by customer count)
    most_active_age = max(age_dist_dict.items(), key=lambda x: x[1])[0] if age_dist_dict else 'Unknown'
    
    # Calculate average age
    age_data = customer_query.exclude(age__isnull=True).values_list('age', flat=True)
    average_age = sum(age_data) / len(age_data) if age_data else 0
    
    response_data = {
        'age_distribution': age_dist_formatted,
        'gender_distribution': gender_dist_formatted,
        'gender_age_distribution': gender_age_formatted,
        'age_sales': age_sales_formatted,
        'gender_age_sales': gender_age_sales_formatted,
        'detailed_demographics': detailed_demographics,
        'gender_ratio': gender_ratio,
        'most_active_age_group': most_active_age,
        'average_age': average_age
    }
    
    return JsonResponse(response_data)


@login_required
def profile(request):
    """
    User profile view
    """
    if request.method == 'POST':
        # Handle theme toggle
        if 'theme' in request.POST:
            new_theme = request.POST.get('theme', 'light')
            request.session['theme'] = new_theme
            messages.info(request, f"Theme changed to {new_theme} mode.")
    
    # Get user theme preference
    theme = request.session.get('theme', 'light')
    
    context = {
        'title': 'Profile',
        'active_page': 'profile',
        'theme': theme
    }
    return render(request, 'core/profile.html', context)


# API endpoints for mock data (frontend-only)
@login_required
def geographical_data_api(request):
    """
    Geographical data API for maps and charts
    Returns formatted data for city customers, city profit, and world map
    """
    from django.db.models import Count, Sum, F
    from collections import defaultdict
    
    # Import models
    from .models import Customer, Sale
    
    # Get file filter parameter
    file_id = request.GET.get('file_id', 'all')
    
    # Debug logging
    print(f"[GEOGRAPHICAL] Request from user: {request.user.username}, file_id: {file_id}")
    
    # Get user's uploaded files
    user_files = UploadedFile.objects.filter(uploaded_by=request.user).values_list('id', flat=True)
    print(f"[GEOGRAPHICAL] User has {len(user_files)} uploaded files: {list(user_files)}")
    
    # Set up queries based on file filter
    if file_id != 'all':
        # Verify the file belongs to the current user
        if int(file_id) not in user_files:
            return JsonResponse({'error': 'Access denied to the selected file.'}, status=403)
        customer_query = Customer.objects.filter(source_file_id=file_id)
        sale_query = Sale.objects.filter(source_file_id=file_id)
    else:
        # Show only data from user's files
        customer_query = Customer.objects.filter(source_file_id__in=user_files)
        sale_query = Sale.objects.filter(source_file_id__in=user_files)
    
    print(f"[GEOGRAPHICAL] Found {customer_query.count()} customers, {sale_query.count()} sales")
    
    # Check if we have any data at all
    if not customer_query.exists() and not sale_query.exists():
        print("[GEOGRAPHICAL] No data found, returning 404")
        return JsonResponse({'error': 'No data available. Please upload a CSV file first.'}, status=404)
    
    # Get customers by city
    customers_by_city_data = customer_query.values('city').annotate(
        count=Count('customer_id')
    ).order_by('-count')
    
    print(f"[GEOGRAPHICAL] Customers by city query result: {list(customers_by_city_data[:5])}")
    
    customers_by_city = {
        item['city'] or 'Unknown': item['count']
        for item in customers_by_city_data
    }
    
    print(f"[GEOGRAPHICAL] Customers by city dict: {dict(list(customers_by_city.items())[:5])}")
    
    # Get profit by city (through customer relationship)
    # Use subtotal_price * profit margin as fallback if profit field is NULL
    profit_by_city_data = sale_query.select_related('order__customer').values(
        'order__customer__city'
    ).annotate(
        total_profit=Sum('profit')
    ).order_by('-total_profit')
    
    print(f"[GEOGRAPHICAL] Profit by city query result: {list(profit_by_city_data[:5])}")
    
    profit_by_city = {}
    for item in profit_by_city_data:
        city = item['order__customer__city'] or 'Unknown'
        profit_value = item['total_profit']
        if profit_value is not None:
            profit_by_city[city] = float(profit_value)
    
    print(f"[GEOGRAPHICAL] Profit by city dict: {dict(list(profit_by_city.items())[:5])}")
    
    # If no profit data, calculate from subtotal_price as fallback
    if not profit_by_city:
        revenue_by_city_data = sale_query.select_related('order__customer').values(
            'order__customer__city'
        ).annotate(
            total_revenue=Sum(F('purchase_quantity') * F('per_product_price'))
        ).order_by('-total_revenue')
        
        for item in revenue_by_city_data:
            city = item['order__customer__city'] or 'Unknown'
            revenue = item['total_revenue']
            if revenue:
                # Use revenue as proxy for profit (assuming 20% margin)
                profit_by_city[city] = float(revenue) * 0.2
    
    # Sort cities by customer count
    sorted_cities_by_customers = sorted(customers_by_city.items(), key=lambda x: x[1], reverse=True)
    
    # Sort cities by profit (highest to lowest)
    sorted_cities_by_profit = sorted(profit_by_city.items(), key=lambda x: x[1], reverse=True)
    
    # Separate cities with negative profit (actual losses)
    cities_with_loss = [(city, profit) for city, profit in profit_by_city.items() if profit < 0]
    cities_with_loss_sorted = sorted(cities_with_loss, key=lambda x: x[1])  # Sort by highest loss (most negative)
    
    # For loss chart: if we have actual losses, use them; otherwise use bottom cities excluding top 10
    if cities_with_loss_sorted:
        loss_data = cities_with_loss_sorted[:10]
    else:
        # Use bottom 10 cities by profit, but exclude the top 10 to avoid duplication
        if len(sorted_cities_by_profit) > 10:
            # Get cities that are not in the top 10
            bottom_cities = sorted_cities_by_profit[10:]  # Skip top 10
            # Get the 10 lowest from the remaining cities
            loss_data = bottom_cities[-10:][::-1] if bottom_cities else []
        else:
            # If we have 10 or fewer cities total, no loss data to show
            loss_data = []
    
    # Get profit by country for world map (aggregate city data by country)
    profit_by_country_data = sale_query.select_related('order__customer').values(
        'order__customer__country'
    ).annotate(
        total_profit=Sum('profit')
    ).order_by('-total_profit')
    
    profit_by_country = {}
    for item in profit_by_country_data:
        country = item['order__customer__country']
        if country:  # Exclude None/Unknown countries
            profit_value = item['total_profit']
            if profit_value is not None:
                profit_by_country[country] = float(profit_value)
    
    # If no profit data, calculate from revenue as fallback
    if not profit_by_country:
        revenue_by_country_data = sale_query.select_related('order__customer').values(
            'order__customer__country'
        ).annotate(
            total_revenue=Sum(F('purchase_quantity') * F('per_product_price'))
        ).order_by('-total_revenue')
        
        for item in revenue_by_country_data:
            country = item['order__customer__country']
            if country:
                revenue = item['total_revenue']
                if revenue:
                    # Use revenue as proxy for profit (assuming 20% margin)
                    profit_by_country[country] = float(revenue) * 0.2
    
    # Prepare response data
    response_data = {
        'cityCustomers': {
            'top': {
                'labels': [city for city, _ in sorted_cities_by_customers[:10]],
                'data': [count for _, count in sorted_cities_by_customers[:10]]
            },
            'bottom': {
                'labels': [city for city, _ in sorted_cities_by_customers[-10:]],
                'data': [count for _, count in sorted_cities_by_customers[-10:]]
            }
        },
        'cityProfit': {
            'profit': {
                'labels': [city for city, _ in sorted_cities_by_profit[:10]],
                'data': [profit for _, profit in sorted_cities_by_profit[:10]]
            },
            'loss': {
                'labels': [city for city, profit in loss_data],
                'data': [abs(profit) for _, profit in loss_data]  # Use absolute values for display
            }
        },
        'mapData': profit_by_country  # Country-level data for world map
    }
    
    print(f"[GEOGRAPHICAL] Returning data - Cities: {len(sorted_cities_by_customers)}, Countries: {len(profit_by_country)}")
    return JsonResponse(response_data)


def analytics_predictions(request):
    """
    Predictions API using simple statistical forecasting for filtered data
    Returns 30-day and 365-day forecasts based on historical trends
    """
    import os
    import joblib
    import pandas as pd
    import numpy as np
    from datetime import timedelta
    from django.db.models import Sum, Avg, Count, F
    from django.utils import timezone
    from django.conf import settings
    
    # Import models
    from .models import Order, Sale
    
    # Get file filter parameter
    file_id = request.GET.get('file_id', 'all')
    
    # Debug logging
    print(f"[PREDICTIONS] Received request with file_id: {file_id}")
    
    # Get user's uploaded files
    user_files = UploadedFile.objects.filter(uploaded_by=request.user).values_list('id', flat=True)
    
    # Check if we have sales data and set up query
    if file_id != 'all':
        # Verify the file belongs to the current user
        if int(file_id) not in user_files:
            return JsonResponse({'error': 'Access denied to the selected file.'}, status=403)
        sale_query = Sale.objects.filter(source_file_id=file_id)
        print(f"[PREDICTIONS] Filtering by file_id={file_id}, found {sale_query.count()} sales records")
        if not sale_query.exists():
            return JsonResponse({'error': 'No data available for the selected file.'}, status=404)
    else:
        # Show only data from user's files
        sale_query = Sale.objects.filter(source_file_id__in=user_files)
        print(f"[PREDICTIONS] Using user's files, found {sale_query.count()} sales records")
        if not sale_query.exists():
            return JsonResponse({'error': 'No data available. Please upload a CSV file first.'}, status=404)
    
    try:
        # Get daily sales data from database
        sales_data = sale_query.select_related('order').values(
            'order__order_date'
        ).annotate(
            daily_total=Sum(F('purchase_quantity') * F('per_product_price'))
        ).order_by('order__order_date')
        
        if not sales_data:
            return JsonResponse({'error': 'No sales data available for forecasting.'}, status=404)
        
        # Create daily sales series
        df = pd.DataFrame(list(sales_data))
        df['order__order_date'] = pd.to_datetime(df['order__order_date'])
        df = df.set_index('order__order_date')
        daily_sales = df['daily_total']
        
        # Debug: Show date range
        print(f"[PREDICTIONS] Raw data date range: {df.index.min()} to {df.index.max()}")
        
        # Ensure daily frequency
        daily_sales = daily_sales.resample('D').sum().fillna(0)
        
        # Debug: Show resampled date range
        print(f"[PREDICTIONS] Resampled data date range: {daily_sales.index.min()} to {daily_sales.index.max()}")
        print(f"[PREDICTIONS] Total days in dataset: {len(daily_sales)}")
        
        if len(daily_sales) < 7:
            return JsonResponse({'error': 'Not enough historical data for forecasting. Need at least 7 days.'}, status=404)
        
        # Calculate simple moving average for trend
        window_size = min(30, len(daily_sales) // 2)  # Use 30 days or half the data
        moving_avg = daily_sales.rolling(window=window_size, min_periods=1).mean()
        trend = moving_avg.iloc[-1]  # Latest trend value
        
        # Calculate growth rate from recent data
        recent_period = min(30, len(daily_sales) // 2)
        recent_sales = daily_sales.iloc[-recent_period:]
        older_sales = daily_sales.iloc[-(recent_period*2):-recent_period] if len(daily_sales) >= recent_period*2 else daily_sales.iloc[:recent_period]
        
        recent_avg = recent_sales.mean()
        older_avg = older_sales.mean() if len(older_sales) > 0 else recent_avg
        growth_rate = (recent_avg - older_avg) / older_avg if older_avg > 0 else 0
        
        # Cap growth rate to reasonable bounds
        growth_rate = max(min(growth_rate, 0.1), -0.1)  # Between -10% and +10%
        
        # Get the last date in the data
        last_date = daily_sales.index[-1]
        
        # Debug logging
        print(f"[PREDICTIONS] Last date in data: {last_date}, forecasting from: {last_date + timedelta(days=1)}")
        print(f"[PREDICTIONS] Last date type: {type(last_date)}, value: {last_date}")
        
        # Generate 30-day forecast using trend with growth
        forecast_30_days = []
        for i in range(30):
            date = last_date + timedelta(days=i+1)
            # Apply growth rate gradually
            predicted_value = trend * (1 + growth_rate * (i / 30))
            # Add some variance for confidence interval (±20%)
            lower_bound = predicted_value * 0.8
            upper_bound = predicted_value * 1.2
            
            forecast_30_days.append({
                'prediction_period': date.strftime('%Y-%m-%d'),
                'predicted_value': f'${predicted_value:,.2f}',
                'predicted_sales': float(predicted_value),
                'lower_bound': float(lower_bound),
                'upper_bound': float(upper_bound),
                'details': {
                    'confidence_interval': f"${lower_bound:,.2f} - ${upper_bound:,.2f}"
                }
            })
        
        # Debug: Show first and last forecast dates
        if forecast_30_days:
            print(f"[PREDICTIONS] First forecast date: {forecast_30_days[0]['prediction_period']}")
            print(f"[PREDICTIONS] Last forecast date: {forecast_30_days[-1]['prediction_period']}")
        
        # Generate 365-day forecast aggregated by month
        forecast_12_months = []
        # Start from the next month after the last data date
        # Convert pandas timestamp to python datetime
        last_date_dt = last_date.to_pydatetime() if hasattr(last_date, 'to_pydatetime') else last_date
        current_date = last_date_dt + timedelta(days=1)
        
        # Get starting month and year
        start_year = current_date.year
        start_month = current_date.month
        
        for month_offset in range(12):
            # Calculate the month for this forecast
            forecast_month = start_month + month_offset
            forecast_year = start_year
            
            # Handle year rollover
            while forecast_month > 12:
                forecast_month -= 12
                forecast_year += 1
            
            # Create date for this month
            from datetime import datetime
            month_start = datetime(forecast_year, forecast_month, 1)
            
            # Calculate monthly sales forecast
            month_sales = 0
            for day in range(30):
                day_offset = 30 * month_offset + day
                predicted_value = trend * (1 + growth_rate * (day_offset / 365))
                month_sales += predicted_value
            
            forecast_12_months.append({
                'prediction_period': month_start.strftime('%Y-%m'),
                'predicted_value': f'${month_sales:,.2f}',
                'predicted_sales': float(month_sales),
                'details': {
                    'period_type': 'monthly',
                    'days_in_forecast': 30
                }
            })
        
        # Debug: Show monthly forecast range
        if forecast_12_months:
            print(f"[PREDICTIONS] First month forecast: {forecast_12_months[0]['prediction_period']}")
            print(f"[PREDICTIONS] Last month forecast: {forecast_12_months[-1]['prediction_period']}")
        
        # Calculate summary statistics
        total_30_days = sum(item['predicted_sales'] for item in forecast_30_days)
        total_365_days = sum(item['predicted_sales'] for item in forecast_12_months)
        avg_daily_30 = total_30_days / 30
        avg_daily_365 = total_365_days / 365
        
        # Top products prediction (using gradient boosting if available)
        top_products_forecast = []
        gb_model_path = os.path.join(settings.BASE_DIR, 'gradient_boosting.pkl')
        if os.path.exists(gb_model_path):
            try:
                import warnings
                
                # Try loading with sklearn compatibility
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    try:
                        gb_model = joblib.load(gb_model_path)
                    except (ModuleNotFoundError, AttributeError) as e:
                        # Model incompatibility - retrain on the fly
                        print(f"Model incompatibility detected: {e}. Retraining model...")
                        from sklearn.ensemble import GradientBoostingRegressor
                        
                        # Get training data from current database
                        training_data = sale_query.values(
                            'product__product_id'
                        ).annotate(
                            total_quantity=Sum('purchase_quantity'),
                            avg_price=Avg('per_product_price'),
                            num_orders=Count('order_id', distinct=True),
                            avg_rating=Avg('rating'),
                            total_profit=Sum('profit'),
                            total_sales=Sum(F('purchase_quantity') * F('per_product_price'))
                        ).filter(total_sales__isnull=False)[:100]
                        
                        if len(training_data) >= 10:
                            X_train = []
                            y_train = []
                            for prod in training_data:
                                features = [
                                    float(prod['total_quantity'] or 0),
                                    float(prod['avg_price'] or 0),
                                    float(prod['num_orders'] or 0),
                                    float(prod['avg_rating'] or 0),
                                    float(prod['total_profit'] or 0)
                                ]
                                X_train.append(features)
                                y_train.append(float(prod['total_sales']))
                            
                            X_train = np.array(X_train)
                            y_train = np.array(y_train)
                            
                            # Train new model
                            gb_model = GradientBoostingRegressor(
                                n_estimators=100,
                                learning_rate=0.1,
                                max_depth=3,
                                random_state=42
                            )
                            gb_model.fit(X_train, y_train)
                            
                            # Save updated model
                            try:
                                joblib.dump(gb_model, gb_model_path)
                                print("Model retrained and saved successfully")
                            except Exception as save_error:
                                print(f"Warning: Could not save retrained model: {save_error}")
                        else:
                            raise Exception("Not enough training data")
                
                # Get product features for prediction
                product_features = sale_query.values(
                    'product__product_id',
                    'product__product_name',
                    'product__category',
                    'product__brand'
                ).annotate(
                    total_sales=Sum(F('purchase_quantity') * F('per_product_price')),
                    total_quantity=Sum('purchase_quantity'),
                    avg_rating=Avg('rating'),
                    num_orders=Count('order_id', distinct=True),
                    avg_price=Avg('per_product_price'),
                    total_profit=Sum('profit')
                ).order_by('-total_sales')[:50]  # Top 50 products for prediction
                
                # Prepare features for the model
                products_data = []
                for prod in product_features:
                    # Create feature vector similar to training data
                    # Features: total_quantity, avg_price, num_orders, avg_rating, total_profit
                    features = [
                        float(prod['total_quantity'] or 0),
                        float(prod['avg_price'] or 0),
                        float(prod['num_orders'] or 0),
                        float(prod['avg_rating'] or 0),
                        float(prod['total_profit'] or 0)
                    ]
                    
                    products_data.append({
                        'product_id': prod['product__product_id'],
                        'product_name': prod['product__product_name'],
                        'category': prod['product__category'] or 'Unknown',
                        'brand': prod['product__brand'] or 'Unknown',
                        'features': features,
                        'historical_sales': float(prod['total_sales'] or 0),
                        'units_sold': int(prod['total_quantity'] or 0),
                        'avg_rating': float(prod['avg_rating'] or 0) if prod['avg_rating'] else 0
                    })
                
                if products_data:
                    # Create feature matrix
                    X = np.array([p['features'] for p in products_data])
                    
                    # Make predictions
                    try:
                        predictions = gb_model.predict(X)
                        
                        # Add predictions to products and sort by predicted value
                        for i, prod in enumerate(products_data):
                            prod['predicted_score'] = float(predictions[i])
                        
                        # Sort by predicted score (highest first)
                        products_data.sort(key=lambda x: x['predicted_score'], reverse=True)
                        
                        # Format top 10 predicted products
                        for idx, prod in enumerate(products_data[:10], 1):
                            confidence_level = 'High' if prod['predicted_score'] > np.percentile(predictions, 75) else 'Medium' if prod['predicted_score'] > np.percentile(predictions, 50) else 'Low'
                            
                            top_products_forecast.append({
                                'prediction_period': 'Next 30 Days',
                                'predicted_value': prod['product_name'],
                                'details': {
                                    'rank': idx,
                                    'predicted_score': f"{prod['predicted_score']:.2f}",
                                    'confidence': confidence_level,
                                    'category': prod['category'],
                                    'brand': prod['brand'],
                                    'historical_sales': f"${prod['historical_sales']:,.2f}",
                                    'units_sold': prod['units_sold'],
                                    'avg_rating': f"{prod['avg_rating']:.2f}" if prod['avg_rating'] else 'N/A',
                                    'prediction_basis': 'ML Model (Gradient Boosting)'
                                }
                            })
                    except Exception as pred_error:
                        print(f"Error making predictions: {pred_error}")
                        # Fallback to historical sales ranking
                        for idx, prod in enumerate(products_data[:10], 1):
                            top_products_forecast.append({
                                'prediction_period': 'Next 30 Days',
                                'predicted_value': prod['product_name'],
                                'details': {
                                    'rank': idx,
                                    'category': prod['category'],
                                    'brand': prod['brand'],
                                    'historical_sales': f"${prod['historical_sales']:,.2f}",
                                    'units_sold': prod['units_sold'],
                                    'avg_rating': f"{prod['avg_rating']:.2f}" if prod['avg_rating'] else 'N/A',
                                    'prediction_basis': 'Historical Performance'
                                }
                            })
                        
            except Exception as e:
                print(f"Error loading gradient boosting model: {e}")
                import traceback
                traceback.print_exc()
        else:
            print(f"Gradient boosting model not found at {gb_model_path}")
        
        # If no predictions were made, use historical data as fallback
        if not top_products_forecast:
            product_sales = sale_query.values(
                'product__product_name',
                'product__category',
                'product__brand'
            ).annotate(
                total_sales=Sum(F('purchase_quantity') * F('per_product_price')),
                total_quantity=Sum('purchase_quantity'),
                avg_rating=Avg('rating')
            ).order_by('-total_sales')[:10]
            
            for idx, prod in enumerate(product_sales, 1):
                top_products_forecast.append({
                    'prediction_period': 'Next 30 Days',
                    'predicted_value': prod['product__product_name'],
                    'details': {
                        'rank': idx,
                        'category': prod['product__category'] or 'Unknown',
                        'brand': prod['product__brand'] or 'Unknown',
                        'historical_sales': f"${prod['total_sales']:,.2f}",
                        'units_sold': int(prod['total_quantity']),
                        'avg_rating': f"{prod['avg_rating']:.2f}" if prod['avg_rating'] else 'N/A',
                        'prediction_basis': 'Historical Performance (Fallback)'
                    }
                })
        
        # Prepare response
        response_data = {
            'low_review_score_db': {
                'future_sales_trend': forecast_30_days[:15],  # First 15 days
                'future_top_product': top_products_forecast[:5]
            },
            'high_review_score_db': {
                'future_sales_trend': forecast_30_days[15:],  # Next 15 days
                'future_top_product': top_products_forecast[5:]
            },
            'summary': {
                'next_30_days_total': f'${total_30_days:,.2f}',
                'next_365_days_total': f'${total_365_days:,.2f}',
                'avg_daily_next_30': f'${avg_daily_30:,.2f}',
                'avg_daily_next_365': f'${avg_daily_365:,.2f}'
            },
            'monthly_forecast': forecast_12_months,
            'meta': {
                'file_id': file_id,
                'last_data_date': last_date.strftime('%Y-%m-%d'),
                'forecast_start_date': (last_date + timedelta(days=1)).strftime('%Y-%m-%d'),
                'total_records': sale_query.count()
            }
        }
        
        # Add cache control headers to prevent browser caching
        response = JsonResponse(response_data)
        response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        response['Pragma'] = 'no-cache'
        response['Expires'] = '0'
        
        print(f"[PREDICTIONS] Response prepared with forecast starting from {(last_date + timedelta(days=1)).strftime('%Y-%m-%d')}")
        
        return response
        
    except Exception as e:
        import traceback
        print(f"Error in predictions API: {e}")
        print(traceback.format_exc())
        return JsonResponse({'error': f'Failed to generate predictions: {str(e)}'}, status=500)


@login_required
def analytics_customer_behavior(request):
    """
    Customer behavior analytics API
    Returns data for purchase frequency, sentiment, segmentation, purchase times, and top customers
    """
    from django.db.models import Count, Sum, Avg, Q
    from collections import Counter, defaultdict
    import calendar
    
    # Import models here to avoid circular imports
    from .models import Customer, Order, Sale, Product
    
    # Get file filter
    file_id = request.GET.get('file_id', 'all')
    
    # Get user's uploaded files
    user_files = UploadedFile.objects.filter(uploaded_by=request.user).values_list('id', flat=True)
    
    # Base queries
    if file_id != 'all':
        # Verify the file belongs to the current user
        if int(file_id) not in user_files:
            return JsonResponse({'error': 'Access denied to the selected file.'}, status=403)
        order_query = Order.objects.filter(source_file_id=file_id)
        sale_query = Sale.objects.filter(source_file_id=file_id)
        customer_query = Customer.objects.filter(source_file_id=file_id)
    else:
        # Show only data from user's files
        order_query = Order.objects.filter(source_file_id__in=user_files)
        sale_query = Sale.objects.filter(source_file_id__in=user_files)
        customer_query = Customer.objects.filter(source_file_id__in=user_files)
    
    # Check if we have any orders in the database
    if not order_query.exists():
        return JsonResponse({'error': 'No data available. Please upload a CSV file first.'}, status=404)
    
    # 1. Purchase Frequency Analysis
    # Count number of orders per customer
    customer_order_counts = order_query.values('customer_id').annotate(
        order_count=Count('order_id')
    ).order_by('order_count')
    
    # Create frequency distribution (how many customers made X purchases)
    frequency_counter = Counter()
    for item in customer_order_counts:
        frequency_counter[item['order_count']] += 1
    
    # Sort by purchase count
    frequency_distribution = [
        {'purchases': purchases, 'customers': count}
        for purchases, count in sorted(frequency_counter.items())
    ]
    
    # Calculate statistics
    all_counts = [item['order_count'] for item in customer_order_counts]
    average_purchases = sum(all_counts) / len(all_counts) if all_counts else 0
    sorted_counts = sorted(all_counts)
    median_purchases = sorted_counts[len(sorted_counts) // 2] if sorted_counts else 0
    
    # 2. Customer Sentiment Analysis - calculate from ratings
    # Get all ratings from sales
    ratings_data = sale_query.exclude(rating__isnull=True).values_list('rating', flat=True)
    
    if ratings_data:
        # Count sentiments based on rating ranges
        positive_count = sum(1 for r in ratings_data if r >= 4.0)
        neutral_count = sum(1 for r in ratings_data if 2.5 <= r < 4.0)
        negative_count = sum(1 for r in ratings_data if r < 2.5)
        
        normalized_sentiments = {
            'Positive': positive_count,
            'Neutral': neutral_count,
            'Negative': negative_count
        }
        
        # Calculate average rating
        average_score = sum(ratings_data) / len(ratings_data) if ratings_data else 0
    else:
        # No ratings available
        normalized_sentiments = {'Positive': 0, 'Neutral': 0, 'Negative': 0}
        average_score = 0
    
    # 3. Customer Segmentation
    # Segment customers based on purchase frequency and value
    customer_stats = order_query.values('customer_id').annotate(
        total_orders=Count('order_id'),
        total_spent=Sum('subtotal_price')
    )
    
    segments = defaultdict(int)
    for stat in customer_stats:
        orders = stat['total_orders']
        spent = float(stat['total_spent'] or 0)
        
        if orders >= 10 and spent >= 1000:
            segments['VIP'] += 1
        elif orders >= 5 and spent >= 500:
            segments['Regular'] += 1
        elif orders >= 2:
            segments['Occasional'] += 1
        elif orders == 1:
            segments['New'] += 1
        else:
            segments['At Risk'] += 1
    
    segment_distribution = [
        {'segment': seg, 'count': count}
        for seg, count in segments.items()
    ]
    
    segment_descriptions = {
        'VIP': '10+ orders, $1000+ spent',
        'Regular': '5-9 orders, $500+ spent',
        'Occasional': '2-4 orders',
        'New': '1 order',
        'At Risk': 'No recent orders'
    }
    
    # 4. Purchase Time Analysis
    # Weekly analysis
    orders_with_dates = order_query.all()
    
    # Day of week distribution
    day_counter = Counter()
    # Hour of day distribution
    hour_counter = Counter()
    # Month distribution
    month_counter = Counter()
    
    for order in orders_with_dates:
        if order.order_date:
            # Day of week (0=Monday, 6=Sunday)
            day_of_week = order.order_date.weekday()
            day_name = calendar.day_name[day_of_week]
            day_counter[day_name] += 1
            
            # Hour of day
            hour_counter[order.order_date.hour] += 1
            
            # Month
            month_name = calendar.month_name[order.order_date.month]
            month_counter[month_name] += 1
    
    # Format time data
    day_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    weekly_data = [
        {'day': day, 'purchases': day_counter.get(day, 0)}
        for day in day_order
    ]
    
    hourly_data = [
        {'hour': hour, 'purchases': hour_counter.get(hour, 0)}
        for hour in range(24)
    ]
    
    # Get month order based on actual data
    month_order_full = list(calendar.month_name)[1:]  # Skip empty string at index 0
    monthly_data = [
        {'month': month, 'purchases': month_counter.get(month, 0)}
        for month in month_order_full
        if month_counter.get(month, 0) > 0  # Only include months with data
    ]
    
    # 5. Top Customers Table
    # Get top 20 customers by total purchase value
    top_customer_stats = order_query.values('customer_id').annotate(
        total_orders=Count('order_id'),
        total_spent=Sum('subtotal_price'),
        avg_order_value=Avg('subtotal_price')
    ).order_by('-total_spent')[:20]
    
    top_customers = []
    for stat in top_customer_stats:
        purchases = stat['total_orders']
        total_spent = float(stat['total_spent'] or 0)
        avg_value = float(stat['avg_order_value'] or 0)
        
        # Determine loyalty level
        if purchases >= 10 and total_spent >= 1000:
            loyalty = 'High'
        elif purchases >= 5 and total_spent >= 500:
            loyalty = 'Medium'
        else:
            loyalty = 'Low'
        
        top_customers.append({
            'id': stat['customer_id'],
            'purchases': purchases,
            'avg_value': avg_value,
            'loyalty': loyalty
        })
    
    # Prepare response
    response_data = {
        'purchase_frequency': {
            'frequency_distribution': frequency_distribution,
            'average_purchases': round(average_purchases, 2),
            'median_purchases': median_purchases
        },
        'customer_sentiment': {
            'sentiment_distribution': normalized_sentiments,
            'average_score': round(average_score, 2)
        },
        'customer_segments': {
            'segment_distribution': segment_distribution,
            'segment_descriptions': segment_descriptions
        },
        'purchase_times': {
            'weekly': weekly_data,
            'hourly': hourly_data,
            'monthly': monthly_data
        },
        'top_customers': top_customers
    }
    
    return JsonResponse(response_data)


def analytics_product_performance(request):
    """
    Product performance analytics API
    Returns data for best selling products, category performance, volume analysis, and detailed product metrics
    """
    from django.db.models import Count, Sum, Avg, F, Q
    from datetime import datetime, timedelta
    from collections import defaultdict
    
    # Import models
    from .models import Product, Sale, Order
    
    # Get file filter parameter
    file_id = request.GET.get('file_id', 'all')
    
    # Get user's uploaded files
    user_files = UploadedFile.objects.filter(uploaded_by=request.user).values_list('id', flat=True)
    
    # Check if we have any sales data and set up query
    if file_id != 'all':
        # Verify the file belongs to the current user
        if int(file_id) not in user_files:
            return JsonResponse({'error': 'Access denied to the selected file.'}, status=403)
        sale_query = Sale.objects.filter(source_file_id=file_id)
        if not sale_query.exists():
            return JsonResponse({'error': 'No data available for the selected file.'}, status=404)
    else:
        # Show only data from user's files
        sale_query = Sale.objects.filter(source_file_id__in=user_files)
        if not sale_query.exists():
            return JsonResponse({'error': 'No data available. Please upload a CSV file first.'}, status=404)
    
    # Get filter parameters
    period = request.GET.get('period', '1y')
    category_filter = request.GET.get('category', 'all')
    
    # Calculate date filter based on period
    # Use timezone-aware datetime for comparison
    from django.utils import timezone
    end_date = timezone.now()
    if period == '7d':
        start_date = end_date - timedelta(days=7)
    elif period == '30d':
        start_date = end_date - timedelta(days=30)
    elif period == '90d':
        start_date = end_date - timedelta(days=90)
    else:  # '1y' or default
        start_date = end_date - timedelta(days=365)
    
    # Base queryset - first check if we have any orders
    # If all orders are outside the date range, use all orders instead
    sales_with_date_filter = sale_query.select_related('product', 'order').filter(
        order__order_date__gte=start_date,
        order__order_date__lte=end_date
    )
    
    # If no sales in the date range, use all sales instead
    if not sales_with_date_filter.exists():
        sales_qs = sale_query.select_related('product', 'order').all()
    else:
        sales_qs = sales_with_date_filter
    
    # Apply category filter if specified
    if category_filter and category_filter != 'all':
        sales_qs = sales_qs.filter(product__category__iexact=category_filter)
    
    # 1. Best Selling Products by Revenue (Top 10)
    best_selling = sales_qs.values(
        'product__product_name',
        'product__category'
    ).annotate(
        revenue=Sum(F('purchase_quantity') * F('per_product_price')),
        quantity=Sum('purchase_quantity')
    ).order_by('-revenue')[:10]
    
    best_selling_data = [
        {
            'name': item['product__product_name'],
            'revenue': float(item['revenue'] or 0),
            'quantity': int(item['quantity'] or 0)
        }
        for item in best_selling
    ]
    
    # 2. Category Performance
    category_performance = sales_qs.values(
        'product__category'
    ).annotate(
        total_sales=Sum(F('purchase_quantity') * F('per_product_price')),
        total_quantity=Sum('purchase_quantity'),
        product_count=Count('product_id', distinct=True)
    ).order_by('-total_sales')
    
    category_performance_data = [
        {
            'category': item['product__category'] or 'Unknown',
            'total_sales': float(item['total_sales'] or 0),
            'total_quantity': int(item['total_quantity'] or 0),
            'product_count': item['product_count']
        }
        for item in category_performance
    ]
    
    # 3. Top Products by Volume (Top 10)
    volume_data = sales_qs.values(
        'product__product_name'
    ).annotate(
        quantity=Sum('purchase_quantity'),
        revenue=Sum(F('purchase_quantity') * F('per_product_price'))
    ).order_by('-quantity')[:10]
    
    volume_data_list = [
        {
            'name': item['product__product_name'],
            'quantity': int(item['quantity'] or 0),
            'revenue': float(item['revenue'] or 0)
        }
        for item in volume_data
    ]
    
    # 4. Top Products by Average Revenue per Sale (Top 10)
    avg_revenue_data = sales_qs.values(
        'product__product_name'
    ).annotate(
        avg_revenue=Avg(F('purchase_quantity') * F('per_product_price')),
        total_sales=Count('id')
    ).order_by('-avg_revenue')[:10]
    
    avg_revenue_list = [
        {
            'name': item['product__product_name'],
            'avg_revenue': float(item['avg_revenue'] or 0),
            'total_sales': item['total_sales']
        }
        for item in avg_revenue_data
    ]
    
    # 5. Detailed Product Performance Table (Top 50)
    detailed_performance = sales_qs.values(
        'product__product_name',
        'product__category'
    ).annotate(
        units_sold=Sum('purchase_quantity'),
        revenue=Sum(F('purchase_quantity') * F('per_product_price')),
        avg_price=Avg('per_product_price')
    ).order_by('-revenue')[:50]
    
    detailed_performance_list = [
        {
            'name': item['product__product_name'],
            'category': item['product__category'] or 'Unknown',
            'units_sold': int(item['units_sold'] or 0),
            'revenue': float(item['revenue'] or 0),
            'avg_price': float(item['avg_price'] or 0),
            'trend': None  # Trend calculation would require historical comparison
        }
        for item in detailed_performance
    ]
    
    # 6. Top Metrics
    # Best product by revenue
    best_product = best_selling_data[0] if best_selling_data else {'name': 'No data', 'revenue': 0}
    
    # Top category
    if category_performance_data:
        top_cat = category_performance_data[0]
        total_sales_all = sum(c['total_sales'] for c in category_performance_data)
        market_share = (top_cat['total_sales'] / total_sales_all * 100) if total_sales_all > 0 else 0
        top_category = {
            'name': top_cat['category'],
            'sales': top_cat['total_sales'],
            'market_share': round(market_share, 1)
        }
    else:
        top_category = {'name': 'No data', 'sales': 0, 'market_share': 0}
    
    # Top volume product
    if volume_data_list:
        top_vol = volume_data_list[0]
        total_volume = sum(v['quantity'] for v in volume_data_list)
        percentage = (top_vol['quantity'] / total_volume * 100) if total_volume > 0 else 0
        top_volume = {
            'name': top_vol['name'],
            'quantity': top_vol['quantity'],
            'percentage': round(percentage, 1)
        }
    else:
        top_volume = {'name': 'No data', 'quantity': 0, 'percentage': 0}
    
    # 7. Available categories for filter
    all_categories = Product.objects.values_list('category', flat=True).distinct().order_by('category')
    available_categories = [cat for cat in all_categories if cat]
    
    # Prepare response
    response_data = {
        'best_selling': best_selling_data,
        'category_performance': category_performance_data,
        'volume_data': volume_data_list,
        'avg_revenue': avg_revenue_list,
        'detailed_performance': detailed_performance_list,
        'best_product': best_product,
        'top_category': top_category,
        'top_volume': top_volume,
        'available_categories': available_categories
    }
    
    return JsonResponse(response_data)


def analytics_dashboard_summary(request):
    """
    Dashboard summary API
    Returns key metrics: total customers, products, orders, revenue with growth rates
    """
    from django.db.models import Count, Sum
    from datetime import datetime, timedelta
    from django.utils import timezone
    
    # Import models
    from .models import Customer, Product, Order, Sale
    
    # Get file filter parameter
    file_id = request.GET.get('file_id', 'all')
    
    # Get user's uploaded files
    user_files = UploadedFile.objects.filter(uploaded_by=request.user).values_list('id', flat=True)
    
    # Set up queries based on file filter
    if file_id != 'all':
        # Verify the file belongs to the current user
        if int(file_id) not in user_files:
            return JsonResponse({'error': 'Access denied to the selected file.'}, status=403)
        order_query = Order.objects.filter(source_file_id=file_id)
        customer_query = Customer.objects.filter(source_file_id=file_id)
        if not order_query.exists():
            return JsonResponse({'error': 'No data available for the selected file.'}, status=404)
    else:
        # Show only data from user's files
        order_query = Order.objects.filter(source_file_id__in=user_files)
        customer_query = Customer.objects.filter(source_file_id__in=user_files)
        if not order_query.exists():
            return JsonResponse({'error': 'No data available. Please upload a CSV file first.'}, status=404)
    
    period = request.GET.get('period', 'all')
    
    # Calculate date ranges
    now = timezone.now()
    if period == 'week':
        start_date = now - timedelta(days=7)
        prev_start = now - timedelta(days=14)
        prev_end = now - timedelta(days=7)
    elif period == 'month':
        start_date = now - timedelta(days=30)
        prev_start = now - timedelta(days=60)
        prev_end = now - timedelta(days=30)
    elif period == 'year':
        start_date = now - timedelta(days=365)
        prev_start = now - timedelta(days=730)
        prev_end = now - timedelta(days=365)
    else:  # 'all'
        start_date = None
        prev_start = None
        prev_end = None
    
    # Current period metrics
    if start_date:
        current_orders = order_query.filter(order_date__gte=start_date)
        current_customers = customer_query.filter(orders__order_date__gte=start_date).distinct()
    else:
        current_orders = order_query.all()
        current_customers = customer_query.all()
    
    total_customers = current_customers.count()
    total_products = Product.objects.count()
    total_orders = current_orders.count()
    total_revenue = current_orders.aggregate(total=Sum('subtotal_price'))['total'] or 0
    
    # Previous period metrics for growth calculation
    if prev_start and prev_end:
        prev_orders = order_query.filter(order_date__gte=prev_start, order_date__lt=prev_end)
        prev_customers = customer_query.filter(orders__order_date__gte=prev_start, orders__order_date__lt=prev_end).distinct()
        
        prev_total_customers = prev_customers.count()
        prev_total_orders = prev_orders.count()
        prev_total_revenue = prev_orders.aggregate(total=Sum('subtotal_price'))['total'] or 0
        
        # Calculate growth percentages
        customer_growth = ((total_customers - prev_total_customers) / prev_total_customers * 100) if prev_total_customers > 0 else 0
        order_growth = ((total_orders - prev_total_orders) / prev_total_orders * 100) if prev_total_orders > 0 else 0
        revenue_growth = ((total_revenue - prev_total_revenue) / prev_total_revenue * 100) if prev_total_revenue > 0 else 0
    else:
        customer_growth = 0
        order_growth = 0
        revenue_growth = 0
    
    response_data = {
        'total_customers': total_customers,
        'total_products': total_products,
        'total_orders': total_orders,
        'total_revenue': float(total_revenue),
        'customer_growth': round(customer_growth, 1),
        'product_growth': 0,  # Products don't typically change period-to-period
        'order_growth': round(order_growth, 1),
        'revenue_growth': round(revenue_growth, 1)
    }
    
    return JsonResponse(response_data)


def analytics_top_sellers(request):
    """
    Top selling products API
    Returns top N products by revenue
    """
    from django.db.models import Sum, Count, Avg, F
    
    # Import models
    from .models import Sale
    
    # Get file filter
    file_id = request.GET.get('file_id', 'all')
    
    # Get user's uploaded files
    user_files = UploadedFile.objects.filter(uploaded_by=request.user).values_list('id', flat=True)
    
    # Base query
    if file_id != 'all':
        # Verify the file belongs to the current user
        if int(file_id) not in user_files:
            return JsonResponse({'error': 'Access denied to the selected file.'}, status=403)
        sale_query = Sale.objects.filter(source_file_id=file_id)
    else:
        # Show only data from user's files
        sale_query = Sale.objects.filter(source_file_id__in=user_files)
    
    # Check if we have sales data
    if not sale_query.exists():
        return JsonResponse({'error': 'No data available. Please upload a CSV file first.'}, status=404)
    
    # Get limit parameter
    limit = int(request.GET.get('limit', 5))
    
    # Get top selling products by revenue
    top_products = sale_query.values(
        'product__product_name',
        'product__category'
    ).annotate(
        total_revenue=Sum(F('purchase_quantity') * F('per_product_price')),
        total_quantity=Sum('purchase_quantity'),
        avg_rating=Avg('rating')
    ).order_by('-total_revenue')[:limit]
    
    # Format response
    products_list = []
    for product in top_products:
        products_list.append({
            'product_name': product['product__product_name'],
            'category': product['product__category'] or 'Unknown',
            'total_revenue': float(product['total_revenue'] or 0),
            'total_quantity': int(product['total_quantity'] or 0),
            'avg_rating': float(product['avg_rating'] or 0) if product['avg_rating'] else None
        })
    
    return JsonResponse(products_list, safe=False)


@login_required
@login_required
def get_uploaded_files(request):
    """API endpoint to list uploaded CSV files for the current user."""
    files = UploadedFile.objects.filter(uploaded_by=request.user).order_by('-uploaded_at').values('id', 'file_name', 'uploaded_at', 'records_processed', 'file_size')
    files_list = [
        {
            'id': f['id'],
            'name': f['file_name'],
            'uploaded_at': f['uploaded_at'].strftime('%Y-%m-%d %H:%M'),
            'records': f['records_processed'],
            'size': f['file_size']
        }
        for f in files
    ]
    return JsonResponse({'files': files_list})
