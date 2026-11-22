# 🏟️ 올림픽공원 혼잡도 도슨트 (가칭)

2026 한국체육산업개발 공공데이터 활용 경진대회 출품작.
사용자가 올린 사진으로 만든 캐릭터가 화면을 걸어 다니며, 공공데이터로 계산한 목적지 혼잡도를 알려주는 웹 서비스.

| 역할 | 이름 | 주로 만지는 파일 |
|---|---|---|
| 데이터 | 이현수 | `congestion/services.py`, `congestion/recommend.py`(규칙), `congestion/management/commands/load_stats.py`, `data/` |
| 백엔드 | 서정빈 | `*/models.py`, `*/views.py`, `*/urls.py`, `config/` |
| 프론트엔드 | 장현지 | `templates/`, `static/` |

---

## 1. 처음 한 번만 (각자 PC에서)

```bash
git clone <저장소 주소>
cd parkdocent

python -m venv venv
source venv/Scripts/activate        # Windows Git Bash  (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt

cp .env.example .env                # 값은 그대로 둬도 개발은 돼요

python manage.py makemigrations accounts congestion characters   # ★ 백엔드만 (처음 한 번, 모델 바꿀 때)
python manage.py migrate
python manage.py load_zones         # 구역 4개 넣기
python manage.py createsuperuser    # admin 계정
python manage.py runserver
```

- http://127.0.0.1:8000/ → 이번 주 캘린더 + 입력 폼
- http://127.0.0.1:8000/admin/ → 데이터 직접 보기·입력 (공연일 EventDay 등)

> 백엔드가 `makemigrations`로 만든 `*/migrations/0001_initial.py`를 push하면,
> 데이터·프론트는 `makemigrations` 없이 `migrate`만 하면 돼요.

## 2. 매일 작업 시작할 때

```bash
git switch main && git pull
git switch feature/내브랜치 && git merge main
python manage.py migrate            # 모델이 바뀌었을 수 있으니
python manage.py runserver
```

## 3. 팀 규칙

- `main`에 직접 push 금지. 각자 `feature/data`, `feature/backend`, `feature/front` 브랜치 → 매일 밤 PR → 백엔드가 합침
- **`models.py` 수정과 `makemigrations`는 백엔드(서정빈)만.** 필드가 필요하면 요청하기
- `.env`, `db.sqlite3`, `media/`, `venv/`는 절대 올리지 않기 (`.gitignore`에 있음)
- **`get_congestion()`의 반환 딕셔너리 키 이름은 바꾸지 않기** (`services.py` 맨 위 주석 참고)

## 4. 데이터 담당(이현수) 가이드

1. pandas로 평균표를 만들어 `data/hourly_stats.csv`로 저장
   - 필수 컬럼: `weekday`(0=월~6=일), `hour`(0~23), `has_event`(True/False), `avg_cars`
   - (선택) `zone` 컬럼에 구역 이름을 넣으면 구역별로, 없으면 모든 구역에 같은 값
2. `python manage.py load_stats` → 화면이 자동으로 진짜 값으로 바뀜
3. 경계값(40/70), 말투별 문장, 계산 방식은 `congestion/services.py`에서 수정
4. 구역별 `capacity`(수용 기준값)는 admin의 구역 목록에서 바로 고칠 수 있음

> 평균표가 DB에 없으면 `services.py`의 `_fake_cars()` 임시 패턴으로 그럴듯한 값이 나와요.
> 그래서 진짜 데이터가 없어도 화면 개발은 계속할 수 있어요.

## 5. 프론트엔드 담당(장현지) 가이드

- `templates/congestion/index.html`, `result.html`은 **동작 확인용 임시 화면**이에요. 자유롭게 교체하세요.
- 각 템플릿 맨 위 주석에 **넘어오는 값 목록**이 있어요.
- 기본 캐릭터 `static/img/default_character.svg`는 임시 그림 → 팀 자체 창작 캐릭터로 교체
- 걷는 캐릭터 CSS는 `static/css/style.css` 아래쪽에 있어요 (`.stage`, `.walker`, `.busy-*`)

## 6. 회원 맞춤 추천 (연령대 · 관심사)

- 회원가입 화면에서 **연령대 · 관심사(여러 개) · 한산한 곳 선호**를 받아요 → `Profile`에 저장
- `/accounts/me/` (상단 "내 정보")에서 언제든 수정
- 메인 화면 맨 위 **"○○ 님을 위한 오늘 추천"** 카드 = `congestion/recommend.py`의 `recommend()`
  - 관심사 → 구역: `INTEREST_ZONES`
  - 연령대 → 추천 시간 범위: `PREFERRED_HOURS` (예: 50대 이상은 오전)
  - 아이·반려동물 동반, 한산 선호면 혼잡한 시간을 "피하세요"로 안내
  - 혼잡도 숫자는 전부 `get_congestion()`에서 나와요 (AI 없음, 규칙 기반)
- 규칙은 **데이터 담당(이현수)**이 근거와 함께 다듬고, 화면 카드는 **프론트(장현지)**가 꾸미면 돼요.
- (디벨롭) 규칙 기반 챗봇이 "나한테 맞는 거 추천해줘" 질문에 `recommend()`로 답하게 연결

## 7. 도트 캐릭터 (사진 → 픽셀아트)

- 상단 **내 캐릭터 → ＋ 새 캐릭터 만들기**: 사진 업로드 + 이름 + 말투 + 도트 크기 + 서약 체크
- `characters/pixelate.py`가 **AI 없이 Pillow로** 도트화 → 비용 0원, 배포 서버에서도 동작
  - `grid`: 24(굵게) / 32(보통) / 48(세밀) · `colors`: 색 개수(기본 16)
- **원본 사진은 저장하지 않고** 도트 PNG만 `media/characters/`에 저장 (EXIF·위치정보도 안 남음)
- 만들 때 크레딧 1개 차감, 첫 캐릭터는 자동으로 **대표**. 목록에서 대표 변경·삭제 가능
- 결과 화면·추천에는 **대표 캐릭터**와 그 말투가 쓰여요

**(선택) 배경 제거로 더 캐릭터답게**
```bash
pip install rembg
```
설치돼 있으면 자동으로 배경을 지우고 인물·반려동물만 도트화해요(없으면 원형으로 잘라요).
처음 실행 때 모델(약 170MB)을 내려받고 메모리를 꽤 써서, 배포 서버에서는 안 될 수 있어요 → 로컬 시연용으로만 써도 OK.

## 8. 남은 작업 (백엔드)

- [x] 캐릭터 업로드(도트화 + 서약 체크 + 크레딧 차감), 내 캐릭터 목록·대표 선택·삭제
- [ ] 11/23~24 실제 사진으로 도트화 확인 → 프론트 템플릿 합치기, 메인 구역 선택(관심사 기반 기본 구역)
- [ ] 11/25 진짜 `get_congestion()`·`load_stats` 연결 → 셋이 통합 테스트
- [ ] 11/26~27 배포 → (선택) 규칙 기반 챗봇 `/chat/` → 실시간 제보 `/report/` → 로컬 LLM
