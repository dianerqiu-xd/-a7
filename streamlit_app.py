import html
import json
import uuid

import streamlit as st
import streamlit.components.v1 as components

from ie_core import extract_pipeline

TYPE_COLOR = {
    "PERSON": "#ee6c4d",
    "ORG": "#3d5a80",
    "LOC": "#2a9d8f",
}

TYPE_LABEL = {
    "PERSON": "人物",
    "ORG": "机构",
    "LOC": "地点",
}

SAMPLE_EN = (
    "Steve Jobs founded Apple in California. Tim Cook works for Apple and serves as CEO of Apple. "
    "Apple is located in California."
)

SAMPLE_ZH = "马云创立了阿里巴巴。阿里巴巴位于杭州。任正非创办华为，华为总部在深圳。"


def render_highlight_html(text: str, entities: list[dict]) -> str:
    entities = sorted(entities, key=lambda x: x["start"])
    cursor = 0
    parts: list[str] = []

    for ent in entities:
        if ent["start"] < cursor:
            continue
        parts.append(html.escape(text[cursor : ent["start"]]))
        color = TYPE_COLOR.get(ent["type"], "#777777")
        parts.append(
            f"""
            <span class="entity" style="--ent-color:{color}">
              {html.escape(ent["text"])}
              <small>{html.escape(ent["type"])}</small>
            </span>
            """
        )
        cursor = ent["end"]

    parts.append(html.escape(text[cursor:]))
    return "".join(parts)


def build_graph_html(entities: list[dict], relations: list[dict]) -> str:
    node_map: dict[str, int] = {}
    nodes: list[dict] = []
    node_id = 1

    for ent in entities:
        key = f"{ent['text']}__{ent['type']}"
        if key in node_map:
            continue
        node_map[key] = node_id
        nodes.append(
            {
                "id": node_id,
                "label": ent["text"],
                "group": ent["type"],
                "color": TYPE_COLOR.get(ent["type"], "#777777"),
                "value": 24 if ent["type"] == "ORG" else 18,
                "font": {"size": 16},
            }
        )
        node_id += 1

    def find_best_key(label: str) -> str | None:
        for key in node_map:
            if key.startswith(f"{label}__"):
                return key
        return None

    edges: list[dict] = []
    for rel in relations:
        source_key = find_best_key(rel["source"])
        target_key = find_best_key(rel["target"])
        if not source_key or not target_key:
            continue
        edges.append(
            {
                "from": node_map[source_key],
                "to": node_map[target_key],
                "arrows": "to",
                "label": rel["relation"],
                "color": {"color": "#64748b"},
                "font": {"align": "middle"},
            }
        )

    graph_id = f"kg_{uuid.uuid4().hex}"
    nodes_json = json.dumps(nodes, ensure_ascii=False)
    edges_json = json.dumps(edges, ensure_ascii=False)

    return f"""
    <div id="{graph_id}" style="height:380px;border:1px solid #d1d5db;border-radius:12px;background:#fff;"></div>
    <script src="https://unpkg.com/vis-network@9.1.9/dist/vis-network.min.js"></script>
    <script>
      const nodes = new vis.DataSet({nodes_json});
      const edges = new vis.DataSet({edges_json});
      const data = {{ nodes, edges }};
      const options = {{
        interaction: {{ dragNodes:true, dragView:true, zoomView:true }},
        physics: {{ enabled:true, barnesHut: {{ springLength: 145 }} }},
        nodes: {{ shape: "dot", scaling: {{ min: 12, max: 30 }} }},
        edges: {{ smooth: {{ type: "dynamic" }}, width: 1.4 }}
      }};
      new vis.Network(document.getElementById("{graph_id}"), data, options);
    </script>
    """


st.set_page_config(page_title="Week 8 IE + KG 实验系统", layout="wide")

st.markdown(
    """
    <style>
      .entity{
        display:inline-block;
        margin:0 1px;
        padding:1px 6px;
        border-radius:6px;
        border:1px solid var(--ent-color);
        background: color-mix(in srgb, var(--ent-color) 18%, #ffffff);
      }
      .entity small{
        margin-left:5px;
        color:#334155;
        font-size:.74em;
      }
      .legend-chip{
        display:inline-block;
        margin-right:8px;
        padding:2px 8px;
        border-radius:999px;
        color:#fff;
        font-size:12px;
      }
      .panel{
        border:1px solid #e2e8f0;
        border-radius:12px;
        padding:12px;
        background:#ffffff;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("信息抽取与知识图谱构建系统")
st.caption("Streamlit 版本：集成 NER、BIO 标注、关系抽取和知识图谱可视化")

if "input_text" not in st.session_state:
    st.session_state.input_text = (
        "Steve Jobs founded Apple in California. Tim Cook is CEO of Apple. Apple is headquartered in Cupertino."
    )

if "result" not in st.session_state:
    st.session_state.result = None

sample_col1, sample_col2 = st.columns(2)
with sample_col1:
    if st.button("加载英文示例", use_container_width=True):
        st.session_state.input_text = SAMPLE_EN
with sample_col2:
    if st.button("加载中文示例", use_container_width=True):
        st.session_state.input_text = SAMPLE_ZH

text = st.text_area("文本输入", key="input_text", height=160, placeholder="请输入中英文文本")
show_bio = st.checkbox("查看底层 BIO 标注")

if st.button("抽取并构建图谱", type="primary", use_container_width=True):
    if not text.strip():
        st.warning("请先输入文本。")
    else:
        st.session_state.result = extract_pipeline(text.strip())

result = st.session_state.result

if result:
    left, right = st.columns(2)

    with left:
        st.subheader("NER 高亮 / BIO 序列")
        if show_bio:
            bio_lines = "\n".join(f"{item['token']}\t{item['tag']}" for item in result["bio"])
            st.code(bio_lines, language="text")
        else:
            highlighted = render_highlight_html(result["text"], result["entities"])
            st.markdown(f'<div class="panel">{highlighted}</div>', unsafe_allow_html=True)
            st.markdown(
                f"""
                <span class="legend-chip" style="background:{TYPE_COLOR['PERSON']}">PERSON</span>
                <span class="legend-chip" style="background:{TYPE_COLOR['ORG']}">ORG</span>
                <span class="legend-chip" style="background:{TYPE_COLOR['LOC']}">LOC</span>
                """,
                unsafe_allow_html=True,
            )

    with right:
        st.subheader("实体关系列表")
        if result["relations"]:
            relation_rows = [
                {"Subject": r["source"], "Predicate": r["relation"], "Object": r["target"]}
                for r in result["relations"]
            ]
            st.dataframe(relation_rows, use_container_width=True, hide_index=True)
        else:
            st.info("未抽取到关系。")

    lower_left, lower_right = st.columns(2)

    with lower_left:
        st.subheader("实体清单")
        if result["entities"]:
            entity_rows = [
                {
                    "实体": e["text"],
                    "类型": TYPE_LABEL.get(e["type"], e["type"]),
                    "跨度": f"{e['start']}-{e['end']}",
                }
                for e in result["entities"]
            ]
            st.dataframe(entity_rows, use_container_width=True, hide_index=True)
        else:
            st.info("未识别到实体。")

    with lower_right:
        st.subheader("知识图谱可视化")
        components.html(build_graph_html(result["entities"], result["relations"]), height=420)

st.markdown("---")
with st.expander("课堂观察提示：嵌套实体与 BIO 标注"):
    st.write(
        "如 `University of California, Los Angeles` 这种嵌套实体，单层 BIO 往往难以同时表达两层边界。"
        "本实验默认采用单层非重叠实体策略，便于教学观察实体边界与关系抽取流程。"
    )
