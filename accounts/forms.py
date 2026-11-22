from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import AGE_GROUPS, INTEREST_CHOICES, Profile


class SignupForm(UserCreationForm):
    """기본 회원가입(아이디·비밀번호) + 맞춤 추천용 정보."""

    age_group = forms.ChoiceField(label="연령대", choices=[("", "선택 안 함")] + AGE_GROUPS, required=False)
    interests = forms.MultipleChoiceField(
        label="관심사 (여러 개 선택 가능)",
        choices=INTEREST_CHOICES,
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )
    prefers_quiet = forms.BooleanField(label="사람 적은 한산한 곳이 좋아요", required=False, initial=True)


class ProfileForm(forms.ModelForm):
    """내 정보 수정 — 연령대·관심사·한산 선호."""

    interests = forms.MultipleChoiceField(
        label="관심사 (여러 개 선택 가능)",
        choices=INTEREST_CHOICES,
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )

    class Meta:
        model = Profile
        fields = ["age_group", "interests", "prefers_quiet"]
        labels = {"prefers_quiet": "사람 적은 한산한 곳이 좋아요"}
