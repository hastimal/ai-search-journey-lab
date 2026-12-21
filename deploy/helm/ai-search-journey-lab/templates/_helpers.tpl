{{/*
Expand the name of the chart.
*/}}
{{- define "ai-search-journey-lab.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "ai-search-journey-lab.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{/*
Resolve target namespace.
*/}}
{{- define "ai-search-journey-lab.namespace" -}}
{{- default .Release.Namespace .Values.namespace.name }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "ai-search-journey-lab.labels" -}}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/part-of: {{ include "ai-search-journey-lab.name" . }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}

{{/*
Secret name for API credentials
*/}}
{{- define "ai-search-journey-lab.secretName" -}}
{{- if .Values.app.secrets.existingSecret }}
{{- .Values.app.secrets.existingSecret }}
{{- else }}
{{- printf "%s-secrets" (include "ai-search-journey-lab.fullname" .) }}
{{- end }}
{{- end }}
