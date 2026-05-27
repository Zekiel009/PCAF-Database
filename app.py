# app.py
import streamlit as st
from extraction.engine import extract_carbon_data

st.set_page_config(page_title="ESG 碳排放数据提取", layout="wide")
st.title("ESG 碳排放数据提取")
st.caption("上传ESG报告PDF，自动提取Scope 1/2/3排放数据、碳减排及强度指标")

uploaded_file = st.file_uploader("选择PDF文件", type=["pdf"])

if uploaded_file is None:
    st.info("请上传一个ESG报告PDF文件")
    st.stop()

if uploaded_file.type != "application/pdf":
    st.warning("请上传PDF格式的文件")
    st.stop()

# --- Extraction ---
with st.spinner("正在分析PDF..."):
    pdf_bytes = uploaded_file.read()
    result = extract_carbon_data(pdf_bytes)

if result["error"] and not result["data"]:
    st.error(result["error"])
    if "API" in result["error"]:
        if st.button("重试"):
            st.rerun()
    st.stop()

if not result["data"]:
    st.info("未能从该PDF中提取到碳排放数据")
    st.stop()

# --- Display results ---
if result["error"]:
    st.warning(result["error"])

st.success(f"提取完成，共找到 {len(result['data'])} 条数据")

sorted_data = sorted(
    result["data"],
    key=lambda d: (d.get("year", 0) or 0),
    reverse=True,
)

FIELD_LABELS = [
    ("scope1", "Scope 1 排放"),
    ("scope2_market", "Scope 2 排放 (Market-based)"),
    ("scope2_location", "Scope 2 排放 (Location-based)"),
    ("scope3", "Scope 3 排放"),
    ("carbon_reduction", "碳减排"),
    ("intensity", "排放强度"),
]


def format_value(value, unit=None):
    if value is None:
        return "—"
    if isinstance(value, (int, float)):
        s = f"{value:,.0f}"
    else:
        s = str(value)
    if unit:
        s += f" {unit}"
    return s


for item in sorted_data:
    year = item.get("year", "未知")
    with st.container(border=True):
        st.subheader(f"{year} 年度" if year != "未知" else "数据")

        col1, col2 = st.columns([1, 2])

        with col1:
            for key, label in FIELD_LABELS:
                val = item.get(key)
                if key in ("scope1", "scope2_market", "scope2_location", "scope3"):
                    display = format_value(val, "t CO₂e")
                elif key == "intensity":
                    unit = item.get("intensity_unit")
                    display = format_value(val, unit)
                else:
                    display = format_value(val)
                st.metric(label=label, value=display)

        source_page = item.get("source_page")
        if source_page and source_page in result["page_images"]:
            with col2:
                st.image(
                    result["page_images"][source_page],
                    caption=f"来源: 第 {source_page} 页",
                    use_container_width=True,
                )

        st.divider()
