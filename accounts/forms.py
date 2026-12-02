from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Group
from django.db import transaction

from .models import Address, Profile, User


class RegistrationForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'placeholder': 'Email address',
        }),
    )

    first_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={
            'placeholder': 'First name',
        }),
    )

    last_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={
            'placeholder': 'Last name',
        }),
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = (
            'username',
            'email',
            'first_name',
            'last_name',
        )

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                'An account with this email address already exists.'
            )

        return email

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=commit)

        if commit:
            Profile.objects.create(user=user)

            customer_group = Group.objects.get(name='Customer')
            user.groups.add(customer_group)

        return user


class ProfileUpdateForm(forms.ModelForm):
    first_name = forms.CharField(max_length=150, required=True)
    last_name = forms.CharField(max_length=150, required=True)

    class Meta:
        model = Profile
        fields = (
            'first_name',
            'last_name',
            'phone_number',
            'date_of_birth',
            'profile_picture',
        )
        widgets = {
            'date_of_birth': forms.DateInput(
                attrs={'type': 'date'},
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance and self.instance.pk:
            self.fields['first_name'].initial = self.instance.user.first_name
            self.fields['last_name'].initial = self.instance.user.last_name

    @transaction.atomic
    def save(self, commit=True):
        profile = super().save(commit=commit)

        if commit:
            profile.user.first_name = self.cleaned_data['first_name']
            profile.user.last_name = self.cleaned_data['last_name']
            profile.user.save(update_fields=['first_name', 'last_name'])

        return profile


class AddressForm(forms.ModelForm):

    class Meta:
        model = Address
        fields = (
            'label',
            'recipient_name',
            'phone_number',
            'address_line_1',
            'address_line_2',
            'city',
            'postal_code',
            'country',
            'is_default',
        )

        widgets = {
            'label': forms.TextInput(attrs={
                'placeholder': 'e.g. Home, Work',
            }),
            'recipient_name': forms.TextInput(attrs={
                'placeholder': 'Full name of recipient',
            }),
            'phone_number': forms.TextInput(attrs={
                'placeholder': 'Phone number',
            }),
            'address_line_1': forms.TextInput(attrs={
                'placeholder': 'Street and building number',
            }),
            'address_line_2': forms.TextInput(attrs={
                'placeholder': 'Apartment, entrance, floor (optional)',
            }),
            'city': forms.TextInput(attrs={
                'placeholder': 'City',
            }),
            'postal_code': forms.TextInput(attrs={
                'placeholder': 'Postal code',
            }),
            'country': forms.TextInput(attrs={
                'placeholder': 'Country',
            }),
        }

    def clean_label(self):
        return self.cleaned_data['label'].strip()

    def clean_postal_code(self):
        return self.cleaned_data['postal_code'].strip()
