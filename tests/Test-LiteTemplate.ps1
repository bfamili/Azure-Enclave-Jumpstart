#requires -Version 7.0
param(
    [string]$TemplatePath = (Join-Path $PSScriptRoot '..\.cache\template.original.json')
)
$ErrorActionPreference = 'Stop'
$template = Get-Content -LiteralPath $TemplatePath -Raw | ConvertFrom-Json -AsHashtable -Depth 100
function Get-Resources {
    param($Template)
    if ($Template.resources -is [System.Collections.IDictionary]) { $Template.resources.Values }
    else { $Template.resources }
}
$lite = @(Get-Resources $template | Where-Object name -EQ 'enclave-lite-local')[0]
if ($lite.condition -cne "[equals(parameters('profile'), 'lite')]") {
    throw 'Lite must remain opt-in; existing profiles must not deploy its resources.'
}
$resources = @(Get-Resources $lite.properties.template)
$groups = @($resources | Where-Object type -EQ 'Microsoft.Resources/resourceGroups')
if ($groups.Count -ne 2) { throw 'Lite requires exactly two isolated control groups.' }
$enclave = @($resources | Where-Object {
    $_.type -eq 'Microsoft.Resources/deployments' -and
    @(Get-Resources $_.properties.template | Where-Object type -EQ 'Microsoft.Mission/virtualEnclaves').Count -eq 1
})[0]
if ($enclave.properties.parameters.communityResourceId.value -notmatch '\.outputs\.resourceId\.value' -or
    -not @($enclave.dependsOn).Count) {
    throw 'The enclave must depend on its own community output.'
}
$enclaveResources = @(Get-Resources $enclave.properties.template)
$enclaveDeclaration = @($enclaveResources | Where-Object type -EQ 'Microsoft.Mission/virtualEnclaves')[0]
$workloadDeclarations = @($enclaveResources | Where-Object type -EQ 'Microsoft.Mission/virtualEnclaves/workloads')
if ($workloadDeclarations.Count -ne 1 -or $workloadDeclarations[0].copy -or
    @($workloadDeclarations[0].properties.resourceGroupCollection).Count -ne 1) {
    throw 'Lite must have exactly one empty logical workload.'
}
if ($enclaveDeclaration.properties.enclaveVirtualNetwork.networkSize -cne 'small') {
    throw 'Lite must use the smallest pinned network preset.'
}
if ($enclaveDeclaration.properties.bastionEnabled -cne $false) {
    throw 'Lite must explicitly disable optional Bastion through the supported parent API.'
}
function Get-DeclaredTypes {
    param($Template)
    foreach ($resource in (Get-Resources $Template)) {
        if ($resource.type -eq 'Microsoft.Resources/deployments') {
            Get-DeclaredTypes $resource.properties.template
        } else {
            $resource.type
        }
    }
}
$types = @(Get-DeclaredTypes $lite.properties.template)
$expected = @(
    'Microsoft.Resources/resourceGroups', 'Microsoft.Resources/resourceGroups',
    'Microsoft.Mission/communities', 'Microsoft.Mission/virtualEnclaves',
    'Microsoft.Mission/virtualEnclaves/workloads'
)
if ((($types | Sort-Object) -join ',') -cne (($expected | Sort-Object) -join ',')) {
    throw "Unexpected lite resource footprint: $($types -join ', ')"
}
foreach ($resource in $resources | Where-Object type -EQ 'Microsoft.Resources/deployments') {
    if ($resource.properties.mode -cne 'Incremental') { throw 'Nested deployments must remain incremental.' }
}
Write-Output 'PASS: opt-in lite topology, isolated groups, community dependency, small network, Bastion off, one workload, no optional connectivity or compute.'
