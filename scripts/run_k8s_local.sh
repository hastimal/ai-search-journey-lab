#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Local Kubernetes (kind + Helm) Orchestrator for AI Search Journey Lab
#
# Commands:
#   up      Create/reuse kind cluster, build/load local image, configure K8s
#           Secret, deploy observability + app via Helm, wait for readiness,
#           and print port-forward commands and local URLs.
#   status  Inspect kind cluster, pods, services, PVCs, and endpoints.
#   logs    Tail logs from all deployments or a single component.
#   down    Uninstall Helm release / namespace (or delete kind cluster with
#           --delete-cluster).
# ==============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

CLUSTER_NAME="${KIND_CLUSTER_NAME:-ai-search-journey-lab}"
KUBE_CONTEXT="kind-${CLUSTER_NAME}"
NAMESPACE="${K8S_NAMESPACE:-ai-search-journey}"
RELEASE_NAME="${HELM_RELEASE_NAME:-ai-search-journey-lab}"
CHART_PATH="${REPO_ROOT}/deploy/helm/ai-search-journey-lab"
SECRET_NAME="${K8S_SECRET_NAME:-ai-search-journey-secrets}"
IMAGE_REPO="${IMAGE_REPO:-ai-search-journey-lab}"
IMAGE_TAG="${IMAGE_TAG:-local}"
FULL_IMAGE="${IMAGE_REPO}:${IMAGE_TAG}"

usage() {
  cat <<EOF
Usage: $0 <up|status|logs|down> [options]

Modes:
  up [--no-build] [--no-pvc]
      Create/reuse kind cluster '${CLUSTER_NAME}', build & load '${FULL_IMAGE}',
      create/update Secret '${SECRET_NAME}' in namespace '${NAMESPACE}' from
      environment or .env (never stored in git), deploy Helm chart, wait for
      all pods to become Ready, and print port-forward commands/URLs.

  status
      Show kind cluster status, pods, services, PVCs, and Helm release info.

  logs [component] [--follow|-f]
      Show pod logs in '${NAMESPACE}'. Optional component:
        all (default) | app | otel-collector | tempo | prometheus | grafana

  down [--delete-cluster]
      Uninstall Helm release and delete namespace '${NAMESPACE}'.
      Pass --delete-cluster (or --all) to also delete the kind cluster.

Environment overrides:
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
  val="${val#"${val%%[![:space:]]*}"}"
  val="${val%"${val##*[![:space:]]}"}"
  if [[ "${val}" == \"*\" && "${val}" == *\" ]]; then
    val="${val:1:${#val}-2}"
  elif [[ "${val}" == \'*\' && "${val}" == *\' ]]; then
    val="${val:1:${#val}-2}"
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
  line="$(grep -E "^[[:space:]]*${key}=" "${env_file}" | tail -n 1 || true)"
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
🚀 AI Search Journey Lab — Local Kubernetes (kind) Ready
   Cluster:    ${CLUSTER_NAME} (context: ${KUBE_CONTEXT})
   Namespace:  ${NAMESPACE}
   Release:    ${RELEASE_NAME}
==========================================================================

📡 Port-Forward Commands (run in a terminal or background):

  # 1. Streamlit Search Journey Inspector UI -> http://localhost:8502
  kubectl --context ${KUBE_CONTEXT} -n ${NAMESPACE} port-forward svc/${RELEASE_NAME} 8502:8080

  # 2. Grafana AgentOps Dashboard -> http://localhost:3000
  kubectl --context ${KUBE_CONTEXT} -n ${NAMESPACE} port-forward svc/grafana 3000:3000

  # 3. Prometheus UI & Targets -> http://localhost:9090
  kubectl --context ${KUBE_CONTEXT} -n ${NAMESPACE} port-forward svc/prometheus 9090:9090

  # 4. Tempo HTTP API -> http://localhost:3200
  kubectl --context ${KUBE_CONTEXT} -n ${NAMESPACE} port-forward svc/tempo 3200:3200

🌐 Local Browser URLs (once port-forwarded):
  • Streamlit App (V1–V5):   http://localhost:8502
  • Grafana UI:              http://localhost:3000  (anonymous Editor or admin / admin)
  • AgentOps Dashboard:      http://localhost:3000/d/ai-search-journey-overview/ai-search-journey-observability-overview
  • Tempo Trace Explore:     http://localhost:3000/explore
  • Prometheus Targets:      http://localhost:9090/targets

🛠️  Day-2 Commands:
  • Status:   ./scripts/run_k8s_local.sh status
  • Logs:     ./scripts/run_k8s_local.sh logs [app|otel-collector|tempo|prometheus|grafana] -f
  • Teardown: ./scripts/run_k8s_local.sh down [--delete-cluster]
==========================================================================
EOF
}

cmd_up() {
  local skip_build=false
  local enable_pvc=true

  while [[ $# -gt 0 ]]; do
    case "$1" in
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
  require_cmd kind
  require_cmd kubectl
  require_cmd helm

  if ! docker info >/dev/null 2>&1; then
    echo "❌ ERROR: Docker daemon is not running. Start Docker Desktop and retry." >&2
    exit 1
  fi

  resolve_api_keys

  # 1. Create or reuse kind cluster
  if kind get clusters 2>/dev/null | grep -Fxq "${CLUSTER_NAME}"; then
    echo "♻️  Reusing existing kind cluster '${CLUSTER_NAME}'..."
  else
    echo "☸️  Creating kind cluster '${CLUSTER_NAME}'..."
    kind create cluster --name "${CLUSTER_NAME}" --wait 90s
  fi

  kubectl cluster-info --context "${KUBE_CONTEXT}" >/dev/null

  # 2. Build & load local application image into kind
  if [[ "${skip_build}" == "false" ]]; then
    echo "🐳 Building local application image '${FULL_IMAGE}'..."
    docker build -t "${FULL_IMAGE}" "${REPO_ROOT}"
  else
    echo "⏭️  Skipping docker build (--no-build)..."
  fi

  echo "📦 Loading '${FULL_IMAGE}' into kind cluster '${CLUSTER_NAME}'..."
  kind load docker-image "${FULL_IMAGE}" --name "${CLUSTER_NAME}"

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
  echo "⛵ Deploying Helm release '${RELEASE_NAME}' into namespace '${NAMESPACE}'..."
  helm upgrade --install "${RELEASE_NAME}" "${CHART_PATH}" \
    --kube-context "${KUBE_CONTEXT}" \
    --namespace "${NAMESPACE}" \
    --set "namespace.name=${NAMESPACE}" \
    --set "app.image.repository=${IMAGE_REPO}" \
    --set "app.image.tag=${IMAGE_TAG}" \
    --set "app.secrets.existingSecret=${SECRET_NAME}" \
    --set "app.persistence.enabled=${enable_pvc}" \
    --wait \
    --timeout 5m

  # 5. Explicitly verify rollout status across all deployments
  echo "⏳ Verifying rollout readiness for app and observability deployments..."
  for deploy in tempo otel-collector prometheus grafana "${RELEASE_NAME}"; do
    kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" rollout status "deployment/${deploy}" --timeout=180s
  done

  kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" get pods,svc,pvc
  print_access_instructions
}

cmd_status() {
  require_cmd kind
  require_cmd kubectl
  require_cmd helm

  echo "=== kind Clusters ==="
  if ! kind get clusters 2>/dev/null | grep -Fxq "${CLUSTER_NAME}"; then
    echo "Cluster '${CLUSTER_NAME}' is not running."
    exit 0
  fi
  echo "Active target cluster: ${CLUSTER_NAME} (context: ${KUBE_CONTEXT})"

  echo -e "\n=== Helm Releases (${NAMESPACE}) ==="
  helm --kube-context "${KUBE_CONTEXT}" -n "${NAMESPACE}" list || true

  echo -e "\n=== Pods (${NAMESPACE}) ==="
  kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" get pods -o wide || true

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
      -f|--follow)
        follow_flag="-f"
        shift
        ;;
      all|app|otel-collector|tempo|prometheus|grafana)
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

  local selector="app.kubernetes.io/part-of=ai-search-journey-lab"
  if [[ "${component}" != "all" ]]; then
    selector="app.kubernetes.io/component=${component}"
  fi

  # shellcheck disable=SC2086
  kubectl --context "${KUBE_CONTEXT}" -n "${NAMESPACE}" logs -l "${selector}" --all-containers=true --tail=100 ${follow_flag}
}

cmd_down() {
  require_cmd kind
  require_cmd kubectl
  require_cmd helm

  local delete_cluster=false
  while [[ $# -gt 0 ]]; do
    case "$1" in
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

  echo "🧹 Uninstalling Helm release '${RELEASE_NAME}' in namespace '${NAMESPACE}'..."
  helm --kube-context "${KUBE_CONTEXT}" -n "${NAMESPACE}" uninstall "${RELEASE_NAME}" --ignore-not-found || true

  echo "🧹 Deleting namespace '${NAMESPACE}' (including Secrets and PVCs)..."
  kubectl --context "${KUBE_CONTEXT}" delete namespace "${NAMESPACE}" --ignore-not-found --wait=true

  echo "✓ Release and namespace removed (kind cluster '${CLUSTER_NAME}' preserved; pass --delete-cluster to delete it)."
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
      echo "❌ ERROR: Unknown mode '${mode}'. Expected one of: up, status, logs, down." >&2
      usage >&2
      exit 1
      ;;
  esac
}

main "$@"
