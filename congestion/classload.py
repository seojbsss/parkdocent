"""강좌정보 CSV → 요일 × 시간대 정원 합계 (Django 없이도 돌아가는 순수 pandas 함수).

강좌정보 CSV 컬럼(data.go.kr 15101610): 시작월, 강좌코드명, 강좌명, 시작종료시간("19:00~19:50"),
                                       정원, 요일("월,수,금"), 강습반 …
"""
import pandas as pd

WEEKDAY_INDEX = {d: i for i, d in enumerate("월화수목금토일")}


def _hours_covered(span):
    """'11:20~12:50' → [11, 12],  '19:00~19:50' → [19]"""
    try:
        start, end = [s.strip() for s in str(span).split("~")]
        sh, sm = map(int, start.split(":"))
        eh, em = map(int, end.split(":"))
    except Exception:
        return []
    last = eh if em > 0 else eh - 1
    return list(range(sh, last + 1)) if last >= sh else [sh]


def aggregate_classes(df, month=None, keyword=None):
    """month: 'YYYY-MM' (없으면 가장 최근 시작월), keyword: 강좌코드명에 포함될 단어 (예: '수영')
    반환: (DataFrame[weekday, hour, capacity_sum], 사용한 month)"""
    df = df.copy()
    df["시작월"] = pd.to_datetime(df["시작월"], errors="coerce")
    df = df.dropna(subset=["시작월"])
    if month:
        target = pd.Timestamp(f"{month}-01")
    else:
        target = df["시작월"].max()
    df = df[df["시작월"] == target]
    if keyword:
        df = df[df["강좌코드명"].astype(str).str.contains(keyword, na=False)]

    rows = []
    for r in df.to_dict("records"):
        cap = r.get("정원")
        cap = 0 if pd.isna(cap) else int(cap)
        days = [WEEKDAY_INDEX[d.strip()] for d in str(r.get("요일", "")).split(",") if d.strip() in WEEKDAY_INDEX]
        for d in days:
            for h in _hours_covered(r.get("시작종료시간")):
                rows.append((d, h, cap))

    out = pd.DataFrame(rows, columns=["weekday", "hour", "capacity_sum"])
    if out.empty:
        return out, target.strftime("%Y-%m")
    out = out.groupby(["weekday", "hour"], as_index=False)["capacity_sum"].sum()
    return out, target.strftime("%Y-%m")
