from django.core.management.base import BaseCommand

from inventory.models import Category, Product, StockMovement
from inventory.services import record_stock_movement


class Command(BaseCommand):
    help = 'Create sample categories, products, and stock movements.'

    def handle(self, *args, **options):
        category_names = ['Stationery', 'Electronics', 'Accessories']
        categories = {
            name: Category.objects.get_or_create(
                name=name,
                defaults={'description': f'Sample {name.lower()} products.'},
            )[0]
            for name in category_names
        }

        product_data = [
            ('STA-001', 'Notebook', categories['Stationery'], '2.50'),
            ('ELE-001', 'USB Keyboard', categories['Electronics'], '18.00'),
            ('ACC-001', 'Desk Organizer', categories['Accessories'], '7.25'),
        ]
        products = {}
        for sku, name, category, price in product_data:
            products[sku] = Product.objects.get_or_create(
                sku=sku,
                defaults={
                    'name': name,
                    'category': category,
                    'unit_price': price,
                    'current_stock': 0,
                },
            )[0]

        movements = [
            ('STA-001', StockMovement.IN, 20, 'Sample opening stock - notebooks'),
            ('ELE-001', StockMovement.IN, 10, 'Sample opening stock - keyboards'),
            ('ACC-001', StockMovement.IN, 8, 'Sample opening stock - organizers'),
            ('STA-001', StockMovement.OUT, 3, 'Sample sale - notebooks'),
            ('ELE-001', StockMovement.OUT, 2, 'Sample sale - keyboards'),
        ]
        for sku, movement_type, quantity, note in movements:
            if not StockMovement.objects.filter(
                product=products[sku],
                reference_note=note,
            ).exists():
                record_stock_movement(
                    product_id=products[sku].pk,
                    movement_type=movement_type,
                    quantity=quantity,
                    reference_note=note,
                )

        self.stdout.write(self.style.SUCCESS('Sample inventory data is ready.'))
