# Contributor boundaries

This is a public learning project, not the private environment used for its
case study. Never add real tenant/subscription IDs, customer names, credentials,
private links, runtime exports, billing records, captures or presentation files.
Runtime state belongs in ignored `.lab/`; downloaded Microsoft source in
ignored `.cache/`.

Do not deploy Azure resources while building or validating the website.
GitHub Actions has no Azure credentials and must never deploy or delete a lab.
Live lab operations need explicit scope, cost/data-loss acknowledgement and
the safety checks in the scripts. Never delete service-managed networking,
resource groups, locks or deny assignments directly.

Use the pinned Microsoft source; keep reference and local adaptations distinct.
The light live profile is smaller, not free. Preserve offline learning.
Do not claim production readiness, measured savings, completed case-study
teardown, reboot resilience or successful live testing without evidence.

Validation:

```powershell
python -m unittest discover -s tests
pwsh -NoProfile -File .\tests\Test-LabSafety.ps1
python .\scripts\build_site.py --check
node --check .\web\site.js
```
