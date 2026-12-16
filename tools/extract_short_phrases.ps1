$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$source = Join-Path $root 'xingbao.cizu.dict.yaml'
$target = Join-Path $root 'xingbao.jianpin.dict.yaml'
$entries = [System.Collections.Generic.List[string]]::new()

foreach ($line in [System.IO.File]::ReadLines($source)) {
    if ($line -notmatch '^([^#\s][^\t]*)\t([a-z]+)(?:\t|$)') { continue }

    $text = $Matches[1]
    $code = $Matches[2]
    if ($text -match '^[\p{IsCJKUnifiedIdeographs}]{3,}$' -and $code.Length -eq $text.Length) {
        $entries.Add("$text`t$code")
    }
}

$header = @(
    '# Rime dictionary'
    '# encoding: utf-8'
    '---'
    'name: xingbao.jianpin'
    'version: "2026.12.09"'
    'sort: original'
    'use_preset_vocabulary: false'
    '...'
)

[System.IO.File]::WriteAllLines($target, $header + $entries, [System.Text.UTF8Encoding]::new($false))
Write-Output "Extracted $($entries.Count) short phrases to $target"
