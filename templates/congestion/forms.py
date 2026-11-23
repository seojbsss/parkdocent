from django import forms

from accounts.models import INTEREST_CHOICES, TRANSPORT_CHOICES

from .models import Zone


class CongestionForm(forms.Form):
    date = forms.DateField(label="방문 날짜", widget=forms.DateInput(attrs={"type": "date"}))
    hour = forms.TypedChoiceField(
        label="시간",
        choices=[(h, f"{h}시") for h in range(6, 24)],
        coerce=int,
        required=False,
        empty_value=14,          # 캘린더 링크처럼 시간이 없으면 14시로
    )
    zone = forms.ModelChoiceField(label="가고 싶은 곳", queryset=Zone.objects.all(), empty_label=None)
    transport = forms.ChoiceField(label="이동수단", choices=TRANSPORT_CHOICES, required=False)
    activity = forms.ChoiceField(label="하고 싶은 것", choices=[("", "선택 안 함")] + INTEREST_CHOICES, required=False)
