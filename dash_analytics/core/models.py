from django.db import models
from django.contrib.auth.models import User
import hashlib


class UploadedFile(models.Model):
	"""Track uploaded CSV files to prevent duplicates."""
	uploaded_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='uploads')
	file_name = models.CharField(max_length=512)
	file_hash = models.CharField(max_length=64)  # SHA256 hash of file content
	file_size = models.BigIntegerField()
	uploaded_at = models.DateTimeField(auto_now_add=True)
	records_processed = models.IntegerField(default=0)

	def __str__(self):
		return f"{self.file_name} ({self.uploaded_at})"

	class Meta:
		ordering = ['-uploaded_at']
		unique_together = [['uploaded_by', 'file_hash']]  # Each user can only upload a file once


class Customer(models.Model):
	customer_id = models.CharField(max_length=128, db_index=True)
	age = models.FloatField(null=True, blank=True)
	gender = models.CharField(max_length=32, blank=True, null=True)
	city = models.CharField(max_length=128, blank=True, null=True)
	country = models.CharField(max_length=128, blank=True, null=True)
	source_file = models.ForeignKey(UploadedFile, on_delete=models.SET_NULL, null=True, blank=True, related_name='customers')

	def __str__(self):
		return str(self.customer_id)

	class Meta:
		indexes = [
			models.Index(fields=['customer_id']),
		]
		unique_together = [['customer_id', 'source_file']]  # Unique per file


class Product(models.Model):
	product_id = models.CharField(max_length=128, db_index=True)
	product_name = models.CharField(max_length=512, blank=True, null=True)
	brand = models.CharField(max_length=256, blank=True, null=True)
	category = models.CharField(max_length=256, blank=True, null=True)
	per_product_price = models.FloatField(null=True, blank=True)
	source_file = models.ForeignKey(UploadedFile, on_delete=models.SET_NULL, null=True, blank=True, related_name='products')

	def __str__(self):
		return f"{self.product_name} ({self.product_id})"

	class Meta:
		indexes = [
			models.Index(fields=['product_id']),
			models.Index(fields=['category']),
		]
		unique_together = [['product_id', 'source_file']]  # Unique per file


class Order(models.Model):
	order_id = models.CharField(max_length=128, db_index=True)
	customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='orders')
	order_date = models.DateTimeField(null=True, blank=True)
	subtotal_price = models.FloatField(null=True, blank=True)
	source_file = models.ForeignKey(UploadedFile, on_delete=models.SET_NULL, null=True, blank=True, related_name='orders')

	def __str__(self):
		return str(self.order_id)

	class Meta:
		indexes = [
			models.Index(fields=['order_id']),
			models.Index(fields=['order_date']),
		]
		unique_together = [['order_id', 'source_file']]  # Unique per file


class Sale(models.Model):
	order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='sales')
	product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='sales')
	purchase_quantity = models.IntegerField(default=1)
	per_product_price = models.FloatField(null=True, blank=True)
	subtotal_price = models.FloatField(null=True, blank=True)
	rating = models.FloatField(null=True, blank=True)
	review_text = models.TextField(blank=True, null=True)
	profit = models.FloatField(null=True, blank=True)
	source_file = models.ForeignKey(UploadedFile, on_delete=models.SET_NULL, null=True, blank=True, related_name='sales')

	def __str__(self):
		return f"Sale {self.id} - {self.product} x {self.purchase_quantity}"

	class Meta:
		unique_together = [['order', 'product']]
		indexes = [
			models.Index(fields=['order', 'product']),
		]
