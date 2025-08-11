# level_dashboard_ko.py
# Streamlit 앱: 레벨 분포 분석 대시보드
# 실행: streamlit run level_dashboard_ko.py

import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="코박 레벨 분포 분석 대시보드", layout="wide")

st.title("📊 코박 레벨 분포 분석 대시보드")
st.caption(
    "CSV 또는 엑셀(.csv, .xlsx, .xls) 파일로 레벨별 유저 수 데이터를 업로드하면 분포, 구간별 통계, 밀집 구간을 시각적으로 확인할 수 있습니다."
)

# 사이드바: 데이터 업로드
st.sidebar.header("1) 데이터 업로드")
uploaded = st.sidebar.file_uploader(
    "CSV 또는 엑셀 파일 업로드 (필수 컬럼: level, count)",
    type=["csv", "xlsx", "xls"],
)
sep = st.sidebar.text_input("CSV 구분자 (비워두면 자동 인식)", value="")
has_header = st.sidebar.checkbox("첫 행을 헤더로 사용", value=True)
excel_sheet = st.sidebar.text_input("엑셀 시트명 (비우면 첫 시트 사용)", value="")
st.sidebar.divider()

# 예시 포맷
with st.expander("샘플 CSV 형식 보기"):
    st.code("level,count\n1,532\n2,410\n3,388\n...\n50,12", language="csv")


def read_tabular(file, filename, sep, header, excel_sheet):
    name = (filename or "").lower()
    if name.endswith(".csv"):
        if sep.strip() == "":
            df = pd.read_csv(file, header=0 if header else None)
        else:
            df = pd.read_csv(file, sep=sep, header=0 if header else None)
        return df
    elif name.endswith(".xlsx") or name.endswith(".xls"):
        # 엑셀: 시트 선택
        sheet = 0 if excel_sheet.strip() == "" else excel_sheet.strip()
        df = pd.read_excel(file, header=0 if header else None, sheet_name=sheet)
        return df
    else:
        # 포맷 모호 시 CSV -> 엑셀 순으로 시도
        try:
            df = pd.read_csv(file, header=0 if header else None)
            return df
        except Exception:
            file.seek(0)
            try:
                df = pd.read_excel(file, header=0 if header else None)
                return df
            except Exception as e:
                raise e


# 데이터 준비
if uploaded is not None:
    try:
        df_raw = read_tabular(uploaded, uploaded.name, sep, has_header, excel_sheet)
        # 컬럼 소문자/트림
        df_raw.columns = [str(c).strip().lower() for c in df_raw.columns]
        # 컬럼 이름 매핑
        col_map = {}
        for c in df_raw.columns:
            if c in ["level", "lvl", "user_level"]:
                col_map[c] = "level"
            if c in ["count", "cnt", "n", "users", "num_users"]:
                col_map[c] = "count"
        df = df_raw.rename(columns=col_map).copy()

        # level만 있을 때: 각 행을 1명으로 처리
        if "level" in df.columns and "count" not in df.columns:
            df["count"] = 1

        # 필수 컬럼 검증
        if "level" not in df.columns or "count" not in df.columns:
            st.error(
                "필수 컬럼을 찾을 수 없습니다. 'level'과 'count' 컬럼을 포함해 주세요."
            )
            st.stop()

        # 타입 정리
        df = df[["level", "count"]].copy()
        df["level"] = pd.to_numeric(df["level"], errors="coerce")
        df["count"] = pd.to_numeric(df["count"], errors="coerce")
        df = df.dropna()
        df["level"] = df["level"].astype(int)
        df["count"] = df["count"].astype(int)

        # 중복 레벨 합산
        df = df.groupby("level", as_index=False)["count"].sum()

        st.success(f"{uploaded.name} 파일을 불러왔습니다.")
    except Exception as e:
        st.exception(e)
        st.stop()
else:
    st.info("시작하려면 CSV 또는 엑셀 파일을 업로드하세요.")
    st.stop()

# 사이드바: 설정
st.sidebar.header("2) 분석 설정")
max_level = int(df["level"].max())
min_level = int(df["level"].min())
level_range = st.sidebar.slider(
    "레벨 범위 필터",
    min_value=min_level,
    max_value=max_level,
    value=(min_level, max_level),
)
smooth_window = st.sidebar.slider(
    "이동평균 윈도우(레벨 수)",
    min_value=1,
    max_value=25,
    value=5,
    help="레벨 축 기준 이동평균으로 추세선을 스무딩합니다.",
)
bucket_size = st.sidebar.slider(
    "버킷 크기(레벨 구간)", min_value=1, max_value=50, value=10
)
top_k_windows = st.sidebar.slider(
    "밀집 구간 개수 (Top-K)", min_value=1, max_value=20, value=5
)
window_width = st.sidebar.slider(
    "밀집 구간 창 너비(레벨 수)", min_value=3, max_value=50, value=10
)

filtered = (
    df[(df["level"] >= level_range[0]) & (df["level"] <= level_range[1])]
    .sort_values("level")
    .reset_index(drop=True)
)

# 파생 지표
total_users = int(filtered["count"].sum())
unique_levels = int(filtered.shape[0])

# 가중 통계 (유저 수를 가중치로)
repeated_levels = np.repeat(filtered["level"].to_numpy(), filtered["count"].to_numpy())
if len(repeated_levels) > 0:
    mean_level = float(np.mean(repeated_levels))
    median_level = float(np.median(repeated_levels))
    p75 = float(np.percentile(repeated_levels, 75))
    p90 = float(np.percentile(repeated_levels, 90))
    p95 = float(np.percentile(repeated_levels, 95))
    p99 = float(np.percentile(repeated_levels, 99))
else:
    mean_level = median_level = p75 = p90 = p95 = p99 = float("nan")

# KPI 요약
kpi1, kpi2, kpi3, kpi4, kpi5, kpi6, kpi7 = st.columns(7)
kpi1.metric("총 유저수", f"{total_users:,}")
kpi2.metric("유니크 레벨 수", f"{unique_levels:,}")
kpi3.metric("평균 레벨", f"{mean_level:.2f}")
kpi4.metric("중앙값(p50)", f"{median_level:.0f}")
kpi5.metric("상위 25%(p75)", f"{p75:.0f}")
kpi6.metric("상위 10%(p90)", f"{p90:.0f}")
kpi7.metric("상위 1%(p99)", f"{p99:.0f}")

st.divider()

# 메인 차트
left, right = st.columns([2, 1])

with left:
    st.subheader("레벨 분포 (막대)")
    st.bar_chart(filtered.set_index("level")["count"])

    st.subheader("추세선 (이동평균)")
    s = filtered.set_index("level")["count"]
    smoothed = s.rolling(window=smooth_window, min_periods=1, center=True).mean()
    st.line_chart(smoothed)

with right:
    st.subheader("누적 분포")
    cum = filtered.sort_values("level").copy()
    cum["cum_users"] = cum["count"].cumsum()
    cum["cum_ratio"] = cum["cum_users"] / total_users if total_users > 0 else 0
    st.area_chart(cum.set_index("level")["cum_ratio"])

    st.subheader("상/하위 레벨 미리보기")
    c1, c2 = st.columns(2)
    c1.dataframe(filtered.head(10), use_container_width=True, hide_index=True)
    c2.dataframe(filtered.tail(10), use_container_width=True, hide_index=True)

st.divider()

# 버킷 세그먼트
st.subheader("레벨 구간별(버킷) 세그먼트")


def bucketize(level, size):
    # 예: 1-10, 11-20
    start = ((level - 1) // size) * size + 1
    end = start + size - 1
    return f"{start}-{end}"


seg = filtered.copy()
seg["bucket"] = seg["level"].apply(lambda x: bucketize(x, bucket_size))
seg = seg.groupby("bucket", as_index=False)["count"].sum()
seg["ratio"] = seg["count"] / total_users if total_users > 0 else 0

b1, b2 = st.columns([2, 1])
with b1:
    st.bar_chart(seg.set_index("bucket")["count"])
with b2:
    st.dataframe(
        seg.sort_values("count", ascending=False),
        use_container_width=True,
        hide_index=True,
    )

st.divider()

# 밀집 구간(연속 레벨대) 탐지
st.subheader("상위 밀집 구간 (연속 레벨대)")
lv = filtered["level"].to_numpy()
cnt = filtered["count"].to_numpy()
# 연속 구간 계산을 위해 레벨 빈칸 채우기
full_levels = np.arange(level_range[0], level_range[1] + 1)
full_counts = np.zeros_like(full_levels, dtype=int)
level_to_idx = {l: i for i, l in enumerate(full_levels)}
for l, c in zip(lv, cnt):
    full_counts[level_to_idx[l]] = c

win = int(window_width)
if win > 0 and win <= len(full_counts):
    roll = np.convolve(full_counts, np.ones(win, dtype=int), "valid")
    idx = np.argsort(roll)[::-1][:top_k_windows]
    records = []
    for i in idx:
        start = int(full_levels[i])
        end = int(full_levels[i + win - 1])
        users = int(roll[i])
        records.append(
            {
                "구간": f"{start}-{end}",
                "유저수": users,
                "비율": users / total_users if total_users > 0 else 0,
            }
        )
    top_ranges = pd.DataFrame(records)
    st.dataframe(top_ranges, use_container_width=True, hide_index=True)
else:
    st.info(
        "데이터가 부족하거나 창 너비가 큽니다. 창 너비를 줄이거나 업로드 범위를 넓혀보세요."
    )

st.divider()

# 데이터 내보내기
st.subheader("파생 데이터 내보내기")
export_choice = st.selectbox(
    "내보낼 테이블 선택",
    ["레벨별_카운트", "스무딩", "누적분포", "버킷_요약"],
)

if export_choice == "레벨별_카운트":
    export_df = filtered
elif export_choice == "스무딩":
    export_df = smoothed.reset_index().rename(columns={"count": "smoothed_count"})
elif export_choice == "누적분포":
    export_df = cum[["level", "cum_users", "cum_ratio"]]
else:
    export_df = seg

csv = export_df.to_csv(index=False).encode("utf-8")
st.download_button(
    "CSV 다운로드", csv, file_name=f"{export_choice}.csv", mime="text/csv"
)

# 사이드바: 팁
st.sidebar.header("팁")
st.sidebar.markdown(
    "- 필수 컬럼: `level`, `count` (대소문자 무관)\n"
    "- `level`만 있으면 각 행을 유저 1명(`count=1`)으로 처리합니다.\n"
    "- 엑셀 파일은 시트명을 비우면 첫 번째 시트를 사용합니다.\n"
    "- [레벨 범위 필터]로 특정 구간만 집중 분석할 수 있습니다.\n"
    "- [버킷 크기]로 1-10, 11-20처럼 구간을 묶어 비교할 수 있습니다.\n"
    "- [밀집 구간]은 연속된 레벨대 중 유저가 몰린 구간을 Top-K로 보여줍니다."
)
