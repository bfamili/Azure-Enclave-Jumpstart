# Azure Enclave Jumpstart

**Learn the architecture, build only what you need, and plan removal before paying for a forgotten lab.**

[Read the complete learning site](https://bfamili.github.io/Azure-Enclave-Jumpstart/)

An independent learning project by **Benyamin**: 23 searchable, responsive chapters,
technical topic coverage of a 94-slide presentation, a sanitized real deployment
and teardown case study, Microsoft-based lab infrastructure and guarded lifecycle
scripts. The presentation itself, customer details and private operational evidence
are **not published**.

## Choose your learning track

| Track | Azure footprint | Purpose |
|---|---|---|
| **Offline first** | None | Read the course, inspect code and run local tests. |
| **Light live** | One community/enclave, one empty workload, sample connectivity, no optional transit | Smaller control-plane lab. **Not free.** |
| **Full reference** | Microsoft's eight-enclave demo with gateway transit | Rich topology with a substantially larger recurring baseline. |

No Azure deployment is needed to read, build or publish the website. There are no
Azure credentials in GitHub Actions. Neither live profile includes application
servers or proves application readiness. No measured savings are claimed.

## Start without an Azure bill

Requires Python 3.10+; PowerShell 7 for the mocked lifecycle tests.

```powershell
git clone https://github.com/bfamili/Azure-Enclave-Jumpstart.git
Set-Location Azure-Enclave-Jumpstart
python .\scripts\build_site.py --check
python -m unittest discover -s tests
pwsh -NoProfile -File .\tests\Test-LabSafety.ps1
```

Open `site\index.html`. The site and search work locally without a web server.
The builder has no third-party Python dependencies. Optional layout/search
validation requires Node.js 22+ and installed Edge, Chrome or Chromium:

```powershell
python .\scripts\build_site.py --check --render
```

## What to read

- **Product and design:** qualification, architecture, object model, network
  design, flows, hybrid integration/DNS, catalog, identity and governance.
- **Operation:** lifecycle costs, maintenance, migration/recovery and realistic
  production-readiness boundaries.
- **Hands-on:** offline exercises, light/full build instructions, immutable
  configuration capture, supported teardown and deliberate rebuild.
- **Experience:** failed prerequisites, throttling, topology-count mismatch,
  interrupted local cleanup, genuine provider failure, avoidable deletion-order
  and progress-reporting mistakes, and separate infrastructure/billing proof.

## Live lab: explicit opt-in

Read the [build](https://bfamili.github.io/Azure-Enclave-Jumpstart/build-lab.html)
and [removal](https://bfamili.github.io/Azure-Enclave-Jumpstart/remove-lab.html)
chapters **before** running live commands. Use an approved disposable subscription,
check current service availability/quotas and set a funded cleanup deadline.
Budget alerts are not spending caps. These scripts require PowerShell 7, Azure
CLI/Bicep, Python and Git.

```powershell
# Replace placeholders; Plan queries Azure but creates no Azure resources.
az login --tenant '<your-tenant-guid>'
.\scripts\Invoke-EnclaveLab.ps1 -Action Plan `
  -SubscriptionId '<your-subscription-guid>' `
  -TenantId '<your-tenant-guid>' -Profile light

# Only after inspecting private .lab outputs and accepting recurring costs:
.\scripts\Invoke-EnclaveLab.ps1 -Action Deploy `
  -AcceptRecurringCost -AcceptDemoLimitations
```

`Plan` refuses an existing Mission estate or unprotected existing groups; it is
not a production-adoption tool. All pre-existing groups must be explicitly named
with `-ProtectedResourceGroup`, and all baseline resources remain protected.
State and captures stay private in ignored `.lab`; pinned Microsoft source stays
in ignored `.cache`. Do not edit state or delete a submission marker to bypass
a safety refusal.

| Action | Meaning |
|---|---|
| `Plan` | Scope checks, clean pinned-source compilation, dependency-only serialization, create-only what-if. |
| `Deploy` | Explicit cost/demo acknowledgements, fresh preview, single recorded submission, confirmation. |
| `Capture` | Hash-verified configuration/evidence for the empty lab; **not data/key/log backup**. |
| `Remove` | Reviewed capture/hash, empty-group and ownership checks, permanent-loss acknowledgement, one supported Mission DELETE per operation. |
| `Verify` | Timestamped residual/protected-resource checks, including externally linked flow logs; never a zero-bill claim. |
| `PreviewRebuild` | Verified removal plus the captured-template what-if; no deployment. |
| `Rebuild` | Fresh cost acknowledgement and single recorded submission per capture; no automatic repair/rebuild. |

Removal/rebuild actions require the printed `-CapturePath` and reviewed
`-ConfirmManifestSha256`. Use `Remove -WhatIf` before approving
`-AcknowledgeDataLoss`. Final ShouldProcess confirmation remains enabled.
Capture each lifecycle separately.

**Safety boundaries:** never directly delete service-managed networking, groups,
locks or deny assignments. Never remove nonempty workload groups. A terminal
provider failure, lost submission result or conflicting evidence requires review,
not blind mutation retry. One local checkout lock is **not** a cross-machine lock.
The controller is foreground/local: it does not survive terminal exit, logoff or
reboot as an unattended cleanup service.

## Source, validation and honest limitations

Infrastructure reuses [Azure/enclave](https://github.com/Azure/enclave) at revision
`0e8359bc8cca33109cfd1cbb82c2e42542d40dee`, with Microsoft's MIT license.
The wrapper chooses its single-enclave or full-demo template. Serialization
changes deployment dependencies only, not topology or recurring cost.

The public tooling is new parameterized learning code. Local tests, browser
checks and Bicep compilation do **not** establish successful live deployment,
teardown or rebuild. Mission type-metadata warnings limit compile-time property
validation. Demo endpoint/security rules are not a production baseline. Read
the [validation notes](VALIDATION.md) and
[source/coverage chapter](https://bfamili.github.io/Azure-Enclave-Jumpstart/references.html).
Case-study timestamps are historical, not live monitoring or final billing proof.

Original code and prose are [MIT licensed](LICENSE). This is not an official
Microsoft website, a support commitment, compliance certification or legal advice.
See [contribution boundaries](AGENTS.md) and [security reporting](SECURITY.md).
