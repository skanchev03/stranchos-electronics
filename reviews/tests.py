from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from catalog.models import Brand, BrandTranslation, Product, ProductTranslation
from inventory.models import Stock

from .models import Review


User = get_user_model()


class ReviewTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username='review_user',
            email='review@example.com',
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
            username='review_user',
            password='TestPassword123!',
        )

        self.product_url = reverse(
            'catalog:product_detail',
            kwargs={'slug': 'asus-gaming-pc'},
        )

        self.add_url = reverse(
            'reviews:add',
            kwargs={'product_id': self.product.pk},
        )

    def create_review(self, user=None):
        return Review.objects.create(
            user=user or self.user,
            product=self.product,
            rating=5,
            title='Excellent product',
            comment='Works perfectly.',
        )


class ReviewCreateTests(ReviewTestBase):

    def test_authenticated_user_can_create_review(self):
        response = self.client.post(
            self.add_url,
            {
                'rating': 5,
                'title': 'Excellent product',
                'comment': 'Works perfectly.',
            },
        )

        self.assertRedirects(response, self.product_url)

        self.assertTrue(
            Review.objects.filter(
                user=self.user,
                product=self.product,
                rating=5,
            ).exists()
        )

    def test_anonymous_user_is_redirected_to_login(self):
        self.client.logout()

        response = self.client.get(self.add_url)

        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response.url)

    def test_cannot_review_inactive_product(self):
        self.product.is_active = False
        self.product.save()

        response = self.client.get(self.add_url)

        self.assertEqual(response.status_code, 404)
        self.assertEqual(Review.objects.count(), 0)

    def test_review_requires_all_fields(self):
        response = self.client.post(
            self.add_url,
            {
                'rating': 5,
                'title': '',
                'comment': '',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Review.objects.count(), 0)

    def test_rating_above_five_is_rejected(self):
        response = self.client.post(
            self.add_url,
            {
                'rating': 6,
                'title': 'Invalid rating',
                'comment': 'Testing invalid rating.',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Review.objects.count(), 0)

    def test_rating_below_one_is_rejected(self):
        response = self.client.post(
            self.add_url,
            {
                'rating': 0,
                'title': 'Invalid rating',
                'comment': 'Testing invalid rating.',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Review.objects.count(), 0)

    def test_user_cannot_create_duplicate_review(self):
        existing_review = self.create_review()

        response = self.client.get(self.add_url)

        self.assertRedirects(
            response,
            reverse(
                'reviews:edit',
                kwargs={'pk': existing_review.pk},
            ),
        )

        self.assertEqual(Review.objects.count(), 1)


class ReviewUpdateTests(ReviewTestBase):

    def test_owner_can_edit_review(self):
        review = self.create_review(user=self.user)

        response = self.client.post(
            reverse('reviews:edit', kwargs={'pk': review.pk}),
            {
                'rating': 4,
                'title': 'Updated review',
                'comment': 'Updated comment.',
            },
        )

        self.assertRedirects(response, self.product_url)

        review.refresh_from_db()

        self.assertEqual(review.rating, 4)
        self.assertEqual(review.title, 'Updated review')
        self.assertEqual(review.comment, 'Updated comment.')

    def test_other_user_cannot_edit_review(self):
        review = self.create_review(user=self.other_user)

        response = self.client.get(
            reverse('reviews:edit', kwargs={'pk': review.pk}),
        )

        self.assertEqual(response.status_code, 404)

    def test_edit_form_displays_existing_review(self):
        review = self.create_review(user=self.user)

        response = self.client.get(
            reverse('reviews:edit', kwargs={'pk': review.pk}),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Excellent product')
        self.assertContains(response, 'ASUS Gaming PC')


class ReviewDeleteTests(ReviewTestBase):

    def test_owner_can_view_delete_confirmation(self):
        review = self.create_review(user=self.user)

        response = self.client.get(
            reverse('reviews:delete', kwargs={'pk': review.pk}),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Excellent product')

    def test_owner_can_delete_review(self):
        review = self.create_review(user=self.user)

        response = self.client.post(
            reverse('reviews:delete', kwargs={'pk': review.pk}),
        )

        self.assertRedirects(response, self.product_url)
        self.assertFalse(Review.objects.filter(pk=review.pk).exists())

    def test_other_user_cannot_delete_review(self):
        review = self.create_review(user=self.other_user)

        response = self.client.get(
            reverse('reviews:delete', kwargs={'pk': review.pk}),
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(Review.objects.filter(pk=review.pk).exists())


class ReviewDisplayTests(ReviewTestBase):

    def test_product_displays_reviews(self):
        self.create_review()

        response = self.client.get(self.product_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Excellent product')
        self.assertEqual(response.context['review_count'], 1)
        self.assertEqual(response.context['average_rating'], 5.0)

    def test_product_displays_average_rating(self):
        self.create_review()

        Review.objects.create(
            user=self.other_user,
            product=self.product,
            rating=3,
            title='Good product',
            comment='Pretty good.',
        )

        response = self.client.get(self.product_url)

        self.assertEqual(response.context['review_count'], 2)
        self.assertEqual(response.context['average_rating'], 4.0)

    def test_product_without_reviews_has_no_average(self):
        response = self.client.get(self.product_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['review_count'], 0)
        self.assertIsNone(response.context['average_rating'])
