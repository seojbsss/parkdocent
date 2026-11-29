from django import forms
from django.contrib.auth.forms import UserCreationForm

from congestion.models import Zone

from .models import AGE_GROUPS, INTEREST_CHOICES, TRANSPORT_CHOICES, Profile


class SignupForm(UserCreationForm):
    """기본 회원가입(아이디·비밀번호) + 개인화 정보."""

    required_css_class = "required"  # 필수 항목 라벨에 * 표시 (style.css)

    age_group = forms.ChoiceField(
        label="연령대", label_suffix="", choices=[("", "선택 안 함")] + AGE_GROUPS, required=False,
    )
    transport = forms.ChoiceField(label="주로 어떻게 오세요?", choices=TRANSPORT_CHOICES, initial="walk")
    interests = forms.MultipleChoiceField(
        label="관심 운동·방문 목적 (여러 개 선택 가능)",
        label_suffix="",
        choices=INTEREST_CHOICES,
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )
    favorite_zone = forms.ModelChoiceField(
        label="자주 가는 곳", label_suffix="", queryset=Zone.objects.all(), required=False, empty_label="선택 안 함",
    )
    prefers_quiet = forms.BooleanField(
        label="사람 적은 곳이 좋아요. 한산한 곳 위주로 추천해 주세요.",
        label_suffix="", required=False, initial=True,
    )
    privacy_agree = forms.BooleanField(
        label="개인정보 수집·이용에 동의합니다",
        label_suffix="",
        error_messages={"required": "개인정보 수집·이용에 동의해야 가입할 수 있어요."},
    )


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
            "prefers_quiet": "사람 적은 곳이 좋아요. 한산한 곳 위주로 추천해 주세요.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("age_group", "interests", "favorite_zone", "prefers_quiet"):  # 회원가입처럼 콜론 없이
            self.fields[name].label_suffix = ""
