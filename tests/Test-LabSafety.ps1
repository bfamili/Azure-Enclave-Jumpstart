#requires -Version 7.0
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\scripts\Lab.Common.ps1')
$script:passed = 0
function Assert-True {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw $Message }
    $script:passed++
}
function Assert-Throws {
    param([scriptblock]$Body, [string]$Pattern)
    try { & $Body } catch {
        if ("$_" -notmatch $Pattern) { throw "Wrong failure: $_" }
        $script:passed++
        return
    }
    throw "Expected a refusal matching $Pattern"
}
$scope = @{
    subscriptionId = 'test-subscription'; tenantId = 'test-tenant'; labId = 'test-marker'
    controlResourceGroups = @('control')
}
$parent = '/subscriptions/test-subscription/resourceGroups/lab'
Assert-True (Test-LabIdUnder "$parent/providers/Example/items/a" $parent) 'Expected exact group child.'
Assert-True (-not (Test-LabIdUnder "$($parent)-other/providers/Example/items/a" $parent)) 'Prefix collision must be refused.'
$mission = @(
    @{ id = 'community'; type = 'Microsoft.Mission/communities' },
    @{ id = 'endpoint'; type = 'Microsoft.Mission/communities/communityEndpoints' },
    @{ id = 'enclave'; type = 'Microsoft.Mission/virtualEnclaves' },
    @{ id = 'workload'; type = 'Microsoft.Mission/virtualEnclaves/workloads' },
    @{ id = 'connection'; type = 'Microsoft.Mission/enclaveConnections' }
)
$order = @(Get-LabRemovalOrder $mission | ForEach-Object id)
Assert-True (($order -join ',') -eq 'connection,workload,enclave,endpoint,community') 'Parent priority must preserve actual dependencies.'
Assert-Throws { Get-LabRemovalOrder @(@{ type = 'Microsoft.Network/azureFirewalls' }) } 'Unknown Mission'
Assert-Throws { Assert-LabOwnership $scope @(@{ name = 'control'; tags = @{ enclaveJumpstartId = 'other' } }) } 'ownership'
$discoveryScope = @{
    subscriptionId = $scope.subscriptionId
    controlResourceGroups = @('control')
    communityId = '/subscriptions/test-subscription/resourceGroups/control/providers/Microsoft.Mission/communities/example'
}
$discoveryEnclaveId = '/subscriptions/test-subscription/resourceGroups/control/providers/Microsoft.Mission/virtualEnclaves/example'
$discoveryHubId = "$($discoveryScope.communityId)/dedicatedHubs/default"
$discoveryWorkloadId = "$discoveryEnclaveId/workloads/example"
$discoveryCommunity = @{ id = $discoveryScope.communityId; type = 'Microsoft.Mission/communities'; properties = @{ provisioningState = 'Succeeded' } }
$discoveryEnclave = @{ id = $discoveryEnclaveId; type = 'Microsoft.Mission/virtualEnclaves'; properties = @{ communityResourceId = $discoveryScope.communityId } }
function Get-LabResource {
    param($Id, $Scope)
    if ($Id -eq $discoveryScope.communityId) { return $discoveryCommunity }
    if ($Id -eq $discoveryEnclaveId) { return $discoveryEnclave }
    throw 'Unexpected mocked resource read; no real Azure CLI is permitted.'
}
function Get-LabCollection {
    param($Path, $Scope)
    if ($Path -like "$discoveryHubId*") { throw 'Expected a collection request, not a child GET.' }
    if ($Path -like "$($discoveryScope.communityId)/dedicatedHubs?*") {
        return @{ id = $discoveryHubId; type = 'Microsoft.Mission/communities/dedicatedHubs'; properties = @{ provisioningState = 'Succeeded' } }
    }
    if ($Path -like "$discoveryEnclaveId/workloads?*") {
        return @{ id = $discoveryWorkloadId; type = 'Microsoft.Mission/virtualEnclaves/workloads'; properties = @{ resourceGroupCollection = @('/subscriptions/test-subscription/resourceGroups/work') } }
    }
    if ($Path -notmatch '/(communityEndpoints|transitHubs|enclaveEndpoints)\?api-version=') {
        throw 'Unexpected mocked collection read; no real Azure CLI is permitted.'
    }
}
$discovered = @(Get-LabMission $discoveryScope @(
    $discoveryCommunity, $discoveryEnclave,
    @{ id = $discoveryHubId; type = 'Microsoft.Mission/communities/dedicatedHubs' },
    @{ id = $discoveryWorkloadId; type = 'Microsoft.Mission/virtualEnclaves/workloads' }
))
$discoveredHub = @($discovered | Where-Object id -EQ $discoveryHubId)
$discoveredWorkload = @($discovered | Where-Object id -EQ $discoveryWorkloadId)
Assert-True ($discovered.Count -eq 4 -and $discoveredHub[0].properties.provisioningState -eq 'Succeeded') 'Authoritative community children must replace generic inventory stubs without duplication.'
Assert-True ($discoveredWorkload[0].properties.resourceGroupCollection.Count -eq 1) 'Workload discovery must preserve the authoritative group association needed by deletion guards.'
. (Join-Path $PSScriptRoot '..\scripts\Lab.Common.ps1')
$workload = @{
    id = "$parent/providers/Microsoft.Mission/virtualEnclaves/app/workloads/work"
    type = 'Microsoft.Mission/virtualEnclaves/workloads'
    properties = @{ resourceGroupCollection = @('/subscriptions/test-subscription/resourceGroups/work') }
}
$groups = @(@{ name = 'work'; managedBy = $workload.id })
Assert-Throws {
    Assert-LabEmptyWorkloads @($workload) @(@{ id = '/subscriptions/test-subscription/resourceGroups/work/providers/Example/items/data' }) $scope $groups
} 'not empty'
Assert-Throws {
    Assert-LabEmptyWorkloads @($workload) @() $scope @(@{ name = 'work'; managedBy = 'other-owner' })
} 'managed owner'
function Invoke-LabAz {
    param([string[]]$Arguments, [string]$SubscriptionId)
    if ($Arguments[0] -eq 'account') { return @{ id = 'other'; tenantId = 'test-tenant' } }
    throw 'Unexpected mocked command; no real Azure CLI is permitted in these tests.'
}
Assert-Throws { Assert-LabAccount $scope } 'mismatch'
Assert-Throws {
    Get-LabCollection 'https://example.invalid/subscriptions/test-subscription/resources' $scope
} 'pagination target'
function Get-LabResource { param($Id, $Scope) return $null }
function Get-LabResources { param($Scope) @{ id = 'still-listed' } }
Assert-Throws { Confirm-LabAbsent 'still-listed' $scope } 'disagrees'

$directory = Join-Path ([IO.Path]::GetTempPath()) ("enclave-safety-" + [guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $directory
try {
    $path = Join-Path $directory 'empty.json'
    Write-LabJson $path @()
    Assert-True ((Get-Content -Raw -LiteralPath $path).Trim() -eq '[]') 'Empty JSON collections must remain arrays.'
    $journal = Join-Path $directory 'journal.jsonl'
    function Confirm-LabAbsent { param($Id, $Scope) return $false }
    function Get-LabResource { param($Id, $Scope) @{ properties = @{ provisioningState = 'Failed' } } }
    Assert-Throws {
        Remove-LabMission @{ id = 'failed' } $scope $journal
    } 'Terminal provider failure'
    Assert-True (-not (Test-Path -LiteralPath $journal)) 'Failure guard must run before submission.'
    function Get-LabResource { param($Id, $Scope) @{ properties = @{ provisioningState = 'Succeeded' } } }
    Add-LabReceipt $journal 'attempted' 'ReviewRequired'
    Assert-Throws {
        Remove-LabMission @{ id = 'attempted' } $scope $journal
    } 'never blindly repeat'
    function Get-LabResource { param($Id, $Scope) @{ properties = @{ provisioningState = 'Deleting' } } }
    $script:waited = $false
    function Wait-LabDeleted { param($Id, $Scope, $TimeoutSeconds) $script:waited = $true }
    Remove-LabMission @{ id = 'attempted' } $scope $journal
    Assert-True $script:waited 'An accepted deletion must resume observation without another mutation.'

    function Get-LabResource { param($Id, $Scope) @{ properties = @{ provisioningState = 'Succeeded' } } }
    $script:deleteCalls = 0
    function Invoke-LabAz {
        param([string[]]$Arguments, [string]$SubscriptionId)
        if ($Arguments[0] -ne 'rest' -or $Arguments[2] -ne 'delete') { throw 'Unexpected mocked command.' }
        $script:deleteCalls++
    }
    function Wait-LabDeleted { param($Id, $Scope, $TimeoutSeconds) throw 'Synthetic read-only wait interruption' }
    Assert-Throws { Remove-LabMission @{ id = 'submitted' } $scope $journal } 'Synthetic read-only wait'
    Assert-Throws { Remove-LabMission @{ id = 'submitted' } $scope $journal } 'never blindly repeat'
    Assert-True ($script:deleteCalls -eq 1) 'A wait interruption must not cause another DELETE submission.'

    . (Join-Path $PSScriptRoot '..\scripts\Lab.Common.ps1')
    $captureScope = [ordered]@{
        subscriptionId = $scope.subscriptionId; tenantId = $scope.tenantId
        labId = $scope.labId; sourceCommit = $script:SourceCommit
        controlResourceGroups = @('control')
    }
    $hashes = [ordered]@{}
    foreach ($name in @('state.json', 'template.serial.json', 'parameters.json', 'mission.json', 'snapshot.json', 'groups.json', 'baseline.json')) {
        $value = if ($name -eq 'state.json') { $captureScope } else { ,@() }
        Write-LabJson (Join-Path $directory $name) $value
        $hashes[$name] = (Get-FileHash -LiteralPath (Join-Path $directory $name) -Algorithm SHA256).Hash
    }
    $manifest = [ordered]@{
        schemaVersion = 1; configurationOnly = $true; scope = $captureScope
        groupNames = @('lab'); fileHashes = $hashes
    }
    $manifestPath = Join-Path $directory 'manifest.json'
    Write-LabJson $manifestPath $manifest
    $manifestHash = (Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash
    $capture = Read-LabCapture $directory $manifestHash
    Assert-True ($capture.Scope.labId -eq $scope.labId) 'A complete real serialized capture must verify.'
    Set-Content -LiteralPath (Join-Path $directory 'snapshot.json') -Value '[] '
    Assert-Throws { Read-LabCapture $directory $manifestHash } 'Capture hash mismatch'
    Write-LabJson (Join-Path $directory 'snapshot.json') @()
    $escapePath = Join-Path '..' 'outside.json'
    $manifest.fileHashes[$escapePath] = 'not-a-hash'
    Write-LabJson $manifestPath $manifest
    $traversalHash = (Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash
    Assert-Throws { Read-LabCapture $directory $traversalHash } 'path traversal'
    $manifest.fileHashes.Remove($escapePath)

    $protected = @{ id = '/subscriptions/test-subscription/resourceGroups/governance/providers/Example/items/keep'; type = 'Example/items' }
    Write-LabJson (Join-Path $directory 'baseline.json') @($protected)
    $flow = @{ id = '/subscriptions/test-subscription/resourceGroups/watcher/providers/Microsoft.Network/networkWatchers/region/flowLogs/lab'; type = 'Microsoft.Network/networkWatchers/flowLogs' }
    $script:currentResources = @($protected, $flow)
    function Assert-LabAccount { param($Scope) }
    function Get-LabResources { param($Scope) $script:currentResources }
    function Get-LabGroups { param($Scope) }
    function Invoke-LabAz {
        param([string[]]$Arguments, [string]$SubscriptionId)
        if ($Arguments[0] -ne 'resource' -or $Arguments[1] -ne 'show' -or $Arguments[3] -ne $flow.id) {
            throw 'Unexpected mocked command; real Azure calls are forbidden.'
        }
        @{
            id = $flow.id
            properties = @{ targetResourceId = '/subscriptions/test-subscription/resourceGroups/lab/providers/Example/items/deleted' }
        }
    }
    $result = Test-LabResiduals $capture
    Assert-True (-not $result.armRemovalVerified -and $result.resourcesRemaining.Count -eq 1) 'Externally hosted lab-linked flow logs must block verified removal.'
    $script:currentResources = @()
    $result = Test-LabResiduals $capture
    Assert-True (-not $result.armRemovalVerified -and $result.missingProtectedBaselineResources.Count -eq 1) 'Missing protected baseline resources must block verification.'
    $script:currentResources = @($protected)
    $result = Test-LabResiduals $capture
    Assert-True ($result.armRemovalVerified -and -not $result.billingVerified) 'Clean ARM verification must remain separate from billing proof.'
    $WhatIfPreference = $true
    try { $previewResult = Test-LabResiduals $capture } finally { $WhatIfPreference = $false }
    Assert-True ($previewResult.armRemovalVerified -and $previewResult.missingProtectedBaselineResources.Count -eq 0) 'WhatIf must not suppress read-only ownership and baseline property lookups.'
} finally {
    foreach ($name in @('empty.json', 'journal.jsonl', 'state.json', 'template.serial.json', 'parameters.json',
        'mission.json', 'snapshot.json', 'groups.json', 'baseline.json', 'manifest.json', 'verification.json')) {
        $path = Join-Path $directory $name
        if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path }
    }
    Remove-Item -LiteralPath $directory
}
Write-Output "PASS: $script:passed focused safety checks; no Azure CLI calls or mutations."
