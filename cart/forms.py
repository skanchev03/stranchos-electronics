from django import forms

from accounts.models import Address


class CartAddProductForm(forms.Form):
    quantity = forms.IntegerField(
        min_value=1,
        initial=1,
        label='Quantity',
    )
    override = forms.BooleanField(
        required=False,
        initial=False,
        widget=forms.HiddenInput,
    )


class CheckoutForm(forms.Form):
    email = forms.EmailField(
        label='Email address',
    )

    coupon_code = forms.CharField(
        max_length=50,
        required=False,
        label='Coupon code',
    )

    saved_address = forms.ModelChoiceField(
        queryset=Address.objects.none(),
        required=False,
        label='Saved address',
        empty_label='Enter a new address instead',
    )

    recipient_name = forms.CharField(
        max_length=150,
        required=False,
        label='Recipient name',
    )
    phone_number = forms.CharField(
        max_length=20,
        required=False,
        label='Phone number',
    )
    address_line_1 = forms.CharField(
        max_length=250,
        required=False,
        label='Address',
    )
    address_line_2 = forms.CharField(
        max_length=250,
        required=False,
        label='Apartment, floor, etc.',
    )
    city = forms.CharField(
        max_length=100,
        required=False,
    )
    postal_code = forms.CharField(
        max_length=20,
        required=False,
    )
    country = forms.CharField(
        max_length=100,
        required=False,
        initial='Bulgaria',
    )

    delivery_instructions = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'rows': 3}),
        label='Additional delivery instructions',
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        if user and user.is_authenticated:
            self.fields['saved_address'].queryset = (
                Address.objects.filter(user=user)
            )

            if not self.is_bound:
                self.fields['email'].initial = user.email

    def clean_coupon_code(self):
        return self.cleaned_data['coupon_code'].strip().upper()

    def clean(self):
        cleaned_data = super().clean()

        saved_address = cleaned_data.get('saved_address')

        if not saved_address:
            required_fields = [
                'recipient_name',
                'phone_number',
                'address_line_1',
                'city',
                'postal_code',
                'country',
            ]

            for field in required_fields:
                if not cleaned_data.get(field):
                    self.add_error(
                        field,
                        'This field is required when entering a new address.',
                    )

        return cleaned_data
