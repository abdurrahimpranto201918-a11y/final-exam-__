from django.test import TestCase
from django.urls import reverse

from .models import Category, Product, StockMovement


class InventoryViewsTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Stationery')
        self.other_category = Category.objects.create(name='Electronics')
        self.product = Product.objects.create(
            sku='PEN-001',
            name='Blue Pen',
            category=self.category,
            unit_price='1.50',
            reorder_level=5,
        )
        self.other_product = Product.objects.create(
            sku='KEY-001',
            name='Keyboard',
            category=self.other_category,
            unit_price='12.00',
            reorder_level=2,
            current_stock=8,
        )

    def test_product_form_rejects_non_positive_price(self):
        response = self.client.post(
            reverse('add_product'),
            {
                'sku': 'BAD-001',
                'name': 'Invalid Price Item',
                'category': self.category.pk,
                'unit_price': '0',
                'reorder_level': 5,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Unit price must be greater than zero')

    def test_product_creation_starts_with_zero_stock(self):
        response = self.client.post(
            reverse('add_product'),
            {
                'sku': 'PAD-001',
                'name': 'Writing Pad',
                'category': self.category.pk,
                'unit_price': '3.25',
                'reorder_level': 4,
            },
        )
        self.assertRedirects(response, reverse('dashboard'))
        self.assertEqual(Product.objects.get(sku='PAD-001').current_stock, 0)

    def test_edit_product_updates_details_but_preserves_stock_and_history(self):
        movement = StockMovement.objects.create(
            product=self.product,
            movement_type=StockMovement.IN,
            quantity=7,
            reference_note='Original delivery',
        )
        self.product.current_stock = 7
        self.product.save(update_fields=['current_stock'])

        response = self.client.post(
            reverse('edit_product', args=[self.product.pk]),
            {
                'sku': 'PEN-002',
                'name': 'Blue Ballpoint Pen',
                'category': self.other_category.pk,
                'unit_price': '2.25',
                'reorder_level': 3,
                'current_stock': 999,
            },
        )

        self.assertRedirects(response, reverse('dashboard'))
        self.product.refresh_from_db()
        self.assertEqual(self.product.sku, 'PEN-002')
        self.assertEqual(self.product.name, 'Blue Ballpoint Pen')
        self.assertEqual(self.product.category, self.other_category)
        self.assertEqual(str(self.product.unit_price), '2.25')
        self.assertEqual(self.product.reorder_level, 3)
        self.assertEqual(self.product.current_stock, 7)
        self.assertTrue(StockMovement.objects.filter(pk=movement.pk).exists())

    def test_edit_product_rejects_duplicate_sku_and_non_positive_price(self):
        response = self.client.post(
            reverse('edit_product', args=[self.product.pk]),
            {
                'sku': self.other_product.sku,
                'name': 'Blue Pen',
                'category': self.category.pk,
                'unit_price': '0',
                'reorder_level': 5,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already exists')
        self.assertContains(response, 'Unit price must be greater than zero')
        self.product.refresh_from_db()
        self.assertEqual(self.product.sku, 'PEN-001')

    def test_edit_product_returns_404_for_missing_product(self):
        response = self.client.get(reverse('edit_product', args=[99999]))
        self.assertEqual(response.status_code, 404)

    def test_edit_product_prefills_existing_values(self):
        response = self.client.get(reverse('edit_product', args=[self.product.pk]))
        self.assertContains(response, 'value="PEN-001"')
        self.assertContains(response, 'value="Blue Pen"')
        self.assertContains(response, 'value="1.50"')

    def test_application_pages_render(self):
        for url_name in ('dashboard', 'add_product', 'edit_product', 'product_detail', 'stock_movement', 'ledger'):
            with self.subTest(page=url_name):
                url = (
                    reverse(url_name, args=[self.product.pk])
                    if url_name in ('edit_product', 'product_detail')
                    else reverse(url_name)
                )
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)

        self.assertEqual(self.client.get(reverse('admin:index')).status_code, 302)

    def test_product_detail_displays_details_and_stock_history(self):
        StockMovement.objects.create(
            product=self.product,
            movement_type=StockMovement.IN,
            quantity=6,
            reference_note='Initial delivery',
        )

        response = self.client.get(reverse('product_detail', args=[self.product.pk]))
        self.assertContains(response, 'Blue Pen')
        self.assertContains(response, 'PEN-001')
        self.assertContains(response, 'Stationery')
        self.assertContains(response, '1.50')
        self.assertContains(response, 'Initial delivery')
        self.assertContains(response, '6')

    def test_product_detail_returns_404_for_missing_product(self):
        response = self.client.get(reverse('product_detail', args=[99999]))
        self.assertEqual(response.status_code, 404)

    def test_stock_in_and_valid_stock_out_update_stock(self):
        self.client.post(
            reverse('stock_movement'),
            {
                'product': self.product.pk,
                'movement_type': StockMovement.IN,
                'quantity': 10,
                'reference_note': 'Delivery',
            },
        )
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 10)

        response = self.client.post(
            reverse('stock_movement'),
            {
                'product': self.product.pk,
                'movement_type': StockMovement.OUT,
                'quantity': 4,
                'reference_note': 'Sale',
            },
        )
        self.assertRedirects(response, reverse('ledger'))
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 6)
        self.assertEqual(StockMovement.objects.count(), 2)

    def test_insufficient_stock_does_not_create_movement_or_change_stock(self):
        response = self.client.post(
            reverse('stock_movement'),
            {
                'product': self.product.pk,
                'movement_type': StockMovement.OUT,
                'quantity': 1,
                'reference_note': 'Sale',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Insufficient stock')
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 0)
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_movement_quantity_must_be_at_least_one(self):
        response = self.client.post(
            reverse('stock_movement'),
            {
                'product': self.product.pk,
                'movement_type': StockMovement.IN,
                'quantity': 0,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Ensure this value is greater than or equal to 1')
        self.product.refresh_from_db()
        self.assertEqual(self.product.current_stock, 0)
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_dashboard_search_category_and_low_stock_filters(self):
        response = self.client.get(reverse('dashboard'), {'q': 'pen'})
        self.assertContains(response, 'Blue Pen')
        self.assertNotContains(response, 'Keyboard')

        response = self.client.get(reverse('dashboard'), {'q': 'PEN-001'})
        self.assertContains(response, 'Blue Pen')
        self.assertNotContains(response, 'Keyboard')

        response = self.client.get(
            reverse('dashboard'),
            {'category': self.other_category.pk},
        )
        self.assertContains(response, 'Keyboard')
        self.assertNotContains(response, 'Blue Pen')

        response = self.client.get(reverse('dashboard'), {'low_stock': '1'})
        self.assertContains(response, 'Blue Pen')
        self.assertNotContains(response, 'Keyboard')

    def test_dashboard_and_ledger_display_product_details(self):
        StockMovement.objects.create(
            product=self.product,
            movement_type=StockMovement.IN,
            quantity=3,
            reference_note='Delivery',
        )

        dashboard_response = self.client.get(reverse('dashboard'))
        self.assertContains(dashboard_response, 'PEN-001')
        self.assertContains(dashboard_response, 'Blue Pen')
        self.assertContains(
            dashboard_response,
            reverse('product_detail', args=[self.product.pk]),
        )

        ledger_response = self.client.get(reverse('ledger'))
        self.assertContains(ledger_response, 'PEN-001')
        self.assertContains(ledger_response, 'Blue Pen')
        self.assertContains(
            ledger_response,
            reverse('product_detail', args=[self.product.pk]),
        )

    def test_ledger_filtering_and_newest_first(self):
        older = StockMovement.objects.create(
            product=self.product,
            movement_type=StockMovement.IN,
            quantity=5,
            reference_note='Delivery',
        )
        newer = StockMovement.objects.create(
            product=self.product,
            movement_type=StockMovement.OUT,
            quantity=1,
            reference_note='Sale',
        )

        response = self.client.get(reverse('ledger'), {'type': StockMovement.IN})
        self.assertEqual(list(response.context['movements']), [older])

        response = self.client.get(reverse('ledger'), {'type': StockMovement.OUT})
        self.assertEqual(list(response.context['movements']), [newer])

        response = self.client.get(reverse('ledger'))
        self.assertEqual(list(response.context['movements']), [newer, older])
