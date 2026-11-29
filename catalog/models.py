from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import get_language
from decimal import Decimal


class Category(models.Model):
    parent = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        related_name='subcategories',
        blank=True,
        null=True,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']
        verbose_name_plural = 'categories'

    def __str__(self):
        language = get_language().split('-')[0]

        translation = self.translations.filter(
            language=language
        ).first()

        if translation:
            return translation.name

        fallback = self.translations.filter(
            language='en'
        ).first()

        return fallback.name if fallback else f'Category {self.pk}'


class CategoryTranslation(models.Model):
    LANGUAGE_CHOICES = [
        ('en', 'English'),
        ('bg', 'Bulgarian'),
    ]

    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        related_name='translations',
    )
    language = models.CharField(
        max_length=2,
        choices=LANGUAGE_CHOICES,
    )
    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=180)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ['language', 'name']
        constraints = [
            models.UniqueConstraint(
                fields=['category', 'language'],
                name='unique_category_translation_language',
            ),
            models.UniqueConstraint(
                fields=['language', 'slug'],
                name='unique_category_translation_slug',
            ),
        ]

    def __str__(self):
        return f'{self.name} ({self.language})'


class Brand(models.Model):
    logo = models.ImageField(
        upload_to='brands/',
        blank=True,
        null=True,
    )
    website = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        language = get_language().split('-')[0]

        translation = self.translations.filter(
            language=language
        ).first()

        if translation:
            return translation.name

        fallback = self.translations.filter(
            language='en'
        ).first()

        return fallback.name if fallback else f'Brand {self.pk}'


class BrandTranslation(models.Model):
    LANGUAGE_CHOICES = [
        ('en', 'English'),
        ('bg', 'Bulgarian'),
    ]

    brand = models.ForeignKey(
        Brand,
        on_delete=models.CASCADE,
        related_name='translations',
    )
    language = models.CharField(
        max_length=2,
        choices=LANGUAGE_CHOICES,
    )
    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=180)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ['language', 'name']
        constraints = [
            models.UniqueConstraint(
                fields=['brand', 'language'],
                name='unique_brand_translation_language',
            ),
            models.UniqueConstraint(
                fields=['language', 'slug'],
                name='unique_brand_translation_slug',
            ),
        ]

    def __str__(self):
        return f'{self.name} ({self.language})'


class Product(models.Model):
    sku = models.CharField(
        max_length=50,
        unique=True,
    )
    brand = models.ForeignKey(
        Brand,
        on_delete=models.PROTECT,
        related_name='products',
    )
    categories = models.ManyToManyField(
        Category,
        related_name='products',
    )
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    sale_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=Q(price__gt=0),
                name='product_price_positive',
            ),
            models.CheckConstraint(
                condition=(
                    Q(sale_price__isnull=True)
                    | Q(sale_price__lt=models.F('price'))
                ),
                name='product_sale_price_below_price',
            ),
        ]

    def clean(self):
        super().clean()

        if (
            self.sale_price is not None
            and self.sale_price >= self.price
        ):
            from django.core.exceptions import ValidationError

            raise ValidationError({
                'sale_price': 'Sale price must be lower than the regular price.'
            })

    def __str__(self):
        return f'{self.sku} - {self.brand}'


class ProductTranslation(models.Model):
    LANGUAGE_CHOICES = [
        ('en', 'English'),
        ('bg', 'Bulgarian'),
    ]

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='translations',
    )
    language = models.CharField(
        max_length=2,
        choices=LANGUAGE_CHOICES,
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220)
    description = models.TextField()

    class Meta:
        ordering = ['language', 'name']
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'language'],
                name='unique_product_translation_language',
            ),
            models.UniqueConstraint(
                fields=['language', 'slug'],
                name='unique_product_translation_slug',
            ),
        ]

    def __str__(self):
        return f'{self.name} ({self.language})'


class ProductImage(models.Model):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='images',
    )
    image = models.ImageField(upload_to='products/')
    alt_text = models.CharField(max_length=200, blank=True)
    is_primary = models.BooleanField(default=False)
    display_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['display_order', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['product'],
                condition=Q(is_primary=True),
                name='unique_primary_image_per_product',
            ),
        ]

    def __str__(self):
        return f'Image for {self.product.sku}'


class Specification(models.Model):
    DATA_TYPE_CHOICES = [
        ('text', 'Text'),
        ('number', 'Number'),
        ('boolean', 'Boolean'),
        ('date', 'Date'),
    ]

    code = models.SlugField(max_length=100, unique=True)
    data_type = models.CharField(
        max_length=10,
        choices=DATA_TYPE_CHOICES,
    )
    unit = models.CharField(
        max_length=30,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['code']

    def __str__(self):
        return self.code


class SpecificationTranslation(models.Model):
    LANGUAGE_CHOICES = [
        ('en', 'English'),
        ('bg', 'Bulgarian'),
    ]

    specification = models.ForeignKey(
        Specification,
        on_delete=models.CASCADE,
        related_name='translations',
    )
    language = models.CharField(
        max_length=2,
        choices=LANGUAGE_CHOICES,
    )
    name = models.CharField(max_length=150)

    class Meta:
        ordering = ['language', 'name']
        constraints = [
            models.UniqueConstraint(
                fields=['specification', 'language'],
                name='unique_specification_translation_language',
            ),
        ]

    def __str__(self):
        return f'{self.name} ({self.language})'


class CategorySpecification(models.Model):
    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        related_name='category_specifications',
    )
    specification = models.ForeignKey(
        Specification,
        on_delete=models.CASCADE,
        related_name='category_specifications',
    )
    is_required = models.BooleanField(default=False)
    is_filterable = models.BooleanField(default=True)
    is_comparable = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['display_order', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['category', 'specification'],
                name='unique_category_specification',
            ),
        ]

    def __str__(self):
        return f'{self.category} - {self.specification}'


class ProductSpecificationValue(models.Model):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='specification_values',
    )
    specification = models.ForeignKey(
        Specification,
        on_delete=models.PROTECT,
        related_name='product_values',
    )

    value_text = models.CharField(
        max_length=255,
        blank=True,
        null=True,
    )
    value_number = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        blank=True,
        null=True,
    )
    value_boolean = models.BooleanField(
        blank=True,
        null=True,
    )
    value_date = models.DateField(
        blank=True,
        null=True,
    )

    class Meta:
        ordering = ['specification__code']
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'specification'],
                name='unique_product_specification',
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        value_text__isnull=False,
                        value_number__isnull=True,
                        value_boolean__isnull=True,
                        value_date__isnull=True,
                    )
                    | Q(
                        value_text__isnull=True,
                        value_number__isnull=False,
                        value_boolean__isnull=True,
                        value_date__isnull=True,
                    )
                    | Q(
                        value_text__isnull=True,
                        value_number__isnull=True,
                        value_boolean__isnull=False,
                        value_date__isnull=True,
                    )
                    | Q(
                        value_text__isnull=True,
                        value_number__isnull=True,
                        value_boolean__isnull=True,
                        value_date__isnull=False,
                    )
                ),
                name='exactly_one_specification_value',
            ),
        ]

    def clean(self):
        super().clean()

        from django.core.exceptions import ValidationError

        value_fields = {
            'text': self.value_text,
            'number': self.value_number,
            'boolean': self.value_boolean,
            'date': self.value_date,
        }

        populated_fields = [
            field
            for field, value in value_fields.items()
            if value is not None
        ]

        if len(populated_fields) != 1:
            raise ValidationError(
                'Exactly one specification value must be provided.'
            )

        if self.specification_id:
            expected_type = self.specification.data_type
            provided_type = populated_fields[0]

            if expected_type != provided_type:
                raise ValidationError({
                    f'value_{provided_type}': (
                        f'This specification requires a {expected_type} value.'
                    )
                })

    def __str__(self):
        return f'{self.product.sku} - {self.specification.code}'
