# Atualiza o sumario e exporta o DOCX para PDF usando o Microsoft Word instalado.
# Uso: powershell -ExecutionPolicy Bypass -File scripts\exportar_pdf.ps1
# O Word consulta a impressora padrao para paginar (nada e impresso). Se ela for de rede e
# estiver fora de alcance, a exportacao fica lenta.
$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
$docx = Join-Path $raiz 'docs\Documentacao_Final_PLN_Forzy.docx'
$pdf = Join-Path $raiz 'docs\Documentacao_Final_PLN_Forzy.pdf'
# Trabalha em uma copia temporaria: abrir o arquivo no proprio repositorio travava o Word.
$copia = Join-Path $env:TEMP 'forzy_documento.docx'
$saida = Join-Path $env:TEMP 'forzy_documento.pdf'
Copy-Item $docx $copia -Force
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $documento = $word.Documents.Open($copia, $false, $false)
    foreach ($sumario in $documento.TablesOfContents) { $sumario.Update() }
    # Listas de figuras, quadros e tabelas; a segunda passada acerta as paginas apos o sumario.
    foreach ($lista in $documento.TablesOfFigures) { $lista.Update() }
    foreach ($sumario in $documento.TablesOfContents) { $sumario.UpdatePageNumbers() }
    foreach ($lista in $documento.TablesOfFigures) { $lista.UpdatePageNumbers() }
    $documento.Save()
    $documento.ExportAsFixedFormat($saida, 17)
    "paginas: $($documento.ComputeStatistics(2))"
    $documento.Close($false)
}
finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
Copy-Item $copia $docx -Force
Copy-Item $saida $pdf -Force
