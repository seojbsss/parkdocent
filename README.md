# 🏟️ 올림픽공원 혼잡도 도슨트 (가칭)

2026 한국체육산업개발 공공데이터 활용 경진대회 출품작.
사용자가 올린 사진으로 만든 캐릭터가 화면을 걸어 다니며, 공공데이터로 계산한 목적지 혼잡도를 알려주는 웹 서비스.

| 역할 | 이름 | 주로 만지는 파일 |
|---|---|---|
| 데이터 | 이현수 | `data/congestion_table.csv`(예측표), `congestion/services.py`(등급 경계), `congestion/recommend.py`·`personal.py`(규칙) |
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

- http://127.0.0.1:8000/ → 맞춤 추천 + 구역 탭 + 이번 주 캘린더 + 입력 폼
- http://127.0.0.1:8000/admin/ → 데이터 직접 보기·입력 (공연·대관 일정, 공휴일 등)

**데이터 넣기 (원본 CSV는 `data/raw/`에 두기 — GitHub엔 안 올라가요)**
```bash
python manage.py load_facilities data/raw/편의시설.csv                 # 화장실·음수대·편의점 위치
python manage.py load_classload  data/raw/수영장강좌.csv --keyword 수영  # 요일×시간 수영 강좌 정원 합계
python manage.py load_stats                                            # data/congestion_table.csv (데이터 담당)
python manage.py load_holidays 2026 --months 11 12                     # 공휴일 (DATA_GO_KR_KEY 필요)
```
예측표가 아직 없으면 화면은 `services.py`의 임시 패턴으로 돌아가요.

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

## 4. 데이터 담당(이현수) 가이드 — '혼잡도 구하는 방법 구체화' 연동

웹은 통계 모델을 직접 돌리지 않고, **미리 계산한 예측표(CSV)**를 받아 조회만 해요.

1. GLM(음이항·감마) 예측값을 같은 구역·시간대의 2025년 분포로 **백분위(0~100)** 지수화
2. 조건 조합별로 `data/congestion_table.csv` 저장 (예시: `data/congestion_table_sample.csv`)

   | 컬럼 | 필수 | 값 |
   |---|---|---|
   | `zone` | 선택 | 구역 이름 (`KSPO DOME 주변` 등). 없으면 모든 구역에 같은 값 |
   | `weekday`, `hour` | ✅ | 0=월~6=일, 0~23 |
   | `holiday` | 선택 | 0/1 |
   | `event_scale` | 선택 | 0 없음 / 1 중간 / 2 대형 (`services.py`의 `BIG_EVENT_AUDIENCE`로 구간) |
   | `rain` | 선택 | 0/1 |
   | `crowd_index`, `parking_index` | ✅ | 0~100 |
   | `factors` | 선택 | 주요 요인 `"대형 공연,주말"` (계수 exp(β) 큰 순) |

   → **수요일까지는 필수 컬럼만 있는 간단한 표**로 먼저 넘기고, GLM 예측표가 나오면 같은 파일명으로 교체
3. `python manage.py load_stats` → 화면이 바로 진짜 값으로 바뀜
4. 조건이 딱 맞는 행이 없으면 `강수→공휴일→공연 규모` 순으로 조건을 풀어서 찾아요 (`services._lookup`)
5. 등급 경계: `services.py`의 `CROWD_BOUNDS`(기본 40/80 = 하위 40%·상위 20%), `PARKING_BOUNDS`(주차장 혼잡도 실제 기록에 맞게 조정)
6. 공연 규모·시작 시간은 admin **공연·대관 일정**(`audience`, `start_time`)에 넣으면 자동 반영
7. 도로 등급(TOPIS)·강수 예보는 `services.get_road_level()`, `will_rain()` 자리만 만들어 둠 (선택)

## 5. 프론트엔드 담당(장현지) 가이드

- `templates/congestion/index.html`, `result.html`은 **동작 확인용 임시 화면**이에요. 자유롭게 교체하세요.
- 각 템플릿 맨 위 주석에 **넘어오는 값 목록**이 있어요.
- 기본 캐릭터 `static/img/default_character.svg`는 임시 그림 → 팀 자체 창작 캐릭터로 교체
- 걷는 캐릭터 CSS는 `static/css/style.css` 아래쪽에 있어요 (`.stage`, `.walker`, `.busy-*`)
- **모든 화면을 돌아다니는 캐릭터 + 챗봇 창**은 `templates/base.html` 맨 아래, 동작은 `static/js/buddy.js`, 모양은 `style.css`의 `.buddy`, `.chat*`, `.chip`
  - 캐릭터 정보는 모든 템플릿에서 `{{ buddy.name }}`, `{{ buddy.tone }}`, `{{ buddy.image }}`, `{{ buddy.is_default }}` (`characters/context_processors.py`)
  - 아무 버튼에나 `data-open-chat`을 붙이면 누를 때 챗봇이 열려요

## 5-1. 챗봇 ("언제, 어디로 가세요?")

- 메인 화면 구조: **① 관심사 기반 오늘 추천 1개 → ② 4개 구역 '지금' 혼잡도 → ③ 챗봇** (일주일 캘린더는 뺐어요)
- 챗봇은 **정해진 질문만** 차례로 해요: 언제 → 몇 시 → 어디(모르면 "하고 싶은 것"으로 골라 줌) → 이동수단 → 혼잡도 답
  - 회원가입 정보는 안 쓰고 **챗봇에서 고른 답만** 써요
  - 버튼 대신 글자로 "내일 오후 3시 수영장 차로"처럼 써도 알아들어요 (키워드 방식, AI 없음)
  - "캐릭터", "사진", "모습" 같은 말을 하면 **캐릭터 만들기 화면**으로 안내해요. 챗봇 창 위 "🎨 캐릭터 설정"도 같은 곳
- 챗봇의 이름·말투 = **대표 캐릭터**의 이름·말투 (캐릭터가 없으면 기본 캐릭터 "공원이", 다정 말투)
- 오늘을 물어보면 챗봇이 **지금 날씨**도 같이 말해요
- 코드: 질문 규칙 `congestion/chat.py`의 `reply()` · 주소 `/chat/api/` (`views.chat_api`) · 말투별 문장 `QUESTIONS`

## 5-2. 오늘 날씨 (기상청)

- 메인 화면 맨 위에 **올림픽공원 지금 날씨**(기온·하늘·비/눈·습도·바람 + 한 줄 안내)가 나와요 → `congestion/weather.py`
- 쓰는 API: data.go.kr **기상청_단기예보 ((구)_동네예보) 조회서비스** (15084084) — 초단기실황 + 초단기예보
  - data.go.kr 에서 **활용신청**만 하면 돼요 (보통 바로 승인). 키는 공휴일 API와 같은 `DATA_GO_KR_KEY`
- 키가 없거나 기상청이 3초 안에 응답하지 않으면 **날씨 칸만 숨겨지고** 나머지 화면은 그대로 나와요
- 30분 동안 결과를 기억해요(캐시). 터미널에 `[날씨] …` 메시지로 실패 이유가 찍혀요

## 6. 회원 맞춤 추천 · 개인화 보조

- 회원가입에서 **연령대 · 이동수단 · 관심 운동/목적(여러 개) · 자주 가는 곳 · 한산 선호**를 받아요 → `Profile`
  - **이동수단이 자가용이면 주차 지수**, 도보·대중교통이면 **인파 지수**를 대표로 보여줘요 (설계 7번)
- 개인화 보조 문장 = `congestion/personal.py` (혼잡도 계산에는 안 씀)
  - 수영 → 강좌가 몰리는 시간 (`ClassLoad`), 러닝·산책·아이·반려동물 → 가까운 화장실·음수대 (`Facility`)
  - 자가용 → 구역의 관련 주차장 (admin 구역 목록의 `parking_lots`에 데이터 담당이 입력)
- `/accounts/me/` (상단 "내 정보")에서 언제든 수정
- 메인 화면 맨 위 **"○○ 님을 위한 오늘 추천"** 카드 1개 = `congestion/recommend.py`의 `recommend()`
  - 관심사 → 구역: `INTEREST_ZONES`
  - 연령대 → 추천 시간 범위: `PREFERRED_HOURS` (예: 50대 이상은 오전)
  - 아이·반려동물 동반, 한산 선호면 혼잡한 시간을 "피하세요"로 안내
  - 혼잡도 숫자는 전부 `get_congestion()`에서 나와요 (AI 없음, 규칙 기반)
- 규칙은 **데이터 담당(이현수)**이 근거와 함께 다듬고, 화면 카드는 **프론트(장현지)**가 꾸미면 돼요.

## 7. 도트 캐릭터 (사진 → 픽셀아트)

- 상단 **내 캐릭터 → ＋ 새 캐릭터 만들기**: 사진 업로드 + 이름 + 말투 + 도트 크기 + 서약 체크
- `characters/pixelate.py`가 **AI 없이 Pillow로** 도트화 → 비용 0원, 배포 서버에서도 동작
  - `grid`: 24(굵게) / 32(보통) / 48(세밀) · `colors`: 색 개수(기본 16)
- **원본 사진은 저장하지 않고** 도트 PNG만 `media/characters/`에 저장 (EXIF·위치정보도 안 남음)
- 만들 때 크레딧 1개 차감, 첫 캐릭터는 자동으로 **대표**. 목록에서 대표 변경·삭제 가능
- 결과 화면·추천에는 **대표 캐릭터**와 그 말투가 쓰여요

**(선택) 배경 제거로 더 캐릭터답게**
```bash
pip install "rembg[cpu]"
```
설치돼 있으면 자동으로 배경을 지우고 인물·반려동물만 도트화해요(없으면 원형으로 잘라요).
처음 실행 때 모델(약 170MB)을 내려받고 메모리를 꽤 써서, 배포 서버에서는 안 될 수 있어요 → 로컬 시연용으로만 써도 OK.

## 8. 남은 작업 (백엔드)

- [x] 캐릭터 업로드(도트화 + 서약 체크 + 크레딧 차감), 내 캐릭터 목록·대표 선택·삭제
- [x] 혼잡도 설계 반영: 인파·주차 지수, 이동수단, 공휴일·공연 규모, 편의시설·강좌 개인화, 구역 탭
- [ ] 11/23~24 실제 사진으로 도트화 확인 → 프론트 템플릿 합치기
- [ ] 11/25 진짜 `get_congestion()`·`load_stats` 연결 → 셋이 통합 테스트
- [ ] 11/26~27 배포 → (선택) 규칙 기반 챗봇 `/chat/` → 실시간 제보 `/report/` → 로컬 LLM
