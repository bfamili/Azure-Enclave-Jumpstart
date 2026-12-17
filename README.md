# Azure Enclave Jumpstart

**Learn where Azure Enclave fits, what it manages, and how to verify the boundary.**

[Open Azure Enclave Jumpstart](https://bfamili.github.io/Azure-Enclave-Jumpstart/)

A **community** groups enclaves around shared networking and policies. Each
**enclave** has its own virtual network. A **workload** links application
resource groups to an enclave. Sharing a community doesn't connect the apps.
[See how the pieces fit](https://bfamili.github.io/Azure-Enclave-Jumpstart/overview.html#managed-boundary)
and [compare default access by scenario](https://bfamili.github.io/Azure-Enclave-Jumpstart/overview.html#network-scenarios).

1. [Start with the architect's guide](https://bfamili.github.io/Azure-Enclave-Jumpstart/overview.html) to see what Enclave is, what it isn't, and how it [fits alongside landing zones](https://bfamili.github.io/Azure-Enclave-Jumpstart/qualification.html#alz-comparison).
2. [Walk through the Azure portal](https://bfamili.github.io/Azure-Enclave-Jumpstart/portal-tour.html) and [create your first workload](https://bfamili.github.io/Azure-Enclave-Jumpstart/portal-tour.html#first-workload). Find the right resource group, then see how a web app gets deployed and verified separately.
3. [Design a private API path](https://bfamili.github.io/Azure-Enclave-Jumpstart/overview.html#example-private-api), then [trace and compile the Bicep](https://bfamili.github.io/Azure-Enclave-Jumpstart/build-lab.html#compile-templates).
4. [Read the field lessons](https://bfamili.github.io/Azure-Enclave-Jumpstart/field-notes.html#lite-experiment) on provisioning, diagnostics and the evidence needed to [verify teardown](https://bfamili.github.io/Azure-Enclave-Jumpstart/remove-lab.html#verify).

## Compare lab profiles

| Track | Azure footprint | Purpose |
|---|---|---|
| **Offline first** | None | Read the course, inspect code and run local tests. |
| **Lite live** | One community/small enclave, one empty workload, Bastion off, no sample connectivity or transit | Minimal optional footprint for lifecycle testing. **Not free.** |
| **Light live** | One community/enclave, one empty workload, sample connectivity, no optional transit | Smaller control-plane lab. **Not free.** |
| **Full reference** | Microsoft's eight-enclave demo with gateway transit | Rich topology with a substantially larger recurring baseline. |

No Azure deployment is needed to read, build or publish the website. There are no
Azure credentials in GitHub Actions. No live profile includes application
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

## Browse the learning guide

[Choose your learning path](https://bfamili.github.io/Azure-Enclave-Jumpstart/index.html#workshop)
based on what you want to learn. All three paths use examples you can work
through without deploying resources.

| Time | Focus | What you'll do |
|---|---|---|
| 15 minutes | [First look](https://bfamili.github.io/Azure-Enclave-Jumpstart/overview.html) | Compare Enclave with a landing zone and find the key resources in the Azure portal. |
| 45 minutes | [Architecture](https://bfamili.github.io/Azure-Enclave-Jumpstart/overview.html#research-brief) | Draw network boundaries and trace a request to a private API. |
| 90 minutes | [Practice](https://bfamili.github.io/Azure-Enclave-Jumpstart/learning-lab.html#workshop-plan) | Plan a private application, troubleshoot a request, estimate costs and rehearse a migration. |

The [full course](https://bfamili.github.io/Azure-Enclave-Jumpstart/index.html#learning-route)
includes a filterable library of **26 topics** in five groups:
*Start here*, *Design & connect*, *Secure & operate*,
*Labs & field lessons* and *Reference*. Every lesson opens with a short **In
plain English** summary and ends with links to the official Microsoft Learn pages
it draws on.

| You want to | Go to |
|---|---|
| Learn what Enclave is and is not | [What is Azure Enclave?](https://bfamili.github.io/Azure-Enclave-Jumpstart/overview.html) and [Enclave vs landing zones](https://bfamili.github.io/Azure-Enclave-Jumpstart/qualification.html#alz-comparison) |
| See the Portal before deploying anything | [Portal walkthrough](https://bfamili.github.io/Azure-Enclave-Jumpstart/portal-tour.html) |
| Practice a design decision | [15 exercises with worked answers](https://bfamili.github.io/Azure-Enclave-Jumpstart/learning-lab.html#exercise-map) and a capstone |
| Follow Microsoft's tutorials in order | [Official tutorial path](https://bfamili.github.io/Azure-Enclave-Jumpstart/tutorial-path.html), mapped to this course's lessons, Portal views and lab exercises |
| Look up a role, a naming limit or a reference template | [Quick reference](https://bfamili.github.io/Azure-Enclave-Jumpstart/quick-reference.html) |
| Pick a service template or a guardrail | [Service catalog](https://bfamili.github.io/Azure-Enclave-Jumpstart/service-catalog.html) and [Governance](https://bfamili.github.io/Azure-Enclave-Jumpstart/governance.html) |
| Fix log delivery or a denied subnet join | [Monitor & troubleshoot](https://bfamili.github.io/Azure-Enclave-Jumpstart/operations.html) |
| Review terms and which official pages the course covers | [Study guide & glossary](https://bfamili.github.io/Azure-Enclave-Jumpstart/content-map.html) |

All chapters use the same current layout. Internal chapter, content and search
links carry a build version so navigation does not reuse an older cached page
layout; query filters and section destinations are preserved.

Search ranks **individual sections**, with chapter context, short excerpts
and direct section links. Use **Ctrl+K** (Command+K on macOS) or `/` to focus
search, arrow keys to browse results, and Escape to close. Search is entirely
local; no queries or reading progress are sent anywhere.

Choose a chapter directly from the desktop sidebar or open **Course contents**
on smaller screens. Use **On this page** or **In this topic** to jump to a
section within the current chapter.
Light/dark mode follows your system unless you choose a theme; that preference
is stored locally when browser storage is available. Print uses the light palette.
The same static site works on GitHub Pages and from `site\index.html`.

The Portal walkthrough combines 22 official Microsoft Azure Docs screenshots
([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), credited in the
captions) with original teaching illustrations. Actual tenant captures and
runtime evidence remain private.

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
  -TenantId '<your-tenant-guid>' -Profile lite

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

`lite` is an explicit opt-in; the controller's existing default remains `light`.
It reuses the pinned Microsoft community module and a clearly separated local
enclave adaptation in `infra\modules\lite-enclave.bicep`. The adaptation uses the
[documented parent API](https://learn.microsoft.com/azure/templates/microsoft.mission/2026-04-01/virtualenclaves)
to set `bastionEnabled: false`; it never directly deletes managed Bastion.
It also omits sample connectivity and transit. `small` sizes address space,
not firewall pricing. No Bastion means no Bastion RDP/SSH admin path; this
empty control-plane lab needs none. Mandatory service-managed security and
monitoring remain. Empty workload associations do not prove application traffic.

The [billing FAQ](https://learn.microsoft.com/azure/enclave/azure-enclave-faq#billing)
includes endpoints/connections in the enclave charge, so removing these objects
is simplification, **not demonstrated savings over `light`**. The public retail
API returned USD 1.67 per commercial enclave-hour on December 15, 2026, before
managed-resource, traffic, storage and diagnostic charges; partial enclave hours
are billed as full hours. Recheck [current pricing](https://learn.microsoft.com/azure/enclave/azure-enclave-pricing)
for your region and agreement. Set a short test window and reserve funded cleanup
time; neither an alert nor the controller enforces a billing cap.

Disabling optional Bastion is a separate cost control, not a consequence of a
smaller CIDR. Verify both the API setting and the actual absence of Bastion
resources. No invoice-measured savings or globally cheapest deployment is claimed.

**Live evidence, December 15:** the initial Bastion-on iteration encountered
`TAUserDoesNotHavePermissions`. Its partial capture contained 23 ARM resources
inside four scoped groups plus one externally hosted linked flow log, including
a provider-created dedicated-hub object;
the intended workload had not been created. The final Bastion-off source is
locally tested, **not live-verified**: further testing stopped rather than
broadening subscription monitoring permissions. **Cleanup verified December 15,
23:07 UTC:** no new lab resources or linked flow logs remain; all 72 protected
resources in nine pre-existing groups remain. The exact temporary watcher grant
was revoked and verified absent. Two empty control groups and registration/
deployment metadata are retained as approved. This is not a zero-bill claim.
See the [separate experiment, statistics and lessons](https://bfamili.github.io/Azure-Enclave-Jumpstart/field-notes.html#lite-experiment).
These observations do not rewrite the older eight-enclave case study.

Follow [current onboarding](https://learn.microsoft.com/azure/enclave/onboard)
before deployment, including required providers and the Mission Enclave
principal's access to `NetworkWatcherRG`. A create-only template what-if does
not expose every provider-side action: the service can attempt to grant
Contributor on that shared group if access is missing. Prefer a separately
approved, group-scoped Network Contributor grant, record whether it pre-existed,
and never remove another workload's grant. Existing shared-group resources are
not disposable lab resources.

The documented watcher-group grant does not itself prove Traffic Analytics
authorization. Check its [additional workspace/data-collection permissions](https://learn.microsoft.com/azure/network-watcher/rbac-permissions#traffic-analytics)
and current flow-log state. Subscription-level monitoring access needs separate
review and approval; the scripts never grant it automatically.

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

## Edit the course content

Each chapter is one file, `content\chapters\<slug>.json`: a title, a one-line
description, a `plain` opener, two to five `learn` references (full
`https://learn.microsoft.com/en-us/...` links) and the `sections`. Section ids are
public anchors, so never rename or delete one. Run
`python .\scripts\build_site.py --check` after editing; it rejects broken links
and anchors, malformed references, mixed page layouts and private-data patterns.
Check every Enclave fact against the linked Microsoft Learn page and keep
Microsoft's documented behavior separate from this repository's lab adaptations.

## Source, validation and honest limitations

Infrastructure reuses [Azure/enclave](https://github.com/Azure/enclave) at revision
`0e8359bc8cca33109cfd1cbb82c2e42542d40dee`, with Microsoft's MIT license.
The wrapper chooses a minimal local module composition, single-enclave quickstart
or full-demo template. Existing reference profiles are unchanged. Serialization
changes deployment dependencies only, not topology or recurring cost.

The public tooling is new parameterized learning code. Local tests, browser
checks and Bicep compilation do **not** establish successful live deployment,
teardown or rebuild. Mission type-metadata warnings limit compile-time property
validation. Demo endpoint/security rules are not a production baseline. Read
the [validation notes](VALIDATION.md) and
[Microsoft Learn and lab source](https://bfamili.github.io/Azure-Enclave-Jumpstart/references.html).
Case-study timestamps are historical, not live monitoring or final billing proof.

Original code and prose are [MIT licensed](LICENSE). This is not an official
Microsoft website, a support commitment, compliance certification or legal advice.
See [contribution boundaries](AGENTS.md) and [security reporting](SECURITY.md).
