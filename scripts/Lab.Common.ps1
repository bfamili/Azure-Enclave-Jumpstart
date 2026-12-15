#requires -Version 7.0
Set-StrictMode -Version Latest
$script:SourceCommit = '0e8359bc8cca33109cfd1cbb82c2e42542d40dee'
$script:MissionApi = '2026-04-01'

function Write-LabJson {
    param([string]$Path, $Value)
    ConvertTo-Json -InputObject $Value -Depth 100 | Set-Content -LiteralPath $Path -Encoding utf8
}

function Invoke-LabAz {
    param([string[]]$Arguments, [string]$SubscriptionId)
    $output = & az @Arguments --subscription $SubscriptionId --only-show-errors --output json 2>&1
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) {
        $errorRecord = [InvalidOperationException]::new("Azure CLI failed ($exitCode); inspect the private diagnostic.")
        $errorRecord.Data['Diagnostic'] = ($output -join "`n")
        $errorRecord.Data['ExitCode'] = $exitCode
        throw $errorRecord
    }
    if ($output) { ($output -join "`n") | ConvertFrom-Json -AsHashtable -Depth 100 }
}

function Test-LabIdUnder {
    param([string]$Id, [string]$Parent)
    $Id -ieq $Parent -or $Id.StartsWith($Parent.TrimEnd('/') + '/', [StringComparison]::OrdinalIgnoreCase)
}

function Get-LabGroupName {
    param([string]$Id)
    if ($Id -match '^/subscriptions/[^/]+/resourceGroups/([^/]+)(/|$)') { return $Matches[1] }
    throw "Not a resource-group scoped ARM ID: $Id"
}

function Get-LabCollection {
    param([string]$Path, $Scope)
    $url = if ($Path.StartsWith('/')) { "https://management.azure.com$Path" } else { $Path }
    $visited = @{}
    while ($url) {
        $uri = [uri]$url
        if ($uri.Scheme -ne 'https' -or $uri.Host -ne 'management.azure.com' -or
            -not (Test-LabIdUnder $uri.AbsolutePath "/subscriptions/$($Scope.subscriptionId)")) {
            throw 'Unexpected ARM pagination target.'
        }
        if ($visited.ContainsKey($url)) { throw 'ARM pagination loop.' }
        $visited[$url] = $true
        $page = Invoke-LabAz @('rest', '--method', 'get', '--url', $url) $Scope.subscriptionId
        if (-not $page.ContainsKey('value')) { throw 'Expected an ARM collection, not an incomplete response.' }
        foreach ($item in $page.value) { $item }
        $url = $page['nextLink']
    }
}

function Get-LabResource {
    param([string]$Id, $Scope)
    try {
        Invoke-LabAz @('resource', 'show', '--ids', $Id, '--api-version', $script:MissionApi) $Scope.subscriptionId
    } catch {
        $diagnostic = [string]$_.Exception.Data['Diagnostic']
        if ($diagnostic -match '\((ResourceNotFound|ResourceGroupNotFound)\)|"code"\s*:\s*"(ResourceNotFound|ResourceGroupNotFound)"') { return $null }
        throw
    }
}

function Assert-LabAccount {
    param($Scope)
    $account = Invoke-LabAz @('account', 'show') $Scope.subscriptionId
    if ($account.id -ine $Scope.subscriptionId -or $account.tenantId -ine $Scope.tenantId) { throw 'Tenant/subscription mismatch.' }
}

function Get-LabResources {
    param($Scope)
    Get-LabCollection "/subscriptions/$($Scope.subscriptionId)/resources?api-version=2021-04-01" $Scope
}

function Get-LabGroups {
    param($Scope)
    Get-LabCollection "/subscriptions/$($Scope.subscriptionId)/resourcegroups?api-version=2024-03-01" $Scope
}

function Assert-LabNoDeployments {
    param($Scope, [string[]]$Groups)
    $deployments = @(Invoke-LabAz @('deployment', 'sub', 'list') $Scope.subscriptionId)
    foreach ($group in $Groups) {
        $deployments += @(Invoke-LabAz @('deployment', 'group', 'list', '--resource-group', $group) $Scope.subscriptionId)
    }
    if (@($deployments | Where-Object { $_.properties.provisioningState -notin @('Succeeded', 'Failed', 'Canceled') }).Count) {
        throw 'An active deployment exists. Do not start a competing operation.'
    }
}

function Get-LabMission {
    param($Scope, [array]$Resources)
    $mission = @($Resources | Where-Object {
        $_.type -like 'Microsoft.Mission/*' -and (Get-LabGroupName $_.id) -in $Scope.controlResourceGroups
    })
    $communities = @($mission | Where-Object type -IEQ 'Microsoft.Mission/communities')
    if (@($communities | Where-Object id -INE $Scope.communityId).Count) { throw 'Unexpected community in the control groups.' }
    $enclaves = @($mission | Where-Object type -IEQ 'Microsoft.Mission/virtualEnclaves')
    foreach ($community in $communities) {
        $details = Get-LabResource $community.id $Scope
        if (-not $details) { throw 'Stale community listing; retry the read later.' }
        $mission = @($mission | Where-Object id -INE $details.id) + @($details)
        foreach ($child in @('communityEndpoints', 'transitHubs', 'dedicatedHubs')) {
            $children = @(Get-LabCollection "$($details.id)/${child}?api-version=$script:MissionApi" $Scope)
            $childIds = @($children | ForEach-Object { $_.id })
            $mission = @($mission | Where-Object { $_.id -notin $childIds }) + $children
        }
    }
    foreach ($enclave in $enclaves) {
        $details = Get-LabResource $enclave.id $Scope
        if (-not $details -or $details.properties.communityResourceId -ine $Scope.communityId) { throw 'Unknown enclave ownership or stale listing; retry the read later.' }
        $mission = @($mission | Where-Object id -INE $details.id) + @($details)
        foreach ($child in @('workloads', 'enclaveEndpoints')) {
            $children = @(Get-LabCollection "$($details.id)/${child}?api-version=$script:MissionApi" $Scope)
            $childIds = @($children | ForEach-Object { $_.id })
            $mission = @($mission | Where-Object { $_.id -notin $childIds }) + $children
        }
    }
    foreach ($connection in @($mission | Where-Object type -IEQ 'Microsoft.Mission/enclaveConnections')) {
        $details = Get-LabResource $connection.id $Scope
        if (-not $details -or $details.properties.communityResourceId -ine $Scope.communityId) { throw 'Unknown connection ownership or stale listing.' }
        $mission = @($mission | Where-Object id -INE $details.id) + @($details)
    }
    $mission | Sort-Object -Property id -Unique
}

function Get-LabRemovalOrder {
    param([array]$Mission)
    $rank = @{
        'Microsoft.Mission/enclaveConnections' = 0
        'Microsoft.Mission/virtualEnclaves/enclaveEndpoints' = 1
        'Microsoft.Mission/virtualEnclaves/workloads' = 2
        'Microsoft.Mission/virtualEnclaves' = 3
        'Microsoft.Mission/communities/communityEndpoints' = 4
        'Microsoft.Mission/communities/transitHubs' = 5
        'Microsoft.Mission/communities/dedicatedHubs' = 6
        'Microsoft.Mission/communities' = 7
    }
    foreach ($item in $Mission) {
        if (-not $rank.ContainsKey($item.type)) { throw "Unknown Mission type: $($item.type)" }
    }
    $Mission | Sort-Object @{ Expression = { $rank[$_.type] } }, @{ Expression = { $_.id } }
}

function Assert-LabEmptyWorkloads {
    param([array]$Mission, [array]$Resources, $Scope, [array]$Groups)
    foreach ($workload in @($Mission | Where-Object type -IEQ 'Microsoft.Mission/virtualEnclaves/workloads')) {
        foreach ($id in $workload.properties.resourceGroupCollection) {
            if (-not (Test-LabIdUnder $id "/subscriptions/$($Scope.subscriptionId)/resourceGroups")) { throw 'Workload subscription mismatch.' }
            $name = Get-LabGroupName $id
            $metadata = @($Groups | Where-Object name -IEQ $name)
            if ($metadata.Count -ne 1) { throw "Missing or ambiguous workload group: $name" }
            if ($metadata[0]['managedBy'] -and $metadata[0].managedBy -ine $workload.id) { throw "Unexpected managed owner: $name" }
            if (@($Resources | Where-Object { (Get-LabGroupName $_.id) -ieq $name }).Count) {
                throw "Workload group is not empty: $name. Back up data separately; this tool will not delete it."
            }
        }
    }
}

function Assert-LabOwnership {
    param($Scope, [array]$Groups, [switch]$AllowMissing)
    foreach ($name in $Scope.controlResourceGroups) {
        $group = @($Groups | Where-Object name -IEQ $name)
        if ($AllowMissing -and $group.Count -eq 0) { continue }
        if ($group.Count -ne 1 -or $group[0].tags['enclaveJumpstartId'] -cne $Scope.labId) { throw "Control-group ownership marker differs: $name" }
    }
}

function Assert-LabLocks {
    param($Scope, [string[]]$GroupNames)
    foreach ($lock in @(Invoke-LabAz @('lock', 'list') $Scope.subscriptionId)) {
        $subscriptionLock = $lock.id -imatch "^/subscriptions/$([regex]::Escape($Scope.subscriptionId))/providers/Microsoft.Authorization/locks/"
        $groupLock = @($GroupNames | Where-Object {
            Test-LabIdUnder $lock.id "/subscriptions/$($Scope.subscriptionId)/resourceGroups/$_"
        }).Count
        if ($subscriptionLock -or $groupLock) { throw 'An applicable resource lock requires review; never remove it automatically.' }
    }
}

function Read-LabCapture {
    param([string]$Path, [string]$ManifestSha256)
    $directory = (Resolve-Path -LiteralPath $Path).Path
    $manifestPath = Join-Path $directory 'manifest.json'
    if ((Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash -ine $ManifestSha256) { throw 'Manifest hash differs from the explicitly confirmed capture.' }
    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json -AsHashtable -Depth 100
    if ($manifest.schemaVersion -ne 1 -or $manifest.scope.sourceCommit -cne $script:SourceCommit -or -not $manifest.configurationOnly) {
        throw 'Unrecognized capture schema, source pin or backup contract.'
    }
    foreach ($required in @('state.json', 'template.serial.json', 'parameters.json', 'mission.json', 'snapshot.json', 'groups.json', 'baseline.json')) {
        if (-not $manifest.fileHashes.ContainsKey($required)) { throw "Missing required capture input: $required" }
    }
    foreach ($entry in $manifest.fileHashes.GetEnumerator()) {
        $target = [IO.Path]::GetFullPath((Join-Path $directory $entry.Key))
        if (-not $target.StartsWith($directory.TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) { throw 'Capture path traversal refused.' }
        if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash -ine $entry.Value) { throw "Capture hash mismatch: $($entry.Key)" }
    }
    $state = Get-Content -LiteralPath (Join-Path $directory 'state.json') -Raw | ConvertFrom-Json -AsHashtable
    if (($state | ConvertTo-Json -Depth 50 -Compress) -cne ($manifest.scope | ConvertTo-Json -Depth 50 -Compress)) { throw 'Captured state differs from manifest scope.' }
    @{ Path = $directory; Manifest = $manifest; Scope = $state }
}

function Add-LabReceipt {
    param([string]$Path, [string]$Id, [string]$State, [string]$Diagnostic = '')
    @{ observedAtUtc = [datetime]::UtcNow.ToString('o'); resourceId = $Id; state = $State; diagnostic = $Diagnostic } |
        ConvertTo-Json -Compress | Add-Content -LiteralPath $Path -Encoding utf8
}

function Confirm-LabAbsent {
    param([string]$Id, $Scope)
    if (Get-LabResource $Id $Scope) { return $false }
    if (@(Get-LabResources $Scope | Where-Object id -IEQ $Id).Count) { throw 'Exact-ID absence disagrees with inventory. Retry read-only later; do not repeat DELETE.' }
    return $true
}

function Wait-LabDeleted {
    param([string]$Id, $Scope, [int]$TimeoutSeconds = 7200)
    $deadline = [datetime]::UtcNow.AddSeconds($TimeoutSeconds)
    while ([datetime]::UtcNow -lt $deadline) {
        $resource = Get-LabResource $Id $Scope
        if (-not $resource) {
            if (Confirm-LabAbsent $Id $Scope) { return }
        } elseif ($resource.properties['provisioningState'] -eq 'Failed') { throw 'Provider reached terminal Failed; retain Activity Log evidence and obtain review.' }
        Start-Sleep -Seconds 15
    }
    throw 'Read-only deletion wait timed out. Inspect current state before any resume.'
}

function Remove-LabMission {
    param($Resource, $Scope, [string]$Journal, [int]$TimeoutSeconds = 7200)
    $latest = $null
    if (Test-Path -LiteralPath $Journal) {
        $latest = @(Get-Content -LiteralPath $Journal | ForEach-Object { $_ | ConvertFrom-Json -AsHashtable } |
            Where-Object resourceId -IEQ $Resource.id | Select-Object -Last 1)
        if ($latest.Count) { $latest = $latest[0] } else { $latest = $null }
    }
    if (Confirm-LabAbsent $Resource.id $Scope) {
        Add-LabReceipt $Journal $Resource.id 'VerifiedAbsent'
        return
    }
    $current = Get-LabResource $Resource.id $Scope
    if ($current.properties['provisioningState'] -eq 'Failed') { throw 'Terminal provider failure requires review, not an automatic retry.' }
    if ($latest -or $current.properties['provisioningState'] -eq 'Deleting') {
        if ($current.properties['provisioningState'] -ne 'Deleting') { throw 'Prior attempt exists but deletion is not currently confirmed. Review; never blindly repeat a mutation.' }
        Wait-LabDeleted $Resource.id $Scope $TimeoutSeconds
        Add-LabReceipt $Journal $Resource.id 'VerifiedAbsent'
        return
    }
    Add-LabReceipt $Journal $Resource.id 'SubmissionStarting'
    try {
        $null = Invoke-LabAz @('rest', '--method', 'delete', '--url',
            "https://management.azure.com$($Resource.id)?api-version=$script:MissionApi") $Scope.subscriptionId
        Add-LabReceipt $Journal $Resource.id 'DeleteAccepted'
        Wait-LabDeleted $Resource.id $Scope $TimeoutSeconds
        Add-LabReceipt $Journal $Resource.id 'VerifiedAbsent'
    } catch {
        Add-LabReceipt $Journal $Resource.id 'ReviewRequired' ([string]$_.Exception.Data['Diagnostic'] + "`n" + "$_")
        throw
    }
}

function Test-LabResiduals {
    param($Capture)
    $scope = $Capture.Scope
    Assert-LabAccount $scope
    $resources = @(Get-LabResources $scope)
    $groups = @(Get-LabGroups $scope)
    $mission = @(Get-Content -LiteralPath (Join-Path $Capture.Path 'mission.json') -Raw | ConvertFrom-Json -AsHashtable)
    $missionIds = @($mission | ForEach-Object { $_.id })
    $names = @($Capture.Manifest.groupNames) + @($groups | Where-Object { $_['managedBy'] -in $missionIds } | ForEach-Object { $_.name })
    $remaining = @($resources | Where-Object { (Get-LabGroupName $_.id) -in $names })
    foreach ($flow in @($resources | Where-Object {
        $_.type -ieq 'Microsoft.Network/networkWatchers/flowLogs' -and (Get-LabGroupName $_.id) -notin $names
    })) {
        $details = Invoke-LabAz @('resource', 'show', '--ids', $flow.id, '--api-version', '2024-05-01') $scope.subscriptionId
        $analytics = $details.properties['flowAnalyticsConfiguration']
        $workspace = if ($analytics -and $analytics['networkWatcherFlowAnalyticsConfiguration']) {
            $analytics.networkWatcherFlowAnalyticsConfiguration['workspaceResourceId']
        } else { $null }
        $refs = @($details.properties['targetResourceId'], $details.properties['storageId'], $workspace)
        if (@($refs | Where-Object {
            $reference = $_
            $reference -and @($names | Where-Object { Test-LabIdUnder $reference "/subscriptions/$($scope.subscriptionId)/resourceGroups/$_" }).Count
        }).Count) { $remaining += $details }
    }
    $baseline = @(Get-Content -LiteralPath (Join-Path $Capture.Path 'baseline.json') -Raw | ConvertFrom-Json -AsHashtable)
    $resourceIds = @($resources | ForEach-Object { $_.id })
    $missing = @($baseline | Where-Object { $_.id -notin $resourceIds } | ForEach-Object { $_.id })
    $report = @{
        checkedAtUtc = [datetime]::UtcNow.ToString('o')
        armRemovalVerified = ($remaining.Count -eq 0 -and $missing.Count -eq 0)
        resourcesRemaining = $remaining
        missingProtectedBaselineResources = $missing
        billingVerified = $false
        limitation = 'ARM absence is not zero billing. Review delayed costs, unrelated services, external diagnostics, retention and soft-deleted data.'
    }
    Write-LabJson (Join-Path $Capture.Path 'verification.json') $report
    $report
}
