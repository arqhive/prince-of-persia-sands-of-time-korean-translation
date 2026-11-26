param(
    [string]$Source,
    [string]$Output,
    [string]$DolphinTool
)

$ErrorActionPreference = 'Stop'
$dataFolder = Join-Path $PSScriptRoot 'data'
$binFolder = Join-Path $PSScriptRoot 'bin'
$buffer = [byte[]]::new(8MB)
$zeros = [byte[]]::new(1MB)
$scratch = $null
$originalStream = $null
$outputStream = $null

function Transfer-Range($From, $To, [long]$Offset, [long]$Length) {
    $From.Position = $Offset
    while ($Length -gt 0) {
        $read = $From.Read($buffer, 0, [int][Math]::Min($Length, $buffer.Length))
        if ($read -eq 0) { throw '디스크 파일이 중간에서 잘렸습니다.' }
        $To.Write($buffer, 0, $read)
        $Length -= $read
    }
}

function Get-RangeHash($Stream, [long]$Offset, [long]$Length) {
    $hash = [Security.Cryptography.IncrementalHash]::CreateHash([Security.Cryptography.HashAlgorithmName]::SHA256)
    try {
        $Stream.Position = $Offset
        while ($Length -gt 0) {
            $read = $Stream.Read($buffer, 0, [int][Math]::Min($Length, $buffer.Length))
            if ($read -eq 0) { throw '디스크 파일이 중간에서 잘렸습니다.' }
            $hash.AppendData($buffer, 0, $read)
            $Length -= $read
        }
        ([BitConverter]::ToString($hash.GetHashAndReset())).Replace('-', '')
    } finally {
        $hash.Dispose()
    }
}

function Find-DolphinTool {
    if ($DolphinTool) {
        return (Get-Item -LiteralPath $DolphinTool).FullName
    }
    foreach ($relative in @(
        'bin\DolphinTool.exe',
        '..\..\..\한국어화\도구\Dolphin\2609b\DolphinTool.exe',
        '..\..\..\..\한국어화\도구\Dolphin\2609b\DolphinTool.exe',
        '..\..\..\..\..\한국어화\도구\Dolphin\2609b\DolphinTool.exe'
    )) {
        $candidate = Join-Path $PSScriptRoot $relative
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            return (Get-Item -LiteralPath $candidate).FullName
        }
    }
    $command = Get-Command DolphinTool.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($command) { return $command.Source }
    throw 'DolphinTool을 찾을 수 없습니다. Dolphin에서 RVZ를 ISO로 변환하거나 DolphinTool.exe를 패처의 bin 폴더에 넣어 주세요.'
}

function Apply-FileDelta($Entry) {
    $oldFile = Join-Path $scratch 'source.bin'
    $patchedFile = Join-Path $scratch 'patched.bin'
    $delta = Join-Path $dataFolder $Entry.delta
    $oldStream = [IO.File]::Create($oldFile)
    try {
        Transfer-Range $originalStream $oldStream $Entry.offset $Entry.size
    } finally {
        $oldStream.Dispose()
    }

    [IO.File]::Copy($delta, (Join-Path $scratch 'patch.xdelta'), $true)
    Push-Location -LiteralPath $scratch
    try {
        & (Join-Path $binFolder 'xdelta3.exe') -d -f -q -s source.bin patch.xdelta patched.bin
    } finally {
        Pop-Location
    }
    if ($LASTEXITCODE -ne 0) { throw "파일별 차분 적용에 실패했습니다 ($($Entry.path))." }
    $patchedStream = [IO.File]::OpenRead($patchedFile)
    try {
        if ($patchedStream.Length -ne $Entry.result_size -or
            (Get-RangeHash $patchedStream 0 $patchedStream.Length) -ne $Entry.result_sha256) {
            throw "패치된 파일의 검증에 실패했습니다 ($($Entry.path))."
        }
        $outputStream.Position = $Entry.offset
        Transfer-Range $patchedStream $outputStream 0 $Entry.result_size
        $remaining = $Entry.size - $Entry.result_size
        while ($remaining -gt 0) {
            $count = [int][Math]::Min($remaining, $zeros.Length)
            $outputStream.Write($zeros, 0, $count)
            $remaining -= $count
        }
    } finally {
        $patchedStream.Dispose()
    }
}

try {
    $config = Get-Content -LiteralPath (Join-Path $dataFolder 'config.txt') -Raw -Encoding UTF8 | ConvertFrom-StringData
    $entries = @(Import-Csv -LiteralPath (Join-Path $dataFolder 'manifest.txt') -Delimiter "`t" -Encoding UTF8)
    foreach ($entry in $entries) {
        $entry.offset = [long]$entry.offset
        $entry.size = [long]$entry.size
        $entry.result_size = [long]$entry.result_size
    }
    $fileTable = @($entries | Where-Object kind -eq 'fst')
    if ($fileTable.Count -ne 1) { throw '패치에 필요한 파일 목록(FST)을 읽을 수 없습니다.' }
    $manifest = @{
        game_id = $config.game_id
        revision = [byte]$config.revision
        disc_size = [long]$config.disc_size
        data_end = [long]$config.data_end
        result_sha256 = $config.result_sha256
        boot = @($entries | Where-Object kind -eq 'boot')
        files = @($entries | Where-Object kind -eq 'file')
        fst = $fileTable[0]
    }
    $supported = @('.iso', '.gcm', '.rvz', '.ciso', '.wia', '.wdf', '.gcz')
    Write-Host "페르시아의 왕자 시간의 모래 · 워헤이븐 디스크 패처 v$($config.version)"
    if (-not $Source) {
        $images = @(Get-ChildItem -LiteralPath $PSScriptRoot -File | Where-Object {
            $_.Extension -in $supported -and $_.Name -notmatch '\.nkit\.|-patched\.|Korean| \(KOR\)\.'
        })
        if ($images.Count -eq 1) { $Source = $images[0].FullName }
        else { $Source = Read-Host '북미판 Rev 1 원본 이미지의 경로를 입력하세요' }
    }
    if (-not $Source -or -not $Source.Trim()) { throw '원본 이미지가 지정되지 않았습니다.' }
    $sourceItem = Get-Item -LiteralPath $Source.Trim().Trim('"')
    if ($sourceItem.PSIsContainer) { throw '원본 디스크 이미지 파일을 지정해 주세요.' }
    $extension = $sourceItem.Extension.ToLowerInvariant()
    if ($sourceItem.Name -match '\.nkit\.') { throw 'NKit 이미지는 표준 ISO로 복원한 뒤 적용해 주세요.' }
    if ($extension -notin $supported) { throw "지원하지 않는 이미지 형식입니다 ($extension)." }
    if (-not $Output) {
        $resultExtension = if ($extension -in @('.iso', '.gcm')) { $sourceItem.Extension } else { '.iso' }
        $Output = Join-Path $sourceItem.DirectoryName ($sourceItem.BaseName + ' (KOR)' + $resultExtension)
    }
    $outputPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Output)
    $outputParent = [IO.Path]::GetDirectoryName($outputPath)
    if ([IO.Path]::GetExtension($outputPath) -notin @('.iso', '.gcm')) { throw '결과 파일 확장자는 .iso 또는 .gcm으로 지정해 주세요.' }
    if (-not [IO.Directory]::Exists($outputParent)) { throw '결과를 저장할 폴더가 없습니다.' }
    if (Test-Path -LiteralPath $outputPath) { throw "결과 경로에 파일이나 폴더가 이미 있습니다 ($outputPath)." }

    $sourceIso = $sourceItem.FullName
    $scratch = Join-Path $outputParent ('.popsot-patch-' + [Guid]::NewGuid().ToString('N'))
    [IO.Directory]::CreateDirectory($scratch) | Out-Null
    $env:TEMP = $scratch
    $env:TMP = $scratch
    $env:TMPDIR = $scratch

    if ($extension -notin @('.iso', '.gcm')) {
        Write-Host '압축된 원본을 ISO로 변환하는 중입니다.'
        $sourceIso = Join-Path $scratch 'converted.iso'
        if ($extension -eq '.rvz') {
            $converter = Find-DolphinTool
            $profile = Join-Path $scratch 'DolphinUser'
            & $converter convert -u $profile -i $sourceItem.FullName -o $sourceIso -f iso
        } else {
            $localName = 'compressed' + $extension
            $localImage = Join-Path $scratch $localName
            [IO.File]::Copy($sourceItem.FullName, $localImage)
            Push-Location -LiteralPath $scratch
            try {
                & (Join-Path $binFolder 'wit.exe') copy $localName converted.iso --iso --raw --trunc -q
            } finally {
                Pop-Location
            }
            [IO.File]::Delete($localImage)
        }
        if ($LASTEXITCODE -ne 0 -or -not [IO.File]::Exists($sourceIso)) { throw '원본을 ISO로 변환하지 못했습니다.' }
    }

    Write-Host '[1/4] 원본 디스크와 게임 파일을 확인하는 중입니다.'
    $originalStream = [IO.File]::OpenRead($sourceIso)
    if ($originalStream.Length -lt $manifest.data_end) { throw '원본 이미지가 게임 데이터 끝까지 들어 있지 않습니다.' }
    $identifier = [byte[]]::new(8)
    $read = $originalStream.Read($identifier, 0, $identifier.Length)
    $gameId = [Text.Encoding]::ASCII.GetString($identifier, 0, 6)
    if ($read -ne 8 -or $gameId -cne $manifest.game_id -or $identifier[6] -ne 0 -or $identifier[7] -ne $manifest.revision) {
        throw '북미판 페르시아의 왕자 시간의 모래 Rev 1 (GPTE41) 원본이 필요합니다.'
    }
    if ((Get-RangeHash $originalStream $manifest.fst.offset $manifest.fst.size) -ne $manifest.fst.sha256) {
        throw '원본 파일 목록(FST)이 다릅니다. 이미 패치한 이미지이거나 디스크 배치가 다른 이미지일 수 있습니다.'
    }
    foreach ($entry in @($manifest.boot) + @($manifest.files)) {
        if ((Get-RangeHash $originalStream $entry.offset $entry.size) -ne $entry.sha256) {
            throw "원본 파일 내용이 다릅니다 ($($entry.path)). 북미판 Rev 1 원본 이미지를 확인해 주세요."
        }
    }

    Write-Host '[2/4] 원본을 새 ISO로 복사하는 중입니다.'
    $stagedIso = Join-Path $scratch 'result.iso'
    $outputStream = [IO.File]::Create($stagedIso)
    Transfer-Range $originalStream $outputStream 0 ([Math]::Min($originalStream.Length, $manifest.disc_size))
    $outputStream.SetLength($manifest.disc_size)

    Write-Host '[3/4] 디스크 파일별 차분을 적용하는 중입니다.'
    foreach ($entry in @($manifest.files | Where-Object { $_.delta }) + @($manifest.fst)) {
        Write-Host "  $($entry.path)"
        Apply-FileDelta $entry
    }

    Write-Host '[4/4] 결과 ISO를 검증하는 중입니다.'
    $outputStream.Flush()
    $finalHash = Get-RangeHash $outputStream 0 $manifest.disc_size
    if ($finalHash -eq $manifest.result_sha256) {
        Write-Host '정본 ISO로 만든 워헤이븐 최종판과 SHA-256이 같습니다.'
    } else {
        foreach ($entry in @($manifest.boot) + @($manifest.files) + @($manifest.fst)) {
            $length = $entry.size
            $expectedHash = $entry.sha256
            if ($entry.delta) {
                $length = $entry.result_size
                $expectedHash = $entry.result_sha256
            }
            if ((Get-RangeHash $outputStream $entry.offset $length) -ne $expectedHash) {
                throw "결과 ISO의 파일 검증에 실패했습니다 ($($entry.path))."
            }
        }
        Write-Host '결과의 게임 파일과 부트 영역을 검증했습니다. 디스크 여유 영역이 달라 전체 SHA-256은 다릅니다.'
    }
    $outputStream.Dispose()
    $outputStream = $null
    [IO.File]::Move($stagedIso, $outputPath)
    Write-Host "완료  $outputPath" -ForegroundColor Green
} catch {
    Write-Host "패치 실패  $($_.Exception.Message)" -ForegroundColor Red
    exit 1
} finally {
    if ($null -ne $originalStream) { $originalStream.Dispose() }
    if ($null -ne $outputStream) { $outputStream.Dispose() }
    if ($scratch -and [IO.Directory]::Exists($scratch)) {
        [IO.Directory]::Delete($scratch, $true)
    }
}
