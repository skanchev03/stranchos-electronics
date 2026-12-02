from django.contrib.auth import login
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import AddressForm, ProfileUpdateForm, RegistrationForm
from .models import Address, Profile


class AddressOwnerMixin(LoginRequiredMixin):
    model = Address

    def get_queryset(self):
        return Address.objects.filter(
            user=self.request.user,
        )


class AddressListView(LoginRequiredMixin, ListView):
    model = Address
    template_name = 'accounts/address_list.html'
    context_object_name = 'addresses'

    def get_queryset(self):
        return Address.objects.filter(
            user=self.request.user,
        )


class AddressCreateView(LoginRequiredMixin, CreateView):
    model = Address
    form_class = AddressForm
    template_name = 'accounts/address_form.html'
    success_url = reverse_lazy('accounts:address_list')

    def form_valid(self, form):
        with transaction.atomic():
            if form.cleaned_data['is_default']:
                Address.objects.filter(
                    user=self.request.user,
                    is_default=True,
                ).update(is_default=False)

            form.instance.user = self.request.user

            messages.success(
                self.request,
                'Address added successfully.',
            )

            return super().form_valid(form)


class AddressUpdateView(AddressOwnerMixin, UpdateView):
    form_class = AddressForm
    template_name = 'accounts/address_form.html'
    success_url = reverse_lazy('accounts:address_list')

    def form_valid(self, form):
        with transaction.atomic():
            if form.cleaned_data['is_default']:
                Address.objects.filter(
                    user=self.request.user,
                    is_default=True,
                ).exclude(
                    pk=self.object.pk,
                ).update(is_default=False)

            messages.success(
                self.request,
                'Address updated successfully.',
            )

            return super().form_valid(form)


class AddressDeleteView(AddressOwnerMixin, DeleteView):
    template_name = 'accounts/address_confirm_delete.html'
    success_url = reverse_lazy('accounts:address_list')

    def form_valid(self, form):
        messages.success(
            self.request,
            'Address deleted successfully.',
        )

        return super().form_valid(form)


class RegistrationView(CreateView):
    form_class = RegistrationForm
    template_name = 'accounts/register.html'
    success_url = reverse_lazy('accounts:profile')

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect('accounts:profile')

        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object)
        return response


class ProfileView(LoginRequiredMixin, DetailView):
    model = Profile
    template_name = 'accounts/profile.html'

    def get_object(self, queryset=None):
        return self.request.user.profile


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    model = Profile
    form_class = ProfileUpdateForm
    template_name = 'accounts/profile_edit.html'
    success_url = reverse_lazy('accounts:profile')

    def get_object(self, queryset=None):
        return self.request.user.profile
