from django.contrib import admin

from .models import Category, Product, StockMovement


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'description']
    search_fields = ['name']


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['sku', 'name', 'category', 'unit_price', 'reorder_level', 'current_stock']
    search_fields = ['sku', 'name']
    list_filter = ['category']
    readonly_fields = ['current_stock', 'created_at']


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ['created_at', 'product', 'movement_type', 'quantity', 'reference_note']
    search_fields = ['product__sku', 'product__name', 'reference_note']
    list_filter = ['movement_type', 'created_at']
    readonly_fields = [
        'product',
        'movement_type',
        'quantity',
        'reference_note',
        'created_at',
    ]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
