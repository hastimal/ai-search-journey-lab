#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Local Kubernetes (Docker Desktop Multi-Node & kind + Helm) Orchestrator
# for AI Search Journey Lab
#
# Commands:
#   up            Detect active Kubernetes cluster (Docker Desktop 3-node
#                 cluster or kind), build local image (tagged by content ID so
#                 multi-node Docker Desktop pulls fresh builds cleanly),
#                 configure K8s Secret, deploy observability (OTel Collector,
#                 Tempo, Prometheus, kube-state-metrics, node-exporter,
#                 Grafana) + app via Helm, wait for readiness, and print
#                 port-forward commands and local URLs.
#   port-forward  Forward app (8502), Grafana (3000), Prometheus (9090), and
#                 Tempo (3200) to localhost in one command.
#   status        Inspect target cluster nodes, deployments, pods, daemonsets,
#                 services, and PVCs.
#   logs          Tail logs from all workloads or a single component.
#   down          Uninstall Helm release / namespace (and ClusterRole/Binding)
#                 or delete kind cluster with --delete-cluster.
# ==============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

CLUSTER_NAME="${KIND_CLUSTER_NAME:-ai-search-journey-lab}"
KUBE_CONTEXT="${KUBE_CONTEXT:-}"
NAMESPACE="${K8S_NAMESPACE:-ai-search-journey}"
RELEASE_NAME="${HELM_RELEASE_NAME:-ai-search-journey-lab}"
CHART_PATH="${REPO_ROOT}/deploy/helm/ai-search-journey-lab"
SECRET_NAME="${K8S_SECRET_NAME:-ai-search-journey-secrets}"
IMAGE_REPO="${IMAGE_REPO:-ai-search-journey-lab}"
IMAGE_TAG="${IMAGE_TAG:-}"

resolve_kube_context() {
  if [[ -n "${KUBE_CONTEXT}" ]]; then
    return 0
  fi

  local current_ctx=""
  current_ctx="$(kubectl config current-context 2>/dev/null || true)"

  # 1. Respect the user's currently active kubectl context if it is reachable
  if [[ -n "${current_ctx}" ]] && kubectl --context "${current_ctx}" cluster-info >/dev/null 2>&1; then
    KUBE_CONTEXT="${current_ctx}"
    return 0
  fi

  # 2. Fall back to Docker Desktop Kubernetes if running
  if kubectl --context docker-desktop cluster-info >/dev/null 2>&1; then
    KUBE_CONTEXT="docker-desktop"
    return 0
  fi

  # 3. Otherwise default to kind-<CLUSTER_NAME>
  KUBE_CONTEXT="kind-${CLUSTER_NAME}"
}

is_kind_context() {
  [[ "${KUBE_CONTEXT}" == kind-* ]]
}

usage() {
  cat <<EOF
Usage: $0 <up|port-forward|status|logs|down> [options]

Modes:
  up [--context <ctx>] [--docker-desktop] [--kind] [--no-build] [--no-pvc]
      Deploy to the active local Kubernetes cluster (prefers your current
      reachable kubectl context such as 'docker-desktop' without creating a
      second kind cluster; falls back to kind '${CLUSTER_NAME}' only if no
      active cluster is reachable or --kind is passed). Builds the local
      container image, creates/updates Secret '${SECRET_NAME}' in namespace
      '${NAMESPACE}' from environment or .env (never stored in git), deploys
      the Helm chart (App, OTel Collector, Tempo, Prometheus,
      kube-state-metrics, node-exporter, and Grafana), waits for all workloads
      to become Ready, and prints port-forward commands/URLs.

  port-forward [--context <ctx>]
      Forward Streamlit App (8502), Grafana (3000), Prometheus (9090), and
      Tempo (3200) to localhost until interrupted (Ctrl+C).

  status [--context <ctx>] [--docker-desktop] [--kind]
      Show cluster nodes, Helm release info, deployments, pods, daemonsets,
      services, and PVCs.

  logs [component] [--context <ctx>] [--docker-desktop] [--kind] [--follow|-f]
      Show pod logs in '${NAMESPACE}'. Optional component:
        all (default) | app | otel-collector | tempo | prometheus | grafana |
        kube-state-metrics | node-exporter

  down [--context <ctx>] [--docker-desktop] [--kind] [--delete-cluster]
      Uninstall Helm release, clean up chart ClusterRole/ClusterRoleBinding
      resources, and delete namespace '${NAMESPACE}'.
      Pass --delete-cluster (or --all) to also delete the kind cluster when
      targeting kind.

Environment overrides:
  KUBE_CONTEXT        (explicit context, e.g. docker-desktop or kind-ai-search-journey-lab)
  KIND_CLUSTER_NAME   (default: ai-search-journey-lab)
  K8S_NAMESPACE       (default: ai-search-journey)
  HELM_RELEASE_NAME   (default: ai-search-journey-lab)
  GEMINI_API_KEY      (read from env or .env)
  GOOGLE_MAPS_API_KEY (read from env or .env)
EOF
}

require_cmd() {
  local cmd="$1"
  if ! command -v "${cmd}" >/dev/null 2>&1; then
    echo "❌ ERROR: Required tool '${cmd}' is not installed or not on PATH." >&2
    exit 1
  fi
}

strip_quotes() {
  local val="$1"
  val="${val//$'\r'/}"
  val="${val#"${val%%[![:space:]]*}"}"
  val="${val%"${val##*[![:space:]]}"}"
  local len="${#val}"
  if [[ "${len}" -ge 2 ]]; then
    if [[ "${val:0:1}" == "\"" && "${val:$((len - 1)):1}" == "\"" ]]; then
      val="${val:1:$((len - 2))}"
    elif [[ "${val:0:1}" == "'" && "${val:$((len - 1)):1}" == "'" ]]; then
      val="${val:1:$((len - 2))}"
    fi
  fi
  printf '%s' "${val}"
}

read_dotenv_key() {
  local key="$1"
  local env_file="${REPO_ROOT}/.env"
  if [[ ! -f "${env_file}" ]]; then
    return 0
  fi
  local line
  line="$(grep -E "^[[:space:]]*(export[[:space:]]+)?${key}=" "${env_file}" | tail -n 1 || true)"
  if [[ -n "${line}" ]]; then
    local raw_val="${line#*=}"
    strip_quotes "${raw_val}"
  fi
}

resolve_api_keys() {
  RESOLVED_GEMINI_KEY="${GEMINI_API_KEY:-}"
  if [[ -z "${RESOLVED_GEMINI_KEY}" ]]; then
    RESOLVED_GEMINI_KEY="$(read_dotenv_key "GEMINI_API_KEY")"
  else
    RESOLVED_GEMINI_KEY="$(strip_quotes "${RESOLVED_GEMINI_KEY}")"
  fi

  RESOLVED_MAPS_KEY="${GOOGLE_MAPS_API_KEY:-}"
  if [[ -z "${RESOLVED_MAPS_KEY}" ]]; then
    RESOLVED_MAPS_KEY="$(read_dotenv_key "GOOGLE_MAPS_API_KEY")"
  else
    RESOLVED_MAPS_KEY="$(strip_quotes "${RESOLVED_MAPS_KEY}")"
  fi

  if [[ -z "${RESOLVED_GEMINI_KEY}" || "${RESOLVED_GEMINI_KEY}" == "your_gemini_api_key_here" ]]; then
    echo "❌ ERROR: GEMINI_API_KEY is not set. Export GEMINI_API_KEY or configure it in ${REPO_ROOT}/.env." >&2
    exit 1
  fi
  if [[ -z "${RESOLVED_MAPS_KEY}" || "${RESOLVED_MAPS_KEY}" == "your_google_maps_api_key_here" ]]; then
    echo "❌ ERROR: GOOGLE_MAPS_API_KEY is not set. Export GOOGLE_MAPS_API_KEY or configure it in ${REPO_ROOT}/.env." >&2
    exit 1
  fi
}

print_access_instructions() {
  cat <<EOF

==========================================================================
🚀 AI Search Journey Lab — Local Kubernetes Ready
   Context:    ${KUBE_CONTEXT}
   Namespace:  ${NAMESPACE}
   Release:    ${RELEASE_NAME}
==========================================================================

📡 Port-Forward Commands (one-liner for all 4 endpoints, or individual):

  # Option A: Forward all 4 endpoints together (Ctrl+C to stop)
  bash ./scripts/run_k8s_local.sh port-forward --context ${KUBE_CONTEXT}

  # Option B: Individual kubectl port-forward commands
  # 1. Streamlit Search Journey Inspector UI -> http://localhost:8502
  kubectl --context ${KUBE_CONTEXT} -n ${NAMESPACE} port-forward svc/${RELEASE_NAME} 8502:8080

  # 2. Grafana Dashboards (AgentOps + Kubernetes Cluster Overview) -> http://localhost:3000
  kubectl --context ${KUBE_CONTEXT} -n ${NAMESPACE} port-forward svc/grafana 3000:3000

  # 3. Prometheus UI & Targets -> http://localhost:9090
  kubectl --context ${KUBE_CONTEXT} -n ${NAMESPACE} port-forward svc/prometheus 9090:9090

  # 4. Tempo HTTP API -> http://localhost:3200
  kubectl --context ${KUBE_CONTEXT} -n ${NAMESPACE} port-forward svc/tempo 3200:3200

🌐 Local Browser URLs (once port-forwarded):
  • Streamlit App (V1–V5):       http://localhost:8502
  • Grafana UI:                  http://localhost:3000  (anonymous Editor or admin / admin)
  • AgentOps Dashboard:          http://localhost:3000/d/ai-search-journey-overview/ai-search-journey-observability-overview
  • Cluster Overview Dashboard:  http://localhost:3000/d/kubernetes-cluster-overview/kubernetes-cluster-overview
  • Tempo Trace Explore:         http://localhost:3000/explore
  • Prometheus Targets:          http://localhost:9090/targets

🛠️  Day-2 Commands:
  • Status:       bash ./scripts/run_k8s_local.sh status --context ${KUBE_CONTEXT}
  • Port-Forward: bash ./scripts/run_k8s_local.sh port-forward --context ${KUBE_CONTEXT}
  • Logs:         bash ./scripts/run_k8s_local.sh logs [app|otel-collector|tempo|prometheus|grafana|kube-state-metrics|node-exporter] -f
  • Teardown:     bash ./scripts/run_k8s_local.sh down --context ${KUBE_CONTEXT}
==========================================================================
EOF
}

cmd_up() {
  local skip_build=false
  local enable_pvc=true

  while [[ $# -gt 0 ]]; do
    case "$1" in
      --context)
        KUBE_CONTEXT="${2:-}"
        shift 2
        ;;
      --docker-desktop)
        KUBE_CONTEXT="docker-desktop"
        shift
        ;;
      --kind)
        KUBE_CONTEXT="kind-${CLUSTER_NAME}"
        shift
        ;;
      --no-build)
        skip_build=true
        shift
        ;;
      --no-pvc)
        enable_pvc=false
        shift
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      *)
        echo "❌ ERROR: Unknown option for 'up': $1" >&2
        usage >&2
        exit 1
        ;;
    esac
  done

  require_cmd docker
  require_cmd kubectl
  require_cmd helm

  if ! docker info >/dev/null 2>&1; then
    echo "❌ ERROR: Docker daemon is not running. Start Docker Desktop and retry." >&2
    exit 1
  fi

  resolve_kube_context
  resolve_api_keys

  # 1. Ensure target Kubernetes cluster is running
  if is_kind_context; then
    require_cmd kind
    CLUSTER_NAME="${KUBE_CONTEXT#kind-}"
    if kind get clusters 2>/dev/null | grep -Fxq "${CLUSTER_NAME}"; then
      echo "♻️  Reusing existing kind cluster '${CLUSTER_NAME}'..."
    else
      echo "☸️  Creating kind cluster '${CLUSTER_NAME}'..."
      kind create cluster --name "${CLUSTER_NAME}" --wait 90s
    fi
  else
    echo "☸️  Using active Kubernetes cluster context '${KUBE_CONTEXT}'..."
  fi

  kubectl cluster-info --context "${KUBE_CONTEXT}" >/dev/null

  # 2. Build local application image & tag deterministically so Docker Desktop
  #    multi-node workers and kind nodes always resolve the exact built image.
  local base_image="${IMAGE_REPO}:local"
  if [[ "${skip_build}" == "false" ]]; then
    echo "🐳 Building local application image '${base_image}'..."
    docker build -t "${base_image}" "${REPO_ROOT}"
  else
    echo "⏭️  Skipping docker build (--no-build)..."
    if ! docker image inspect "${base_image}" >/dev/null 2>&1; then
      echo "🐳 Image '${base_image}' not found locally; building now..."
      docker build -t "${base_image}" "${REPO_ROOT}"
    fi
  fi

  local resolved_tag="${IMAGE_TAG}"
  if [[ -z "${resolved_tag}" ]]; then
    local img_sha=""
    img_sha="$(docker image inspect -f '{{.Id}}' "${base_image}" 2>/dev/null || true)"
    img_sha="${img_sha#sha256:}"
    if [[ -n "${img_sha}" ]]; then
      resolved_tag="local-${img_sha:0:12}"
      docker tag "${base_image}" "${IMAGE_REPO}:${resolved_tag}"
    else
      resolved_tag="local"
    fi
  fi
  local deploy_image="${IMAGE_REPO}:${resolved_tag}"

  if is_kind_context; then
    echo "📦 Loading '${deploy_image}' into kind cluster '${CLUSTER_NAME}'..."
    kind load docker-image "${deploy_image}" --name "${CLUSTER_NAME}"
  else
    echo "📦 Image '${deploy_image}' ready in local Docker daemon for '${KUBE_CONTEXT}' nodes..."
  fi

  # 3. Ensure namespace & Kubernetes Secret (idempotent, never prints keys)
  echo "🔐 Ensuring namespace '${NAMESPACE}' and Kubernetes Secret '${SECRET_NAME}'..."
  kubectl --context "${KUBE_CONTEXT}" create namespace "${NAMESPACE}" --dry-run=client -o yaml \
    | kubectl --context "${KUBE_CONTEXT}" apply -f - >/dev/null

  kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" create secret generic "${SECRET_NAME}" \
    --from-literal="GEMINI_API_KEY=${RESOLVED_GEMINI_KEY}" \
    --from-literal="GOOGLE_MAPS_API_KEY=${RESOLVED_MAPS_KEY}" \
    --dry-run=client -o yaml \
    | kubectl --context "${KUBE_CONTEXT}" apply -f - >/dev/null

  # 4. Deploy observability stack + Streamlit app via Helm
  echo "⛵ Deploying Helm release '${RELEASE_NAME}' into namespace '${NAMESPACE}' on '${KUBE_CONTEXT}'..."
  helm upgrade --install "${RELEASE_NAME}" "${CHART_PATH}" \
    --kube-context "${KUBE_CONTEXT}" \
    --namespace "${NAMESPACE}" \
    --set "namespace.name=${NAMESPACE}" \
    --set "app.image.repository=${IMAGE_REPO}" \
    --set "app.image.tag=${resolved_tag}" \
    --set "app.secrets.existingSecret=${SECRET_NAME}" \
    --set "app.persistence.enabled=${enable_pvc}" \
    --wait \
    --timeout 5m

  # 5. Explicitly verify rollout status across all deployments and node-exporter daemonset
  echo "⏳ Verifying rollout readiness for app and observability workloads..."
  for deploy in tempo otel-collector kube-state-metrics prometheus grafana "${RELEASE_NAME}"; do
    kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" rollout status "deployment/${deploy}" --timeout=180s
  done
  kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" rollout status "daemonset/node-exporter" --timeout=180s

  echo -e "\n=== Cluster Nodes (${KUBE_CONTEXT}) ==="
  kubectl --context "${KUBE_CONTEXT}" get nodes -o wide
  echo -e "\n=== Workloads in Namespace '${NAMESPACE}' ==="
  kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" get deployments,ds,pods,svc,pvc -o wide
  print_access_instructions
}

cmd_port_forward() {
  require_cmd kubectl

  while [[ $# -gt 0 ]]; do
    case "$1" in
      --context)
        KUBE_CONTEXT="${2:-}"
        shift 2
        ;;
      --docker-desktop)
        KUBE_CONTEXT="docker-desktop"
        shift
        ;;
      --kind)
        KUBE_CONTEXT="kind-${CLUSTER_NAME}"
        shift
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      *)
        echo "❌ ERROR: Unknown option for 'port-forward': $1" >&2
        usage >&2
        exit 1
        ;;
    esac
  done

  resolve_kube_context

  echo "📡 Starting port-forwards on context '${KUBE_CONTEXT}' (namespace '${NAMESPACE}')..."
  echo "   • Streamlit App:               http://localhost:8502"
  echo "   • Grafana UI:                  http://localhost:3000"
  echo "   • Cluster Overview Dashboard:  http://localhost:3000/d/kubernetes-cluster-overview/kubernetes-cluster-overview"
  echo "   • AgentOps Dashboard:          http://localhost:3000/d/ai-search-journey-overview/ai-search-journey-observability-overview"
  echo "   • Prometheus Targets:          http://localhost:9090/targets"
  echo "   • Tempo HTTP API:              http://localhost:3200"
  echo "Press Ctrl+C to stop all port-forwards."

  local pids=()
  cleanup_pf() {
    for pid in "${pids[@]:-}"; do
      kill "${pid}" 2>/dev/null || true
    done
  }
  trap cleanup_pf EXIT INT TERM

  kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" port-forward "svc/${RELEASE_NAME}" 8502:8080 &
  pids+=($!)
  kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" port-forward svc/grafana 3000:3000 &
  pids+=($!)
  kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" port-forward svc/prometheus 9090:9090 &
  pids+=($!)
  kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" port-forward svc/tempo 3200:3200 &
  pids+=($!)

  wait
}

cmd_status() {
  require_cmd kubectl
  require_cmd helm

  while [[ $# -gt 0 ]]; do
    case "$1" in
      --context)
        KUBE_CONTEXT="${2:-}"
        shift 2
        ;;
      --docker-desktop)
        KUBE_CONTEXT="docker-desktop"
        shift
        ;;
      --kind)
        KUBE_CONTEXT="kind-${CLUSTER_NAME}"
        shift
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      *)
        echo "❌ ERROR: Unknown option for 'status': $1" >&2
        usage >&2
        exit 1
        ;;
    esac
  done

  resolve_kube_context

  echo "=== Kubernetes Cluster (${KUBE_CONTEXT}) ==="
  if is_kind_context; then
    require_cmd kind
    CLUSTER_NAME="${KUBE_CONTEXT#kind-}"
    if ! kind get clusters 2>/dev/null | grep -Fxq "${CLUSTER_NAME}"; then
      echo "Cluster '${CLUSTER_NAME}' is not running."
      exit 0
    fi
  fi

  if ! kubectl --context "${KUBE_CONTEXT}" cluster-info >/dev/null 2>&1; then
    echo "Context '${KUBE_CONTEXT}' is not reachable."
    exit 0
  fi

  kubectl --context "${KUBE_CONTEXT}" get nodes -o wide || true

  echo -e "\n=== Helm Releases (${NAMESPACE}) ==="
  helm --kube-context "${KUBE_CONTEXT}" -n "${NAMESPACE}" list || true

  echo -e "\n=== Deployments (${NAMESPACE}) ==="
  kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" get deployments -o wide || true

  echo -e "\n=== Pods (${NAMESPACE}) ==="
  kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" get pods -o wide || true

  echo -e "\n=== DaemonSets (${NAMESPACE}) ==="
  kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" get ds -o wide || true

  echo -e "\n=== Services (${NAMESPACE}) ==="
  kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" get svc || true

  echo -e "\n=== PersistentVolumeClaims (${NAMESPACE}) ==="
  kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" get pvc || true
}

cmd_logs() {
  require_cmd kubectl

  local component="all"
  local follow_flag=""

  while [[ $# -gt 0 ]]; do
    case "$1" in
      --context)
        KUBE_CONTEXT="${2:-}"
        shift 2
        ;;
      --docker-desktop)
        KUBE_CONTEXT="docker-desktop"
        shift
        ;;
      --kind)
        KUBE_CONTEXT="kind-${CLUSTER_NAME}"
        shift
        ;;
      -f|--follow)
        follow_flag="-f"
        shift
        ;;
      all|app|otel-collector|tempo|prometheus|grafana|kube-state-metrics|node-exporter)
        component="$1"
        shift
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      *)
        echo "❌ ERROR: Unknown logs argument: $1" >&2
        usage >&2
        exit 1
        ;;
    esac
  done

  resolve_kube_context

  local selector="app.kubernetes.io/part-of=ai-search-journey-lab"
  if [[ "${component}" != "all" ]]; then
    selector="app.kubernetes.io/component=${component}"
  fi

  # shellcheck disable=SC2086
  kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" logs -l "${selector}" --all-containers=true --tail=100 ${follow_flag}
}

cmd_down() {
  require_cmd kubectl
  require_cmd helm

  local delete_cluster=false
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --context)
        KUBE_CONTEXT="${2:-}"
        shift 2
        ;;
      --docker-desktop)
        KUBE_CONTEXT="docker-desktop"
        shift
        ;;
      --kind)
        KUBE_CONTEXT="kind-${CLUSTER_NAME}"
        shift
        ;;
      --delete-cluster|--all)
        delete_cluster=true
        shift
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      *)
        echo "❌ ERROR: Unknown option for 'down': $1" >&2
        usage >&2
        exit 1
        ;;
    esac
  done

  resolve_kube_context

  if is_kind_context; then
    require_cmd kind
    CLUSTER_NAME="${KUBE_CONTEXT#kind-}"
    if ! kind get clusters 2>/dev/null | grep -Fxq "${CLUSTER_NAME}"; then
      echo "ℹ️  kind cluster '${CLUSTER_NAME}' does not exist. Nothing to tear down."
      exit 0
    fi

    if [[ "${delete_cluster}" == "true" ]]; then
      echo "🗑️  Deleting kind cluster '${CLUSTER_NAME}'..."
      kind delete cluster --name "${CLUSTER_NAME}"
      echo "✓ kind cluster '${CLUSTER_NAME}' deleted."
      exit 0
    fi
  elif [[ "${delete_cluster}" == "true" ]]; then
    echo "ℹ️  Context '${KUBE_CONTEXT}' is not a kind cluster; skipping cluster deletion and uninstalling release/namespace instead."
  fi

  echo "🧹 Uninstalling Helm release '${RELEASE_NAME}' in namespace '${NAMESPACE}' on '${KUBE_CONTEXT}'..."
  helm --kube-context "${KUBE_CONTEXT}" -n "${NAMESPACE}" uninstall "${RELEASE_NAME}" --ignore-not-found || true

  echo "🧹 Cleaning up cluster-scoped RBAC resources for '${RELEASE_NAME}'..."
  kubectl --context "${KUBE_CONTEXT}" delete clusterrolebinding \
    "${RELEASE_NAME}-kube-state-metrics" "${RELEASE_NAME}-prometheus" --ignore-not-found >/dev/null 2>&1 || true
  kubectl --context "${KUBE_CONTEXT}" delete clusterrole \
    "${RELEASE_NAME}-kube-state-metrics" "${RELEASE_NAME}-prometheus" --ignore-not-found >/dev/null 2>&1 || true

  echo "🧹 Deleting namespace '${NAMESPACE}' (including Secrets and PVCs)..."
  kubectl --context "${KUBE_CONTEXT}" delete namespace "${NAMESPACE}" --ignore-not-found --wait=true

  echo "✓ Release and namespace removed on context '${KUBE_CONTEXT}'."
}

main() {
  if [[ $# -lt 1 ]]; then
    usage
    exit 1
  fi

  local mode="$1"
  shift

  case "${mode}" in
    up)
      cmd_up "$@"
      ;;
    port-forward|pf)
      cmd_port_forward "$@"
      ;;
    status)
      cmd_status "$@"
      ;;
    logs)
      cmd_logs "$@"
      ;;
    down)
      cmd_down "$@"
      ;;
    -h|--help|help)
      usage
      exit 0
      ;;
    *)
      echo "❌ ERROR: Unknown mode '${mode}'. Expected one of: up, port-forward, status, logs, down." >&2
      usage >&2
      exit 1
      ;;
  esac
}

main "$@"
