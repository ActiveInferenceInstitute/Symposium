"""Offline CLI status and naming checks with real reductions and controlled writers."""

import importlib.util
import logging
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sklearn.decomposition import PCA

from symposium import cli
from symposium.cli import visualize
from symposium.core import logging_utils


@pytest.fixture
def inputs(tmp_path):
    source = tmp_path / "input"
    source.mkdir()
    for index, text in enumerate(["alpha beta", "beta gamma", "gamma delta", "delta alpha"]):
        (source / f"{index}.md").write_text(text, encoding="utf-8")
    return source


@pytest.fixture
def writers(monkeypatch):
    # Capture logs without replacing the test process's root handlers.
    monkeypatch.setattr(logging_utils, "setup_logging", lambda **kwargs: None)
    calls = {}
    for cls, name in (
        (visualize.TextVisualizer, "plot_dimension_reduction"),
        (visualize.TextVisualizer, "create_word_cloud"),
        (visualize.TextVisualizer, "plot_term_frequency"),
        (visualize.NetworkAnalyzer, "plot_network"),
        (visualize.NetworkAnalyzer, "plot_community_analysis"),
        (visualize.DistributionPlotter, "plot_document_length_distribution"),
        (visualize.PCAAnalyzer, "create_comprehensive_pca_report"),
    ):
        result = {"scree_plot": True} if cls is visualize.PCAAnalyzer else True
        calls[name] = Mock(return_value=result)
        monkeypatch.setattr(cls, name, calls[name])
    return calls


def _dispatch(monkeypatch, inputs, command, *options):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "symposium",
            "visualize",
            command,
            "--input-dir",
            str(inputs),
            "--output-dir",
            str(inputs.parent / "out"),
            *options,
        ],
    )
    cli.main()


@pytest.mark.parametrize(
    "command,writer,artifact",
    [
        ("embeddings", "plot_dimension_reduction", "embedding_pca_2d.png"),
        ("embeddings", "create_word_cloud", "word_cloud.png"),
        ("embeddings", "plot_term_frequency", "term_frequency.png"),
        ("networks", "plot_network", "similarity_network_spring.png"),
        ("networks", "plot_community_analysis", "community_analysis.png"),
        ("distributions", "plot_document_length_distribution", "document_length_distribution.png"),
    ],
)
def test_failed_plot_exits_nonzero_without_success(
    command, writer, artifact, inputs, writers, monkeypatch, caplog
):
    caplog.set_level(logging.INFO)
    writers[writer].return_value = False
    with pytest.raises(SystemExit) as error:
        _dispatch(monkeypatch, inputs, command)
    assert error.value.code == 1
    assert artifact in caplog.text
    assert "Visualizations saved" not in caplog.text
    assert f"Created {artifact}" not in caplog.text


@pytest.mark.parametrize(
    "command,requested,documents,dimensions",
    [
        ("embeddings", 50, 4, 3),
        ("embeddings", 50, 2, 2),
        ("embeddings", 2, 4, 2),
        ("all", 2, 4, 3),
    ],
)
def test_fitted_scatter_dimensions(
    command, requested, documents, dimensions, inputs, writers, monkeypatch
):
    for index in range(documents, 4):
        (inputs / f"{index}.md").unlink()
    _dispatch(monkeypatch, inputs, command, "--n-components", str(requested))
    matrix, _, _, title, path, _, _ = writers["plot_dimension_reduction"].call_args.args
    assert matrix.shape == (documents, dimensions)
    assert title == f"PCA Visualization ({dimensions}D)"
    assert path.name == f"embedding_pca_{dimensions}d.png"
    if command == "all":
        # The scatter's column limit must leave the analysis matrix intact.
        report = writers["create_comprehensive_pca_report"].call_args
        assert report.args[1].shape == (documents, documents)


@pytest.mark.parametrize(
    "command,method,components,dimensions",
    [("embeddings", "umap", 2, 2), ("all", "isomap", 4, 3)],
)
def test_scatter_identifies_pca_fallback(
    command, method, components, dimensions, inputs, writers, monkeypatch, caplog
):
    caplog.set_level(logging.INFO)
    if method == "umap":
        monkeypatch.setitem(sys.modules, "umap", None)
    else:
        monkeypatch.setattr(
            "sklearn.manifold.Isomap.fit_transform", Mock(side_effect=ValueError("failed fit"))
        )

    _dispatch(monkeypatch, inputs, command, "--method", method, "--n-components", str(components))
    matrix, _, _, title, path, _, model = writers["plot_dimension_reduction"].call_args.args
    assert isinstance(model, PCA)
    assert matrix.shape == (4, dimensions)
    assert title == f"PCA Visualization ({dimensions}D) — fallback for {method.upper()}"
    assert path.name == f"embedding_pca_fallback_for_{method}_{dimensions}d.png"
    assert f"Reduced 4 documents to {components}D using pca" in caplog.text
    writers["create_comprehensive_pca_report"].assert_not_called()


@pytest.mark.parametrize("method", ["lsa", "lda"])
def test_scatter_preserves_estimator_aliases(method, inputs, writers, monkeypatch):
    _dispatch(monkeypatch, inputs, "embeddings", "--method", method)
    _, _, _, title, path, _, _ = writers["plot_dimension_reduction"].call_args.args
    assert title == f"{method.upper()} Visualization (2D)"
    assert path.name == f"embedding_{method}_2d.png"


def test_one_dimension_still_attempts_text_plots(inputs, writers, monkeypatch):
    with pytest.raises(SystemExit) as error:
        _dispatch(monkeypatch, inputs, "embeddings", "--n-components", "1")
    assert error.value.code == 1
    writers["create_word_cloud"].assert_called_once()
    writers["plot_term_frequency"].assert_called_once()


@pytest.mark.parametrize(
    "failure", ["plot", "network", "distribution", "pca", "participants", "exception"]
)
def test_all_propagates_partial_failures(failure, inputs, writers, monkeypatch, capsys, caplog):
    if failure == "plot":
        writers["plot_dimension_reduction"].return_value = False
    elif failure == "network":
        writers["plot_community_analysis"].return_value = False
    elif failure == "distribution":
        writers["plot_document_length_distribution"].return_value = False
    elif failure == "exception":
        writers["create_word_cloud"].side_effect = RuntimeError("plot error")
    elif failure == "pca":
        writers["create_comprehensive_pca_report"].return_value = {"plot": True, "table": False}
    else:
        for name in ("alpha", "beta"):
            person = inputs / "people" / name
            person.mkdir(parents=True)
            (person / "example.md").write_text(f"{name} research", encoding="utf-8")
        writers["create_comprehensive_pca_report"].side_effect = [
            {"table": True},
            {"plot": True, "table": False},
        ]

    with pytest.raises(SystemExit) as error:
        _dispatch(monkeypatch, inputs, "all")
    assert error.value.code == 1
    writers["plot_network"].assert_called_once()
    writers["plot_document_length_distribution"].assert_called_once()
    assert "All visualizations completed" not in capsys.readouterr().out
    assert "Visualization stages failed" in caplog.text
    if failure in {"pca", "participants"}:
        assert "pca_analysis/table" in caplog.text


def test_failed_reduction_exits_nonzero(inputs, writers, monkeypatch):
    monkeypatch.setattr(
        visualize.DimensionReducer,
        "perform_tfidf_and_reduction",
        Mock(return_value=(None, None, None)),
    )
    with pytest.raises(SystemExit) as error:
        _dispatch(monkeypatch, inputs, "embeddings")
    assert error.value.code == 1
    writers["plot_dimension_reduction"].assert_not_called()


def test_missing_inputs_exit_nonzero(tmp_path, writers, monkeypatch):
    with pytest.raises(SystemExit) as error:
        _dispatch(monkeypatch, tmp_path / "absent", "networks")
    assert error.value.code == 1
    writers["plot_network"].assert_not_called()


def test_interactive_menu_does_not_claim_success_on_failure(inputs, writers, monkeypatch, capsys):
    path = Path(__file__).resolve().parents[2] / "run.py"
    spec = importlib.util.spec_from_file_location("symposium_runner", path)
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    instance = runner.SymposiumRunner.__new__(runner.SymposiumRunner)
    instance.edition = SimpleNamespace(output_dir=inputs.parent)
    inputs.rename(inputs.parent / "people")
    monkeypatch.setattr("builtins.input", lambda _: "3")
    writers["plot_document_length_distribution"].return_value = False
    instance.create_visualizations()
    output = capsys.readouterr().out
    assert "Some visualizations failed" in output
    assert "Visualization completed!" not in output
