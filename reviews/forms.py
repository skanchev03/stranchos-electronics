from django import forms

from .models import Review


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['rating', 'title', 'comment']
        widgets = {
            'rating': forms.Select(
                choices=[
                    (1, '1 - Very poor'),
                    (2, '2 - Poor'),
                    (3, '3 - Average'),
                    (4, '4 - Good'),
                    (5, '5 - Excellent'),
                ]
            ),
            'title': forms.TextInput(
                attrs={'placeholder': 'Summarize your experience'}
            ),
            'comment': forms.Textarea(
                attrs={
                    'placeholder': 'Share your thoughts about this product',
                    'rows': 4,
                }
            ),
        }
