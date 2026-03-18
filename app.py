import io
import re
import struct
import pandas as pd
import streamlit as st


st.set_page_config(page_title="DAT 数据转 Excel 工具", layout="wide")


# ===============================
# 点位类型判断
# ===============================
def get_tag_type(tag: str) -> str:
    tag = tag.split("\\")[-1].strip()

    if tag in {"OUT_SO2", "SO2_AVERAGE", "SO2_SET"}:
        return "SO2"

    if tag.startswith("PDT"):
        return "压差"
    if tag.startswith("TE"):
        return "温度"
    if tag.startswith("PT"):
        return "压力"
    if tag.startswith("FT"):
        return "流量"
    if tag.startswith("LT"):
        return "液位"
    if tag.startswith("AT"):
        return "分析仪"
    if tag.startswith("CVR"):
        return "控制阀"
    if tag.startswith("FAN"):
        return "风机"
    if tag.startswith("HXF"):
        return "换热器"
    if tag.startswith("WATER"):
        return "补水"
    if tag.startswith("OUT_"):
        return "输出"

    return "其他"


# ===============================
# 点位中文翻译规则
# ===============================
def translate_tag(tag: str) -> str:
    tag = tag.split("\\")[-1].strip()

    exact_map = {
        "OUT_SO2": "SO2浓度",
        "SO2_AVERAGE": "SO2平均值",
        "SO2_SET": "SO2设定值",
    }
    if tag in exact_map:
        return exact_map[tag]

    if tag.startswith("PDT"):
        return "压差_" + tag[3:]
    if tag.startswith("TE"):
        return "温度_" + tag[2:]
    if tag.startswith("PT"):
        return "压力_" + tag[2:]
    if tag.startswith("FT"):
        return "流量_" + tag[2:]
    if tag.startswith("LT"):
        return "液位_" + tag[2:]
    if tag.startswith("AT"):
        return "分析仪_" + tag[2:]
    if tag.startswith("CVR"):
        return "控制阀_" + tag[3:]
    if tag.startswith("FAN"):
        return "风机_" + tag
    if tag.startswith("HXF"):
        return "换热器_" + tag
    if tag.startswith("WATER"):
        suffix = re.sub(r"[^0-9A-Za-z_]+", "", tag.replace("WATER", ""))
        return f"补水_{suffix}" if suffix else "补水"
    if tag.startswith("OUT_"):
        return "输出_" + tag[4:]

    return tag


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
# 读取主数据
# ===============================
def parse_main_data_from_bytes(file_bytes: bytes, tag_map: dict):
    info = read_dbf_header_from_bytes(file_bytes)
    stream = io.BytesIO(file_bytes)
    stream.seek(info["header_len"])

    rows = []

    progress_bar = st.progress(0, text="开始解析主数据...")
    total = max(info["num_records"], 1)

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

        if i % 50000 == 0 or i == info["num_records"] - 1:
            progress_bar.progress(
                min((i + 1) / total, 1.0),
                text=f"正在解析主数据... {i + 1}/{info['num_records']}"
            )

    progress_bar.empty()
    return pd.DataFrame(rows)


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

    first_time = pd.to_datetime(df_wide["时间"].iloc[0], errors="coerce")
    if pd.isna(first_time):
        return "运行数据.xlsx"

    return f"{first_time.strftime('%Y-%m-%d')}运行数据.xlsx"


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
# 页面
# ===============================
st.title("脱硫系统运行数据转换")
st.caption("上传主数据 DAT 文件和 Tagname DAT 文件，自动解析全部点位并输出中文列名 Excel。")

with st.sidebar:
    st.subheader("使用说明")
    st.write("1. 上传主数据文件，例如 `2025 03 05 0000.DAT`")
    st.write("2. 上传点位文件，例如 `2025 03 05 0000 (Tagname).DAT`")
    st.write("3. 点击“开始解析并生成Excel”")
    st.write("4. 下载结果文件")

main_file = st.file_uploader(
    "上传主数据文件（DAT）",
    type=["dat", "DAT"],
    key="main_dat"
)

tag_file = st.file_uploader(
    "上传 Tagname 文件（DAT）",
    type=["dat", "DAT"],
    key="tag_dat"
)

if main_file is not None:
    st.write(f"主数据文件：`{main_file.name}`")

if tag_file is not None:
    st.write(f"Tagname 文件：`{tag_file.name}`")

if st.button("开始解析并生成Excel", type="primary", use_container_width=True):
    if main_file is None or tag_file is None:
        st.error("请先同时上传主数据文件和 Tagname 文件。")
    else:
        try:
            with st.spinner("正在读取 Tagname 文件..."):
                main_bytes = main_file.read()
                tag_bytes = tag_file.read()

                tag_map, tag_cn_map, tag_df = read_tagname_dbf_from_bytes(tag_bytes)

            st.success(f"点位读取完成，共 {len(tag_map)} 个点位。")

            with st.spinner("正在解析主数据文件..."):
                df_long = parse_main_data_from_bytes(main_bytes, tag_map)

            st.info(f"解析完成，共 {len(df_long)} 条有效记录。")

            with st.spinner("正在生成宽表..."):
                df_wide = pivot_all(df_long, tag_cn_map)

            if df_wide.empty:
                st.warning("没有生成有效数据，请检查上传的文件是否匹配。")
            else:
                st.success("已生成中文列名数据表。")

                col1, col2 = st.columns(2)
                with col1:
                    st.metric("时间点数量", len(df_wide))
                with col2:
                    st.metric("数据列数量", len(df_wide.columns) - 1)

                st.subheader("数据预览")
                st.dataframe(df_wide.head(50), use_container_width=True)

                st.subheader("点位对照表预览")
                st.dataframe(tag_df, use_container_width=True)

                excel_bytes = build_excel_bytes(df_wide, tag_df)
                output_filename = build_output_filename(df_wide)

                st.download_button(
                    label="下载 Excel 文件",
                    data=excel_bytes,
                    file_name=output_filename,
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )

        except Exception as e:
            st.error(f"处理失败：{e}")
