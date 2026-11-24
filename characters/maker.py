"""캐릭터 그림 만들기: ① 현수 님 생성기(포즈 4장) → (실패하면) ② 예비용 도트화(기본 1장).

views.py 는 make_character() 하나만 불러요.
현수 님 방식이 정해지면 _generate_by_hyunsu() 안쪽만 고치면 돼요.

돌려주는 값: ({"base": PNG, "aha": PNG, "happy": PNG, "think": PNG}, "ai")
            또는 ({"base": PNG}, "dot")   ← 나머지 포즈는 기본 그림으로 대신 보여줘요
"""
import base64
import json
import os
import urllib.request

from .pixelate import pixelate

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
POSE_KEYS = ("base", "aha", "happy", "think")


def _check_png(data, name):
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError(f"{name} 그림이 PNG가 아님")
    return data


def _generate_by_hyunsu(photo):
    """현수 님 이미지 생성기 호출 → {포즈: PNG bytes}.

    임시 약속 (현수 님과 맞추면 바꿔요):
      · .env 의 CHARACTER_GENERATOR_URL 로 사진 bytes 를 POST
      · 응답이 PNG 한 장이면 → 기본 포즈로만 사용
      · 응답이 JSON {"base": "<base64>", "aha": ..., "happy": ..., "think": ...} 이면 → 포즈 4장
    """
    url = os.getenv("CHARACTER_GENERATOR_URL", "").strip()
    if not url:
        raise RuntimeError("CHARACTER_GENERATOR_URL 이 비어 있음")

    timeout = float(os.getenv("CHARACTER_GENERATOR_TIMEOUT", "60"))
    photo.seek(0)
    req = urllib.request.Request(
        url,
        data=photo.read(),
        headers={"Content-Type": getattr(photo, "content_type", None) or "application/octet-stream"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read()

    if body.startswith(PNG_SIGNATURE):
        return {"base": body}

    data = json.loads(body)
    poses = {k: _check_png(base64.b64decode(data[k]), k) for k in POSE_KEYS if data.get(k)}
    if "base" not in poses:
        raise ValueError("생성기 응답에 기본(base) 포즈가 없음")
    return poses


def make_character(photo, grid=32):
    """({포즈: PNG bytes}, 만든 방법) — 만든 방법은 'ai' 또는 'dot'."""
    try:
        poses = _generate_by_hyunsu(photo)
        print(f"[캐릭터] 현수 님 생성기로 만들었어요 (포즈 {len(poses)}장)")
        return poses, "ai"
    except Exception as e:
        print(f"[캐릭터] 생성기 사용 안 함 → 도트화로 대체: {e}")

    photo.seek(0)                      # 위에서 한 번 읽었을 수 있어서 처음으로 되감기
    return {"base": pixelate(photo, grid=grid)}, "dot"
