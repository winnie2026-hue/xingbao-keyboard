param(
    [string]$Source = "xingbao.cizu.dict.yaml",
    [string]$Output = "xingbao.cizu.超过四字的四码简码.yaml"
)

$items = [System.Collections.Generic.List[object]]::new()
$lineNumber = 0
foreach ($line in Get-Content -Path $Source -Encoding UTF8) {
    $lineNumber++
    if (-not $line -or $line.StartsWith('#') -or -not $line.Contains("`t")) { continue }
    $fields = $line -split "`t"
    if ($fields.Count -lt 2) { continue }
    $text = $fields[0].Trim()
    $code = $fields[1].Trim()
    if ($text -match '^[\u3400-\u9FFF]+$' -and $text.Length -gt 4 -and $code -match '^[a-z]{4}$') {
        $items.Add([pscustomobject]@{
            Line = $lineNumber
            Text = $text
            Length = $text.Length
            Code = $code
        })
    }
}

function Quote-Yaml([string]$value) {
    return "'" + $value.Replace("'", "''") + "'"
}

$encoding = [System.Text.UTF8Encoding]::new($false)
$writer = [System.IO.StreamWriter]::new((Join-Path (Get-Location) $Output), $false, $encoding)
try {
    $writer.WriteLine('# 词面超过四个汉字、编码恰好为四个小写字母的词条')
    $writer.WriteLine('# 这些通常是长词四码简码，不等同于普通拼音输入法的简拼。')
    $writer.WriteLine("source: $(Quote-Yaml $Source)")
    $writer.WriteLine("count: $($items.Count)")
    $writer.WriteLine('items:')
    foreach ($item in $items) {
        $writer.WriteLine("  - line: $($item.Line)")
        $writer.WriteLine("    text: $(Quote-Yaml $item.Text)")
        $writer.WriteLine("    length: $($item.Length)")
        $writer.WriteLine("    code: $(Quote-Yaml $item.Code)")
    }
}
finally {
    $writer.Dispose()
}

Write-Output "count=$($items.Count)"
Write-Output "output=$Output"
