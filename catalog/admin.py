from django.contrib import admin
from .models import (
    Category,
    CategoryTranslation,
    Brand,
    BrandTranslation,
    Product,
    ProductTranslation,
    ProductImage,
    Specification,
    SpecificationTranslation,
    CategorySpecification,
    ProductSpecificationValue
)


class CategoryTranslationInline(admin.TabularInline):
    model = CategoryTranslation
    extra = 1


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'parent', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('translations__name', 'translations__slug')
    inlines = [CategoryTranslationInline]


class BrandTranslationInline(admin.TabularInline):
    model = BrandTranslation
    extra = 1


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ('id', 'website', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('translations__name', 'translations__slug')
    inlines = [BrandTranslationInline]


class ProductTranslationInline(admin.TabularInline):
    model = ProductTranslation
    extra = 1


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


class ProductSpecificationValueInline(admin.TabularInline):
    model = ProductSpecificationValue
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        'sku',
        'brand',
        'price',
        'sale_price',
        'is_active',
        'created_at',
    )
    list_filter = ('is_active', 'brand', 'categories')
    search_fields = (
        'sku',
        'translations__name',
        'translations__slug',
    )
    filter_horizontal = ('categories',)
    inlines = [
        ProductTranslationInline,
        ProductImageInline,
        ProductSpecificationValueInline,
    ]


@admin.register(ProductTranslation)
class ProductTranslationAdmin(admin.ModelAdmin):
    list_display = ('name', 'product', 'language', 'slug')
    list_filter = ('language',)
    search_fields = ('name', 'slug', 'product__sku')


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ('product', 'is_primary', 'display_order')
    list_filter = ('is_primary',)
    search_fields = ('product__sku',)


class SpecificationTranslationInline(admin.TabularInline):
    model = SpecificationTranslation
    extra = 1


@admin.register(Specification)
class SpecificationAdmin(admin.ModelAdmin):
    list_display = ('code', 'data_type', 'unit', 'created_at')
    list_filter = ('data_type',)
    search_fields = ('code', 'translations__name')
    inlines = [SpecificationTranslationInline]


@admin.register(CategorySpecification)
class CategorySpecificationAdmin(admin.ModelAdmin):
    list_display = (
        'category',
        'specification',
        'is_required',
        'is_filterable',
        'is_comparable',
        'display_order',
    )
    list_filter = (
        'category',
        'is_required',
        'is_filterable',
        'is_comparable',
    )
    search_fields = (
        'category__translations__name',
        'specification__code',
    )


@admin.register(ProductSpecificationValue)
class ProductSpecificationValueAdmin(admin.ModelAdmin):
    list_display = ('product', 'specification')
    list_filter = ('specification__data_type',)
    search_fields = ('product__sku', 'specification__code')
