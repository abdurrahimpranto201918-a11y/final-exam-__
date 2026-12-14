from django.contrib import messages
from django.db import IntegrityError
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render
from decimal import Decimal, InvalidOperation

from .forms import ProductForm
from .models import Category, Product, StockMovement
from .services import InsufficientStockError, record_stock_movement


def dashboard(request):
    products = Product.objects.select_related('category')
    search_query = request.GET.get('q', '').strip()
    category_id = request.GET.get('category', '').strip()
    low_stock_only = request.GET.get('low_stock') == '1'

    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) | Q(sku__icontains=search_query)
        )
    if category_id.isdigit():
        products = products.filter(category_id=category_id)
    if low_stock_only:
        products = products.filter(current_stock__lte=F('reorder_level'))

    context = {
        'products': products,
        'categories': Category.objects.all(),
        'search_query': search_query,
        'selected_category': category_id,
        'low_stock_only': low_stock_only,
        'product_count': Product.objects.count(),
        'low_stock_count': Product.objects.filter(
            current_stock__lte=F('reorder_level')
        ).count(),
    }
    return render(request, 'dashboard.html', context)


def product_detail(request, pk):
    product = get_object_or_404(
        Product.objects.select_related('category'),
        pk=pk,
    )
    movements = StockMovement.objects.filter(product=product)
    return render(
        request,
        'product_detail.html',
        {'product': product, 'movements': movements},
    )


def add_product(request):
    errors = {}
    values = {
        'sku': '',
        'name': '',
        'category': '',
        'unit_price': '',
        'reorder_level': '5',
    }

    if request.method == 'POST':
        values = {key: request.POST.get(key, '').strip() for key in values}

        if not values['sku']:
            errors['sku'] = 'SKU is required.'
        if not values['name']:
            errors['name'] = 'Product name is required.'
        if not values['category']:
            errors['category'] = 'Category is required.'

        try:
            unit_price = Decimal(values['unit_price'])
            if unit_price <= 0:
                errors['unit_price'] = 'Unit price must be greater than zero.'
        except (InvalidOperation, TypeError):
            errors['unit_price'] = 'Enter a valid unit price.'
            unit_price = None

        try:
            reorder_level = int(values['reorder_level'])
            if reorder_level < 0:
                errors['reorder_level'] = 'Reorder level must be zero or greater.'
        except (ValueError, TypeError):
            errors['reorder_level'] = 'Enter a valid reorder level.'
            reorder_level = None

        category = Category.objects.filter(pk=values['category']).first() if values['category'].isdigit() else None
        if values['category'] and category is None:
            errors['category'] = 'Select a valid category.'

        if not errors:
            try:
                Product.objects.create(
                    sku=values['sku'],
                    name=values['name'],
                    category=category,
                    unit_price=unit_price,
                    reorder_level=reorder_level,
                )
            except IntegrityError:
                errors['sku'] = 'A product with this SKU already exists.'
            else:
                messages.success(request, 'Product added successfully.')
                return redirect('dashboard')

    return render(
        request,
        'product_form.html',
        {
            'categories': Category.objects.all(),
            'values': values,
            'errors': errors,
        },
    )


def edit_product(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        form = ProductForm(request.POST, instance=product)
        if form.is_valid():
            try:
                form.save()
            except IntegrityError:
                form.add_error('sku', 'A product with this SKU already exists.')
            else:
                messages.success(request, 'Product updated successfully.')
                return redirect('dashboard')
    else:
        form = ProductForm(instance=product)

    return render(request, 'product_edit.html', {'form': form, 'product': product})


def stock_movement(request):
    errors = {}
    values = {
        'product': '',
        'movement_type': '',
        'quantity': '',
        'reference_note': '',
    }
    products = Product.objects.order_by('name')

    if request.method == 'POST':
        values = {key: request.POST.get(key, '').strip() for key in values}
        product = products.filter(pk=values['product']).first() if values['product'].isdigit() else None

        if product is None:
            errors['product'] = 'Select a valid product.'
        if values['movement_type'] not in (StockMovement.IN, StockMovement.OUT):
            errors['movement_type'] = 'Select Stock IN or Stock OUT.'

        try:
            quantity = int(values['quantity'])
            if quantity < 1:
                errors['quantity'] = 'Ensure this value is greater than or equal to 1.'
        except (ValueError, TypeError):
            errors['quantity'] = 'Ensure this value is greater than or equal to 1.'
            quantity = None

        if not errors:
            try:
                record_stock_movement(
                    product_id=product.pk,
                    movement_type=values['movement_type'],
                    quantity=quantity,
                    reference_note=values['reference_note'],
                )
            except InsufficientStockError as error:
                errors['quantity'] = f'Insufficient stock. Only {error.available} unit(s) are available.'
            else:
                messages.success(request, 'Stock movement recorded successfully.')
                return redirect('ledger')

    return render(
        request,
        'movement_form.html',
        {
            'products': products,
            'values': values,
            'errors': errors,
        },
    )


def movement_ledger(request):
    selected_type = request.GET.get('type', '')
    movements = StockMovement.objects.select_related('product')
    if selected_type in (StockMovement.IN, StockMovement.OUT):
        movements = movements.filter(movement_type=selected_type)
    else:
        selected_type = ''
    return render(
        request,
        'ledger.html',
        {'movements': movements, 'selected_type': selected_type},
    )
