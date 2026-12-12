"""Tests for local Kubernetes (Docker Desktop / kind) Helm chart and orchestration script."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
CHART_DIR = REPO_ROOT / "deploy" / "helm" / "ai-search-journey-lab"
K8S_SCRIPT = REPO_ROOT / "scripts" / "run_k8s_local.sh"


def _render_helm_manifests(*extra_args: str) -> list[dict[str, Any]]:
    if shutil.which("helm") is None:
        pytest.skip("helm binary not installed on host")

    res = subprocess.run(
        [
            "helm",
            "template",
            "ai-search-journey-lab",
            str(CHART_DIR),
            "--namespace",
            "ai-search-journey",
            *extra_args,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    docs = [doc for doc in yaml.safe_load_all(res.stdout) if isinstance(doc, dict)]
    return docs


def test_helm_chart_files_and_no_committed_secrets() -> None:
    """Verify Helm chart structure exists and contains zero real API keys."""
    assert (CHART_DIR / "Chart.yaml").is_file()
    assert (CHART_DIR / "values.yaml").is_file()
    assert (CHART_DIR / "dashboards" / "ai_search_journey_dashboard.json").is_file()
    assert (CHART_DIR / "dashboards" / "kubernetes_cluster_overview.json").is_file()

    secret_patterns = [
        re.compile(r"AIza[0-9A-Za-z_-]{20,}"),
        re.compile(r"AQ\.[0-9A-Za-z_-]{20,}"),
    ]
    for file_path in CHART_DIR.rglob("*"):
        if file_path.is_file():
            content = file_path.read_text(encoding="utf-8", errors="ignore")
            for pat in secret_patterns:
                assert not pat.search(content), f"Potential secret found in {file_path}"


def test_helm_lint_passes() -> None:
    """Verify `helm lint` passes with zero errors."""
    if shutil.which("helm") is None:
        pytest.skip("helm binary not installed on host")

    res = subprocess.run(
        ["helm", "lint", str(CHART_DIR)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"helm lint failed:\n{res.stdout}\n{res.stderr}"


def test_helm_renders_deployments_daemonset_probes_resources_and_non_root_security() -> None:
    """Verify deployments and node-exporter daemonset include probes, limits, and non-root."""
    docs = _render_helm_manifests("--set", "namespace.create=true")

    kinds = {d.get("kind") for d in docs}
    expected_kinds = {
        "Namespace",
        "ServiceAccount",
        "ClusterRole",
        "ClusterRoleBinding",
        "ConfigMap",
        "PersistentVolumeClaim",
        "Deployment",
        "DaemonSet",
        "Service",
    }
    assert expected_kinds <= kinds

    deployments = {d["metadata"]["name"]: d for d in docs if d.get("kind") == "Deployment"}
    expected_deployments = {
        "ai-search-journey-lab",
        "otel-collector",
        "tempo",
        "prometheus",
        "kube-state-metrics",
        "grafana",
    }
    assert expected_deployments == set(deployments.keys())

    daemonsets = {d["metadata"]["name"]: d for d in docs if d.get("kind") == "DaemonSet"}
    assert set(daemonsets.keys()) == {"node-exporter"}

    workloads: dict[str, dict[str, Any]] = {**deployments, **daemonsets}
    for name, workload in workloads.items():
        pod_spec = workload["spec"]["template"]["spec"]
        pod_sec = pod_spec.get("securityContext", {})
        assert pod_sec.get("runAsNonRoot") is True, f"{name} missing runAsNonRoot=true"
        assert pod_sec.get("runAsUser", 0) > 0, f"{name} must run as non-zero UID"

        container = pod_spec["containers"][0]
        c_sec = container.get("securityContext", {})
        assert c_sec.get("allowPrivilegeEscalation") is False, f"{name} allows privilege escalation"
        assert "ALL" in c_sec.get("capabilities", {}).get("drop", []), f"{name} must drop ALL caps"

        assert "readinessProbe" in container, f"{name} missing readinessProbe"
        assert "livenessProbe" in container, f"{name} missing livenessProbe"

        resources = container.get("resources", {})
        assert "requests" in resources and "limits" in resources, f"{name} missing resource bounds"

    # Verify Streamlit app references Kubernetes Secret keys & in-cluster OTLP collector
    app_pod_spec = deployments["ai-search-journey-lab"]["spec"]["template"]["spec"]
    app_container = app_pod_spec["containers"][0]
    secret_envs = {
        e["name"]: e["valueFrom"]["secretKeyRef"]["name"]
        for e in app_container.get("env", [])
        if "valueFrom" in e and "secretKeyRef" in e["valueFrom"]
    }
    assert secret_envs["GEMINI_API_KEY"] == "ai-search-journey-secrets"
    assert secret_envs["GOOGLE_MAPS_API_KEY"] == "ai-search-journey-secrets"

    app_cm = next(
        d
        for d in docs
        if d.get("kind") == "ConfigMap"
        and d["metadata"]["name"] == "ai-search-journey-lab-app-config"
    )
    assert app_cm["data"]["OTEL_EXPORTER_OTLP_ENDPOINT"] == "http://otel-collector:4318"
    assert app_cm["data"]["AI_SEARCH_HISTORY_BACKEND"] == "local"


def test_prometheus_scrapes_kube_state_metrics_and_node_metrics() -> None:
    """Verify Prometheus config includes kube-state-metrics and node-level scrape jobs."""
    docs = _render_helm_manifests()
    prom_cm = next(
        d
        for d in docs
        if d.get("kind") == "ConfigMap" and d["metadata"]["name"] == "prometheus-config"
    )
    prom_cfg = yaml.safe_load(prom_cm["data"]["prometheus.yml"])
    job_names = {j["job_name"] for j in prom_cfg["scrape_configs"]}
    assert {
        "otel-collector",
        "prometheus",
        "tempo",
        "kube-state-metrics",
        "kubernetes-node-exporter",
        "kubernetes-nodes-resource",
        "kubernetes-nodes-cadvisor",
    } <= job_names


def test_kubernetes_cluster_overview_dashboard_provisioned() -> None:
    """Verify 'Kubernetes Cluster Overview' Grafana dashboard is provisioned with key panels."""
    dashboard_path = CHART_DIR / "dashboards" / "kubernetes_cluster_overview.json"
    dashboard = json.loads(dashboard_path.read_text(encoding="utf-8"))

    assert dashboard["title"] == "Kubernetes Cluster Overview"
    assert dashboard["uid"] == "kubernetes-cluster-overview"

    panel_titles = {p.get("title", "") for p in dashboard["panels"]}
    assert "Total Nodes" in panel_titles
    assert "Ready Nodes" in panel_titles
    assert "Cluster Nodes — Names, Roles, Readiness & Versions" in panel_titles
    assert "Node CPU Utilization (%)" in panel_titles
    assert "Node Memory Utilization (%)" in panel_titles
    assert "Pod Count by Node" in panel_titles
    assert "Pod Status by Phase" in panel_titles

    all_exprs = " ".join(
        t.get("expr", "")
        for p in dashboard["panels"]
        for t in p.get("targets", [])
    )
    assert "kube_node_info" in all_exprs
    assert "kube_node_status_condition" in all_exprs
    assert "kube_pod_info" in all_exprs
    assert "kube_pod_status_phase" in all_exprs

    docs = _render_helm_manifests()
    gf_cm = next(
        d
        for d in docs
        if d.get("kind") == "ConfigMap" and d["metadata"]["name"] == "grafana-dashboards"
    )
    assert "ai_search_journey_dashboard.json" in gf_cm["data"]
    assert "kubernetes_cluster_overview.json" in gf_cm["data"]


def test_helm_optional_pvc_can_be_disabled() -> None:
    """Verify SQLite PVC is optional and falls back cleanly to emptyDir when disabled."""
    docs = _render_helm_manifests("--set", "app.persistence.enabled=false")
    pvcs = [d for d in docs if d.get("kind") == "PersistentVolumeClaim"]
    assert pvcs == []

    app_deploy = next(
        d
        for d in docs
        if d.get("kind") == "Deployment" and d["metadata"]["name"] == "ai-search-journey-lab"
    )
    volumes = {v["name"]: v for v in app_deploy["spec"]["template"]["spec"]["volumes"]}
    assert "emptyDir" in volumes["history-data"]


def test_run_k8s_local_script_cli_modes() -> None:
    """Verify scripts/run_k8s_local.sh syntax and CLI mode validation."""
    assert K8S_SCRIPT.is_file()

    syntax = subprocess.run(["bash", "-n", str(K8S_SCRIPT)], capture_output=True, text=True)
    assert syntax.returncode == 0

    help_res = subprocess.run([str(K8S_SCRIPT), "--help"], capture_output=True, text=True)
    assert help_res.returncode == 0
    for mode in ("up", "port-forward", "status", "logs", "down"):
        assert mode in help_res.stdout

    bad_res = subprocess.run([str(K8S_SCRIPT), "invalid-mode"], capture_output=True, text=True)
    assert bad_res.returncode != 0
    assert "Unknown mode" in bad_res.stderr
