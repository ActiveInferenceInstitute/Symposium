"""CLI for visualization commands."""

import argparse
import logging
from collections.abc import Iterable
from functools import partial
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer

from symposium.io.readers import ReportReader
from symposium.visualization.distributions import DistributionPlotter
from symposium.visualization.embeddings import DimensionReducer, TextVisualizer
from symposium.visualization.networks import NetworkAnalyzer
from symposium.visualization.pca_analysis import PCAAnalyzer

logger = logging.getLogger(__name__)


def _read_documents(
    source: Path, *, single_label: str | None = None, participants: bool = False
) -> tuple[list[str], list[str], list[str]]:
    """Read the same Markdown inputs for standalone and combined plots."""
    documents, filenames, labels = [], [], []
    paths: Iterable[Path]
    single = source.is_file()
    if participants:
        paths = source.glob("*/*.md")
    elif single:
        paths = [source]
    else:
        paths = source.rglob("*.md")

    for path in paths:
        try:
            content = ReportReader.read_markdown(path)
        except Exception as exc:
            logger.warning("Could not read %s: %s", path, exc)
            continue
        documents.append(content)
        filenames.append(path.name if single or participants else str(path.relative_to(source)))
        labels.append(single_label if single and single_label else path.parent.name or "document")

    return documents, filenames, labels


def _check_results(results: dict[str, bool], output_dir: Path) -> bool:
    """Report all missing outputs after the independent plots have run."""
    if not results:
        logger.error("No visualization outputs were requested")
        return False
    failed = [name for name, success in results.items() if not success]
    if failed:
        logger.error("Failed to create %s in %s", ", ".join(failed), output_dir)
        return False
    logger.info("Created %s in %s", ", ".join(results), output_dir)
    return True


def _embeddings(
    args: argparse.Namespace, *, comprehensive: bool = False, participants: bool = False
) -> bool:
    source = Path(args.input_dir)
    if participants:
        source = source / "people"
    documents, filenames, labels = _read_documents(
        source, single_label=getattr(args, "label", None) or "document", participants=participants
    )
    if not documents:
        logger.error("No documents found to visualize in %s", source)
        return False

    method = "pca" if participants else args.method.lower()
    n_components = args.n_components
    if participants:
        n_components = min(max(50, len(documents) // 5), len(documents), 1000)
    elif comprehensive:
        requested = max(n_components, 50) if method == "pca" else n_components
        n_components = min(requested, len(documents), 1000)

    config = {
        "max_features": getattr(args, "max_features", 5000),
        "n_components": n_components,
        "reduction_method": method,
    }
    matrix, vectorizer, model = DimensionReducer(config).perform_tfidf_and_reduction(
        documents, n_components=n_components, method=method
    )
    if matrix is None or model is None:
        logger.error("Dimension reduction failed for %s", source)
        return False

    fitted = DimensionReducer.fitted_method(model)
    config["reduction_method"] = fitted
    visualizer = TextVisualizer(config)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    # The fitted matrix can be narrower than requested. The scatter renderer
    # shows only its first two or three columns, even for a larger PCA report.
    dims = min(3, matrix.shape[1])
    results = {}
    if dims < 2:
        logger.error("Embedding scatter needs at least two fitted dimensions, got %s", dims)
        results["embedding scatter"] = False
    else:
        prefix = "participants_embedding" if participants else "embedding"
        name = fitted
        title = "Participant PCA Embeddings" if participants else f"{fitted.upper()} Visualization"
        title = f"{title} ({dims}D)"
        if fitted != method:
            name = f"{fitted}_fallback_for_{method}"
            title += f" — fallback for {method.upper()}"
        plot_path = output_dir / f"{prefix}_{name}_{dims}d.png"
        results[plot_path.name] = visualizer.plot_dimension_reduction(
            matrix[:, :dims], labels, filenames, title, plot_path, vectorizer, model
        )

    if not participants:
        cloud = output_dir / "word_cloud.png"
        results[cloud.name] = visualizer.create_word_cloud(documents, "Research Word Cloud", cloud)
        frequency = output_dir / "term_frequency.png"
        results[frequency.name] = visualizer.plot_term_frequency(
            documents, "Term Frequency Distribution", frequency
        )

    # Only a requested PCA fit uses the component budget for the full report.
    if comprehensive and method == "pca":
        prefix = "participants_pca_analysis" if participants else "pca_analysis"
        if vectorizer is None:
            results[prefix] = False
        else:
            report = PCAAnalyzer().create_comprehensive_pca_report(
                model, matrix, vectorizer, labels, output_dir, prefix=prefix
            )
            if not report:
                results[prefix] = False
            for name, success in report.items():
                results[f"{prefix}/{name}"] = success

    return _check_results(results, output_dir)


def visualize_embeddings(args: argparse.Namespace) -> bool:
    """Create a scatter, word cloud and term frequencies and report any failed output."""
    return _embeddings(args)


def visualize_networks(args: argparse.Namespace) -> bool:
    """Create both network plots and report whether both succeeded."""
    documents, filenames, _ = _read_documents(Path(args.input_dir))
    if not documents:
        logger.error("No documents found for network analysis")
        return False

    max_terms = getattr(args, "max_terms", 50)
    config = {"similarity_threshold": args.threshold, "max_terms": max_terms, "layout": args.layout}
    vectorizer = TfidfVectorizer(max_features=max_terms, stop_words="english")
    analyzer = NetworkAnalyzer(config)
    graph = analyzer.create_similarity_network(
        vectorizer.fit_transform(documents),
        vectorizer,
        filenames,
        threshold=args.threshold,
        max_terms=max_terms,
    )
    if graph is None or len(graph.nodes()) == 0:
        logger.error("Could not create similarity network")
        return False

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    network = output_dir / f"similarity_network_{args.layout}.png"
    community = output_dir / "community_analysis.png"
    results = {
        network.name: analyzer.plot_network(
            graph,
            f"Research Similarity Network (threshold: {args.threshold})",
            network,
            layout=args.layout,
        ),
        community.name: analyzer.plot_community_analysis(
            graph, "Research Community Analysis", community
        ),
    }
    return _check_results(results, output_dir)


def visualize_distributions(args: argparse.Namespace) -> bool:
    """Create the document-length distribution and return its status."""
    documents, _, labels = _read_documents(Path(args.input_dir))
    if not documents:
        logger.error("No documents found for distribution analysis")
        return False

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "document_length_distribution.png"
    success = DistributionPlotter().plot_document_length_distribution(
        documents, labels, "Document Length Distribution by Category", path
    )
    return _check_results({path.name: success}, output_dir)


def visualize_all(args: argparse.Namespace) -> bool:
    """Attempt independent stages and fail if any requested output failed."""
    stages = {
        "embeddings": partial(_embeddings, args, comprehensive=True),
        "networks": partial(visualize_networks, args),
        "distributions": partial(visualize_distributions, args),
    }
    people = Path(args.input_dir) / "people"
    if any(people.glob("*/*.md")):
        stages["participant PCA"] = partial(
            _embeddings, args, comprehensive=True, participants=True
        )
    else:
        logger.info("Skipping participant PCA, no participant Markdown in %s", people)

    failed = []
    for name, create in stages.items():
        logger.info("Creating %s visualizations", name)
        try:
            if create():
                continue
        except Exception as exc:
            logger.error("Error creating %s: %s", name, exc)
        failed.append(name)

    if failed:
        logger.error("Visualization stages failed: %s", ", ".join(failed))
        return False
    print(f"🎉 All visualizations completed! Results saved to: {args.output_dir}")
    return True
