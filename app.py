import io
import re
import struct
import pandas as pd
import streamlit as st


st.set_page_config(
    page_title="脱硫系统运行数据转换",
    page_icon="🏭",
    layout="wide"
)

# ===============================
# 页面样式
# ===============================
st.markdown("""
<style>
    .stApp {
        background: linear-gradient(180deg, #0f172a 0%, #111827 100%);
        color: #e5e7eb;
    }

    .main-title {
        font-size: 34px;
        font-weight: 800;
        color: #f8fafc;
        margin-bottom: 6px;
        letter-spacing: 1px;
    }

    .sub-title {
        color: #94a3b8;
        font-size: 15px;
        margin-bottom: 18px;
    }

    .block-card {
        background: rgba(30, 41, 59, 0.95);
        border: 1px solid rgba(148, 163, 184, 0.18);
        border-radius: 14px;
        padding: 18px 20px;
        margin-bottom: 16px;
        box-shadow: 0 8px 24px rgba(0,0,0,0.18);
    }

    .metric-box {
        background: linear-gradient(135deg, #1e293b, #0f172a);
        border: 1px solid rgba(59, 130, 246, 0.28);
        border-radius: 14px;
        padding: 16px;
        text-align: center;
    }

    .metric-title {
        font-size: 14px;
        color: #94a3b8;
        margin-bottom: 8px;
    }

    .metric-value {
        font-size: 28px;
        font-weight: 700;
        color: #38bdf8;
    }

    .section-title {
        font-size: 20px;
        font-weight: 700;
        color: #f8fafc;
        margin-bottom: 10px;
        border-left: 4px solid #38bdf8;
        padding-left: 10px;
    }

    div[data-testid="stFileUploader"] {
        background: rgba(15, 23, 42, 0.8);
        border: 1px dashed rgba(56, 189, 248, 0.45);
        border-radius: 12px;
        padding: 10px;
    }

    div[data-testid="stDownloadButton"] > button {
        background: linear-gradient(90deg, #0ea5e9, #2563eb);
        color: white;
        border: none;
        border-radius: 10px;
        font-weight: 700;
    }

    div[data-testid="stButton"] > button {
        background: linear-gradient(90deg, #0284c7, #1d4ed8);
        color: white;
        border: none;
        border-radius: 10px;
        font-weight: 700;
    }

    section[data-testid="stSidebar"] {
        background: #0b1220;
        border-right: 1px solid rgba(148, 163, 184, 0.16);
    }

    .small-note {
        color: #cbd5e1;
        font-size: 13px;
        line-height: 1.7;
    }
</style>
""", unsafe_allow_html=True)


# ===============================
# 精确中文名称映射（按你提供的表逐个写）
# ===============================
EXACT_CN_MAP = {
    r"ANALOG\AT3101": "分析仪",
    r"ANALOG\AT3101A": "进口SO2",
    r"ANALOG\AT3101B": "进口粉尘",
    r"ANALOG\AT3101C": "进口HF",
    r"ANALOG\AT3102": "进口流量",
    r"ANALOG\CVR3101": "1#弧形阀",
    r"ANALOG\CVR3102": "2#弧形阀",
    r"ANALOG\FT3100": "用水流量累计",
    r"ANALOG\FT3101": "1#水枪流量",
    r"ANALOG\FT3102": "2#水枪流量",
    r"ANALOG\FT3103": "3#水枪流量",
    r"ANALOG\FT3104": "4#水枪流量",
    r"ANALOG\FT3105": "5#水枪流量",
    r"ANALOG\FT3106": "6#水枪流量",
    r"ANALOG\FT_W": "水枪总流量",
    r"ANALOG\H1": "1#除尘器粉尘高报警",
    r"ANALOG\H2": "2#除尘器粉尘高报警",
    r"ANALOG\H3": "3#除尘器粉尘高报警",
    r"ANALOG\H4": "4#除尘器粉尘高报警",
    r"ANALOG\H5": "5#除尘器粉尘高报警",
    r"ANALOG\H6": "6#除尘器粉尘高报警",
    r"ANALOG\H7": "7#除尘器粉尘高报警",
    r"ANALOG\H8": "8#除尘器粉尘高报警",
    r"ANALOG\ITFBC3101": "1#溜槽风机电流",
    r"ANALOG\ITFBC3102": "2#溜槽风机电流",
    r"ANALOG\ITFBR3101": "1#缓冲装置气提风机电流",
    r"ANALOG\ITFBR3102": "2#缓冲装置气提风机电流",
    r"ANALOG\ITVC3101": "脱硫剂仓下绞龙变频器反馈",
    r"ANALOG\LT3101": "水箱液位",
    r"ANALOG\LT3102": "脱硫剂仓料位",
    r"ANALOG\LT3103": "脱硫灰仓料位",
    r"ANALOG\PDT3101": "1#除尘器差压",
    r"ANALOG\PDT3102": "2#除尘器差压",
    r"ANALOG\PDT3103": "3#除尘器差压",
    r"ANALOG\PDT3104": "4#除尘器差压",
    r"ANALOG\PDT3105": "5#除尘器差压",
    r"ANALOG\PDT3106": "6#除尘器差压",
    r"ANALOG\PDT3107": "7#除尘器差压",
    r"ANALOG\PDT3108": "8#除尘器差压",
    r"ANALOG\PT3101": "1#脱硫塔入口压力",
    r"ANALOG\PT3101A": "缓冲装置1#气提出口压力",
    r"ANALOG\PT3101B": "缓冲装置2#气提出口压力",
    r"ANALOG\PT3102": "2#脱硫塔出口压力",
    r"ANALOG\PT3104": "脱硫灰仓气提压力",
    r"ANALOG\PT3105": "溜槽风机出口压力",
    r"ANALOG\PT3106A": "1#压缩空气",
    r"ANALOG\PT3106B": "塔底绞龙电流",
    r"ANALOG\PT3107": "阀架压缩空气压力",
    r"ANALOG\PT3108": "阀架水泵出口压力",
    r"ANALOG\TE3101A": "脱硫塔入口温度1#",
    r"ANALOG\TE3101B": "脱硫塔入口温度2#",
    r"ANALOG\TE3101C": "脱硫塔入口温度3#",
    r"ANALOG\TE3102A": "脱硫塔出口温度1#",
    r"ANALOG\TE3102B": "脱硫塔出口温度2#",
    r"ANALOG\TE3102C": "脱硫塔出口温度3#",
    r"ANALOG\VDF3101": "1#水泵频率反馈",
    r"ANALOG\VDF3102": "2#水泵频率反馈",
    r"ANALOG\OUT_FC": "出口粉尘",
    r"ANALOG\OUT_FT": "出口烟气流量",
    r"ANALOG\OUT_HF": "出口HF",
    r"ANALOG\OUT_SO2": "出口SO2",
    r"ANALOG\SO2_AVERAGGE": "SO2平均值",
    r"ANALOG\SO2_SET": "SO2设定值",
    r"ANALOG\CPT_VAL": "其他",
    r"ANALOG\CVR3103": "3#弧形阀",
    r"ANALOG\TLJ_LL": "其他",
    r"ANALOG\FAN_INLET_V1": "风机",
    r"ANALOG\FAN_INLET_V2": "风机",
    r"ANALOG\PC_PERIOD": "循环周期修改值",
    r"ANALOG\MATERIAL_INPUT": "其他",
    r"ANALOG\WATER_2": "补水",
    r"ANALOG\WATER_1": "补水",
    r"[HY_400]AT3104_AVERAGE_1": "其他",
    r"[HY_400]AT3105_AVERAGE_1": "其他",
    r"[HY_400]AT3105_AVERAGE": "其他",
    r"[HY_400]AT3104_AVERAGE": "其他",
    r"ANALOG\AT3104_AVERAGE_1": "分析仪",
    r"ANALOG\AT3105_AVERAGE_1": "分析仪",
    r"ANALOG\FT_W_S_D": "流量",
    r"ANALOG\PT3101_02": "压力",
    r"ANALOG\PTF_V_AUTO": "压缩空气",
    r"ANALOG\HXF_OUT_1": "换热器",
    r"ANALOG\HXF_OUT_2": "换热器",
    r"ANALOG\FT_W_LIMIT": "水枪流量设置限制",
    r"ANALOG\PERIOD_SET_2": "循环周期当前值",
    r"ANALOG\HXF_KD_1": "换热器",
    r"ANALOG\HXF_KD_2": "换热器",
    r"ANALOG\PTF_KD": "压力",
    r"ANALOG\TLT_SUB_SET_L": "设定的塔压上限",
    r"ANALOG\FT3107": "7#水枪流量",
    r"ANALOG\FT3108": "8#水枪流量",
    r"ANALOG\FT3109": "9#水枪流量",
    r"ANALOG\FT3110": "10#水枪流量",
    r"ANALOG\ITPUMP3101": "其他",
    r"ANALOG\ITPUMP3102": "其他",
    r"ANALOG\ITPUMP3103": "其他",
    r"ANALOG\ITPUMP3104": "其他",
    r"ANALOG\TLT_IN_PT": "其他",
    r"ANALOG\TLT_OUT_PT": "其他",
    r"ANALOG\PT3101_2": "2#脱硫塔入口压力",
    r"ANALOG\PT3102_2": "2#脱硫塔出口压力",
    r"ANALOG\ADD_TLH_1": "排灰总累计",
    r"ANALOG\ADD_TLJ_1": "加料总累计",
    r"ANALOG\PT3105_SET_H": "供风压力上限",
    r"ANALOG\PT3105_SET_L": "供风压力下限",
    r"ANALOG\FT_ADJUST_W": "流量",
}


# ===============================
# 点位类型判断
# ===============================
def get_tag_type(tag: str) -> str:
    short_tag = tag.split("\\")[-1].strip()

    if short_tag in {"OUT_SO2", "SO2_AVERAGE", "SO2_AVERAGGE", "SO2_SET"}:
        return "SO2"
    if short_tag.startswith("PDT"):
        return "压差"
    if short_tag.startswith("TE"):
        return "温度"
    if short_tag.startswith("PT"):
        return "压力"
    if short_tag.startswith("FT"):
        return "流量"
    if short_tag.startswith("LT"):
        return "液位"
    if short_tag.startswith("AT"):
        return "分析仪"
    if short_tag.startswith("CVR"):
        return "控制阀"
    if short_tag.startswith("FAN"):
        return "风机"
    if short_tag.startswith("HXF"):
        return "换热器"
    if short_tag.startswith("WATER"):
        return "补水"
    if short_tag.startswith("OUT_"):
        return "输出"

    if short_tag in {"CPT_VAL", "TLJ_LL", "MATERIAL_INPUT", "ITPUMP3101", "ITPUMP3102", "ITPUMP3103", "ITPUMP3104", "TLT_IN_PT", "TLT_OUT_PT"}:
        return "其他"

    return "其他"


# ===============================
# 点位中文翻译规则
# ===============================
def translate_tag(tag: str) -> str:
    if tag in EXACT_CN_MAP:
        return EXACT_CN_MAP[tag]

    short_tag = tag.split("\\")[-1].strip()

    exact_map = {
        "OUT_SO2": "SO2浓度",
        "SO2_AVERAGE": "SO2平均值",
        "SO2_AVERAGGE": "SO2平均值",
        "SO2_SET": "SO2设定值",
    }
    if short_tag in exact_map:
        return exact_map[short_tag]

    if short_tag.startswith("PDT"):
        return "压差_" + short_tag[3:]
    if short_tag.startswith("TE"):
        return "温度_" + short_tag[2:]
    if short_tag.startswith("PT"):
        return "压力_" + short_tag[2:]
    if short_tag.startswith("FT"):
        return "流量_" + short_tag[2:]
    if short_tag.startswith("LT"):
        return "液位_" + short_tag[2:]
    if short_tag.startswith("AT"):
        return "分析仪_" + short_tag[2:]
    if short_tag.startswith("CVR"):
        return "控制阀_" + short_tag[3:]
    if short_tag.startswith("FAN"):
        return "风机_" + short_tag
    if short_tag.startswith("HXF"):
        return "换热器_" + short_tag
    if short_tag.startswith("WATER"):
        suffix = re.sub(r"[^0-9A-Za-z_]+", "", short_tag.replace("WATER", ""))
        return f"补水_{suffix}" if suffix else "补水"
    if short_tag.startswith("OUT_"):
        return "输出_" + short_tag[4:]

    return short_tag


# ===============================
# 读取 DBF 头
# ===============================
def read_dbf_header_from_bytes(file_bytes: bytes):
    stream = io.BytesIO(file_bytes)
    header = stream.read(32)

    if len(header) < 32:
        raise ValueError("文件头长度不足，无法识别为有效 DBF/DAT 文件。")

    num_records = struct.unpack("<I", header[4:8])[0]
    header_len = struct.unpack("<H", header[8:10])[0]
    record_len = struct.unpack("<H", header[10:12])[0]

    fields = []
    while True:
        desc = stream.read(32)
        if not desc:
            break
        if desc[0] == 0x0D:
            break

        name = desc[:11].split(b"\x00", 1)[0].decode("ascii", errors="ignore")
        field_type = chr(desc[11])
        field_len = desc[16]
        field_dec = desc[17]

        fields.append({
            "name": name,
            "type": field_type,
            "length": field_len,
            "decimal": field_dec
        })

    return {
        "num_records": num_records,
        "header_len": header_len,
        "record_len": record_len,
        "fields": fields
    }


# ===============================
# 读取 Tagname
# ===============================
def read_tagname_dbf_from_bytes(file_bytes: bytes):
    info = read_dbf_header_from_bytes(file_bytes)
    stream = io.BytesIO(file_bytes)
    stream.seek(info["header_len"])

    tag_map = {}
    tag_cn_map = {}
    rows = []

    for _ in range(info["num_records"]):
        rec = stream.read(info["record_len"])
        if not rec or len(rec) < info["record_len"]:
            continue
        if rec[0:1] == b"*":
            continue

        pos = 1
        row = {}
        for field in info["fields"]:
            raw = rec[pos:pos + field["length"]]
            pos += field["length"]
            row[field["name"]] = raw

        try:
            tagname = row["Tagname"].decode("ascii", errors="ignore").strip()
            tagindex = int(row["TTagIndex"].decode("ascii", errors="ignore").strip())
        except Exception:
            continue

        tag_map[tagindex] = tagname
        tag_cn_map[tagname] = translate_tag(tagname)

        rows.append({
            "TagIndex": tagindex,
            "Tagname": tagname,
            "中文名称": tag_cn_map[tagname],
            "类型": get_tag_type(tagname)
        })

    tag_df = pd.DataFrame(rows).sort_values("TagIndex").reset_index(drop=True)
    return tag_map, tag_cn_map, tag_df


# ===============================
# 读取主数据（单文件）
# ===============================
def parse_main_data_from_bytes(file_bytes: bytes, tag_map: dict, show_progress: bool = False, progress_text: str = "开始解析主数据..."):
    info = read_dbf_header_from_bytes(file_bytes)
    stream = io.BytesIO(file_bytes)
    stream.seek(info["header_len"])

    rows = []
    progress_bar = None
    total = max(info["num_records"], 1)

    if show_progress:
        progress_bar = st.progress(0, text=progress_text)

    for i in range(info["num_records"]):
        rec = stream.read(info["record_len"])
        if not rec or len(rec) < info["record_len"]:
            continue
        if rec[0:1] == b"*":
            continue

        try:
            date_str = rec[1:9].decode("ascii", errors="ignore").strip()
            time_str = rec[9:17].decode("ascii", errors="ignore").strip()
            millitm = rec[17:20].decode("ascii", errors="ignore").strip()
            tagindex_str = rec[20:25].decode("ascii", errors="ignore").strip()

            if not tagindex_str:
                continue

            tagindex = int(tagindex_str)
            tagname = tag_map.get(tagindex)
            if not tagname:
                continue

            value = struct.unpack("<d", rec[25:33])[0]

            dt = pd.to_datetime(
                f"{date_str} {time_str}.{millitm.zfill(3)}",
                format="%Y%m%d %H:%M:%S.%f",
                errors="coerce"
            )
            if pd.isna(dt):
                continue

            rows.append({
                "时间": dt,
                "Tagname": tagname,
                "数值": value
            })
        except Exception:
            continue

        if show_progress and (i % 50000 == 0 or i == info["num_records"] - 1):
            progress_bar.progress(
                min((i + 1) / total, 1.0),
                text=f"{progress_text} {i + 1}/{info['num_records']}"
            )

    if progress_bar is not None:
        progress_bar.empty()

    return pd.DataFrame(rows)


# ===============================
# 多文件合并解析
# ===============================
def parse_multiple_main_files(main_files, tag_map: dict):
    all_parts = []
    total_files = len(main_files)

    overall_progress = st.progress(0, text="开始处理多天数据...")

    for idx, file in enumerate(main_files, start=1):
        file_bytes = file.read()
        df_part = parse_main_data_from_bytes(
            file_bytes,
            tag_map,
            show_progress=False
        )
        if not df_part.empty:
            all_parts.append(df_part)

        overall_progress.progress(
            idx / total_files,
            text=f"正在处理第 {idx}/{total_files} 个文件：{file.name}"
        )

    overall_progress.empty()

    if not all_parts:
        return pd.DataFrame(columns=["时间", "Tagname", "数值"])

    df_long = pd.concat(all_parts, ignore_index=True)
    df_long = df_long.drop_duplicates()
    df_long = df_long.sort_values("时间").reset_index(drop=True)
    return df_long


# ===============================
# 长表转宽表
# ===============================
def pivot_all(df_long: pd.DataFrame, tag_cn_map: dict):
    if df_long.empty:
        return pd.DataFrame()

    df_wide = df_long.pivot_table(
        index="时间",
        columns="Tagname",
        values="数值",
        aggfunc="last"
    ).reset_index()

    new_columns = []
    used_names = {}

    for col in df_wide.columns:
        if col == "时间":
            new_columns.append(col)
            continue

        cn = tag_cn_map.get(col, col)
        if cn in used_names:
            used_names[cn] += 1
            cn = f"{cn}_{used_names[cn]}"
        else:
            used_names[cn] = 1

        new_columns.append(cn)

    df_wide.columns = new_columns
    df_wide = df_wide.sort_values("时间").reset_index(drop=True)
    return df_wide


# ===============================
# 根据数据时间生成文件名
# ===============================
def build_output_filename(df_wide: pd.DataFrame) -> str:
    if df_wide.empty or "时间" not in df_wide.columns:
        return "运行数据.xlsx"

    start_time = pd.to_datetime(df_wide["时间"].min(), errors="coerce")
    end_time = pd.to_datetime(df_wide["时间"].max(), errors="coerce")

    if pd.isna(start_time) or pd.isna(end_time):
        return "运行数据.xlsx"

    start_str = start_time.strftime("%Y-%m-%d")
    end_str = end_time.strftime("%Y-%m-%d")

    if start_str == end_str:
        return f"{start_str}运行数据.xlsx"
    return f"{start_str}至{end_str}运行数据.xlsx"


# ===============================
# 导出 Excel 到内存
# ===============================
def build_excel_bytes(df_wide: pd.DataFrame, tag_df: pd.DataFrame) -> bytes:
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df_wide.to_excel(writer, sheet_name="全部数据", index=False)
        tag_df.to_excel(writer, sheet_name="点位对照表", index=False)
    output.seek(0)
    return output.getvalue()


# ===============================
# 页面头部
# ===============================
st.markdown('<div class="main-title">🏭 脱硫系统运行数据转换平台</div>', unsafe_allow_html=True)

with st.sidebar:
    st.markdown("### 📘 使用说明")
    st.markdown("""
<div class="small-note">
1. 可上传 <b>一个或多个</b>主数据 DAT 文件<br>
2. 上传一个对应的 Tagname DAT 文件<br>
3. 点击“开始解析并生成Excel”<br>
4. 系统会自动合并多天数据并导出总表
</div>
""", unsafe_allow_html=True)

    st.markdown("### 🛠 功能说明")
    st.markdown("""
<div class="small-note">
- 支持多天数据处理<br>
- 自动按时间排序合并<br>
- 自动替换为中文列名<br>
- 自动生成时间范围文件名
</div>
""", unsafe_allow_html=True)

st.markdown('<div class="section-title">文件上传</div>', unsafe_allow_html=True)

upload_col1, upload_col2 = st.columns(2)

with upload_col1:
    st.markdown('<div class="block-card">', unsafe_allow_html=True)
    main_files = st.file_uploader(
        "上传主数据文件（可多选 DAT）",
        type=["dat", "DAT"],
        accept_multiple_files=True,
        key="main_dat"
    )
    if main_files:
        st.success(f"已选择 {len(main_files)} 个主数据文件")
        for f in main_files:
            st.write(f"• {f.name}")
    st.markdown('</div>', unsafe_allow_html=True)

with upload_col2:
    st.markdown('<div class="block-card">', unsafe_allow_html=True)
    tag_file = st.file_uploader(
        "上传 Tagname 文件（DAT）",
        type=["dat", "DAT"],
        key="tag_dat"
    )
    if tag_file is not None:
        st.success("Tagname 文件已选择")
        st.write(f"• {tag_file.name}")
    st.markdown('</div>', unsafe_allow_html=True)

if st.button("开始解析并生成Excel", type="primary", use_container_width=True):
    if not main_files or tag_file is None:
        st.error("请先上传主数据文件（可多选）和 Tagname 文件。")
    else:
        try:
            with st.spinner("正在读取 Tagname 文件..."):
                tag_bytes = tag_file.read()
                tag_map, tag_cn_map, tag_df = read_tagname_dbf_from_bytes(tag_bytes)

            st.success(f"点位读取完成，共 {len(tag_map)} 个点位。")

            with st.spinner("正在解析并合并主数据文件..."):
                df_long = parse_multiple_main_files(main_files, tag_map)

            st.info(f"解析完成，共 {len(df_long)} 条有效记录。")

            with st.spinner("正在生成宽表..."):
                df_wide = pivot_all(df_long, tag_cn_map)

            if df_wide.empty:
                st.warning("没有生成有效数据，请检查上传文件是否匹配。")
            else:
                st.success("已生成中文列名数据表。")

                st.markdown('<div class="section-title">结果概览</div>', unsafe_allow_html=True)
                m1, m2, m3, m4 = st.columns(4)

                start_time = pd.to_datetime(df_wide["时间"].min(), errors="coerce")
                end_time = pd.to_datetime(df_wide["时间"].max(), errors="coerce")

                with m1:
                    st.markdown(f"""
                    <div class="metric-box">
                        <div class="metric-title">时间点数量</div>
                        <div class="metric-value">{len(df_wide)}</div>
                    </div>
                    """, unsafe_allow_html=True)

                with m2:
                    st.markdown(f"""
                    <div class="metric-box">
                        <div class="metric-title">数据列数量</div>
                        <div class="metric-value">{len(df_wide.columns) - 1}</div>
                    </div>
                    """, unsafe_allow_html=True)

                with m3:
                    st.markdown(f"""
                    <div class="metric-box">
                        <div class="metric-title">开始日期</div>
                        <div class="metric-value" style="font-size:20px;">{start_time.strftime('%Y-%m-%d') if not pd.isna(start_time) else '-'}</div>
                    </div>
                    """, unsafe_allow_html=True)

                with m4:
                    st.markdown(f"""
                    <div class="metric-box">
                        <div class="metric-title">结束日期</div>
                        <div class="metric-value" style="font-size:20px;">{end_time.strftime('%Y-%m-%d') if not pd.isna(end_time) else '-'}</div>
                    </div>
                    """, unsafe_allow_html=True)

                st.markdown('<div class="section-title">数据预览</div>', unsafe_allow_html=True)
                st.dataframe(df_wide.head(50), use_container_width=True, height=420)

                st.markdown('<div class="section-title">点位对照表</div>', unsafe_allow_html=True)
                st.dataframe(tag_df, use_container_width=True, height=420)

                excel_bytes = build_excel_bytes(df_wide, tag_df)
                output_filename = build_output_filename(df_wide)

                st.download_button(
                    label=f"下载 Excel 文件（{output_filename}）",
                    data=excel_bytes,
                    file_name=output_filename,
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )

        except Exception as e:
            st.error(f"处理失败：{e}")
