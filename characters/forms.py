from django import forms

MAX_MB = 10

# 화면에 보이는 말투 설명. 저장값(다정·씩씩·츤데레)은 models.TONE_CHOICES 와 같아야 해요.
TONE_LABELS = [
    ("다정", "다정 — 상냥하게 챙겨 줘요. \"천천히 즐기다 와\""),
    ("씩씩", "씩씩 — 밝고 힘차게 알려 줘요. \"지금 바로 출발!\""),
    ("츤데레", "새침 — 툭툭대지만 챙겨 줘요. \"딱히 가라는 건 아니고.\""),
]


class CharacterForm(forms.Form):
    photo = forms.ImageField(label="사진", help_text=f"{MAX_MB}MB 이하 사진. 얼굴이 하나만, 전부 나온 사진이 잘 나와요. 원본은 캐릭터를 만든 뒤 바로 지워요.")
    nickname = forms.CharField(label="캐릭터 이름", max_length=20)
    tone = forms.ChoiceField(label="말투", choices=TONE_LABELS)
    agree = forms.BooleanField(
        label="확인했습니다.",  # 서약 문장은 characters/create.html 에 있어요
        label_suffix="",
        required=True,
    )

    def clean_photo(self):
        photo = self.cleaned_data["photo"]
        if photo.size > MAX_MB * 1024 * 1024:
            raise forms.ValidationError(f"{MAX_MB}MB 이하 사진만 올릴 수 있어요.")
        return photo
