# Security and public-data boundaries

This is educational reference tooling, not a production security product.
Use only a separately approved disposable lab. No repository workflow may
authenticate to Azure, create resources or remove a lab.

Do not post credentials, tokens, private tenant/subscription or resource IDs,
customer information, billing exports, captures, Activity Logs or presentation
files in an issue, pull request or discussion. `.lab`, `.azure` and `.cache`
are ignored intentionally.

For a suspected vulnerability, use GitHub's private vulnerability reporting
on the repository Security tab when enabled. Otherwise contact the maintainer
through GitHub without including sensitive details in public. Include a minimal
synthetic reproduction and affected code paths, not a private Azure export.

Before any live use, independently review exact subscription/tenant scope,
source pin, generated template, demo network rules, current provider support,
permissions, cost and destructive-loss boundaries. Stop on unknown ownership,
nonempty workload groups, unresolved provider errors or incomplete evidence.
Do not bypass checks, directly delete managed infrastructure or erase journals.

Publication checks are defense in depth, not a guarantee of complete redaction.
The original presentation and all private recovery/operational artifacts must
remain outside this public project.
