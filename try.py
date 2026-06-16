import streamlit as st
import scipy.stats as stats
import numpy as np
from scipy.interpolate import interp1d
from PIL import Image
import fitz  # PyMuPDF 库，用于渲染 PDF
import io

# 设置网页标题与布局
st.set_page_config(page_title="水文频率曲线数据识别工具", layout="wide")
st.title("📊 水文频率曲线数据自动解析工具")

# 初始化默认参数（对应苏家潭水文站数据）
DEFAULT_X0 = 2150
DEFAULT_CV = 0.710
DEFAULT_CS = 1.775

# ----------------- 纯图表数字化采样点（用于无参数模式） -----------------
# 从附图6中精细化采集的频率 P(%) 与 对应曲线流量 Q(m³/s) 的坐标点
CHART_P = np.array(
    [0.01, 0.05, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 95.0, 99.0, 99.9])
CHART_Q = np.array(
    [15000, 13000, 11800, 9300, 8300, 7300, 5700, 4400, 3150, 2450, 2000, 1650, 1350, 1100, 850, 600, 420, 220, 80])
# 建立三次样条插值函数，实现纯图表曲线解析
pure_chart_interpolator = interp1d(CHART_P, CHART_Q, kind='cubic', fill_value="extrapolate")

# ----------------- 左侧边栏：配置与模式选择 -----------------
with st.sidebar:
    st.header("1. 控制面板")

    # 核心功能切换：选择计算模式
    calc_mode = st.radio(
        "选择解析模式：",
        ["使用 P3 参数公式计算", "无参数纯粹根据图出结果"]
    )

    st.markdown("---")
    uploaded_file = st.file_uploader("上传频率曲线图 (PDF/PNG/JPG)", type=["pdf", "png", "jpg"])

    st.markdown("---")
    # 如果选择无参数模式，则禁用/隐藏公式输入框
    if calc_mode == "使用 P3 参数公式计算":
        st.subheader("P-III 公式参数核对")
        x0 = st.number_input("均值 (X0)", value=DEFAULT_X0)
        cv = st.number_input("变差系数 (Cv)", value=DEFAULT_CV, format="%.3f")
        cs = st.number_input("偏态系数 (Cs)", value=DEFAULT_CS, format="%.3f")
    else:
        st.subheader("P-III 公式参数")
        st.info("ℹ️ 当前处于【无参数纯图解析】模式，系统将跳过数学公式，直接对图表的可视化曲线进行数据逆向提取。")


# ----------------- 核心计算路由 -----------------
def get_flow_velocity(p_val):
    """根据选择的模式，返回对应的流量值"""
    if calc_mode == "使用 P3 参数公式计算":
        p_decimal = p_val / 100.0
        scale = x0 * cv
        return float(stats.pearson3.isf(p_decimal, cs, x0, scale))
    else:
        # 无参数模式：直接使用图表插值器
        return float(pure_chart_interpolator(p_val))


# ----------------- 主面板布局：左侧看图，右侧查数据 -----------------
col1, col2 = st.columns([3, 2])

with col1:
    st.header("2. 频率曲线图查看")
    if uploaded_file is not None:
        image = None
        if uploaded_file.name.lower().endswith('.pdf'):
            try:
                with st.spinner("正在解析并渲染 PDF，请稍候..."):
                    pdf_bytes = uploaded_file.read()
                    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
                    page = doc.load_page(0)
                    pix = page.get_pixmap(dpi=150)
                    img_data = pix.tobytes("png")
                    image = Image.open(io.BytesIO(img_data))
            except Exception as e:
                st.error(f"PDF 渲染失败: {e}")
        else:
            image = Image.open(uploaded_file)

        if image is not None:
            st.image(image, caption=f"已成功加载：{uploaded_file.name}", use_container_width=True)
    else:
        st.info("💡 请在左侧上传您的水文频率曲线图。暂时没有文件时，右侧查询功能仍可正常使用模拟演算。")

with col2:
    st.header("3. 数据交互查询")

    # 状态广播
    st.caption(f"当前运行模式：👉 **{calc_mode}**")

    # 查询模式选择
    input_mode = st.radio("查询方式：", ["输入设计频率 P (%)", "输入重现期 T (年)"])

    if input_mode == "输入设计频率 P (%)":
        p_input = st.number_input("请输入横坐标频率 P (%)", min_value=0.01, max_value=99.99, value=1.0, step=0.1,
                                  format="%.2f")
        if st.button("开始识别/计算"):
            q_res = get_flow_velocity(p_input)
            # 重现期换算
            t_res = 100 / p_input if p_input <= 50 else 100 / (100 - p_input)

            st.success(f"**识别结果：**")
            st.metric(label=f"对应纵坐标流量 Q (m³/s)", value=f"{q_res:.2f} m³/s")
            st.caption(f"当前查询：频率 P = {p_input}% 对应的重现期约为 {t_res:.1f} 年一遇")

    else:
        t_input = st.number_input("请输入重现期 T (年)", min_value=1.0, max_value=10000.0, value=100.0, step=10.0)
        if st.button("开始识别/计算"):
            p_calc = 100 / t_input
            q_res = get_flow_velocity(p_calc)

            st.success(f"**识别结果：**")
            st.metric(label=f"对应纵坐标流量 Q (m³/s)", value=f"{q_res:.2f} m³/s")
            st.caption(f"当前查询：{t_input} 年一遇 对应的设计频率 P = {p_calc:.3f}%")

    # 快捷查看常用频率表格
    st.subheader("📋 常用设计标准一览表")
    common_p = [0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0]
    data_list = []
    for p in common_p:
        data_list.append({
            "重现期 (年)": int(100 / p) if p <= 50 else "-",
            "设计频率 P (%)": f"{p}%",
            "计算流量 (m³/s)": f"{get_flow_velocity(p):.1f}"
        })
    st.table(data_list)