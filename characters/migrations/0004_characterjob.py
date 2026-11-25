# 캐릭터 생성 작업(CharacterJob) 표 추가 — 현수 님 캐릭터 생성기(워커) 연동

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('characters', '0003_character_image_aha_character_image_happy_and_more'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='CharacterJob',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('nickname', models.CharField(max_length=20, verbose_name='이름')),
                ('tone', models.CharField(choices=[('다정', '다정'), ('씩씩', '씩씩'), ('츤데레', '츤데레')], default='다정', max_length=10, verbose_name='말투')),
                ('photo', models.ImageField(blank=True, upload_to='character_jobs/', verbose_name='임시 사진')),
                ('status', models.CharField(choices=[('pending', '대기 중'), ('running', '만드는 중'), ('done', '완료'), ('failed', '실패')], default='pending', max_length=10, verbose_name='상태')),
                ('error', models.TextField(blank=True, verbose_name='실패 이유')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='요청 시각')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='마지막 변경')),
                ('character', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='characters.character', verbose_name='만들어진 캐릭터')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='character_jobs', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': '캐릭터 생성 작업',
                'verbose_name_plural': '캐릭터 생성 작업',
                'ordering': ['created_at'],
            },
        ),
    ]
