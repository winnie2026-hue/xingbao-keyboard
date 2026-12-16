param(
    [string]$Source = "xingbao.cizu.dict.yaml",
    [string]$Output = "xingbao.cizu.非日常用语候选.yaml"
)

$lines = Get-Content -Path $Source -Encoding UTF8
$rows = [System.Collections.Generic.List[object]]::new()
$charFrequency = @{}
$region = "未分区"

for ($i = 0; $i -lt $lines.Count; $i++) {
    $line = $lines[$i]
    if ($line -match '^#region\s*(.*)$') {
        $region = $Matches[1].Trim().Trim('(', ')', '（', '）')
        continue
    }
    if ($line -match '^#endregion') {
        $region = "未分区"
        continue
    }
    if (-not $line -or $line.StartsWith('#') -or -not $line.Contains("`t")) {
        continue
    }

    $fields = $line -split "`t"
    if ($fields.Count -lt 2) { continue }
    $text = $fields[0].Trim()
    $code = $fields[1].Trim()
    $rows.Add([pscustomobject]@{
        Line = $i + 1
        Text = $text
        Code = $code
        Region = $region
    })

    if ($region -eq '核心词库') {
        foreach ($character in $text.ToCharArray()) {
            if ($character -match '[\u3400-\u9FFF]') {
                $key = [string]$character
                if ($charFrequency.ContainsKey($key)) { $charFrequency[$key]++ }
                else { $charFrequency[$key] = 1 }
            }
        }
    }
}

$keep = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
[void]$keep.Add('标柴')
[void]$keep.Add('标品')

$safeRegions = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
[void]$safeRegions.Add('常用')
[void]$safeRegions.Add('高频误删词回补（2026-10-19）')
[void]$safeRegions.Add('流行')

$candidates = [System.Collections.Generic.List[object]]::new()
foreach ($row in $rows) {
    if ($keep.Contains($row.Text)) { continue }

    $reasons = [System.Collections.Generic.List[string]]::new()
    if ($row.Region -ne '核心词库' -and -not $safeRegions.Contains($row.Region)) {
        $reasons.Add("专题区域：$($row.Region)")
    }
    if ($row.Text.Length -ge 8) {
        $reasons.Add('长度不少于 8 个字符，疑似整句、模板或长专名')
    }
    if ($row.Text -match '[A-Za-z0-9]|[（）()【】\[\]，。？！,:;|]|[\uD800-\uDBFF]') {
        $reasons.Add('包含外文、数字、标点、表情或扩展字符')
    }

    if ($row.Region -eq '核心词库') {
        $rare = [System.Collections.Generic.List[string]]::new()
        foreach ($character in $row.Text.ToCharArray()) {
            $key = [string]$character
            if ($charFrequency.ContainsKey($key) -and $charFrequency[$key] -le 2) {
                if (-not $rare.Contains($key)) { $rare.Add($key) }
            }
        }
        if ($rare.Count -gt 0) {
            $reasons.Add("含核心词库中仅出现 1-2 次的汉字：$($rare -join '')")
        }
    }

    if ($reasons.Count -gt 0) {
        $candidates.Add([pscustomobject]@{
            Line = $row.Line
            Text = $row.Text
            Code = $row.Code
            Region = $row.Region
            Reasons = $reasons
        })
    }
}

function Quote-Yaml([string]$value) {
    return "'" + $value.Replace("'", "''") + "'"
}

$encoding = [System.Text.UTF8Encoding]::new($false)
$writer = [System.IO.StreamWriter]::new((Join-Path (Get-Location) $Output), $false, $encoding)
try {
    $writer.WriteLine('# 自动筛选的非日常用语候选；只供复核，不应直接整批删除。')
    $writer.WriteLine("source: $(Quote-Yaml $Source)")
    $writer.WriteLine("generated_at: '2026-12-09'")
    $writer.WriteLine("source_entries: $($rows.Count)")
    $writer.WriteLine("candidate_entries: $($candidates.Count)")
    $writer.WriteLine('criteria:')
    $writer.WriteLine("  - '文件已有的专题区域，排除流行、常用和高频误删词回补'")
    $writer.WriteLine("  - '长度不少于 8 个字符的整句、模板或长专名'")
    $writer.WriteLine("  - '含外文、数字、标点、表情或扩展字符的词面'")
    $writer.WriteLine("  - '含核心区中仅出现 1-2 次汉字的词条，作为生僻度信号'")
    $writer.WriteLine('confirmed_keep:')
    $writer.WriteLine("  - '标柴'")
    $writer.WriteLine("  - '标品'")
    $writer.WriteLine('candidates:')
    foreach ($candidate in $candidates) {
        $writer.WriteLine("  - line: $($candidate.Line)")
        $writer.WriteLine("    text: $(Quote-Yaml $candidate.Text)")
        $writer.WriteLine("    code: $(Quote-Yaml $candidate.Code)")
        $writer.WriteLine("    region: $(Quote-Yaml $candidate.Region)")
        $writer.WriteLine('    reasons:')
        foreach ($reason in $candidate.Reasons) {
            $writer.WriteLine("      - $(Quote-Yaml $reason)")
        }
    }
}
finally {
    $writer.Dispose()
}

Write-Output "source_entries=$($rows.Count)"
Write-Output "candidate_entries=$($candidates.Count)"
Write-Output "output=$Output"
