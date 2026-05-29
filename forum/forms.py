from django import forms
from .models import Thread, Post


class ThreadForm(forms.ModelForm):
    initial_message = forms.CharField(
        widget=forms.Textarea(
            attrs={'rows': 5, 'placeholder': 'Share your first question, idea, or resource...'}
        ),
        label='Start the discussion',
        required=True,
    )

    class Meta:
        model = Thread
        fields = ['title']


class PostForm(forms.ModelForm):
    class Meta:
        model = Post
        fields = ['content']
        widgets = {
            'content': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Write your reply...'})
        }
