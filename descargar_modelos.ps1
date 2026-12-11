<#
Descarga los modelos BETO (ONNX, int8) publicados en el Release del repositorio
y los coloca en backend/modelos/. Sin ellos el asistente funciona solo con Gemini.

Uso (desde la raíz del proyecto):
    powershell -ExecutionPolicy Bypass -File .\descargar_modelos.ps1
#>
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'   # la barra de progreso hace muy lenta la descarga en PowerShell 5.1
$base = 'https://github.com/EmilioHerreraRmz/sistema-solicitudes-udi/releases/download/modelos-v1'
$modelos = [ordered]@{
    'intencion-modelo.onnx' = 'backend\modelos\intencion\modelo.onnx'
    'extractor-modelo.onnx' = 'backend\modelos\extractor\modelo.onnx'
}

function Get-Sha256($ruta) { (Get-FileHash $ruta -Algorithm SHA256).Hash.ToLower() }

# Sumas publicadas (se descarga a archivo: en PowerShell 5.1 el contenido llega como bytes)
$archivoSumas = [IO.Path]::GetTempFileName()
Invoke-WebRequest "$base/SHA256SUMS.txt" -OutFile $archivoSumas -UseBasicParsing
$sumas = @{}
foreach ($linea in Get-Content $archivoSumas) {
    if ($linea -match '^([0-9a-f]{64}) \*?(\S+)') { $sumas[$Matches[2]] = $Matches[1] }
}
Remove-Item $archivoSumas
foreach ($archivo in $modelos.Keys) {
    if (-not $sumas.ContainsKey($archivo)) { throw "No se encontró la suma SHA-256 de $archivo en el Release." }
}

foreach ($archivo in $modelos.Keys) {
    $destino = Join-Path $PSScriptRoot $modelos[$archivo]
    if ((Test-Path $destino) -and (Get-Sha256 $destino) -eq $sumas[$archivo]) {
        Write-Host "Ya existe: $($modelos[$archivo])"
        continue
    }
    Write-Host "Descargando $archivo (~110 MB)..."
    $temporal = "$destino.descarga"
    Invoke-WebRequest "$base/$archivo" -OutFile $temporal -UseBasicParsing
    if ((Get-Sha256 $temporal) -ne $sumas[$archivo]) {
        Remove-Item $temporal
        throw "La suma SHA-256 de $archivo no coincide; no se modificó $($modelos[$archivo])."
    }
    Move-Item $temporal $destino -Force
    Write-Host "Listo: $($modelos[$archivo])"
}
