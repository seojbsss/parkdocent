from django import forms

from .models import TONE_CHOICES

MAX_MB = 10


class CharacterForm(forms.Form):
    photo = forms.ImageField(label="사진", help_text=f"{MAX_MB}MB 이하 사진. 한 명(한 마리)만, 얼굴이 다 나온 사진이 잘 나와요. 원본은 캐릭터를 만든 뒤 바로 지워요.")
    nickname = forms.CharField(label="캐릭터 이름", max_length=20)
    tone = forms.ChoiceField(label="말투", choices=TONE_CHOICES)
    agree = forms.BooleanField(
        label="본인 사진, 반려동물, 직접 그린 그림만 올립니다. (다른 사람·연예인·상업 캐릭터 금지)",
        required=True,
    )

    def clean_photo(self):
        photo = self.cleaned_data["photo"]
        if photo.size > MAX_MB * 1024 * 1024:
            raise forms.ValidationError(f"{MAX_MB}MB 이하 사진만 올릴 수 있어요.")
        return photo
