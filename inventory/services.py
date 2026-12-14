from django.db import transaction
from django.db.models import F

from .models import Product, StockMovement


class InsufficientStockError(Exception):
    def __init__(self, available):
        self.available = available
        super().__init__(f'Only {available} unit(s) are available.')


@transaction.atomic
def record_stock_movement(*, product_id, movement_type, quantity, reference_note=''):
    if quantity < 1:
        raise ValueError('Quantity must be at least 1.')
    if movement_type not in (StockMovement.IN, StockMovement.OUT):
        raise ValueError('Movement type must be IN or OUT.')

    if movement_type == StockMovement.IN:
        updated = Product.objects.filter(pk=product_id).update(
            current_stock=F('current_stock') + quantity
        )
    else:
        updated = Product.objects.filter(
            pk=product_id,
            current_stock__gte=quantity,
        ).update(current_stock=F('current_stock') - quantity)

    if not updated:
        product = Product.objects.filter(pk=product_id).only('current_stock').first()
        if product is None:
            raise Product.DoesNotExist(f'Product with id {product_id} does not exist.')
        raise InsufficientStockError(product.current_stock)

    return StockMovement.objects.create(
        product_id=product_id,
        movement_type=movement_type,
        quantity=quantity,
        reference_note=reference_note,
    )
