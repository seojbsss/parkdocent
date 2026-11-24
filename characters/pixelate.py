"""
사용자 사진 → 도트(픽셀아트) 캐릭터.  AI 없이 Pillow 만 사용 → 비용 0원, 배포 서버에서도 동작.

과정
  1) 휴대폰 사진 회전 보정 + 정사각형으로 가운데 자르기
  2) (선택) 배경 제거 — rembg 가 설치돼 있으면 사용, 없으면 원형으로 잘라 배경 정리
  3) 색감 살짝 올리기 → 작게 줄이기(grid×grid) → 색 개수 줄이기(colors)
  4) 테두리(외곽선) 1칸 그리기
  5) NEAREST 로 크게 키우기 → 또렷한 도트 느낌
  6) PNG 로 저장 (EXIF·위치정보는 남지 않음)

조절값
  grid   : 도트 칸 수 (24=굵은 도트, 32=기본, 48=세밀)
  colors : 색 개수 (8~24)
"""
import os
from io import BytesIO

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

_remove_bg = None
_rembg_checked = False


def _get_remove_bg():
    """배경 제거(선택, pip install "rembg[cpu]")는 필요할 때 한 번만 불러와요.
    모델은 .env 의 REMBG_MODEL 로 바꿀 수 있어요 (기본 u2net / 예: isnet-general-use, u2net_human_seg).
    없거나 고장 나도 서버는 안 멈추고 원형 마스크로 대체해요."""
    global _remove_bg, _rembg_checked
    if not _rembg_checked:
        _rembg_checked = True
        try:
            from rembg import new_session, remove
            session = new_session(os.getenv("REMBG_MODEL", "u2net"))
            _remove_bg = lambda img: remove(img, session=session)
        except (Exception, SystemExit) as e:   # rembg 는 onnxruntime 이 없으면 SystemExit 을 던져요
            print(f"[도트화] 배경 제거 사용 안 함: {e}")
            _remove_bg = None
    return _remove_bg

OUTLINE_COLOR = (40, 32, 48, 255)


def _subject_mask(img_rgba, size):
    """배경 제거 결과의 알파, 또는 원형 마스크."""
    remove_bg = _get_remove_bg()
    if remove_bg is not None:
        try:
            cut = remove_bg(img_rgba)
            if isinstance(cut, Image.Image):
                return cut.getchannel("A")
        except Exception as e:
            print(f"[도트화] 배경 제거 실패 → 원형으로 대체: {e}")
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    return mask


def pixelate(photo, grid=32, colors=16, out_size=256, outline=True):
    """photo: 업로드 파일(파일 객체) 또는 경로.  반환: PNG bytes."""
    base = 512
    img = Image.open(photo)
    img = ImageOps.exif_transpose(img).convert("RGBA")
    img = ImageOps.fit(img, (base, base), Image.LANCZOS)

    alpha = _subject_mask(img, base)

    rgb = img.convert("RGB")
    rgb = ImageEnhance.Color(rgb).enhance(1.35)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.15)

    # 작게 줄이고 색 개수 줄이기
    inner = grid - 2                                   # 테두리 1칸씩 여유
    small = rgb.resize((inner, inner), Image.BOX)
    small = small.quantize(colors=colors, method=Image.Quantize.MEDIANCUT).convert("RGBA")
    small_alpha = alpha.resize((inner, inner), Image.BOX).point(lambda a: 255 if a >= 128 else 0)
    small.putalpha(small_alpha)

    canvas = Image.new("RGBA", (grid, grid), (0, 0, 0, 0))
    canvas.paste(small, (1, 1), small)

    if outline:
        a = canvas.getchannel("A")
        grown = a.filter(ImageFilter.MaxFilter(3))       # 한 칸 넓힌 모양
        edge = Image.eval(grown, lambda v: v).point(lambda v: 255 if v else 0)
        edge_only = Image.composite(Image.new("L", a.size, 255), Image.new("L", a.size, 0),
                                    Image.eval(a, lambda v: 255 - v))   # 원래 투명했던 칸
        edge_mask = Image.composite(edge, Image.new("L", a.size, 0), edge_only)
        line = Image.new("RGBA", canvas.size, OUTLINE_COLOR)
        canvas = Image.composite(line, canvas, edge_mask)

    big = canvas.resize((out_size, out_size), Image.NEAREST)
    buf = BytesIO()
    big.save(buf, "PNG")
    return buf.getvalue()
