from django import forms

from .models import Zone

ACTIVITY_CHOICES = [
    ("run", "러닝"),
    ("walk", "산책"),
    ("swim", "수영"),
    ("show", "공연 관람"),
    ("picnic", "피크닉"),
]


class CongestionForm(forms.Form):
    date = forms.DateField(label="방문 날짜", widget=forms.DateInput(attrs={"type": "date"}))
    hour = forms.TypedChoiceField(
        label="시간",
        choices=[(h, f"{h}시") for h in range(6, 24)],
        coerce=int,
        required=False,
        empty_value=14,          # 캘린더 링크처럼 시간이 없으면 14시로
    )
    activity = forms.ChoiceField(label="하고 싶은 것", choices=ACTIVITY_CHOICES, required=False)
    zone = forms.ModelChoiceField(label="가고 싶은 곳", queryset=Zone.objects.all(), empty_label=None)
    has_event = forms.BooleanField(label="공연 있는 날", required=False)
