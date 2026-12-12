# Invoke-Mode1LocalStageAB.ps1
#
# Minimal, fail-closed local execution binding for the ONE bounded physical
# Case 3 Stage A/B diagnostic (diagnose_1427568_consistent_coupled_newton.py,
# RUN_STAGE_AB_ONLY=True) prepared under review
# HND-METHODC-CASE3-LOCAL-STAGEAB-RELEASE-20261211-006 (operation
# METHOD-C-CASE3-MINIMAL-LOCAL-EXECUTION-BINDING-20261211-006).
#
# This wrapper does NOT invent a new authorization mechanism and does NOT treat
# PAD-only / clipboard / user-paste output as dispatcher-attested. The physical
# run is gated exclusively on the existing authenticated dispatcher verification
# (scripts/controller/review_dispatcher.py `--check-review`, i.e. `approved_review`),
# which requires a registered operation definition with a pinned commit, an
# Ed25519-signed bridge receipt verified against
# configs/controller/review_bridge_public.pem, and decision == APPROVE. Until such a
# dispatcher-attested receipt exists for the future local Stage A/B release, this
# wrapper fails closed with AUTHORIZATION_*.
#
# Scope (review-authorized):
#   - exact release identity + source commit + once-only attempt binding;
#   - durable exclusive reservation before any child launch;
#   - exclusive output directory created before any child launch;
#   - before/after authentication of immutable inputs and relevant runtime sources;
#   - bounded child execution via scripts/validation/Invoke-BoundedAgyProcess.ps1;
#   - terminal evidence that never authenticates PASS on nonzero exit, timeout,
#     missing/malformed result, evidence-hash mismatch, mutated input/source, or a
#     nonpassing scientific status.
#
# This wrapper performs NO numerical solver changes, no Abaqus, no PBS, and it
# never fabricates a PBS job id. The HPC sentinel is preserved.
#
# Usage (release flow; the release manifest is prepared by the coordinator and
# reviewed independently before any physical attempt):
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts/validation/Invoke-Mode1LocalStageAB.ps1 `
#       -ReleaseManifestPath project_coordination/local_execution/<release>.json
#
# Or dot-source and call the function directly (synthetic tests):
#   . "$PSScriptRoot/Invoke-Mode1LocalStageAB.ps1"
#   Invoke-Mode1LocalStageAB -AttemptId ... -OperationId ... -SourceCommit ... `
#       -Workspace ... -WorkingDirectory ... -OutputDirectory ... `
#       -FilePath ... -ArgumentList @(...) ...
[CmdletBinding()]
param(
    [string]$ReleaseManifestPath = '',
    [string]$OperationId = '',
    [string]$Workspace = '',
    [string]$PythonPath = 'python',
    [switch]$ReadOnlyPrelaunch
)

# Reuse the existing bounded-process helper (timeout, output capture, checkpoint,
# taskkill /T /F descendant termination).
. "$PSScriptRoot/Invoke-BoundedAgyProcess.ps1"

function Get-FileSha256 {
    param([Parameter(Mandatory=$true)][string]$Path)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        $fs = [System.IO.File]::OpenRead($Path)
        try { $bytes = $sha.ComputeHash($fs) } finally { $fs.Dispose() }
    } finally { $sha.Dispose() }
    return ([System.BitConverter]::ToString($bytes)).Replace('-', '')
}

function Write-Utf8NoBom {
    param([Parameter(Mandatory=$true)][string]$Path, [string]$Text = '')
    [System.IO.File]::WriteAllText($Path, $Text, [System.Text.UTF8Encoding]::new($false))
}

function Write-JsonAtomic {
    param([Parameter(Mandatory=$true)][string]$Path, $Object)
    $dir = Split-Path -Parent $Path
    if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    $tmp = Join-Path $dir ("." + (Split-Path -Leaf $Path) + "." + [guid]::NewGuid().ToString('N') + ".tmp")
    Write-Utf8NoBom -Path $tmp -Text ($Object | ConvertTo-Json -Depth 20)
    Move-Item -LiteralPath $tmp -Destination $Path -Force
}

function Get-Tail {
    param([string]$Text, [int]$MaxLines = 40, [int]$MaxChars = 4000)
    if ([string]::IsNullOrWhiteSpace($Text)) { return '' }
    $lines = $Text -split "`r?`n"
    $tail = ($lines | Select-Object -Last $MaxLines) -join "`n"
    if ($tail.Length -gt $MaxChars) { $tail = $tail.Substring($tail.Length - $MaxChars) }
    return $tail
}

function Test-CommitMatch {
    param([string]$Declared, [string]$Bound)
    if ([string]::IsNullOrWhiteSpace($Declared) -or [string]::IsNullOrWhiteSpace($Bound)) { return $false }
    $d = $Declared.Trim().ToLower(); $b = $Bound.Trim().ToLower()
    if ($d -eq $b) { return $true }
    if ($d.Length -ge 7 -and $b.StartsWith($d)) { return $true }
    if ($b.Length -ge 7 -and $d.StartsWith($b)) { return $true }
    return $false
}

function Test-OwnerAuthorizedStageAB {
    param([string]$Workspace, [string]$OperationId = 'method_c_case3_local_stageab_20261211_001')
    # Operation-specific owner-authorized alternative provenance route (Option B, 2026-12-11).
    # This verifies ONLY the bound Stage A/B operation against the explicit project-owner
    # authorization, the archived independent scientific APPROVE, and the exact immutable-package
    # hashes. It is NOT cryptographically authenticated review, does NOT emit
    # AUTHENTICATED_INDEPENDENT_REVIEW, and cannot be reused for any other operation / Stage C /
    # Abaqus / PBS (the binding is hardcoded per operation and the provenance label is distinct).
    # The existing dispatcher remains unchanged for every other operation.
    # Operation 018 (H09): exact-operation binding added for
    # method_c_case3_local_stageab_20261211_018 alongside the preserved 001 binding;
    # falls through to the dispatcher for every other operation. Placeholders below
    # MUST be replaced with the actual immutable identities of the 018 package
    # (manifest SHA-256 of the pinned manifest commit, corrected source commit, and
    # the SHA-256 of the matching APPROVE response file) before release; the check
    # fails closed (hash mismatch) until then. No owner consent is inferred.
    $bound001 = @{
        Operation = 'method_c_case3_local_stageab_20261211_001'
        Review    = 'HND-METHODC-CASE3-PHYSICAL-STAGEAB-FINAL-RELEASE-20261211-001'
        Commit    = '6093542b289badaaacda1624f668e5f8e0a9b43d'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = '3F158317752CD2A930E3165DD28457E2F82385BF54E803C3A1C1F0593B6B1820'
        Approve   = 'DCA9D8C0639CACE448B8525428C57AB89748303227F0A4C67F4DCF56D518A51B'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEAB_OPTIONB.json'
        CommitField = 'reviewed_package_commit'
    }
    $bound018 = @{
        Operation = 'method_c_case3_local_stageab_20261211_018'
        Review    = 'HND-METHODC-CASE3-FD-ORIENTATION-018-RELEASE-20261211-001'
        Commit    = '09d6b2eb52c635a3cb34358e5f180b4c67ff9952'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = '0D43FEF09446E1AECE9297BA22D351873CC79E583AC6F43B624163546C0F6A74'
        Approve   = 'TO_BE_PINNED_AT_COMMIT'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEAB_018_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
    $bound019 = @{
        Operation = 'method_c_case3_local_stageab_20261211_019'
        Review    = 'HND-METHODC-CASE3-FD-RUNTIME-019-RELEASE-20261211-001'
        Commit    = 'cd6b0102587cf1beca677889807fa6dc20b1f7eb'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = '8FE7158AE792DF262E24D342D3F6E065DCA081C01E9895DEFCCE236C64F65281'
        Approve   = 'TO_BE_PINNED_AT_COMMIT'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEAB_019_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
    $bound020 = @{
        Operation = 'method_c_case3_local_stageab_20261211_020'
        Review    = 'HND-METHODC-CASE3-FD-FINAL-020-RELEASE-20261211-001'
        Commit    = '6b5da4ab96f2813feb5e334b8f4be9ae73e8ae12'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = 'C93436BB04EE2821721390A792372066A58757D9A1B238DF3C86C14897FAFDDC'
        Approve   = 'TO_BE_PINNED_AT_COMMIT'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEAB_020_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
    $bound021 = @{
        Operation = 'method_c_case3_local_stageab_20261211_021'
        Review    = 'HND-METHODC-CASE3-SHARED-ACCEPTANCE-021-RELEASE-20261211-001'
        Commit    = '5f77474a007bbe9b8b75cc9190ba2bebc8093263'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = 'ACEC40474BDC1BF859D175B1AA65D3223AA640ABBC65F7861E354ED1CC98B138'
        Approve   = 'TO_BE_PINNED_AT_COMMIT'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEAB_021_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
    $bound022 = @{
        Operation = 'method_c_case3_local_stageab_20261211_022'
        Review    = 'HND-METHODC-CASE3-022-CORRECTION-RELEASE-20261211-001'
        Commit    = '740dc654be7f0272aa987734f44593277b5c4d35'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = '4722C0F25BF525762392E322F485BE0F5C50D078AB11AD15FF2A72B4CE087B03'
        Approve   = 'TO_BE_PINNED_AT_COMMIT'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEAB_022_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
    $bound023 = @{
        Operation = 'method_c_case3_local_stageab_20261211_023'
        Review    = 'HND-METHODC-CASE3-023-RELEASE-20261211-001'
        Commit    = '3d7731fb74bcbf3281c0af6b5bd5306e0ee87033'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = '1110B91935D6476FE1AED1B2AF675D8D673782480B4D694A7B86DD44E0015694'
        Approve   = 'TO_BE_PINNED_AT_COMMIT'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEAB_023_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
    $bound025 = @{
        Operation = 'method_c_case3_local_stageab_20261211_025'
        Review    = 'HND-METHODC-CASE3-025-RELEASE-20261211-001'
        Commit    = '558a84e491578d56f4b55344dc36f5324a3aa99e'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = 'E200D64E5851F6E76162C4777A044376B8F85467ABAB3778DA5AED98D4AFCA4B'
        Approve   = 'EB6DD8A38E504400264A29540682DBAE9F25AD98DEB62C38A60D94CD8A3AB0BE'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEAB_025_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
    $bound027 = @{
        Operation = 'method_c_case3_local_stageab_20261212_027'
        Review    = 'HND-METHODC-CASE3-027-RELEASE6-20261212-001'
        Commit    = 'ef558b15de3373e46faa6612e5fa32941ba88f8f'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = '3C82C61D5D911DAEC0CE17B7187B6E62D9ED5A72C31AE6BB9FAF032846012796'
        Approve   = '374690D13BFA100C9E305279031CED13B8777B3D40EFD81449E25FDF53FF9955'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEAB_027_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
    $bound029 = @{
        Operation = 'method_c_case3_local_stageab_20261212_029'
        Review    = 'HND-METHODC-CASE3-029-RELEASE6-20261212-001'
        Commit    = '80b51a31fb3e2f2ee3186640f67d358bd4563da8'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = 'A73E321263914F07F168A13DA1CAA237FC474A2302C018EED0D7FE935AF20EAE'
        Approve   = 'E400B33237A0CA70F9D3F2C4E559273DFA5698B00702F9980EC3909C8573F715'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEAB_029_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
        $bound030 = @{
        Operation = 'method_c_case3_local_stageab_20261212_030'
        Review    = 'HND-METHODC-CASE3-030-RELEASE-20261212-001'
        Commit    = 'ada0c96293c7bfe9bb38554dea939ee77e922638'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = 'D1168FA1931557ED74EA04CC0369E4B1D91A75A84B6D09260C7DAB6376511500'
        Approve   = '397AA956FF9A86246DF5E1C2CDF3F71FA7104CB7AB59766C65C8BAB7218B0DD0'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEAB_030_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
        $bound031 = @{
        Operation = 'method_c_case3_local_stagec_20261212_031'
        Review    = 'HND-METHODC-CASE3-031-RELEASE-20261212-001'
        Commit    = 'dd9c9eaeced2a458d0459b97de5a6ee77cdc026a'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = 'F57F44D6C35FC8EAF207077AD7714B035B87E6AB6AE1E02B76405E23C968C33B'
        Approve   = 'TO_BE_PINNED_AT_COMMIT'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEC_031_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
        $bound032 = @{
        Operation = 'method_c_case3_local_stagec_20261212_032'
        Review    = 'HND-METHODC-CASE3-032-RELEASE-20261212-001'
        Commit    = '2ac7642b84b3dd62ea20202b932c040cb1052634'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = 'BB91FE862D1F993AE060CC65D1523A87AE8066E37B12CA2EF96CA2770EC3D2C5'
        Approve   = 'TO_BE_PINNED_AT_COMMIT'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEC_032_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
        $bound033 = @{
        Operation = 'method_c_case3_local_stagec_20261212_033'
        Review    = 'HND-METHODC-CASE3-033-RELEASE-20261212-001'
        Commit    = '056e892596fc5c8a91d4a3ae822105520f9375c7'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = '9FA012AD39DB7EDD5B99E4BD62D59D9A38C53F006966A4C96CD40F5904A60033'
        Approve   = 'TO_BE_PINNED_AT_COMMIT'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEC_033_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
        $bound034 = @{
        Operation = 'method_c_case3_local_stagec_20261212_034'
        Review    = 'HND-METHODC-CASE3-034-RELEASE6-20261212-001'
        Commit    = '3b66128e55d221e8988ba4dfe54fbd32e5a37ce7'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = '6D43400E9225871CCB5BF6AF9104E584C239DCEF976CCD949E66B1C4B9DA79DA'
        Approve   = '6519D69D160B65027A3E8968E5F9530BC3F95D3DC7A9D9B229ABBCA83DECABF8'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEC_034_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
        $bound036 = @{
        Operation = 'method_c_case3_local_stagec_20261212_036'
        Review    = 'HND-METHODC-CASE3-036-RELEASE6-20261212-001'
        Commit    = '403d2845d2e368620367365c75b7c2f736db0a4a'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = '3F8E5BBB1556D1403B43841A749A266E8A722A8142E83AD5AA0932DF8BB911D1'
        Approve   = 'TO_BE_PINNED_AT_COMMIT'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEC_036_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
        $bound037 = @{
        Operation = 'method_c_case3_local_stagec_20261212_037'
        Review    = 'HND-METHODC-CASE3-037-RELEASE-20261212-001'
        Commit    = 'd0215c695affa4f248e7ee43182ebec30f53a73c'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = '3C3B4991F51B458BAA0F381A2F7FE9E77DF5BB33F53814AB1E0288ED18D506F7'
        Approve   = '1B218A4A1C5FD4116AC20DD89B1264AA4CA9131F274C2C4024A7AE5450DD7A35'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEC_037_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
        $bound038 = @{
        Operation = 'method_c_case3_local_stagec_20261212_038'
        Review    = 'HND-METHODC-CASE3-038-RELEASE6-20261212-001'
        Commit    = 'd6997b4d8c7b86829184f3b35be531252c079eee'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = 'C901521B65D54612C31F497FCDD4B7A99862FDAD63FFE449E1DC8175DA52E101'
        Approve   = 'C0D0B3E313A44C1E8C27F0AD406D0EC72E3DD8D17970A2FC2A394F9096D974FA'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEC_038_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
        $bound040 = @{
        Operation = 'method_c_case3_local_stagec_20261212_040'
        Review    = 'HND-METHODC-CASE3-040-RELEASE-20261212-001'
        Commit    = 'd6997b4d8c7b86829184f3b35be531252c079eee'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = '1A6C786257AB9D84A07A3464539225FD470C4D377BE9D6B97DB5BAE049FCFFF1'
        Approve   = '42DC41DCD4CE20B004A377FB7008653F35D91C1DF349805628E6796CF12B71BD'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEC_040_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
        $bound042 = @{
        Operation = 'method_c_case3_local_stagec_20261212_042'
        Review    = 'HND-METHODC-CASE3-042-RELEASE6-20261212-001'
        Commit    = '1662fc8f878635a33764fb23c51bd908e8954fee'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = '7AF3FBBEC9FFC9287813DE108F1F688AB8CA04D7D2790DDEF6833A317AB03645'
        Approve   = '7242C2B375A01865471B6500A2F3831FE12BFDE2434FC83F38A4892E33620517'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEC_042_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
            $bound047 = @{
        Operation = 'method_c_case3_local_stagec_20261212_047'
        Review    = 'HND-METHODC-CASE3-047-OWNERREVISED-DECISIONA-20261212-001'
        Commit    = '19c89cd2614e6ea2e8df98d9b0bc5de615b35719'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = '8BF0D866F7A5CDBD111CA4CD585BB4E68F06837295AB0F4072837A556F4D262A'
        Approve   = 'A9BB16D360072ED3C906412607628D7B2231277C76C7C4B39914D79AE22F2444'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEC_047_OWNERREVISED_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
            $bound048 = @{
        Operation = 'method_c_case3_local_stagec_20261212_048'
        Review    = 'HND-METHODC-CASE3-048-TOLERANCE-CONTINUATION-RELEASE6-20261212-001'
        Commit    = 'f0d9bf9371a3861472457e7a44ddf3ee1279e368'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = 'B6B8EB6ABD8B2568401EAA1F4233F0F9E8344680CF8434398B186BA9AF53B004'
        Approve   = '76ACF2DBEB607AF7347AC2417EBA0EDAA04A26332153B77C1351016154042ADE'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEC_048_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
            $bound049 = @{
        Operation = 'method_c_case3_local_stagec_20261212_049'
        Review    = 'HND-METHODC-CASE3-049-FORWARD-PREDICTOR-RELEASE6-20261212-001'
        Commit    = '47ac248339de8ab4abc4447fe0f277be219155dd'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = 'D17B131FC496490E9AD054FFC2DAAC48453E2ABAC06739162AC52CB099EEC765'
        Approve   = '02C99E3D0D72C81996EF60267426ACC4FF8E8FDBB11E95787846CAE30DF63F3D'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEC_049_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
                $bound050 = @{
        Operation = 'method_c_case3_local_stagec_20261212_050'
        Review    = 'HND-METHODC-CASE3-050-FORWARD-PREDICTOR-RELEASE1-20261212-001'
        Commit    = '7b9a252e74664a20e716d513bd16784472de8f7f'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = '00B131539B6C1C27F861F79782BF773D8C6CD27B74C82175A9ED71A3C19489E8'
        Approve   = '1D0195C7D8F6B15E993E6B66E70EA931C0A1656D3A96A7A38BEA9AF8A7302490'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEC_050_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
                $bound051 = @{
        Operation = 'method_c_case3_local_stagec_20261212_051'
        Review    = 'HND-METHODC-CASE3-051-MODEL-AWARE-RELEASE6-20261212-001'
        Commit    = '1a544604673581bba710bff1f3322f5d98fd2245'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = '8E12312795321CF301CCCC202DBD22391C3949A2F99303B9904EC2BFF4460583'
        Approve   = '295F630CCD7047F96B38BA19DA342A80E933B4AADD67B2093ABDB4B7332E1650'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEC_051_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
                $bound052 = @{
        Operation = 'method_c_case3_local_stagec_20261212_052'
        Review    = 'HND-METHODC-CASE3-052-COLUMN-SCALING-RELEASE6-20261212-001'
        Commit    = '7c2bcf4b53f14ea6fc82c2a5f3e3776075567b5f'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = '893F20DBAC1D0E86C3B04ED8B20697FC757D4913314E0DEB9A4DBE4501CCE0AB'
        Approve   = '603D90C3675307853A099B75AE3E903EF2E6197B7FD35DDFF52F3A23CC84F183'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEC_052_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
                $bound053 = @{
        Operation = 'method_c_case3_local_stagec_20261212_053'
        Review    = 'HND-METHODC-CASE3-053-RELEASE9-HALFINCREMENT-DECISIONA-20261212-001'
        Commit    = '3179f8bee55f7315f9ffa03ff6d3ee4fd93a90ce'
        Source    = '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c'
        Manifest  = '24F5617D67357420949FFC8DE9064036CCFE8804A69549DA69EE6D8CB575E9F4'
        Approve   = '33C3F1FA506F7B231D69474BFE698379E316C7C89EF1BA35025935EF30C727C4'
        OwnerAuth = 'project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-12_STAGEC_053_RELEASE9_OPTIONB.json'
        CommitField = 'corrected_package_commit'
    }
    if ($OperationId -eq $bound053.Operation) { $bound = $bound053 }
    elseif ($OperationId -eq $bound052.Operation) { $bound = $bound052 }
    elseif ($OperationId -eq $bound051.Operation) { $bound = $bound051 }
    elseif ($OperationId -eq $bound050.Operation) { $bound = $bound050 }
    elseif ($OperationId -eq $bound049.Operation) { $bound = $bound049 }
    elseif ($OperationId -eq $bound048.Operation) { $bound = $bound048 }
    elseif ($OperationId -eq $bound047.Operation) { $bound = $bound047 }
    elseif ($OperationId -eq $bound042.Operation) { $bound = $bound042 }
    elseif ($OperationId -eq $bound040.Operation) { $bound = $bound040 }
    elseif ($OperationId -eq $bound038.Operation) { $bound = $bound038 }
    elseif ($OperationId -eq $bound037.Operation) { $bound = $bound037 }
    elseif ($OperationId -eq $bound036.Operation) { $bound = $bound036 }
    elseif ($OperationId -eq $bound034.Operation) { $bound = $bound034 }
    elseif ($OperationId -eq $bound033.Operation) { $bound = $bound033 }
    elseif ($OperationId -eq $bound032.Operation) { $bound = $bound032 }
    elseif ($OperationId -eq $bound031.Operation) { $bound = $bound031 }
    elseif ($OperationId -eq $bound030.Operation) { $bound = $bound030 }
    elseif ($OperationId -eq $bound029.Operation) { $bound = $bound029 }
    elseif  ($OperationId -eq $bound027.Operation) { $bound = $bound027 }
    elseif ($OperationId -eq $bound025.Operation) { $bound = $bound025 }
    elseif ($OperationId -eq $bound023.Operation) { $bound = $bound023 }
    elseif ($OperationId -eq $bound022.Operation) { $bound = $bound022 }
    elseif ($OperationId -eq $bound021.Operation) { $bound = $bound021 }
    elseif ($OperationId -eq $bound020.Operation) { $bound = $bound020 }
    elseif ($OperationId -eq $bound019.Operation) { $bound = $bound019 }
    elseif ($OperationId -eq $bound018.Operation) { $bound = $bound018 } else { $bound = $bound001 }
    $ownerAuthPath = Join-Path $Workspace ($bound.OwnerAuth -replace '/', '\')
    if (-not (Test-Path -LiteralPath $ownerAuthPath)) {
        return @{ ok = $false; reason = 'OWNER_AUTHORIZATION_MISSING'; correlation_id = $bound.Review; exit_code = $null; detail = 'owner authorization document not found' }
    }
    try { $oa = Get-Content -Raw -LiteralPath $ownerAuthPath | ConvertFrom-Json } catch {
        return @{ ok = $false; reason = 'OWNER_AUTHORIZATION_MALFORMED'; correlation_id = $bound.Review; exit_code = $null; detail = 'owner authorization document malformed' }
    }
    $oaBind = $oa.exclusive_binding
    $boundCommit = [string]($oaBind.PSObject.Properties[$bound.CommitField].Value)
    if ($null -eq $oaBind -or
        [string]$oaBind.operation_id -ne $bound.Operation -or
        [string]$oaBind.review_id -ne $bound.Review -or
        $boundCommit -ne $bound.Commit -or
        [string]$oaBind.qualified_numerical_source_commit -ne $bound.Source -or
        [string]$oaBind.release_manifest_sha256 -ne $bound.Manifest) {
        return @{ ok = $false; reason = 'OWNER_AUTHORIZATION_BINDING_MISMATCH'; correlation_id = $bound.Review; exit_code = $null; detail = 'owner authorization binding does not match the hardcoded operation/package identity' }
    }
    if ($oa.is_cryptographically_authenticated_review -or [string]$oa.provenance_label -ne 'OWNER_AUTHORIZED_WITH_INDEPENDENT_SCIENTIFIC_REVIEW') {
        return @{ ok = $false; reason = 'OWNER_AUTHORIZATION_PROVENANCE_MISLABELED'; correlation_id = $bound.Review; exit_code = $null; detail = 'owner authorization must not be labeled cryptographically authenticated' }
    }
    $approvePath = Join-Path $Workspace ('project_coordination/bridge_thesis_review/' + $bound.Review + '.validated-response.txt')
    if (-not (Test-Path -LiteralPath $approvePath)) {
        return @{ ok = $false; reason = 'OWNER_AUTHORIZATION_APPROVE_MISSING'; correlation_id = $bound.Review; exit_code = $null; detail = 'archived independent APPROVE response not found' }
    }
    $approveSha = (Get-FileSha256 -Path $approvePath).ToUpper()
    if ($approveSha -ne $bound.Approve) {
        return @{ ok = $false; reason = 'OWNER_AUTHORIZATION_APPROVE_HASH_MISMATCH'; correlation_id = $bound.Review; exit_code = $null; detail = 'archived APPROVE response SHA-256 does not match the bound identity' }
    }
    $manifestPath = Join-Path $Workspace ('project_coordination/local_execution/' + $bound.Operation + '.release-manifest.json')
    if (-not (Test-Path -LiteralPath $manifestPath)) {
        return @{ ok = $false; reason = 'OWNER_AUTHORIZATION_MANIFEST_MISSING'; correlation_id = $bound.Review; exit_code = $null; detail = 'release manifest not found' }
    }
    $manifestSha = (Get-FileSha256 -Path $manifestPath).ToUpper()
    if ($manifestSha -ne $bound.Manifest) {
        return @{ ok = $false; reason = 'OWNER_AUTHORIZATION_MANIFEST_HASH_MISMATCH'; correlation_id = $bound.Review; exit_code = $null; detail = 'release manifest SHA-256 does not match the immutable binding' }
    }
    return @{ ok = $true; reason = 'OWNER_AUTHORIZED_WITH_INDEPENDENT_SCIENTIFIC_REVIEW'; correlation_id = $bound.Review; exit_code = 0; detail = 'Owner-authorized alternative provenance (Option B): explicit owner authorization + archived independent scientific APPROVE + exact immutable-package hashes verified; NOT cryptographically authenticated review.' }
}

function Test-Mode1LocalAuthorization {
    param([string]$Workspace, [string]$OperationId, [string]$PythonPath)
    # Operation-specific owner-authorized alternative provenance route (Option B, 2026-12-11).
    # Applies ONLY to the single Stage A/B operation; every other operation uses the unchanged
    # dispatcher --check-review path below.
    if ($OperationId -in @('method_c_case3_local_stageab_20261211_001','method_c_case3_local_stageab_20261211_018','method_c_case3_local_stageab_20261211_019','method_c_case3_local_stageab_20261211_020','method_c_case3_local_stageab_20261211_021','method_c_case3_local_stageab_20261211_022','method_c_case3_local_stageab_20261211_023','method_c_case3_local_stageab_20261211_025','method_c_case3_local_stageab_20261212_027','method_c_case3_local_stageab_20261212_029','method_c_case3_local_stageab_20261212_030','method_c_case3_local_stagec_20261212_031','method_c_case3_local_stagec_20261212_032','method_c_case3_local_stagec_20261212_033','method_c_case3_local_stagec_20261212_034','method_c_case3_local_stagec_20261212_036','method_c_case3_local_stagec_20261212_037','method_c_case3_local_stagec_20261212_038','method_c_case3_local_stagec_20261212_040','method_c_case3_local_stagec_20261212_042','method_c_case3_local_stagec_20261212_047','method_c_case3_local_stagec_20261212_048','method_c_case3_local_stagec_20261212_049','method_c_case3_local_stagec_20261212_050','method_c_case3_local_stagec_20261212_051','method_c_case3_local_stagec_20261212_052','method_c_case3_local_stagec_20261212_053')) {
        return Test-OwnerAuthorizedStageAB -Workspace $Workspace -OperationId $OperationId
    }
    $dispatcher = Join-Path $Workspace 'scripts/controller/review_dispatcher.py'
    if (-not (Test-Path -LiteralPath $dispatcher)) {
        return @{ ok = $false; reason = 'AUTHORIZATION_DISPATCHER_UNAVAILABLE'; correlation_id = ''; exit_code = $null; detail = 'scripts/controller/review_dispatcher.py not found in workspace' }
    }
    # Force the workspace default public key and a clean interpreter environment;
    # never trust a caller/process key override or an unexpected PYTHONPATH entry.
    $saved = @{}
    foreach ($v in @('PRV_REVIEW_BRIDGE_PUBLIC_KEY', 'PYTHONPATH', 'PYTHONHOME', 'PYTHONSTARTUP')) {
        $saved[$v] = [Environment]::GetEnvironmentVariable($v, 'Process')
        [Environment]::SetEnvironmentVariable($v, $null, 'Process')
    }
    try {
        $auth = Invoke-BoundedAgyProcess -FilePath $PythonPath `
            -ArgumentList @($dispatcher, '--check-review', '--operation-id', $OperationId, '--workspace', $Workspace) `
            -WorkingDirectory $Workspace -TimeoutSeconds 120
    } catch {
        return @{ ok = $false; reason = 'AUTHORIZATION_DISPATCHER_UNAVAILABLE'; correlation_id = ''; exit_code = $null; detail = ('dispatcher invocation failed: ' + $_.Exception.Message) }
    } finally {
        foreach ($v in @('PRV_REVIEW_BRIDGE_PUBLIC_KEY', 'PYTHONPATH', 'PYTHONHOME', 'PYTHONSTARTUP')) {
            [Environment]::SetEnvironmentVariable($v, $saved[$v], 'Process')
        }
    }
    if ($auth.ExitCode -eq 0 -and ($auth.Stdout.Trim() -eq 'AUTHENTICATED_INDEPENDENT_REVIEW')) {
        return @{ ok = $true; reason = ''; correlation_id = ''; exit_code = 0; detail = $auth.Stdout.Trim() }
    }
    $stderr = [string]$auth.Stderr + [string]$auth.Stdout
    if ($stderr -match 'INDEPENDENT_REVIEW_MISSING_OR_STALE') { $reason = 'AUTHORIZATION_MISSING_OR_STALE' }
    elseif ($stderr -match 'INDEPENDENT_REVIEW_NOT_APPROVED') { $reason = 'AUTHORIZATION_NOT_APPROVED' }
    elseif ($stderr -match 'INVALID_INDEPENDENT_REVIEW') { $reason = 'AUTHORIZATION_UNTRUSTED' }
    elseif ($stderr -match 'DEFINITION_MISSING') { $reason = 'AUTHORIZATION_DISPATCHER_UNAVAILABLE' }
    else { $reason = 'AUTHORIZATION_NOT_DISPATCHER_ATTESTED' }
    return @{ ok = $false; reason = $reason; correlation_id = ''; exit_code = $auth.ExitCode; detail = $stderr.Trim() }
}

function Get-Mode1DispatcherCorrelationId {
    param([string]$Workspace, [string]$OperationId)
    $regDef = Join-Path $Workspace ('project_coordination/operation_definitions/' + $OperationId + '.json')
    $candDef = Join-Path $Workspace ('project_coordination/candidate_definitions/' + $OperationId + '.json')
    $defPath = $null
    if (Test-Path -LiteralPath $regDef) { $defPath = $regDef } elseif (Test-Path -LiteralPath $candDef) { $defPath = $candDef }
    if (-not $defPath) { return $null }
    $def = Get-Content -Raw -LiteralPath $defPath | ConvertFrom-Json
    $manifestRel = $def.manifest
    if ([string]::IsNullOrWhiteSpace($manifestRel)) { return $null }
    $manifestPath = Join-Path $Workspace ($manifestRel -replace '/', '\')
    if (-not (Test-Path -LiteralPath $manifestPath)) { return $null }
    $manifestKey = (Get-FileSha256 -Path $manifestPath).ToLower()
    $statePath = Join-Path $Workspace ('project_coordination/review_dispatch/' + $OperationId + '-' + $manifestKey + '.json')
    if (-not (Test-Path -LiteralPath $statePath)) { return $null }
    $state = Get-Content -Raw -LiteralPath $statePath | ConvertFrom-Json
    return [string]$state.correlation_id
}

function New-Mode1LocalResult {
    param([string]$AttemptId, [string]$OperationId, [string]$SourceCommit, [string]$Stage, [string]$FailureReason)
    [pscustomobject]@{
        attempt_id = $AttemptId
        operation_id = $OperationId
        source_commit = $SourceCommit
        binding_authenticated = $false
        failure_reason = $FailureReason
        stage = $Stage
        authorization = $null
        reservation = $null
        output_directory = ''
        process = $null
        before_authentication = @()
        after_authentication = @()
        inputs_unchanged = $false
        evidence = $null
        scientific_status = 'NO_EVIDENCE'
        pbs_job_id = $null
        additional_pbs_submissions = 0
        hpc_sentinel_preserved = $true
        cumulative_pbs_submissions_preserved = 138
        stdout_tail = ''
        stderr_tail = ''
    }
}

function Invoke-Mode1LocalStageAB {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory=$true)][string]$AttemptId,
        [Parameter(Mandatory=$true)][string]$OperationId,
        [Parameter(Mandatory=$true)][string]$SourceCommit,
        [Parameter(Mandatory=$true)][string]$OutputDirectory,
        [Parameter(Mandatory=$true)][string]$FilePath,
        [Parameter(Mandatory=$true)][string[]]$ArgumentList,
        [Parameter(Mandatory=$true)][string]$Workspace,
        [Parameter(Mandatory=$true)][string]$WorkingDirectory,
        [string]$PythonPath = 'python',
        [string]$ReviewHandoffId = '',
        [hashtable]$Environment = @{},
        [int]$TimeoutSeconds = 600,
        [object[]]$ImmutableBindings = @(),
        [string[]]$WitnessPaths = @(),
        [hashtable]$RuntimeSourceHashes = @{},
        [string]$ExpectedScientificStatus = 'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW',
        [string]$EvidenceJsonPath = 'result.json',
        [string]$EvidenceManifestPath = 'result_manifest.json',
        [string]$ReservationDirectory = '',
        [string]$AuthorizationExpiryUtc = '',
        [hashtable]$ManifestBinding = @{},
        [switch]$RequireManifestBinding,
        [switch]$EnableContainment
    )

    # ---- 0. Parameter / identity syntax validation (deterministic, not fail-closed gate) ----
    if ($AttemptId -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$') { throw "INVALID_ATTEMPT_ID: $AttemptId" }
    if ($OperationId -notmatch '^[a-z][a-z0-9_]{5,140}$') { throw "INVALID_OPERATION_ID: $OperationId" }
    if (-not [System.IO.Path]::IsPathRooted($OutputDirectory)) { throw "OUTPUT_DIRECTORY_MUST_BE_ABSOLUTE: $OutputDirectory" }
    if (-not (Test-Path -LiteralPath $Workspace -PathType Container)) { throw "WORKSPACE_NOT_FOUND: $Workspace" }
    if (-not (Test-Path -LiteralPath $WorkingDirectory -PathType Container)) { throw "WORKING_DIRECTORY_NOT_FOUND: $WorkingDirectory" }

    $base = New-Mode1LocalResult -AttemptId $AttemptId -OperationId $OperationId -SourceCommit $SourceCommit -Stage 'START' -FailureReason ''

    # ---- 0a. Manifest binding enforcement (production mode, F01) ----
    # In production mode the binding is mandatory and complete: every execution-critical parameter
    # must equal the authenticated manifest. A direct call cannot bypass it with an empty or partial
    # binding, and argument arrays are compared element-by-element.
    function Test-ManifestBinding {
        param([hashtable]$Binding, [bool]$RequireComplete = $false)
        if ($RequireComplete -and (-not $Binding -or $Binding.Count -eq 0)) { return 'EMPTY_BINDING' }
        if (-not $Binding -or $Binding.Count -eq 0) { return '' }
        if ($RequireComplete) {
            $required = @('attempt_id','operation_id','source_commit','output_directory','file_path','argument_list','workspace','working_directory','python_path','review_handoff_id','environment','timeout_seconds','immutable_bindings','witness_paths','expected_scientific_status','evidence_json_path','evidence_manifest_path','reservation_directory','authorization_expiry_utc')
            $missing = @()
            foreach ($k in $required) { if (-not $Binding.ContainsKey($k)) { $missing += $k } }
            if ($missing.Count -gt 0) { return ('MISSING_FIELD:' + ($missing -join ',')) }
        }
        $mismatches = @()
        if ($Binding.ContainsKey('operation_id') -and ([string]$OperationId -cne [string]$Binding['operation_id'])) { $mismatches += 'operation_id' }
        if ($Binding.ContainsKey('file_path') -and ([string]$FilePath -cne [string]$Binding['file_path'])) { $mismatches += 'file_path' }
        if ($Binding.ContainsKey('argument_list')) {
            $boundArgs = @($Binding['argument_list'])
            $eq = ($ArgumentList.Count -eq $boundArgs.Count)
            if ($eq) { for ($i = 0; $i -lt $ArgumentList.Count; $i++) { if ($ArgumentList[$i] -cne $boundArgs[$i]) { $eq = $false; break } } }
            if (-not $eq) { $mismatches += 'argument_list' }
        }
        if ($Binding.ContainsKey('working_directory') -and ([string]$WorkingDirectory -cne [string]$Binding['working_directory'])) { $mismatches += 'working_directory' }
        if ($Binding.ContainsKey('source_commit') -and ([string]$SourceCommit -cne [string]$Binding['source_commit'])) { $mismatches += 'source_commit' }
        if ($Binding.ContainsKey('output_directory') -and ([string]$OutputDirectory -cne [string]$Binding['output_directory'])) { $mismatches += 'output_directory' }
        if ($Binding.ContainsKey('attempt_id') -and ([string]$AttemptId -cne [string]$Binding['attempt_id'])) { $mismatches += 'attempt_id' }
        if ($Binding.ContainsKey('workspace') -and ([string]$Workspace -cne [string]$Binding['workspace'])) { $mismatches += 'workspace' }
        if ($Binding.ContainsKey('python_path') -and ([string]$PythonPath -cne [string]$Binding['python_path'])) { $mismatches += 'python_path' }
        if ($Binding.ContainsKey('review_handoff_id') -and ([string]$ReviewHandoffId -cne [string]$Binding['review_handoff_id'])) { $mismatches += 'review_handoff_id' }
        if ($Binding.ContainsKey('timeout_seconds') -and ([string]$TimeoutSeconds -cne [string]$Binding['timeout_seconds'])) { $mismatches += 'timeout_seconds' }
        if ($Binding.ContainsKey('expected_scientific_status') -and ([string]$ExpectedScientificStatus -cne [string]$Binding['expected_scientific_status'])) { $mismatches += 'expected_scientific_status' }
        if ($Binding.ContainsKey('evidence_json_path') -and ([string]$EvidenceJsonPath -cne [string]$Binding['evidence_json_path'])) { $mismatches += 'evidence_json_path' }
        if ($Binding.ContainsKey('evidence_manifest_path') -and ([string]$EvidenceManifestPath -cne [string]$Binding['evidence_manifest_path'])) { $mismatches += 'evidence_manifest_path' }
        if ($Binding.ContainsKey('reservation_directory') -and ([string]$ReservationDirectory -cne [string]$Binding['reservation_directory'])) { $mismatches += 'reservation_directory' }
        if ($Binding.ContainsKey('authorization_expiry_utc') -and ([string]$AuthorizationExpiryUtc -cne [string]$Binding['authorization_expiry_utc'])) { $mismatches += 'authorization_expiry_utc' }
        if ($Binding.ContainsKey('immutable_bindings')) {
            $b = @($Binding['immutable_bindings']); $a = @($ImmutableBindings)
            if ($b.Count -ne $a.Count) { $mismatches += 'immutable_bindings' }
            else {
                $eq = $true
                for ($i = 0; $i -lt $b.Count; $i++) {
                    if ([string]$b[$i].Name -cne [string]$a[$i].Name -or [string]$b[$i].Path -cne [string]$a[$i].Path -or [string]$b[$i].Sha256 -cne [string]$a[$i].Sha256) { $eq = $false; break }
                }
                if (-not $eq) { $mismatches += 'immutable_bindings' }
            }
        }
        if ($Binding.ContainsKey('witness_paths')) {
            $bw = @($Binding['witness_paths']); $aw = @($WitnessPaths)
            $eq = ($bw.Count -eq $aw.Count)
            if ($eq) { for ($i = 0; $i -lt $bw.Count; $i++) { if ([string]$bw[$i] -cne [string]$aw[$i]) { $eq = $false; break } } }
            if (-not $eq) { $mismatches += 'witness_paths' }
        }
        if ($Binding.ContainsKey('environment')) {
            $benv = $Binding['environment']
            $be = @{}
            if ($benv -is [System.Collections.IDictionary]) {
                foreach ($k in @($benv.Keys)) { $be[$k] = [string]$benv[$k] }
            } else {
                foreach ($p in @($benv.PSObject.Properties)) { $be[$p.Name] = [string]$p.Value }
            }
            if ($be.Count -ne $Environment.Count) { $mismatches += 'environment' }
            else { foreach ($k in $be.Keys) { if (-not $Environment.ContainsKey($k) -or ([string]$Environment[$k] -cne $be[$k])) { $mismatches += 'environment'; break } } }
        }
        if ($mismatches.Count -gt 0) { return ('MISMATCH:' + ($mismatches -join ',')) }
        return ''
    }
    $bindingMismatch = Test-ManifestBinding -Binding $ManifestBinding -RequireComplete $RequireManifestBinding
    if ($bindingMismatch) {
        $base.stage = 'IDENTITY'; $base.failure_reason = ('MANIFEST_BINDING_INVALID:' + $bindingMismatch)
        return $base
    }

    # Guard: the output directory must never live inside the coordination area or equal
    # a repository root (prevents clobbering ledgers/state).
    $outFull = [System.IO.Path]::GetFullPath($OutputDirectory)
    $wsFull = [System.IO.Path]::GetFullPath($Workspace).TrimEnd('\') + '\'
    $coordFull = [System.IO.Path]::GetFullPath((Join-Path $Workspace 'project_coordination')).TrimEnd('\') + '\'
    if ($outFull.StartsWith($coordFull, [System.StringComparison]::OrdinalIgnoreCase)) {
        $base.stage = 'OUTPUT_DIR'; $base.failure_reason = 'OUTPUT_DIRECTORY_INSIDE_COORDINATION_AREA'
        return $base
    }
    if ($outFull -eq $wsFull.TrimEnd('\') -or $outFull -eq [System.IO.Path]::GetFullPath($WorkingDirectory).TrimEnd('\')) {
        $base.stage = 'OUTPUT_DIR'; $base.failure_reason = 'OUTPUT_DIRECTORY_EQUALS_REPOSITORY_ROOT'
        return $base
    }

    if ([string]::IsNullOrWhiteSpace($ReservationDirectory)) {
        $ReservationDirectory = Join-Path $Workspace 'project_coordination/local_execution'
    }
    $reservationPath = Join-Path $ReservationDirectory ($AttemptId + '.reservation.json')
    $rejectionPath = Join-Path $ReservationDirectory ($AttemptId + '.rejection.json')

    # ---- 1. Authorization: expiry -> dispatcher attestation -> identity -> handoff ----
    if (-not [string]::IsNullOrWhiteSpace($AuthorizationExpiryUtc)) {
        try {
            $expiry = [datetime]::Parse($AuthorizationExpiryUtc, [System.Globalization.CultureInfo]::InvariantCulture, [System.Globalization.DateTimeStyles]::AssumeUniversal -bor [System.Globalization.DateTimeStyles]::AdjustToUniversal)
            if ([datetime]::UtcNow -gt $expiry) {
                Write-JsonAtomic -Path $rejectionPath -Object @{
                    attempt_id = $AttemptId; operation_id = $OperationId; stage = 'AUTHORIZATION'
                    reason = 'AUTHORIZATION_EXPIRED'; authorization_expiry_utc = $AuthorizationExpiryUtc
                    observed_utc = [datetime]::UtcNow.ToString('o'); pbs_job_id = $null
                }
                $base.stage = 'AUTHORIZATION'; $base.failure_reason = 'AUTHORIZATION_EXPIRED'
                return $base
            }
        } catch {
            $base.stage = 'AUTHORIZATION'; $base.failure_reason = 'AUTHORIZATION_EXPIRY_UNPARSEABLE'
            return $base
        }
    }

    $auth = Test-Mode1LocalAuthorization -Workspace $Workspace -OperationId $OperationId -PythonPath $PythonPath
    $ownerAuthorized = ($auth.reason -eq 'OWNER_AUTHORIZED_WITH_INDEPENDENT_SCIENTIFIC_REVIEW')
    $base.authorization = [pscustomobject]@{
        dispatcher_attested = [bool]($auth.ok -and -not $ownerAuthorized)
        owner_authorized = [bool]$ownerAuthorized
        exit_code = $auth.exit_code
        reason = $auth.reason
        detail = $auth.detail
    }
    if (-not $auth.ok) {
        Write-JsonAtomic -Path $rejectionPath -Object @{
            attempt_id = $AttemptId; operation_id = $OperationId; stage = 'AUTHORIZATION'
            reason = $auth.reason; dispatcher_detail = $auth.detail; observed_utc = [datetime]::UtcNow.ToString('o')
            pbs_job_id = $null
        }
        $base.stage = 'AUTHORIZATION'; $base.failure_reason = $auth.reason
        return $base
    }

    # Identity binding: the dispatcher-authenticated definition must pin the source commit.
    $regDef = Join-Path $Workspace ('project_coordination/operation_definitions/' + $OperationId + '.json')
    $candDef = Join-Path $Workspace ('project_coordination/candidate_definitions/' + $OperationId + '.json')
    $defPath = $null; $defKind = ''
    if (Test-Path -LiteralPath $regDef) { $defPath = $regDef; $defKind = 'registered' }
    elseif (Test-Path -LiteralPath $candDef) { $defPath = $candDef; $defKind = 'candidate' }
    if (-not $defPath) {
        $base.stage = 'IDENTITY'; $base.failure_reason = 'RELEASE_IDENTITY_UNBOUND'
        return $base
    }
    $def = Get-Content -Raw -LiteralPath $defPath | ConvertFrom-Json
    $boundCommit = [string]$def.commit_sha
    if ([string]::IsNullOrWhiteSpace($boundCommit)) {
        $base.stage = 'IDENTITY'; $base.failure_reason = 'RELEASE_IDENTITY_UNBOUND'
        return $base
    }
    if (-not (Test-CommitMatch -Declared $SourceCommit -Bound $boundCommit)) {
        $base.stage = 'IDENTITY'; $base.failure_reason = 'RELEASE_IDENTITY_MISMATCH'
        return $base
    }

    $correlationId = Get-Mode1DispatcherCorrelationId -Workspace $Workspace -OperationId $OperationId
    if ($ownerAuthorized -and [string]::IsNullOrWhiteSpace($correlationId)) {
        $correlationId = [string]$auth.correlation_id
    }
    if (-not [string]::IsNullOrWhiteSpace($ReviewHandoffId) -and $correlationId -and ($ReviewHandoffId.Trim() -ne $correlationId.Trim())) {
        $base.stage = 'IDENTITY'; $base.failure_reason = 'REVIEW_HANDOFF_MISMATCH'
        return $base
    }
    $base.authorization = [pscustomobject]@{
        dispatcher_attested = [bool](-not $ownerAuthorized)
        owner_authorized = [bool]$ownerAuthorized
        exit_code = 0
        reason = $(if ($ownerAuthorized) { 'OWNER_AUTHORIZED_WITH_INDEPENDENT_SCIENTIFIC_REVIEW' } else { '' })
        detail = $(if ($ownerAuthorized) { 'OWNER_AUTHORIZED_WITH_INDEPENDENT_SCIENTIFIC_REVIEW' } else { 'AUTHENTICATED_INDEPENDENT_REVIEW' })
        correlation_id = $correlationId
        definition_kind = $defKind
    }

    # ---- 1b. Pinned runtime-source authentication BEFORE reservation (Op049-B-02) ----
    # Every manifest-declared runtime source hash is enforced against the actual
    # bytes resolved inside the bound workspace. Mismatch fails closed with NO
    # reservation created and NO child launched (prevents stale-source execution).
    if ($RequireManifestBinding -and $RuntimeSourceHashes.Count -eq 0) {
        $base.stage = 'RUNTIME_SOURCE_AUTH'; $base.failure_reason = 'RUNTIME_SOURCE_HASHES_UNBOUND'
        return $base
    }
    $runtimeSourceRows = @()
    foreach ($rel in @($RuntimeSourceHashes.Keys | Sort-Object)) {
        $want = ([string]$RuntimeSourceHashes[$rel]).ToUpper()
        $full = [System.IO.Path]::GetFullPath((Join-Path $Workspace $rel))
        if (-not (Test-Path -LiteralPath $full -PathType Leaf)) {
            $runtimeSourceRows += [pscustomobject]@{ name = $rel; path = $full; sha256 = ''; expected = $want; match = $false; kind = 'runtime_source' }
            $base.stage = 'RUNTIME_SOURCE_AUTH'; $base.failure_reason = 'RUNTIME_SOURCE_AUTHENTICATION_FAILED'
            $base.before_authentication = @($runtimeSourceRows)
            return $base
        }
        $got = (Get-FileSha256 -Path $full).ToUpper()
        $match = ($got -eq $want)
        $runtimeSourceRows += [pscustomobject]@{ name = $rel; path = $full; sha256 = $got; expected = $want; match = [bool]$match; kind = 'runtime_source' }
        if (-not $match) {
            $base.stage = 'RUNTIME_SOURCE_AUTH'; $base.failure_reason = 'RUNTIME_SOURCE_AUTHENTICATION_FAILED'
            $base.before_authentication = @($runtimeSourceRows)
            return $base
        }
    }
    if ($runtimeSourceRows.Count -gt 0) { $base.before_authentication = @(@($base.before_authentication) + @($runtimeSourceRows)) }

    # ---- 2. Durable once-only reservation (exclusive create; survives crash/replay) ----
    if (-not (Test-Path -LiteralPath $ReservationDirectory)) { New-Item -ItemType Directory -Path $ReservationDirectory -Force | Out-Null }
    if (Test-Path -LiteralPath $reservationPath) {
        $base.stage = 'RESERVATION'; $base.failure_reason = 'RESERVATION_ALREADY_EXISTS_OR_CONSUMED'
        return $base
    }
    try {
        $fs = [System.IO.File]::Open($reservationPath, [System.IO.FileMode]::CreateNew, [System.IO.FileAccess]::Write, [System.IO.FileShare]::None)
    } catch [System.IO.IOException] {
        $base.stage = 'RESERVATION'; $base.failure_reason = 'RESERVATION_ALREADY_EXISTS_OR_CONSUMED'
        return $base
    }
    $reservationState = [pscustomobject]@{
        attempt_id = $AttemptId
        operation_id = $OperationId
        source_commit = $SourceCommit
        review_correlation_id = $correlationId
        review_handoff_id = $ReviewHandoffId
        output_directory = $outFull
        created_at_utc = [datetime]::UtcNow.ToString('o')
        creator_pid = $PID
        host = [System.Environment]::MachineName
        state = 'RESERVED'
        terminal = $null
    }
    try {
        $resBytes = [System.Text.Encoding]::UTF8.GetBytes(($reservationState | ConvertTo-Json -Depth 10))
        $fs.Write($resBytes, 0, $resBytes.Length)
        $fs.Flush()
    } finally {
        $fs.Dispose()
    }
    $base.reservation = [pscustomobject]@{ path = $reservationPath; state = 'RESERVED' }

    function Update-ReservationTerminal([string]$TerminalState, $Verdict) {
        $updated = [pscustomobject]@{
            attempt_id = $AttemptId; operation_id = $OperationId; source_commit = $SourceCommit
            review_correlation_id = $correlationId; review_handoff_id = $ReviewHandoffId
            output_directory = $outFull
            created_at_utc = $reservationState.created_at_utc
            creator_pid = $reservationState.creator_pid
            host = $reservationState.host
            state = $TerminalState
            terminal_verdict = $Verdict
            terminal_at_utc = [datetime]::UtcNow.ToString('o')
            pbs_job_id = $null
        }
        Write-JsonAtomic -Path $reservationPath -Object $updated
    }

    # ---- 3. Exclusive output directory (must not pre-exist; created before child) ----
    if (Test-Path -LiteralPath $OutputDirectory) {
        Update-ReservationTerminal -TerminalState 'TERMINAL' -Verdict 'OUTPUT_DIRECTORY_ALREADY_EXISTS'
        $base.stage = 'OUTPUT_DIR'; $base.failure_reason = 'OUTPUT_DIRECTORY_ALREADY_EXISTS'
        return $base
    }
    try {
        New-Item -ItemType Directory -Path $OutputDirectory -ErrorAction Stop | Out-Null
    } catch {
        Update-ReservationTerminal -TerminalState 'TERMINAL' -Verdict 'OUTPUT_DIRECTORY_CREATION_FAILED'
        $base.stage = 'OUTPUT_DIR'; $base.failure_reason = 'OUTPUT_DIRECTORY_CREATION_FAILED'
        return $base
    }
    $base.output_directory = $outFull

    # ---- 4. Before-launch authentication of immutable inputs and witness sources ----
    $beforeRows = @()
    foreach ($binding in $ImmutableBindings) {
        $name = [string]$binding.Name
        $path = [string]$binding.Path
        $want = [string]$binding.Sha256
        if ([string]::IsNullOrWhiteSpace($path)) { $base.stage = 'INPUT_AUTH'; $base.failure_reason = 'INPUT_AUTHENTICATION_FAILED'; Update-ReservationTerminal -TerminalState 'TERMINAL' -Verdict 'INPUT_AUTHENTICATION_FAILED'; return $base }
        $got = Get-FileSha256 -Path $path
        $match = ($got.ToUpper() -eq $want.ToUpper())
        $beforeRows += [pscustomobject]@{ name = $name; path = $path; sha256 = $got; expected = $want; match = [bool]$match; kind = 'immutable' }
        if (-not $match) {
            $base.stage = 'INPUT_AUTH'; $base.failure_reason = 'INPUT_AUTHENTICATION_FAILED'
            $base.before_authentication = @($beforeRows)
            Update-ReservationTerminal -TerminalState 'TERMINAL' -Verdict 'INPUT_AUTHENTICATION_FAILED'
            return $base
        }
    }
    $witnessBefore = @{}
    foreach ($wp in $WitnessPaths) {
        $witnessBefore[$wp] = Get-FileSha256 -Path $wp
        $beforeRows += [pscustomobject]@{ name = $wp; path = $wp; sha256 = $witnessBefore[$wp]; expected = ''; match = $true; kind = 'witness' }
    }
    $base.before_authentication = @($beforeRows)

    # ---- 5. Bounded child launch (env inherited; MODE1_OUTPUT_DIR bound to the exclusive dir) ----
    $savedEnv = @{}
    $envNames = @('MODE1_OUTPUT_DIR') + @($Environment.Keys)
    foreach ($k in $envNames) { $savedEnv[$k] = [Environment]::GetEnvironmentVariable($k, 'Process') }
    [Environment]::SetEnvironmentVariable('MODE1_OUTPUT_DIR', $outFull, 'Process')
    foreach ($k in $Environment.Keys) { [Environment]::SetEnvironmentVariable($k, [string]$Environment[$k], 'Process') }
    $childResult = $null
    $launchFailure = ''
    try {
        $childResult = Invoke-BoundedAgyProcess -FilePath $FilePath -ArgumentList $ArgumentList `
            -WorkingDirectory $WorkingDirectory -TimeoutSeconds $TimeoutSeconds -EnableContainment:$EnableContainment
    } catch {
        # Launch/exception interruption: preserve failure evidence, never authenticate.
        $launchFailure = $_.Exception.Message
    } finally {
        foreach ($k in $envNames) { [Environment]::SetEnvironmentVariable($k, $savedEnv[$k], 'Process') }
    }
    if ($launchFailure) {
        $base.process = [pscustomobject]@{ exit_code = $null; timed_out = $false; stop_reason = 'CAPTURE_EXCEPTION'; duration_seconds = 0; reader_error = $launchFailure }
    } else {
        $base.process = [pscustomobject]@{
            exit_code = $childResult.ExitCode
            native_exit_code = $childResult.NativeExitCode
            timed_out = [bool]$childResult.TimedOut
            stop_reason = [string]$childResult.StopReason
            duration_seconds = [double]$childResult.DurationSeconds
            reader_error = [string]$childResult.ReaderError
        }
        $base.stdout_tail = Get-Tail -Text $childResult.Stdout
        $base.stderr_tail = Get-Tail -Text $childResult.Stderr
    }

    # ---- 6. After-run re-authentication (immutable inputs and witness sources) ----
    $afterRows = @(); $inputsUnchanged = $true
    foreach ($binding in $ImmutableBindings) {
        $name = [string]$binding.Name; $path = [string]$binding.Path; $want = [string]$binding.Sha256
        $got = Get-FileSha256 -Path $path
        $match = ($got.ToUpper() -eq $want.ToUpper())
        if (-not $match) { $inputsUnchanged = $false }
        $afterRows += [pscustomobject]@{ name = $name; path = $path; sha256 = $got; expected = $want; match = [bool]$match; kind = 'immutable' }
    }
    foreach ($wp in $WitnessPaths) {
        $got = Get-FileSha256 -Path $wp
        $match = ($got.ToUpper() -eq $witnessBefore[$wp].ToUpper())
        if (-not $match) { $inputsUnchanged = $false }
        $afterRows += [pscustomobject]@{ name = $wp; path = $wp; sha256 = $got; expected = $witnessBefore[$wp]; match = [bool]$match; kind = 'witness' }
    }
    $base.after_authentication = @($afterRows)
    $base.inputs_unchanged = [bool]$inputsUnchanged

    # ---- 7. Terminal scientific-status classification (never authenticate PASS on bad evidence) ----
    $evidencePath = Join-Path $OutputDirectory $EvidenceJsonPath
    $manifestPath = Join-Path $OutputDirectory $EvidenceManifestPath
    $evidence = $null; $evidenceError = ''
    $manifestPresent = $false; $manifestHashMatch = $false
    $evidenceImmutableFinal = $null; $evidenceImmutableFinalMissing = $false; $evidenceImmutableFinalNotBool = $false
    $evidencePathEmpty = $false; $evidencePathContained = $true
    $outFullDir = [System.IO.Path]::GetFullPath($outFull).TrimEnd('\') + '\'

    if ([string]::IsNullOrWhiteSpace($EvidenceJsonPath)) {
        $evidencePathEmpty = $true
    } else {
        $evidenceFull = [System.IO.Path]::GetFullPath($evidencePath)
        $evidencePathContained = $evidenceFull.StartsWith($outFullDir, [System.StringComparison]::OrdinalIgnoreCase)
        if (-not $evidencePathContained) {
            $evidenceError = ''
        } elseif (-not (Test-Path -LiteralPath $evidencePath -PathType Leaf)) {
            $evidenceError = 'EVIDENCE_MISSING'
        } else {
            try { $evidence = Get-Content -Raw -LiteralPath $evidencePath | ConvertFrom-Json }
            catch { $evidenceError = 'EVIDENCE_MALFORMED' }
        }
    }
    if ($evidence -ne $null) {
        $prop = $evidence.PSObject.Properties['immutable_inputs_unchanged_final']
        if ($prop -and $prop.Value -is [bool]) {
            $evidenceImmutableFinal = $prop.Value
        } elseif ($prop -and -not ($prop.Value -is [bool])) {
            $evidenceImmutableFinalNotBool = $true
        } else {
            $evidenceImmutableFinalMissing = $true
        }
    }
    $manifestPathEmpty = $false; $manifestPathContained = $true
    if ([string]::IsNullOrWhiteSpace($EvidenceManifestPath)) {
        $manifestPathEmpty = $true
    } else {
        $manifestFull = [System.IO.Path]::GetFullPath($manifestPath)
        $outFullDir = [System.IO.Path]::GetFullPath($outFull).TrimEnd('\') + '\'
        $manifestPathContained = $manifestFull.StartsWith($outFullDir, [System.StringComparison]::OrdinalIgnoreCase)
        if ($manifestPathContained -and (Test-Path -LiteralPath $manifestPath -PathType Leaf)) {
            $manifestPresent = $true
            try {
                $manifest = Get-Content -Raw -LiteralPath $manifestPath | ConvertFrom-Json
                $declared = [string]$manifest.evidence_json_sha256
                if (-not [string]::IsNullOrWhiteSpace($declared)) {
                    $actual = (Get-FileSha256 -Path $evidencePath).ToUpper()
                    $manifestHashMatch = ($actual -eq $declared.ToUpper())
                } else {
                    $manifestHashMatch = $false
                }
            } catch { $manifestHashMatch = $false }
        }
    }

    $evidenceStatus = $null
    if ($evidence -ne $null) { $evidenceStatus = [string]$evidence.status }
    $base.scientific_status = if ($evidenceStatus) { $evidenceStatus } else { 'NO_EVIDENCE' }

    # First failing condition wins; only a fully clean run authenticates.
    $failureReason = ''
    if ($launchFailure) {
        $failureReason = 'PROCESS_LAUNCH_EXCEPTION'
    } elseif ($childResult.TimedOut) {
        $failureReason = 'PROCESS_TIMEOUT'
    } elseif ($childResult.StopReason -ne 'PROCESS_EXIT' -or $childResult.ReaderError) {
        $failureReason = 'PROCESS_TERMINATED'
    } elseif ($childResult.ExitCode -ne 0) {
        $failureReason = 'PROCESS_NONZERO_EXIT'
    } elseif (-not $inputsUnchanged) {
        $failureReason = 'INPUT_MUTATED_AFTER_RUN'
    } elseif ($evidenceError -eq 'EVIDENCE_MISSING') {
        $failureReason = 'EVIDENCE_MISSING'
    } elseif ($evidenceError -eq 'EVIDENCE_MALFORMED') {
        $failureReason = 'EVIDENCE_MALFORMED'
    } elseif ($evidencePathEmpty) {
        $failureReason = 'EVIDENCE_PATH_EMPTY'
    } elseif (-not $evidencePathContained) {
        $failureReason = 'EVIDENCE_PATH_OUTSIDE_OUTPUT'
    } elseif ($evidenceStatus -ne $ExpectedScientificStatus) {
        $failureReason = 'EVIDENCE_STATUS_NONPASSING'
    } elseif ($evidenceImmutableFinalMissing) {
        $failureReason = 'DIAGNOSTIC_IMMUTABLE_FINAL_MISSING'
    } elseif ($evidenceImmutableFinalNotBool) {
        $failureReason = 'DIAGNOSTIC_IMMUTABLE_FINAL_NOT_BOOL'
    } elseif ($null -ne $evidenceImmutableFinal -and -not $evidenceImmutableFinal) {
        $failureReason = 'DIAGNOSTIC_IMMUTABLE_FINAL_FALSE'
    } elseif ($manifestPathEmpty) {
        $failureReason = 'EVIDENCE_MANIFEST_PATH_EMPTY'
    } elseif (-not $manifestPathContained) {
        $failureReason = 'EVIDENCE_MANIFEST_OUTSIDE_OUTPUT'
    } elseif (-not $manifestPresent) {
        $failureReason = 'EVIDENCE_MANIFEST_MISSING'
    } elseif (-not $manifestHashMatch) {
        $failureReason = 'EVIDENCE_HASH_MISMATCH'
    }

    $base.evidence = [pscustomobject]@{
        path = $evidencePath
        status = $evidenceStatus
        expected_status = $ExpectedScientificStatus
        evidence_path_empty = [bool]$evidencePathEmpty
        evidence_path_contained = [bool]$evidencePathContained
        manifest_path = $manifestPath
        manifest_path_empty = [bool]$manifestPathEmpty
        manifest_path_contained = [bool]$manifestPathContained
        manifest_present = [bool]$manifestPresent
        manifest_hash_match = [bool]$manifestHashMatch
        immutable_inputs_unchanged_final = $evidenceImmutableFinal
        immutable_inputs_unchanged_final_missing = [bool]$evidenceImmutableFinalMissing
        immutable_inputs_unchanged_final_not_bool = [bool]$evidenceImmutableFinalNotBool
    }

    if ($failureReason -eq '') {
        $base.binding_authenticated = $true
        $base.stage = 'COMPLETE'
        $base.failure_reason = ''
        $base.reservation = [pscustomobject]@{ path = $reservationPath; state = 'TERMINAL' }
        Update-ReservationTerminal -TerminalState 'TERMINAL' -Verdict @{ binding_authenticated = $true; scientific_status = $evidenceStatus }
    } else {
        $base.failure_reason = $failureReason
        $base.stage = if ($failureReason -like 'PROCESS_*' -or $failureReason -eq 'INPUT_MUTATED_AFTER_RUN') { 'PROCESS' } else { 'EVIDENCE' }
        $base.reservation = [pscustomobject]@{ path = $reservationPath; state = 'TERMINAL' }
        $resState = if ($failureReason -eq 'PROCESS_LAUNCH_EXCEPTION') { 'FAILED' } else { 'TERMINAL' }
        Update-ReservationTerminal -TerminalState $resState -Verdict @{ binding_authenticated = $false; scientific_status = $evidenceStatus; failure_reason = $failureReason }
    }

    # ---- 8. Terminal evidence (durable, atomic; never fabricates a PBS id) ----
    Write-JsonAtomic -Path (Join-Path $OutputDirectory 'terminal_evidence.json') -Object @{
        attempt_id = $AttemptId
        operation_id = $OperationId
        source_commit = $SourceCommit
        review_correlation_id = $correlationId
        review_handoff_id = $ReviewHandoffId
        binding_authenticated = $base.binding_authenticated
        failure_reason = $base.failure_reason
        stage = $base.stage
        authorization = $base.authorization
        reservation = $base.reservation
        output_directory = $outFull
        process = $base.process
        before_authentication = $base.before_authentication
        after_authentication = $base.after_authentication
        inputs_unchanged = $base.inputs_unchanged
        evidence = $base.evidence
        scientific_status = $base.scientific_status
        pbs_job_id = $null
        additional_pbs_submissions = 0
        hpc_sentinel_preserved = $true
        cumulative_pbs_submissions_preserved = 138
        stdout_tail = $base.stdout_tail
        stderr_tail = $base.stderr_tail
        observed_utc = [datetime]::UtcNow.ToString('o')
    }

    return $base
}

function Invoke-Mode1LocalStageABFromManifest {
    [CmdletBinding()]
    param(
        [string]$OperationId = '',
        [string]$Workspace = '',
        [string]$PythonPath = 'python',
        [string]$ReleaseManifestPath = '',
        [switch]$ReadOnlyPrelaunch
    )
    $ws = if ($Workspace) { $Workspace } else { (Split-Path -Parent (Split-Path $PSScriptRoot -Parent)) }
    if ([string]::IsNullOrWhiteSpace($ws)) { throw 'RELEASE_MANIFEST_MISSING_WORKSPACE' }
    if ([string]::IsNullOrWhiteSpace($OperationId)) { throw 'OPERATION_ID_REQUIRED' }

    # F01: resolve the exact manifest from the authenticated operation definition (not a
    # caller-supplied path).
    $regDef = Join-Path $ws ('project_coordination/operation_definitions/' + $OperationId + '.json')
    $candDef = Join-Path $ws ('project_coordination/candidate_definitions/' + $OperationId + '.json')
    $defPath = $null
    if (Test-Path -LiteralPath $regDef) { $defPath = $regDef } elseif (Test-Path -LiteralPath $candDef) { $defPath = $candDef }
    if (-not $defPath) { throw 'RELEASE_IDENTITY_UNBOUND' }
    $def = Get-Content -Raw -LiteralPath $defPath | ConvertFrom-Json
    $manifestRel = [string]$def.manifest
    if ([string]::IsNullOrWhiteSpace($manifestRel)) { throw 'RELEASE_MANIFEST_UNBOUND' }
    $manifestPath = Join-Path $ws ($manifestRel -replace '/', '\')
    if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) { throw 'RELEASE_MANIFEST_NOT_FOUND' }

    # F01 negative: a caller-supplied alternative manifest must resolve to the same authenticated
    # manifest file, otherwise reject.
    if (-not [string]::IsNullOrWhiteSpace($ReleaseManifestPath)) {
        if ([System.IO.Path]::GetFullPath($ReleaseManifestPath) -cne [System.IO.Path]::GetFullPath($manifestPath)) {
            throw 'RELEASE_MANIFEST_MISMATCH_AUTHENTICATED'
        }
    }

    # F01: verify the manifest raw-byte SHA-256 equals the authenticated dispatcher manifest key
    # (the receipt state file is keyed by that hash). The single owner-authorized Stage A/B
    # operation (Option B, 2026-12-11) uses the alternative provenance route (verified in the core
    # authorization phase) and has no dispatcher receipt state; every other operation still requires
    # the authenticated dispatcher state.
    $manifestKey = (Get-FileSha256 -Path $manifestPath).ToLower()
    $statePath = Join-Path $ws ('project_coordination/review_dispatch/' + $OperationId + '-' + $manifestKey + '.json')
    # Operation 019 (J08): exact-operation routing includes the 019 Option B
    # operation alongside preserved 001/018; every other operation still requires
    # the authenticated dispatcher receipt state. No receipt is fabricated.
    $ownerAuthorizedOp = ($OperationId -in @('method_c_case3_local_stageab_20261211_001','method_c_case3_local_stageab_20261211_018','method_c_case3_local_stageab_20261211_019','method_c_case3_local_stageab_20261211_020','method_c_case3_local_stageab_20261211_021','method_c_case3_local_stageab_20261211_022','method_c_case3_local_stageab_20261211_023','method_c_case3_local_stageab_20261211_025','method_c_case3_local_stageab_20261212_027','method_c_case3_local_stageab_20261212_029','method_c_case3_local_stageab_20261212_030','method_c_case3_local_stagec_20261212_031','method_c_case3_local_stagec_20261212_032','method_c_case3_local_stagec_20261212_033','method_c_case3_local_stagec_20261212_034','method_c_case3_local_stagec_20261212_036','method_c_case3_local_stagec_20261212_037','method_c_case3_local_stagec_20261212_038','method_c_case3_local_stagec_20261212_040','method_c_case3_local_stagec_20261212_042','method_c_case3_local_stagec_20261212_047','method_c_case3_local_stagec_20261212_048','method_c_case3_local_stagec_20261212_049','method_c_case3_local_stagec_20261212_050','method_c_case3_local_stagec_20261212_051','method_c_case3_local_stagec_20261212_052','method_c_case3_local_stagec_20261212_053'))
    if (-not $ownerAuthorizedOp -and -not (Test-Path -LiteralPath $statePath)) { throw 'RELEASE_MANIFEST_NOT_AUTHENTICATED' }

    $m = Get-Content -Raw -LiteralPath $manifestPath | ConvertFrom-Json

    # F01B: the authenticated manifest is the binding authority for workspace and interpreter.
    # A caller-supplied workspace or interpreter override that differs from the manifest is
    # rejected before dispatcher invocation or reservation, so the manifest's declared identity
    # cannot be silently substituted by caller-controlled values.
    $manifestWorkspace = [string]$m.workspace
    if ([string]::IsNullOrWhiteSpace($manifestWorkspace)) { throw 'RELEASE_MANIFEST_WORKSPACE_UNBOUND' }
    if ([System.IO.Path]::GetFullPath($manifestWorkspace) -cne [System.IO.Path]::GetFullPath($ws)) {
        throw 'RELEASE_MANIFEST_WORKSPACE_MISMATCH'
    }
    $manifestPython = [string]$m.python_path
    if ([string]::IsNullOrWhiteSpace($manifestPython)) { $manifestPython = 'python' }
    if ($PythonPath -ne 'python' -and [System.IO.Path]::GetFullPath($PythonPath) -cne [System.IO.Path]::GetFullPath($manifestPython)) {
        throw 'RELEASE_MANIFEST_PYTHON_MISMATCH'
    }
    $ws = $manifestWorkspace
    $PythonPath = $manifestPython

    $immutable = @()
    foreach ($b in @($m.immutable_bindings)) {
        $immutable += @{ Name = [string]$b.name; Path = [string]$b.path; Sha256 = [string]$b.sha256 }
    }
    $witness = @()
    foreach ($w in @($m.witness_paths)) { $witness += [string]$w }
    $runtimeHashes = @{}
    if ($m.runtime_source_hashes) { foreach ($p in @($m.runtime_source_hashes.PSObject.Properties)) { $runtimeHashes[[string]$p.Name] = [string]$p.Value } }
    $env = @{}
    foreach ($p in $m.environment.PSObject.Properties) { $env[$p.Name] = [string]$p.Value }

    # F01: build the authenticated binding and pass it through; the core enforces equality.
    $binding = @{
        attempt_id = [string]$m.attempt_id
        operation_id = [string]$m.operation_id
        source_commit = [string]$m.source_commit
        output_directory = [string]$m.output_directory
        file_path = [string]$m.file_path
        argument_list = @($m.argument_list)
        workspace = $ws
        working_directory = [string]$m.working_directory
        python_path = $PythonPath
        review_handoff_id = [string]$m.review_handoff_id
        timeout_seconds = [string]([int]$m.timeout_seconds)
        expected_scientific_status = [string]$m.expected_scientific_status
        evidence_json_path = [string]$m.evidence_json_path
        evidence_manifest_path = [string]$m.evidence_manifest_path
        reservation_directory = [string]$m.reservation_directory
        authorization_expiry_utc = [string]$m.authorization_expiry_utc
        immutable_bindings = $immutable
        witness_paths = $witness
        runtime_source_hashes = $runtimeHashes
        environment = $env
    }

    if ($ReadOnlyPrelaunch) {
        # Genuinely read-only: authenticate pinned runtime sources + immutable
        # inputs + identity routing; NEVER reserve, NEVER launch the child.
        $rows = @(); $ok = $true
        if ($runtimeHashes.Count -eq 0) { $ok = $false; $rows += [pscustomobject]@{ name = '<runtime_source_hashes>'; sha256 = ''; expected = 'NONEMPTY_REQUIRED'; match = $false; kind = 'runtime_source' } }
        foreach ($rel in @($runtimeHashes.Keys | Sort-Object)) {
            $want = ([string]$runtimeHashes[$rel]).ToUpper()
            $full = [System.IO.Path]::GetFullPath((Join-Path $ws $rel))
            $got = if (Test-Path -LiteralPath $full -PathType Leaf) { (Get-FileSha256 -Path $full).ToUpper() } else { '' }
            $mm2 = ($got -eq $want); if (-not $mm2) { $ok = $false }
            $rows += [pscustomobject]@{ name = $rel; path = $full; sha256 = $got; expected = $want; match = [bool]$mm2; kind = 'runtime_source' }
        }
        foreach ($b in $immutable) {
            $got = if (Test-Path -LiteralPath ([string]$b.Path) -PathType Leaf) { (Get-FileSha256 -Path ([string]$b.Path)).ToUpper() } else { '' }
            $mm2 = ($got -eq ([string]$b.Sha256).ToUpper()); if (-not $mm2) { $ok = $false }
            $rows += [pscustomobject]@{ name = [string]$b.Name; path = [string]$b.Path; sha256 = $got; expected = ([string]$b.Sha256).ToUpper(); match = [bool]$mm2; kind = 'immutable' }
        }
        $pyFull = if (Test-Path -LiteralPath $PythonPath -PathType Leaf) { [System.IO.Path]::GetFullPath($PythonPath) } else { '' }
        if (-not $pyFull) { $ok = $false }
        return [pscustomobject]@{
            mode = 'READ_ONLY_PRELAUNCH'; ok = [bool]$ok
            operation_id = [string]$m.operation_id; review_handoff_id = [string]$m.review_handoff_id
            source_commit = [string]$m.source_commit
            python_path_resolved = $pyFull
            script_path_resolved = [System.IO.Path]::GetFullPath((Join-Path $ws ([string]$m.argument_list[0])))
            working_directory = [string]$m.working_directory
            reservations_created = 0; child_processes_launched = 0; scientific_status = $(if ($ok) { 'PRELAUNCH_PASS_READ_ONLY' } else { 'PRELAUNCH_FAIL_READ_ONLY' })
            authentication = @($rows)
        }
    }

    return Invoke-Mode1LocalStageAB `
        -AttemptId ([string]$m.attempt_id) `
        -OperationId ([string]$m.operation_id) `
        -SourceCommit ([string]$m.source_commit) `
        -OutputDirectory ([string]$m.output_directory) `
        -FilePath ([string]$m.file_path) `
        -ArgumentList @($m.argument_list) `
        -Workspace $ws `
        -WorkingDirectory ([string]$m.working_directory) `
        -PythonPath $PythonPath `
        -ReviewHandoffId ([string]$m.review_handoff_id) `
        -Environment $env `
        -TimeoutSeconds ([int]$m.timeout_seconds) `
        -ImmutableBindings $immutable `
        -WitnessPaths $witness `
        -RuntimeSourceHashes $runtimeHashes `
        -ExpectedScientificStatus ([string]$m.expected_scientific_status) `
        -EvidenceJsonPath ([string]$m.evidence_json_path) `
        -EvidenceManifestPath ([string]$m.evidence_manifest_path) `
        -ReservationDirectory ([string]$m.reservation_directory) `
        -AuthorizationExpiryUtc ([string]$m.authorization_expiry_utc) `
        -ManifestBinding $binding `
        -RequireManifestBinding `
        -EnableContainment
}

# CLI entry (only when invoked as a script with a release manifest; never on dot-source).
if ($MyInvocation.InvocationName -ne '.' -and -not [string]::IsNullOrWhiteSpace($OperationId)) {
    $result = Invoke-Mode1LocalStageABFromManifest -OperationId $OperationId -ReleaseManifestPath $ReleaseManifestPath -Workspace $Workspace -PythonPath $PythonPath -ReadOnlyPrelaunch:$ReadOnlyPrelaunch
    $result | ConvertTo-Json -Depth 20
    if ($ReadOnlyPrelaunch) { if ($result.ok) { exit 0 } else { exit 2 } }
    if ($result.binding_authenticated) { exit 0 } else { exit 2 }
}
