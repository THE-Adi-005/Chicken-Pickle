# app/report.py
from typing import List, Dict, Tuple
import networkx as nx
from app.fuse import fuse


def build_graph(
    ids: List[int],
    S_txt: Dict[Tuple[int, int], float],
    S_img: Dict[Tuple[int, int], float],
    S_code: Dict[Tuple[int, int], float],
) -> nx.Graph:
    G = nx.Graph()

    for i in ids:
        G.add_node(i)

    for i, a in enumerate(ids):
        for j, b in enumerate(ids):
            if j <= i:
                continue
            st = S_txt.get((a, b), 0.0)
            si = S_img.get((a, b), 0.0)
            sc = S_code.get((a, b), 0.0)
            sf = fuse(st, si, sc)
            if sf > 0:
                G.add_edge(a, b, s_txt=st, s_img=si, s_code=sc, s_fuse=sf)

    return G


def graph_to_json(G: nx.Graph) -> Dict[str, List[Dict]]:
    nodes = [{"id": int(n)} for n in G.nodes]
    edges = [
        {
            "source": int(u),
            "target": int(v),
            "s_txt": d.get("s_txt", 0.0),
            "s_img": d.get("s_img", 0.0),
            "s_code": d.get("s_code", 0.0),
            "s_fuse": d.get("s_fuse", 0.0),
        }
        for u, v, d in G.edges(data=True)
    ]
    return {"nodes": nodes, "edges": edges}
