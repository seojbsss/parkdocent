from django import forms
from django.contrib.auth.forms import UserCreationForm

from congestion.models import Zone

from .models import AGE_GROUPS, INTEREST_CHOICES, TRANSPORT_CHOICES, Profile


class SignupForm(UserCreationForm):
    """기본 회원가입(아이디·비밀번호) + 개인화 정보."""

    age_group = forms.ChoiceField(label="연령대", choices=[("", "선택 안 함")] + AGE_GROUPS, required=False)
    transport = forms.ChoiceField(label="주로 어떻게 오세요?", choices=TRANSPORT_CHOICES, initial="walk")
    interests = forms.MultipleChoiceField(
        label="관심 운동·방문 목적 (여러 개 선택 가능)",
        choices=INTEREST_CHOICES,
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )
    favorite_zone = forms.ModelChoiceField(
        label="자주 가는 곳", queryset=Zone.objects.all(), required=False, empty_label="선택 안 함",
    )
    prefers_quiet = forms.BooleanField(label="사람 적은 한산한 곳이 좋아요", required=False, initial=True)


class ProfileForm(forms.ModelForm):
    """내 정보 수정."""

    interests = forms.MultipleChoiceField(
        label="관심 운동·방문 목적 (여러 개 선택 가능)",
        choices=INTEREST_CHOICES,
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )

    class Meta:
        model = Profile
        fields = ["age_group", "transport", "interests", "favorite_zone", "prefers_quiet"]
        labels = {
            "transport": "주로 어떻게 오세요?",
            "favorite_zone": "자주 가는 곳",
            "prefers_quiet": "사람 적은 한산한 곳이 좋아요",
        }
