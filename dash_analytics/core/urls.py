from django.urls import path
from .views import (
    index, dashboard, sales_trend, product_performance, geographical_insights, 
    customer_behavior, prediction, demographics, data_upload, signin, signup, logout_view, profile,
    geographical_data_api,
    get_uploaded_files
)
from .views import (
    analytics_sales_trend, analytics_demographics, analytics_customer_behavior, 
    analytics_product_performance, analytics_predictions, analytics_dashboard_summary, analytics_top_sellers
)

urlpatterns = [
    # Authentication URLs
    path('signin/', signin, name='signin'),
    path('signup/', signup, name='signup'),
    path('logout/', logout_view, name='logout'),
    path('profile/', profile, name='profile'),

    # Dashboard and analytics URLs
    path('', index, name='index'),
    path('dashboard/', dashboard, name='dashboard'),
    path('sales-trend/', sales_trend, name='sales_trend'),
    path('product-performance/', product_performance, name='product_performance'),
    path('demographics/', demographics, name='demographics'),
    path('geographical-insights/', geographical_insights, name='geographical_insights'),
    path('customer-behavior/', customer_behavior, name='customer_behavior'),
    path('prediction/', prediction, name='prediction'),
    path('data-upload/', data_upload, name='data_upload'),

    # API endpoints
    path('api/uploaded-files/', get_uploaded_files, name='get_uploaded_files'),
    # Analytics endpoints used by templates
    path('api/analytics/sales_trend/', analytics_sales_trend, name='analytics_sales_trend'),
    path('api/analytics/geographical/', geographical_data_api, name='analytics_geographical'),
    path('api/analytics/demographics/', analytics_demographics, name='analytics_demographics'),
    path('api/analytics/customer_behavior/', analytics_customer_behavior, name='analytics_customer_behavior'),
    path('api/analytics/product_performance/', analytics_product_performance, name='analytics_product_performance'),
    path('api/analytics/predictions/', analytics_predictions, name='analytics_predictions'),
    path('api/analytics/dashboard_summary/', analytics_dashboard_summary, name='analytics_dashboard_summary'),
    path('api/products/top_sellers/', analytics_top_sellers, name='analytics_top_sellers'),
]
