#requires -Version 7.0
<#
.SYNOPSIS
Plans, deploys, captures, removes or verifies a disposable Enclave learning lab.
.DESCRIPTION
Defaults to read-only planning and the existing light live profile. No live
profile is free. Runtime captures stay local. No service-managed network,
resource group, lock or deny assignment is directly deleted.
#>
[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
param(
    [ValidateSet('Plan', 'Deploy', 'Capture', 'Remove', 'Verify', 'PreviewRebuild', 'Rebuild')]
    [string]$Action = 'Plan',
    [guid]$SubscriptionId,
    [guid]$TenantId,
    [ValidateSet('lite', 'light', 'full')][string]$Profile = 'light',
    [ValidatePattern('^[a-z][a-z0-9]{1,4}$')][string]$Prefix = 'js',
    [ValidatePattern('^[a-z][a-z0-9]{1,5}$')][string]$Suffix = 'learn',
    [string]$Location = 'centralus',
    [string]$AddressSpace = '10.0.0.0/16',
    [string[]]$ProtectedResourceGroup = @(),
    [string]$CapturePath,
    [string]$ConfirmManifestSha256,
    [switch]$AcceptRecurringCost,
    [switch]$AcceptDemoLimitations,
    [switch]$AcknowledgeWhatIfWarnings,
    [switch]$AcknowledgeDataLoss,
    [ValidateRange(60, 14400)][int]$DeletionTimeoutSeconds = 7200
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Lab.Common.ps1')
$root = Split-Path $PSScriptRoot -Parent
$private = Join-Path $root '.lab'
$null = New-Item -ItemType Directory -Force -Path $private
$lock = [IO.File]::Open((Join-Path $private 'controller.lock'), [IO.FileMode]::OpenOrCreate,
    [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)

function Assert-Preview {
    param($Preview)
    if ($Preview.status -ne 'Succeeded' -or -not @($Preview.changes).Count) { throw 'What-if did not return a populated successful plan.' }
    if (@($Preview.changes | Where-Object changeType -NotIn @('Create', 'NoChange', 'Ignore')).Count) {
        throw 'Plan includes modifications, deletions or unrecognized changes. Review; this tool only creates a new lab.'
    }
    if ($Preview['error']) { throw 'What-if reported an error.' }
    if ($Preview['diagnostics'] -and -not $AcknowledgeWhatIfWarnings) {
        throw 'Review what-if diagnostics and rerun with -AcknowledgeWhatIfWarnings only after accepting the expansion limitations.'
    }
}

function Get-Preview {
    param($Scope, [string]$Template, [string]$Parameters)
    $result = Invoke-LabAz @('deployment', 'sub', 'what-if', '--location', $Scope.location,
        '--name', $Scope.deploymentName, '--template-file', $Template,
        '--parameters', "@$Parameters", '--no-pretty-print') $Scope.subscriptionId
    Write-LabJson (Join-Path $private 'latest-what-if.json') $result
    Assert-Preview $result
}

try {
    if ($Action -eq 'Plan') {
        if ($SubscriptionId -eq [guid]::Empty -or $TenantId -eq [guid]::Empty) { throw 'Plan requires explicit -SubscriptionId and -TenantId.' }
        $statePath = Join-Path $private 'state.json'
        if (Test-Path -LiteralPath $statePath) { throw 'Local lab state already exists. Use its lifecycle actions; do not overwrite or reset an active lab.' }
        $controls = if ($Profile -eq 'full') { @("rg-$Prefix-full-$Suffix") } else { @("rg-$Prefix-community-$Suffix", "rg-$Prefix-enclave-$Suffix") }
        $community = if ($Profile -eq 'full') { "cmt-$Prefix-$Suffix-1" } else { "cmt-$Prefix-com-$Suffix" }
        $scope = [ordered]@{
            schemaVersion = 1; sourceCommit = $script:SourceCommit
            subscriptionId = "$SubscriptionId"; tenantId = "$TenantId"
            profile = $Profile; prefix = $Prefix; suffix = $Suffix; location = $Location
            controlResourceGroups = @($controls); communityName = $community
            communityId = "/subscriptions/$SubscriptionId/resourceGroups/$($controls[0])/providers/Microsoft.Mission/communities/$community"
            deploymentName = "enclave-jumpstart-$Prefix-$Suffix"
            labId = [guid]::NewGuid().ToString()
        }
        Assert-LabAccount $scope
        $groups = @(Get-LabGroups $scope)
        if (@($groups | Where-Object name -NotIn $ProtectedResourceGroup).Count -or
            @($controls | Where-Object { $_ -in @($groups | ForEach-Object { $_.name }) }).Count) {
            throw 'Use a fresh dedicated lab scope. Every existing group must be explicitly protected, and target control groups must not exist.'
        }
        Assert-LabNoDeployments $scope @()
        $baseline = @(Get-LabResources $scope)
        if (@($baseline | Where-Object type -Like 'Microsoft.Mission/*').Count) { throw 'Existing Mission resources detected; do not create another reference lab here.' }
        $source = Join-Path $root '.cache\azure-enclave'
        if (-not (Test-Path -LiteralPath $source)) {
            $null = New-Item -ItemType Directory -Force -Path (Split-Path $source -Parent)
            & git clone --filter=blob:none --no-checkout https://github.com/Azure/enclave.git $source
            if ($LASTEXITCODE -ne 0) { throw 'Public upstream clone failed.' }
            & git --no-pager -C $source checkout --detach $script:SourceCommit
            if ($LASTEXITCODE -ne 0) { throw 'Pinned revision checkout failed.' }
        }
        $head = & git --no-pager -C $source rev-parse HEAD
        $dirty = & git --no-pager -C $source status --porcelain
        if ($LASTEXITCODE -ne 0 -or $head -cne $script:SourceCommit -or $dirty) { throw 'Upstream source is not clean at the pinned revision.' }
        $compiled = Join-Path $private 'template.original.json'
        & az bicep build --file (Join-Path $root 'infra\main.bicep') --outfile $compiled
        if ($LASTEXITCODE -ne 0) { throw 'Bicep compilation failed.' }
        & python (Join-Path $PSScriptRoot 'serialize_template.py') $compiled (Join-Path $private 'template.serial.json')
        if ($LASTEXITCODE -ne 0) { throw 'Dependency-only serialization failed.' }
        $parameters = @{
            '$schema' = 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#'
            contentVersion = '1.0.0.0'
            parameters = @{
                profile = @{ value = $Profile }; prefix = @{ value = $Prefix }; suffix = @{ value = $Suffix }
                location = @{ value = $Location }; addressSpace = @{ value = $AddressSpace }; labId = @{ value = $scope.labId }
            }
        }
        Write-LabJson (Join-Path $private 'parameters.json') $parameters
        Write-LabJson (Join-Path $private 'baseline.json') @($baseline)
        Get-Preview $scope (Join-Path $private 'template.serial.json') (Join-Path $private 'parameters.json')
        Write-LabJson $statePath $scope
        $integrity = [ordered]@{}
        foreach ($name in @('state.json', 'baseline.json', 'template.original.json', 'template.serial.json', 'template.serial.proof.json', 'parameters.json')) {
            $integrity[$name] = (Get-FileHash -LiteralPath (Join-Path $private $name) -Algorithm SHA256).Hash
        }
        Write-LabJson (Join-Path $private 'plan-integrity.json') $integrity
        Write-Host 'Plan saved privately. No Azure resource was created. Review latest-what-if.json and all limitations.'
        return
    }

    $capture = $null
    if ($Action -in @('Remove', 'Verify', 'PreviewRebuild', 'Rebuild')) {
        if (-not $CapturePath -or -not $ConfirmManifestSha256) { throw 'Provide -CapturePath and the reviewed -ConfirmManifestSha256.' }
        $capture = Read-LabCapture $CapturePath $ConfirmManifestSha256
        $scope = $capture.Scope
    } else {
        $scope = Get-Content -LiteralPath (Join-Path $private 'state.json') -Raw | ConvertFrom-Json -AsHashtable
        if ($scope.sourceCommit -cne $script:SourceCommit) { throw 'Source pin changed.' }
        $integrity = Get-Content -LiteralPath (Join-Path $private 'plan-integrity.json') -Raw | ConvertFrom-Json -AsHashtable
        foreach ($entry in $integrity.GetEnumerator()) {
            if ((Get-FileHash -LiteralPath (Join-Path $private $entry.Key) -Algorithm SHA256).Hash -ine $entry.Value) {
                throw 'Prepared lab inputs changed. Review; do not overwrite the plan or silently deploy changed inputs.'
            }
        }
    }
    Assert-LabAccount $scope
    if ($Action -eq 'Verify') {
        $result = Test-LabResiduals $capture
        $result | ConvertTo-Json -Depth 100
        if (-not $result.armRemovalVerified) { throw 'Residual or protected-resource verification failed.' }
        return
    }
    $resources = @(Get-LabResources $scope)
    $groups = @(Get-LabGroups $scope)
    $existingControls = @($groups | Where-Object name -In $scope.controlResourceGroups | ForEach-Object { $_.name })
    Assert-LabNoDeployments $scope $existingControls
    if ($Action -in @('Deploy', 'PreviewRebuild', 'Rebuild')) {
        $template = if ($capture) { Join-Path $capture.Path 'template.serial.json' } else { Join-Path $private 'template.serial.json' }
        $parameters = if ($capture) { Join-Path $capture.Path 'parameters.json' } else { Join-Path $private 'parameters.json' }
        if ($capture) {
            if (-not (Test-LabResiduals $capture).armRemovalVerified) { throw 'Rebuild refused: cleanup is not verified.' }
            Assert-LabOwnership $scope @($groups | Where-Object name -In $existingControls) -AllowMissing
        } elseif ($existingControls.Count) { throw 'Deployment scope already exists. Do not replay over an active or partial lab; capture and review instead.' }
        Get-Preview $scope $template $parameters
        if ($Action -eq 'PreviewRebuild') { Write-Host 'Preview only. No deployment submitted.'; return }
        if (-not $AcceptRecurringCost -or -not $AcceptDemoLimitations) { throw 'Requires -AcceptRecurringCost and -AcceptDemoLimitations after reviewing the plan and demo security limitations.' }
        $submission = if ($capture) { Join-Path $capture.Path 'rebuild-submission.json' } else { Join-Path $private 'deployment-submission.json' }
        if (Test-Path -LiteralPath $submission) { throw 'A prior submission exists for this plan/capture. Inspect Azure; do not submit twice. Capture each new lifecycle separately.' }
        if ($PSCmdlet.ShouldProcess($scope.subscriptionId, "Create $($scope.profile) Enclave lab; ongoing managed-service charges")) {
            Write-LabJson $submission @{ startedAtUtc = [datetime]::UtcNow.ToString('o'); state = 'SubmissionStarting'; deploymentName = $scope.deploymentName }
            $null = Invoke-LabAz @('deployment', 'sub', 'create', '--location', $scope.location,
                '--name', $scope.deploymentName, '--template-file', $template, '--parameters', "@$parameters", '--no-wait') $scope.subscriptionId
            Write-LabJson $submission @{ acceptedAtUtc = [datetime]::UtcNow.ToString('o'); state = 'Accepted'; deploymentName = $scope.deploymentName }
            Write-Warning 'Accepted is not completed. Inspect root and child deployment states; charges can continue after this terminal closes.'
        }
        return
    }
    Assert-LabOwnership $scope $groups -AllowMissing
    $mission = @(Get-LabMission $scope $resources)
    if ($Action -eq 'Capture' -and -not $mission.Count) { throw 'No Mission objects found. Use an existing capture to verify removal; do not invent a fresh pre-delete capture of an absent lab.' }
    $null = @(Get-LabRemovalOrder $mission)
    Assert-LabEmptyWorkloads $mission $resources $scope $groups
    $workloadGroups = @($mission | Where-Object type -IEQ 'Microsoft.Mission/virtualEnclaves/workloads' |
        ForEach-Object { $_.properties.resourceGroupCollection } | ForEach-Object { Get-LabGroupName $_ } | Sort-Object -Unique)
    $missionIds = @($mission | ForEach-Object { $_.id })
    $groupNames = @($scope.controlResourceGroups) + $workloadGroups +
        @($groups | Where-Object { $_['managedBy'] -in $missionIds } | ForEach-Object { $_.name })
    Assert-LabNoDeployments $scope @($groups | Where-Object name -In $groupNames | ForEach-Object { $_.name })
    Assert-LabLocks $scope $groupNames
    $ownerNames = @($mission | Where-Object type -In @('Microsoft.Mission/communities', 'Microsoft.Mission/virtualEnclaves') |
        ForEach-Object { [regex]::Escape($_.name) }) -join '|'
    if (@($resources | Where-Object {
        (Get-LabGroupName $_.id) -in $scope.controlResourceGroups -and
        $_.type -notlike 'Microsoft.Mission/*' -and
        -not ($_.type -ieq 'Microsoft.Resources/moboBrokers' -and $_.name -match "^mobo_($ownerNames)_[a-z0-9]+$")
    }).Count) { throw 'Unexpected non-Enclave control-group resource. Review; do not delete customer data or unknown infrastructure.' }
    if ($Action -eq 'Capture') {
        $directory = Join-Path $private ("captures\" + [datetime]::UtcNow.ToString('yyyyMMddTHHmmssfffffffZ'))
        $null = New-Item -ItemType Directory -Path $directory
        foreach ($name in @('state.json', 'template.serial.json', 'parameters.json', 'baseline.json')) {
            Copy-Item -LiteralPath (Join-Path $private $name) -Destination (Join-Path $directory $name)
        }
        Write-LabJson (Join-Path $directory 'mission.json') @($mission)
        Write-LabJson (Join-Path $directory 'snapshot.json') @($resources)
        Write-LabJson (Join-Path $directory 'groups.json') @($groups)
        $hashes = [ordered]@{}
        foreach ($file in Get-ChildItem -LiteralPath $directory -File) { $hashes[$file.Name] = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash }
        Write-LabJson (Join-Path $directory 'manifest.json') @{
            schemaVersion = 1; capturedAtUtc = [datetime]::UtcNow.ToString('o')
            configurationOnly = $true; scope = $scope; groupNames = @($groupNames | Sort-Object -Unique)
            fileHashes = $hashes; allWorkloadGroupsEmpty = $true
            limitation = 'No application data, logs, blob contents, secrets or key material. Immutable inputs; later receipts/verification are separate.'
        }
        $hash = (Get-FileHash -LiteralPath (Join-Path $directory 'manifest.json') -Algorithm SHA256).Hash
        $null = Read-LabCapture $directory $hash
        Write-Host "Private verified capture: $directory"
        Write-Host "Review and retain manifest SHA256: $hash"
        Write-Warning 'Copy the capture to approved private durable storage. Never commit it or upload it to this repository.'
        return
    }
    if ($Action -eq 'Remove') {
        if (-not $capture.Manifest.allWorkloadGroupsEmpty) { throw 'Capture did not contain empty workload groups.' }
        $captured = @(Get-Content -LiteralPath (Join-Path $capture.Path 'mission.json') -Raw | ConvertFrom-Json -AsHashtable)
        $capturedIds = @($captured | ForEach-Object { $_.id })
        if (@($mission | Where-Object id -NotIn $capturedIds).Count) { throw 'Uncaptured Mission object appeared. Freeze changes and review a new capture.' }
        if (-not $WhatIfPreference -and -not $AcknowledgeDataLoss) { throw 'Permanent removal requires -AcknowledgeDataLoss.' }
        $order = @(Get-LabRemovalOrder $captured)
        Write-Host "Captured Mission objects, not billable-service savings: $($order.Count)"
        if ($PSCmdlet.ShouldProcess($scope.communityName, 'PERMANENTLY remove captured empty lab and managed logs/keys')) {
            foreach ($item in $order) {
                if ($item.type -ieq 'Microsoft.Mission/virtualEnclaves/workloads') {
                    Assert-LabEmptyWorkloads @($item) @(Get-LabResources $scope) $scope @(Get-LabGroups $scope)
                }
                Remove-LabMission $item $scope (Join-Path $capture.Path 'teardown-journal.jsonl') $DeletionTimeoutSeconds
            }
            $result = Test-LabResiduals $capture
            if (-not $result.armRemovalVerified) { throw 'Owner deletion finished but residual/protected-resource verification did not pass. Review; never delete managed children directly.' }
            Write-Warning 'ARM removal verified; empty groups retained. Billing is NOT verified. Review subsequent usage costs and retained/soft-deleted services.'
        }
    }
} finally {
    $lock.Dispose()
}
