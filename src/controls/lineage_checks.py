from __future__ import annotations

from pathlib import Path
from typing import Iterable, List, Tuple

import matplotlib.pyplot as plt
import networkx as nx


LineageEdge = Tuple[str, str, str]


DEFAULT_LINEAGE_EDGES: List[LineageEdge] = [
    ("trades", "positions_front_office", "trade aggregation"),
    ("positions_front_office", "positions_finance", "finance normalization"),
    ("instrument_master", "positions_finance", "reference enrichment"),
    ("market_prices", "positions_finance", "valuation"),
    ("risk_factors", "positions_finance", "risk enrichment"),
    ("positions_finance", "regulatory_report", "book/asset-class aggregation"),
    ("regulatory_report", "control_results", "source-to-report validation"),
    ("control_results", "exception_report", "exception management"),
    ("control_results", "data_quality_scorecard", "control health summary"),
]


def generate_lineage_graph(output_path: Path, lineage_edges: Iterable[LineageEdge] = DEFAULT_LINEAGE_EDGES) -> None:
    graph = nx.DiGraph()

    for source, target, transformation in lineage_edges:
        graph.add_edge(source, target, label=transformation)

    plt.figure(figsize=(14, 8))
    positions = nx.spring_layout(graph, seed=42, k=1.1)

    nx.draw_networkx_nodes(graph, positions, node_size=3500, alpha=0.9)
    nx.draw_networkx_edges(graph, positions, arrows=True, arrowstyle="-|>", arrowsize=18, width=1.5)
    nx.draw_networkx_labels(graph, positions, font_size=9)

    edge_labels = nx.get_edge_attributes(graph, "label")
    nx.draw_networkx_edge_labels(graph, positions, edge_labels=edge_labels, font_size=8)

    plt.title("Source-to-Report Data Lineage", fontsize=14)
    plt.axis("off")
    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=160)
    plt.close()
