# Project profile

What the factory must know about this repo and the two test clusters.
The `factory-surveyor` agent fills this file from the repo. Lines marked `TODO` are not filled yet. Lines marked `ASK` need an answer from you.
All agents read this file. When it is wrong, the factory is wrong, so keep it up to date.

## Repo layout

| What | Where |
| --- | --- |
| Helm charts | TODO, for example `charts/<name>/` |
| Zarf packages | TODO, for example `packages/<name>/zarf.yaml` |
| Helm values for the test clusters | TODO, for example `deploy/test/<name>-values.yaml` (per-cluster settings go in the Test clusters table) |
| Static tests (Pester, no cluster) | `tests/static/` |
| Cluster tests (Pester, with kubectl) | `tests/cluster/` |
| Load tests (k6) | `tests/load/` |
| Factory working files (not in git) | `.factory/build/` |

## Packages

One row per Zarf package. The cluster tester uses this table to know what to install, where, and how to check it.

| Package | zarf.yaml | Charts | Namespaces | Health check | Downgrade safe |
| --- | --- | --- | --- | --- | --- |
| TODO | TODO | TODO | TODO | TODO, for example `svc/api:8080 /healthz` | TODO yes/no |

"Downgrade safe" = the cluster can go back to the older version by deploying the older package (no CRD or database changes that break it). If no, the cluster tester removes the package and installs the old version fresh.

## Test clusters

Two test clusters, tested in parallel. The factory reaches them only through `bash .factory/bin/on-cluster <single|multi> ...`, which reads the kubeconfig file and context name from the settings (`FACTORY_KUBECONFIG_SINGLE`, `FACTORY_CONTEXT_SINGLE`, `FACTORY_KUBECONFIG_MULTI`, `FACTORY_CONTEXT_MULTI`, see FACTORY.md).

| Setting | `single` | `multi` |
| --- | --- | --- |
| Kubeconfig file (only this cluster in it) | ASK, for example `C:/factory/single.kubeconfig` | ASK, for example `C:/factory/multi.kubeconfig` |
| Context name | ASK | ASK |
| Nodes | 1 | TODO |
| Allocatable CPU and memory per node | TODO | TODO |
| Storage classes | TODO | TODO |
| CPU architecture | TODO | TODO |
| Zarf init done, version | TODO | TODO |
| Deploy settings (package variables) | ASK, for example `deploy/single-node/zarf-config.yaml` | ASK, for example `deploy/multi-node/zarf-config.yaml` |
| Air-gapped | yes | yes |
| Storage class | TODO |
| Package archive folder | ASK, for example `C:/factory/packages/`. The main folder holds every version that ran in the test clusters (put there by the promoter). `candidates/` holds released versions that are not merged and promoted yet |

Both clusters run the base-branch version of every package: the promoter installs it on both after each merge. Cluster tests are upgrade tests: from that version to the card's version, on both clusters at once. Afterwards each cluster tester puts its cluster back.

Before the first run, the main archive folder needs the package file of every version that is in the clusters now, so the factory can always restore them. Both clusters should run the same versions.

## Target clusters

The packages must install and run on both profiles. These are the sizes of the **target** clusters (where the packages will run later). The resource and topology reviewers check against them, together with the results from the two test clusters.

| Setting | Single node | Multi node |
| --- | --- | --- |
| Nodes | 1 | ASK, for example 3 |
| CPU per node (allocatable) | ASK | ASK |
| Memory per node (allocatable) | ASK | ASK |
| Reserved for system (Kubernetes, Zarf registry and agent, monitoring) | ASK, for example 1 CPU, 2 GiB | ASK, per node |
| Storage classes (and access modes) | ASK, for example `local-path` (RWO) | ASK, for example `longhorn` (RWO, RWX) |
| Storage capacity | ASK | ASK |
| Node labels and taints | ASK, for example control-plane taint: no | ASK, for example zones: `topology.kubernetes.io/zone` a, b, c |
| CPU architecture | ASK, for example amd64 | ASK |
| Load balancer for `LoadBalancer` Services | ASK, for example none | ASK, for example MetalLB |
| Values or Zarf settings for this profile | ASK, for example `deploy/single-node/` | ASK, for example `deploy/multi-node/` |
| Must survive one node down (N−1) | no | ASK yes/no |

## Build machine

| Setting | Value |
| --- | --- |
| Where Zarf gets images when building | ASK: internet, or an internal registry mirror (name it) |
| Tool versions | TODO: helm, zarf, kubectl, pwsh, Pester, k6, kubescape, kubeconform |
| Kubescape artifacts (offline) | ASK: folder with the frameworks and controls, made with `kubescape download artifacts --output <folder>` on a machine with internet and copied here, for example `C:/factory/kubescape-artifacts` |
| Kubescape severity threshold | high (a failed control of this severity or above fails the gate) |
| PowerShell YAML module for static tests | TODO, for example `powershell-yaml` |

## Conventions

These are the defaults. Change them to your team's rules.

- **One open card per package:** the factory works on a package with only one card at a time. Plan big changes as a row of cards.
- **Chart version:** bump on every change. Patch for fixes, minor for new features, major for breaking value changes. `appVersion` = the main image tag.
- **Package version:** `metadata.version` in zarf.yaml changes with its chart versions.
- **Images:** a fixed tag on every image, never `latest`. Every image a chart uses is listed in the component's `images` in zarf.yaml. `zarf dev find-images` must find no missing image.
- **Values:** new values get a safe default. Never rename or remove a value without a note in the chart's `CHANGELOG.md` and a migration line in the spec.
- **Pods:** CPU and memory requests and limits on every container. `runAsNonRoot: true`. No `privileged`, no `hostPath`, no `hostNetwork` unless the spec says why.
- **Secrets:** never in values files or zarf.yaml. Use Zarf variables marked `sensitive: true`, or existing secrets.
- **RBAC:** least privilege. No ClusterRole unless the spec says why.
- **Resources:** CPU limits: ASK (set them, or requests only). Headroom on every profile: 20% of allocatable left free after all packages.

## Impact levels

Every card gets an impact level: the planner estimates it, the lead reviewer sets the final one. **The highest level that matches wins.** Change these rules to fit your team.

| Level | Typical signs |
| --- | --- |
| **Small** | Labels, annotations, docs, a default value; one package; no new images; patch version; pods only restart |
| **Medium** | New or updated images, new config options, resource changes, a new Service or ConfigMap; minor version; rolling update without downtime |
| **High** | Breaking value changes (major version), CRDs, storage or data migration, RBAC or security changes, new external access, cluster-wide objects, more than one package, rollback not safe, downtime expected, total requests up by more than 25% |

## Security baseline

| Setting | Value |
| --- | --- |
| Pod security level | `restricted` (Kubernetes Pod Security Standards) |
| Trusted registries | ASK, for example `registry.company.local`, `docker.io/library` |
| Image scanning | ASK: `kubescape scan image <image> --severity-threshold high` if your Kubescape version has it and an offline vulnerability database is available, another scanner you use, or `none` |
| NetworkPolicies | ASK: required (default deny plus needed allows) or optional |
| New external exposure (NodePort, LoadBalancer, Ingress) | only when the spec asks for it |
