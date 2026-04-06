from django.contrib import admin
from .models import Company, Client, Invoice, InvoiceItem, Quote, QuoteItem, Payment


class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 0


class QuoteItemInline(admin.TabularInline):
    model = QuoteItem
    extra = 0


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'email', 'city', 'created_at']
    search_fields = ['name', 'email']


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ['name', 'company', 'email', 'city', 'is_active']
    list_filter = ['is_active', 'client_type']
    search_fields = ['name', 'email']


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ['number', 'client', 'status', 'issue_date', 'due_date', 'total_ttc']
    list_filter = ['status', 'issue_date']
    search_fields = ['number', 'client__name']
    inlines = [InvoiceItemInline]


@admin.register(Quote)
class QuoteAdmin(admin.ModelAdmin):
    list_display = ['number', 'client', 'status', 'issue_date', 'valid_until', 'total_ttc']
    list_filter = ['status']
    search_fields = ['number', 'client__name']
    inlines = [QuoteItemInline]


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['invoice', 'amount', 'payment_date', 'method']
    list_filter = ['method']
