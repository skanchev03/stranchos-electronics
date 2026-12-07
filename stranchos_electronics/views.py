from urllib.parse import urlsplit, urlunsplit

from django.conf import settings
from django.http import HttpResponseRedirect
from django.urls import NoReverseMatch, Resolver404, resolve, reverse
from django.utils import translation
from django.utils.translation import get_language
from django.views.decorators.http import require_POST
from django.views.i18n import set_language

from catalog.models import CategoryTranslation, ProductTranslation


@require_POST
def switch_language(request):
    language = request.POST.get('language')

    available_languages = dict(settings.LANGUAGES)

    if language not in available_languages:
        return HttpResponseRedirect('/')

    next_url = request.POST.get('next', '/')
    parsed_url = urlsplit(next_url)

    current_language = (get_language() or 'en').split('-')[0]

    try:
        match = resolve(parsed_url.path)

        with translation.override(language):
            if match.view_name == 'catalog:product_detail':
                current_translation = ProductTranslation.objects.get(
                    language=current_language,
                    slug=match.kwargs['slug'],
                )

                target_translation = ProductTranslation.objects.get(
                    product=current_translation.product,
                    language=language,
                )

                target_url = reverse(
                    'catalog:product_detail',
                    kwargs={'slug': target_translation.slug},
                )

            elif match.view_name == 'catalog:product_list':
                current_translation = CategoryTranslation.objects.get(
                    language=current_language,
                    slug=match.kwargs['slug'],
                )

                target_translation = CategoryTranslation.objects.get(
                    category=current_translation.category,
                    language=language,
                )

                target_url = reverse(
                    'catalog:product_list',
                    kwargs={'slug': target_translation.slug},
                )

            else:
                target_url = reverse(
                    match.view_name,
                    kwargs=match.kwargs,
                )

    except (
        Resolver404,
        NoReverseMatch,
        ProductTranslation.DoesNotExist,
        CategoryTranslation.DoesNotExist,
    ):
        with translation.override(language):
            target_url = reverse('home')

    target_url = urlunsplit((
        '',
        '',
        target_url,
        parsed_url.query,
        '',
    ))

    post_data = request.POST.copy()
    post_data['next'] = target_url
    request.POST = post_data

    return set_language(request)
