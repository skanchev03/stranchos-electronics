from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from accounts.models import Profile


User = get_user_model()


class RegistrationTests(TestCase):

    def setUp(self):
        self.registration_url = reverse('accounts:register')

        self.valid_data = {
            'username': 'testcustomer',
            'email': 'test@example.com',
            'first_name': 'Test',
            'last_name': 'Customer',
            'password1': 'Strong-Test-Password-2026!',
            'password2': 'Strong-Test-Password-2026!',
        }

    def test_successful_registration(self):
        response = self.client.post(
            self.registration_url,
            self.valid_data,
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            User.objects.filter(username='testcustomer').exists()
        )
        self.assertTrue(
            Profile.objects.filter(
                user__username='testcustomer'
            ).exists()
        )

    def test_registration_normalizes_email(self):
        self.client.post(self.registration_url, self.valid_data)

        user = User.objects.get(username='testcustomer')

        self.assertEqual(user.email, 'test@example.com')

    def test_duplicate_email_is_rejected(self):
        User.objects.create_user(
            username='existing',
            email='test@example.com',
            password='Another-Strong-Password-2026!',
        )

        response = self.client.post(
            self.registration_url,
            self.valid_data,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 1)

    def test_mismatched_passwords_are_rejected(self):
        data = self.valid_data.copy()
        data['password2'] = 'Different-Password-2026!'

        response = self.client.post(self.registration_url, data)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            User.objects.filter(username='testcustomer').exists()
        )

    def test_invalid_email_is_rejected(self):
        data = self.valid_data.copy()
        data['email'] = 'not-an-email'

        response = self.client.post(self.registration_url, data)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            User.objects.filter(username='testcustomer').exists()
        )

    def test_new_user_is_added_to_customer_group(self):
        self.client.post(
            reverse('accounts:register'),
            {
                'username': 'newcustomer',
                'email': 'customer@example.com',
                'first_name': 'New',
                'last_name': 'Customer',
                'password1': 'StrongPassword123!',
                'password2': 'StrongPassword123!',
            },
        )

        user = User.objects.get(username='newcustomer')

        self.assertTrue(
            user.groups.filter(name='Customer').exists()
        )


class AuthenticationTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username='testcustomer',
            email='test@example.com',
            password='Strong-Test-Password-2026!',
        )

        Profile.objects.create(user=self.user)

        self.login_url = reverse('accounts:login')
        self.logout_url = reverse('accounts:logout')
        self.profile_url = reverse('accounts:profile')

    def test_successful_login(self):
        response = self.client.post(
            self.login_url,
            {
                'username': 'testcustomer',
                'password': 'Strong-Test-Password-2026!',
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, self.profile_url)

    def test_invalid_login(self):
        response = self.client.post(
            self.login_url,
            {
                'username': 'testcustomer',
                'password': 'Wrong-Password!',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_logout(self):
        self.client.force_login(self.user)

        response = self.client.post(self.logout_url)

        self.assertEqual(response.status_code, 302)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_anonymous_user_cannot_access_profile(self):
        response = self.client.get(self.profile_url)

        self.assertEqual(response.status_code, 302)
        self.assertIn(self.login_url, response.url)

    def test_authenticated_user_cannot_access_login_page(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('accounts:login'))

        self.assertRedirects(
            response,
            reverse('accounts:profile'),
        )

    def test_authenticated_user_cannot_access_registration_page(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('accounts:register'))

        self.assertRedirects(
            response,
            reverse('accounts:profile'),
        )


class ProfileTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username='testcustomer',
            email='test@example.com',
            password='Strong-Test-Password-2026!',
        )

        self.profile = Profile.objects.create(user=self.user)

        self.edit_url = reverse('accounts:profile_edit')

    def test_profile_update(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.edit_url,
            {
                'first_name': 'Updated',
                'last_name': 'Customer',
                'phone_number': '0888123456',
                'date_of_birth': '2000-01-15',
            },
        )

        self.assertEqual(response.status_code, 302)

        self.user.refresh_from_db()
        self.profile.refresh_from_db()

        self.assertEqual(self.user.first_name, 'Updated')
        self.assertEqual(self.user.last_name, 'Customer')
        self.assertEqual(self.profile.phone_number, '0888123456')

    def test_profile_edit_requires_authentication(self):
        response = self.client.get(self.edit_url)

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('accounts:login'), response.url)



class PasswordManagementTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username='passwordcustomer',
            email='password@example.com',
            password='Original-Strong-Password-2026!',
        )

    def test_password_change(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse('accounts:password_change'),
            {
                'old_password': 'Original-Strong-Password-2026!',
                'new_password1': 'New-Strong-Password-2026!',
                'new_password2': 'New-Strong-Password-2026!',
            },
        )

        self.assertRedirects(
            response,
            reverse('accounts:password_change_done'),
        )

        self.user.refresh_from_db()

        self.assertTrue(
            self.user.check_password('New-Strong-Password-2026!')
        )

    def test_password_reset_email_is_sent(self):
        response = self.client.post(
            reverse('accounts:password_reset'),
            {'email': self.user.email},
        )

        self.assertRedirects(
            response,
            reverse('accounts:password_reset_done'),
        )
        self.assertEqual(len(mail.outbox), 1)

    def test_password_reset_for_unknown_email_sends_no_email(self):
        self.client.post(
            reverse('accounts:password_reset'),
            {'email': 'unknown@example.com'},
        )

        self.assertEqual(len(mail.outbox), 0)

    def test_password_reset_with_valid_token(self):
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        token = default_token_generator.make_token(self.user)

        confirm_url = reverse(
            'accounts:password_reset_confirm',
            kwargs={'uidb64': uid, 'token': token},
        )

        # First visit the original reset URL.
        response = self.client.get(confirm_url)

        # Django validates the token and redirects to set-password.
        self.assertEqual(response.status_code, 302)
        self.assertIn('/set-password/', response.url)

        # Submit the new password using the redirected URL.
        response = self.client.post(
            response.url,
            {
                'new_password1': 'Reset-Strong-Password-2026!',
                'new_password2': 'Reset-Strong-Password-2026!',
            },
        )

        self.assertRedirects(
            response,
            reverse('accounts:password_reset_complete'),
        )

        self.user.refresh_from_db()

        self.assertTrue(
            self.user.check_password('Reset-Strong-Password-2026!')
        )
