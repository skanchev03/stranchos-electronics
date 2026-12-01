from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from catalog.models import Brand, BrandTranslation, Product, ProductTranslation
from inventory.models import Stock

from .models import Wishlist, WishlistItem


User = get_user_model()


class WishlistTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username='wishlist_user',
            email='wishlist@example.com',
            password='TestPassword123!',
        )

        cls.other_user = User.objects.create_user(
            username='other_user',
            email='other@example.com',
            password='TestPassword123!',
        )

        cls.brand = Brand.objects.create()

        BrandTranslation.objects.create(
            brand=cls.brand,
            language='en',
            name='ASUS',
            slug='asus',
        )

        cls.product = Product.objects.create(
            sku='ASUS-001',
            brand=cls.brand,
            price='1500.00',
        )

        ProductTranslation.objects.create(
            product=cls.product,
            language='en',
            name='ASUS Gaming PC',
            slug='asus-gaming-pc',
            description='Gaming desktop computer.',
        )

        Stock.objects.create(
            product=cls.product,
            quantity=10,
        )

    def setUp(self):
        self.client.login(
            username='wishlist_user',
            password='TestPassword123!',
        )

        self.wishlist_url = reverse('wishlist:detail')
        self.add_url = reverse(
            'wishlist:add',
            kwargs={'product_id': self.product.pk},
        )
        self.remove_url = reverse(
            'wishlist:remove',
            kwargs={'product_id': self.product.pk},
        )


class WishlistViewTests(WishlistTestBase):

    def test_anonymous_user_is_redirected_to_login(self):
        self.client.logout()

        response = self.client.get(self.wishlist_url)

        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response.url)

    def test_authenticated_user_can_view_wishlist(self):
        response = self.client.get(self.wishlist_url)

        self.assertEqual(response.status_code, 200)
        self.assertIn('wishlist', response.context)
        self.assertEqual(response.context['items'].count(), 0)

    def test_wishlist_displays_saved_products(self):
        wishlist = Wishlist.objects.create(user=self.user)
        WishlistItem.objects.create(
            wishlist=wishlist,
            product=self.product,
        )

        response = self.client.get(self.wishlist_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['items'].count(), 1)
        self.assertContains(response, 'ASUS Gaming PC')


class WishlistActionTests(WishlistTestBase):

    def test_add_product_to_wishlist(self):
        response = self.client.post(self.add_url)

        self.assertRedirects(response, self.wishlist_url)

        self.assertTrue(
            WishlistItem.objects.filter(
                wishlist__user=self.user,
                product=self.product,
            ).exists()
        )

    def test_prevent_duplicate_products(self):
        self.client.post(self.add_url)
        self.client.post(self.add_url)

        self.assertEqual(
            WishlistItem.objects.filter(
                wishlist__user=self.user,
                product=self.product,
            ).count(),
            1,
        )

    def test_remove_product_from_wishlist(self):
        wishlist = Wishlist.objects.create(user=self.user)

        WishlistItem.objects.create(
            wishlist=wishlist,
            product=self.product,
        )

        response = self.client.post(self.remove_url)

        self.assertRedirects(response, self.wishlist_url)

        self.assertFalse(
            WishlistItem.objects.filter(
                wishlist=wishlist,
                product=self.product,
            ).exists()
        )

    def test_user_cannot_remove_another_users_product(self):
        other_wishlist = Wishlist.objects.create(
            user=self.other_user,
        )

        WishlistItem.objects.create(
            wishlist=other_wishlist,
            product=self.product,
        )

        response = self.client.post(self.remove_url)

        self.assertEqual(response.status_code, 404)

        self.assertTrue(
            WishlistItem.objects.filter(
                wishlist=other_wishlist,
                product=self.product,
            ).exists()
        )

    def test_cannot_add_inactive_product(self):
        self.product.is_active = False
        self.product.save()

        response = self.client.post(self.add_url)

        self.assertEqual(response.status_code, 404)

        self.assertFalse(
            WishlistItem.objects.filter(
                wishlist__user=self.user,
                product=self.product,
            ).exists()
        )
