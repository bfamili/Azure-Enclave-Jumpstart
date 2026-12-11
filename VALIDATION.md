# Validation record and limits

Local checks recorded on December 11, 2026. This is not a live Azure
deployment, removal, rebuild, compliance assessment or production-readiness claim.

| Check | Observed result |
|---|---|
| Standard-library Python tests | 9 passed: serial dependency derivation and site/coverage/privacy guards. |
| PowerShell safety checks | 24 passed, entirely mocked; no Azure CLI calls or mutations. |
| Bicep compilation | Exit 0 against the pinned Microsoft source; wrapper's own length warning corrected. |
| Dependency-only proof | 76 added dependencies; resource content preserved. Includes the public wrapper and both conditional profiles, unlike the historical single-profile case study. |
| Static course | 23 pages; every presentation slide 1-94 mapped exactly once. |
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

The public entry-point's entire live interaction, RBAC/feature/region behavior,
reboot interruptions, provider failures and all current what-if diagnostic
shapes have **not** been integration-tested in Azure. The private case study used
different operational recovery helpers; its success/failure history is not a
test result for these new scripts. There is no public unattended cleanup worker.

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
complete, and no Azure deployment was performed for publication.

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
