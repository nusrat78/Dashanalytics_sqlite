"""
Script to check and clear old data to allow fresh upload with new format
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'dash_analytics.settings')
django.setup()

from core.models import AnalysisResult, Customer, Product, Order, Sale, UploadedFile

print("=" * 60)
print("CURRENT DATABASE STATUS")
print("=" * 60)

# Check AnalysisResult
ar = AnalysisResult.objects.filter(name='latest_analysis').first()
if ar and ar.result:
    print(f"✓ AnalysisResult exists")
    sales_trend = ar.result.get('sales_trend', {})
    monthly = sales_trend.get('monthly', [])
    
    if monthly:
        print(f"  - Monthly data entries: {len(monthly)}")
        first_entry = monthly[0] if monthly else {}
        print(f"  - First entry keys: {list(first_entry.keys())}")
        print(f"  - First entry sample: {first_entry}")
        
        # Check if new format (with growth_rate, order_count)
        has_new_format = 'growth_rate' in first_entry and 'order_count' in first_entry
        if has_new_format:
            print(f"  ✓ Data is in NEW FORMAT (includes growth_rate and order_count)")
        else:
            print(f"  ✗ Data is in OLD FORMAT (missing growth_rate and order_count)")
            print(f"  → You need to RE-UPLOAD your CSV file to get the new format")
    else:
        print(f"  ✗ No monthly data found")
else:
    print("✗ No AnalysisResult found")

print(f"\nCustomers: {Customer.objects.count()}")
print(f"Products: {Product.objects.count()}")
print(f"Orders: {Order.objects.count()}")
print(f"Sales: {Sale.objects.count()}")
print(f"Uploaded Files: {UploadedFile.objects.count()}")

print("\n" + "=" * 60)
print("OPTIONS")
print("=" * 60)
print("1. If data is in OLD FORMAT, clear it and re-upload CSV")
print("2. If data is in NEW FORMAT, your issue is elsewhere")
print("\nTo clear all data, run:")
print("  python manage.py shell")
print("  Then execute:")
print("  from core.models import *")
print("  AnalysisResult.objects.all().delete()")
print("  Customer.objects.all().delete()")
print("  Product.objects.all().delete()")
print("  Order.objects.all().delete()")
print("  Sale.objects.all().delete()")
print("  UploadedFile.objects.all().delete()")
print("=" * 60)
