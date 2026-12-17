# Validation record and limits

## December 17, 2026: networking defaults and first workload

The overview compares seven network scenarios. The Portal walkthrough follows
one workload from an empty linked resource group to a separate App Service
deployment. These are documented examples, not a live deployment.

- All 26 chapters and 246 previous section anchors remain. The course now has
  248 searchable sections and 2,233 local references.
- All 20 Python tests, 27 offline safety checks and both JavaScript syntax
  checks passed. The 53 browser cases covered the desktop sidebar, mobile
  course menu, scenario cards and cached navigation. After moving lab guidance
  out of the overview, all five edited chapters passed desktop and mobile checks.

## December 17, 2026: guided architecture workshop

The workshop follows a fictional reporting app from the first isolation
decision through a private API call, troubleshooting and a cost and recovery
handoff. The 15-, 45- and 90-minute routes are suggested study times.

| Check | Observed result |
|---|---|
| Course continuity | All 26 chapters and 216 prior section anchors retained; 246 searchable sections after the update. |
| Tutorial map | All 12 tutorials link to a Portal example and a worked exercise. The learning lab has 15 exercises and a capstone. |
| Official sources | The course links all 100 Enclave table-of-contents entries, including the documentation home page. All 124 Microsoft Learn links across 118 pages resolved, including fragments. |
| Portal images | 22 local Microsoft Azure Docs PNGs with source and CC BY 4.0 credits. All 22 original image links resolved. Image dimensions matched, with no EXIF or PNG text metadata. |
| Local validation | 20 Python tests and 27 PowerShell safety checks passed. The site and browser runner passed JavaScript syntax checks. |
| Site and browser | `build_site.py --check --render` resolved 2,183 local references and passed 53 browser cases, including desktop, mobile and cached navigation. |

The diagrams, example log entries and cost calculations are teaching examples,
not evidence of a live deployment, actual charges or savings. No Azure resources
were created or changed for this update.

## December 17, 2026: official-content refresh

This earlier refresh brought the course to 26 chapters and 216 searchable sections, up from 24 and 150.
Every lesson opens with an **In plain English** summary and closes with two to
five links to the Microsoft Learn pages it draws on. Two chapters are new: an
**Official tutorial path** that maps Microsoft's tutorials and quickstarts to the
course, the Portal views and the lab exercises, and a **Quick reference** for
roles, naming limits and reference templates. Content now lives in one file per
chapter, `content\chapters\<slug>.json`, in place of the two earlier bundles.

An AI-assisted, claim-by-claim review compared the text with the linked
Microsoft Learn pages (roughly 1,600 claims) and corrected about 130 statements
that were wrong, unsupported, overstated or ambiguous. Where Microsoft's own
pages disagree, such as which maintenance modes allow a subnet join, the lesson
states both versions. Product behavior stays separate from this repository's own
lab rules, which are labelled as such.

| Check | Observed result |
|---|---|
| Python tests / mocked safety checks | 19 tests / 27 checks passed; no Azure CLI calls or mutations. |
| Site build and browser run | `build_site.py --check --render`: 26 pages, 1,927 local references and anchors resolved, 85 public files checked, 53 desktop/mobile cases passed. |
| Earlier URLs and anchors | All 24 earlier chapter URLs and all 150 earlier section anchors still exist, compared against the previous commit. |
| Microsoft Learn links | 123 links to 118 pages all answered HTTP 200, and every `#fragment` exists on its page. |
| Official coverage | 99 of the 100 pages in the official Azure Enclave table of contents are cited in lesson text, up from 45. The hundredth is the documentation home page, which the Microsoft Learn and source chapter links. |
| Reading level | 0 of 26 chapters at Flesch-Kincaid grade 13 or higher by a simple heuristic, down from 14 of 24. |
| Figures and tables | 5 chapters without a figure (was 15); 2 without a table (was 8). |

The link, coverage and reading-level measurements come from local authoring
scripts that are not part of this repository, so they are a dated record rather
than a CI gate. CI still runs the tests and the build above and has no Azure
login.

No Azure resources were deployed and no live testing was performed for this
refresh. The checks show that the site builds, links resolve and the text was
compared with Microsoft's pages on the date above. They do not show that
Microsoft's documentation is unchanged since, and they are not a
production-readiness, savings or live-deployment claim. Counts in the sections
below describe the site when each was written.

## Architect guide and Portal walkthrough

The course now has 24 chapters and 150 searchable sections. All 135 previous
content anchors still resolve, including the landing-zone comparison, the lab
visual tour and the study guide's former overview link. The new path begins
with the architect guide and leads through the Portal, a private API example,
local compilation, optional live planning and verified teardown.

- **Browser and links:** 49 desktop/mobile cases cover search, themes, print,
  chapter navigation, the homepage-to-architect link, local screenshot loading
  and the cached-layout regression. All 61 distinct Microsoft Learn and image
  credit/license links returned HTTP 200 when checked.
- **Portal images:** Seven allowlisted Microsoft Azure Docs PNGs are published
  under CC BY 4.0 with source links and edits identified in captions. Each was
  visually reviewed, including cropped or masked sample values. None contains
  text or EXIF metadata; no live lab captures or runtime files are included.
- **Lab code:** 15 Python tests and 27 PowerShell safety checks passed.
  Bicep compiled against the pinned source with the existing Mission type
  metadata warnings. Template serialization added 76 dependencies without
  changing resource content; the compiled lite topology guard passed.

No Azure resources were deployed for this review. The live evidence and billing
limits below are unchanged.

## December 15, 2026: minimal optional lite profile

The opt-in `lite` profile reuses the pinned community module and a local
enclave adaptation with the documented `bastionEnabled: false` setting. It omits
sample endpoints, connections, transit and application compute. Existing `light`
and `full` behavior and the `light` default remain unchanged. The compiled-template
check asserts exactly two control groups, one community, one small enclave and
one empty workload association, including the enclave's community dependency and
Bastion-off property. Negative checks rejected an accidental VM and accidental
Bastion re-enablement.

| Check | Observed result |
|---|---|
| Bicep compilation | Exit 0; upstream Mission BCP081 metadata warnings remain. |
| Compiled lite topology | Passed `tests\Test-LiteTemplate.ps1`; also runs in CI without Azure credentials. |
| Dependency-only serialization | 76 added dependencies; resource content preserved across all three conditional profiles. |
| Python tests / mocked safety checks | 11 tests / 27 checks passed. |
| Website and JavaScript | Site/link/privacy checks and syntax checks for runtime/browser scripts passed. |
| Checkov 3.4.14 | Bicep and compiled ARM scans both exit 0, but **zero resources/policies checked**. Not a security pass. |

Pricing research used the official Enclave pricing/onboarding/FAQ pages and the
public Azure retail API, not private bills. The public commercial Enclave meter
was USD 1.67/hour, excluding managed infrastructure and usage. Omitting sample
connectivity simplifies the topology; it does not demonstrate savings over the
original single-enclave light track. A create-only what-if does not enumerate
all service-side effects, including shared Network Watcher permission setup.

### Separate live attempt: partial provisioning, not a successful lite acceptance

The first immutable plan used Bastion **on**. The final local enclave adaptation
sets it **off**; that final configuration was not live deployed. Further live
testing ended rather than broadening subscription monitoring permissions.

The create-only preview contained five declared creates: two control groups,
one community, one enclave and one workload. The partial pre-removal capture
instead observed 24 ARM resource objects (resource groups/deployment records
excluded): 23 inside four scoped groups plus one externally hosted linked
flow log. There were one community, one enclave and one provider-created
dedicated hub, but no workload. Counts are an observation of this incomplete
Bastion-on attempt, not a complete-profile footprint or cost comparison.

The community, regional hub and enclave eventually reported `Succeeded`, but
during the trial the flow log remained `Failed` with `TAUserDoesNotHavePermissions`.
The failed Activity Log caller matched the verified Mission service principal;
the CLI caller's Owner role did not establish the application's permissions.
A later successful Activity Log event did not establish flow-log recovery.
Resource Health availability was unavailable for this resource type; application
traffic, telemetry ingestion and billing were not verified.

Only the owned ARM deployments were cancelled. A late provider-created hub
invalidated the first capture; the removal preflight refused before DELETE.
The reviewed fresh capture included the hub, and `Remove -WhatIf` passed before
supported Mission-parent deletion was submitted.

**Final verification, December 15 at 23:07 UTC:** all three captured Mission
owners are absent, zero lab resources remain, direct watcher-child enumeration
found zero linked flow logs, and all 72 protected resources/nine pre-existing
groups remain. The exact newly-created watcher grant was deleted once and its
absence verified; no Mission watcher assignment remains, and other assignments
observed before revocation remain present. Two empty control groups, provider
registration and deployment records are retained as approved. Billing and
soft-deleted/retained-data costs are not established by ARM absence.

Each owner deletion encountered exact-ID NotFound before generic inventory
converged. All three read conflicts stopped mutation; read-only reconciliation
resumed the original journal without another DELETE. Exactly one DELETE was
accepted for each Enclave, pooled hub and Community. Acceptance-to-first-verified
absence was 22.67, 28.78 and 8.25 minutes respectively; submission-to-ARM
verification was 118.79 minutes and submission-to-final/grant verification
120.98 minutes. These intervals include CLI, polling and operator review, not
just provider execution or billed time.

Two live-discovered local defects now have focused mocked regression checks:
authoritative child-collection records replace generic inventory stubs without
losing properties; explicit script-block property reads remain accurate under
PowerShell 7.7 `-WhatIf`. Default ownership, nonempty-workload, provider-failure,
capture-integrity and single-submission guards remain.

See the course's [experiment and statistics](https://bfamili.github.io/Azure-Enclave-Jumpstart/field-notes.html#lite-experiment).
Raw captures, identifiers, operation receipts and screenshots remain private.

### Learning experience redesign

All 23 chapter URLs and existing section anchors remain. Five mutually exclusive
topic groups cover every chapter, with three suggested paths, a filterable topic
library and ranked section-level search. Search results retain chapter/group
context and link directly to the matched section. The site remains
standard-library Python plus local CSS/JavaScript: no framework, CDN, account,
server or Azure deployment is needed.

The browser runner exercises all 23 pages at 1680px and 390px: 46 passing cases,
each checking both light/dark themes, readable light print colors from dark
mode, search matches/no matches, arrow/Escape/
Ctrl+K handling, active grouped navigation, responsive menus and visible anchor
targets. Homepage cases also exercise group/text filters, the empty state and
clear/reset. Additional representative checks include a 320px narrow phone,
900px tablet and group-filter deep links. The runner fails on uncaught page
JavaScript errors. These checks are
not a full accessibility audit or a claim about every browser/device.

Theme variables are defined once in `web\theme.css` and inlined before page
styles; versioned local CSS/JavaScript keep a newly built page's assets coherent.
Theme preferences stay in browser storage when available. Search and reading
progress have no telemetry. Print uses the light palette even when reading dark.
The build report records topic-group/search-section counts alongside per-page
hashes and the actual interaction results.

### Follow-up: one layout, versioned navigation and visual lessons

The reported mixed-layout symptom was consistent with a cached old HTML page:
all 23 origin pages already matched the new published shell, while GitHub Pages
returned `Cache-Control: max-age=600`. Previously only CSS/JavaScript URLs had
build versions. Every internal chapter link now carries the same build version,
including raw lesson links, topic cards, navigation, filters and section-search
results. Stable chapter paths/anchors remain, and canonical URLs omit the cache
version. The build rejects mixed page shells and unversioned chapter links.
The repeated offline/cost/certification banner was removed from every page;
track-specific explanations remain in the lab guide.

The visual tour adds eight original, labeled recreations beside the relevant
topics, with fictional identifiers and explicit distinctions between settings,
parent state and independently verified results. The course now has 134
searchable sections. The actual eight valid trial screenshots, redacted
derivatives and linked offline companion remain private and ignored. Redaction
crops account/directory headers, flattens opaque masks over identifying values
into new PNGs, and records original/derivative hashes without modifying originals.

Follow-up validation: 14 Python tests and 27 mocked safety checks passed.
All 23 pages at both widths now include a real cross-document click into the
current shell. A 47th browser case first caches retired Architecture HTML under
its bare URL, then follows Network design's sidebar link and verifies that the
versioned destination loads the new layout. This is a local cache regression,
not a claim about every browser or an Azure live test.

The existing qualification chapter is now visibly named **Enclave vs landing
zones** in navigation and linked directly from the homepage. Its expanded
comparison covers platform/workload landing zones, managed-boundary ownership,
traffic authorization, policy, application responsibilities, cost drivers and
selection scenarios, followed by a coexistence example. Current Microsoft
landing-zone, shared-responsibility and coexistence documentation grounds
the public text.
Browser search checks verify that `landing zones` finds the comparison section.

## Historical publication validation

Local checks recorded on December 11, 2026. This is not a live Azure
deployment, removal, rebuild, compliance assessment or production-readiness claim.

| Check | Observed result |
|---|---|
| Standard-library Python tests | 9 passed: serial dependency derivation and site/coverage/privacy guards. |
| PowerShell safety checks | 24 passed, entirely mocked; no Azure CLI calls or mutations. |
| Bicep compilation | Exit 0 against the pinned Microsoft source; wrapper's own length warning corrected. |
| Dependency-only proof | 76 added dependencies; resource content preserved. Includes the public wrapper and both conditional profiles, unlike the historical single-profile case study. |
| Static course | 23 pages passed local chapter and link checks. |
| Desktop/mobile browser checks | 46 passed at exact 1680px/390px widths; layout overflow, one main heading and working course search checked. |
| Official documentation citations | 41 distinct Microsoft Learn links returned HTTP 200 when checked. Content can change later. |
| JavaScript and PowerShell parsing | Passed for public runtime/validation scripts. |
| Public-data checks | Generic identifier/secret/customer patterns and excluded artifacts checked, supplemented by scoped human review. Not a complete DLP guarantee. |

Focused PowerShell coverage includes exact group boundaries, supported removal
ordering, ownership mismatch, nonempty workloads, changed managed owner, account
mismatch, invalid pagination target, disagreeing absence evidence, empty JSON
arrays, provider Failed, prior-attempt refusal, resume-only observation,
single-submission behavior after interrupted waits, real serialized-capture
verification, file tampering, path traversal, external linked flow-log residue,
missing protected baseline resources and ARM/billing separation.

The December 11 record did not integration-test the public entry point in Azure.
The separate December 15 trial exercises selected partial-lab lifecycle paths,
not the complete interaction matrix, final Bastion-off topology, all RBAC/
feature/region behavior, reboot interruptions or every provider/what-if failure.
The earlier private case used different recovery helpers; its success/failure
history is not a test result for these scripts. There is no public unattended
cleanup worker.

## Important scanner coverage gap

Checkov **3.4.14** was installed in an isolated ignored local environment and run
without an API key or cloud enrichment:

```powershell
.\.cache\scanner\Scripts\python.exe .\.cache\scanner\Scripts\checkov `
  --directory .\infra --framework bicep --skip-download --output json
.\.cache\scanner\Scripts\python.exe .\.cache\scanner\Scripts\checkov `
  --file .\.cache\validated-template.json --framework arm `
  --skip-download --output json
```

**Both returned exit 0 but checked zero resources and zero policies. This is
not a meaningful security pass.** The ARM scan also warned about symbolic
dependency resolution and a parameter without a default. Mission type metadata
is unavailable to the Bicep compiler; its warnings mean provider properties
cannot be fully validated locally.

The service creates its managed internals outside these resource declarations.
Demo endpoint rules and identity ports are not a production security baseline.
Before any real application or production use, obtain a supported provider/
template review and meaningful network, identity, diagnostics, encryption,
policy and data-classification validation. No such security gate is claimed
complete. Website builds and publication never deploy a lab; the separately
approved December 15 live trial and its limitations are recorded above.

## Reproduce the site checks

```powershell
python -m unittest discover -s tests
pwsh -NoProfile -File .\tests\Test-LabSafety.ps1
node --check .\web\site.js
node --check .\scripts\render_site.cjs
python .\scripts\build_site.py --check --render
```

The generated `site\build-report.json` carries the actual build timestamp,
per-page hashes and browser results. Generated pages are not checked into Git;
GitHub Pages publishes a freshly tested static artifact. CI has no Azure login
and never runs a lab lifecycle mutation.
