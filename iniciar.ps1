<#
Levanta el proyecto completo: base de datos y correo (Docker), API (FastAPI) y frontend (React).
La API y el frontend se abren cada uno en su propia ventana para ver sus mensajes.

Uso (desde C:\Proyectos\TTR):
    powershell -ExecutionPolicy Bypass -File .\iniciar.ps1            # levantar todo
    powershell -ExecutionPolicy Bypass -File .\iniciar.ps1 -Detener   # apagar todo
#>
param([switch]$Detener)

$raiz = $PSScriptRoot

function Escribir($texto) { Write-Host "`n>> $texto" -ForegroundColor Cyan }

function Fallar($texto) {
    Write-Host "`nERROR: $texto" -ForegroundColor Red
    exit 1
}

# Vite escucha en ::1 y uvicorn en 127.0.0.1, así que se prueban ambas direcciones
function Puerto-Abierto($puerto) {
    foreach ($direccion in '127.0.0.1', '::1') {
        $ip = [System.Net.IPAddress]::Parse($direccion)
        $cliente = New-Object System.Net.Sockets.TcpClient($ip.AddressFamily)
        try { if ($cliente.ConnectAsync($ip, $puerto).Wait(500)) { return $true } } catch {} finally { $cliente.Dispose() }
    }
    return $false
}

function Esperar-Puerto($puerto, $nombre, $segundos) {
    for ($i = 0; $i -lt $segundos; $i++) {
        if (Puerto-Abierto $puerto) { return }
        Start-Sleep -Seconds 1
    }
    Fallar "$nombre no respondió en el puerto $puerto. Revisa su ventana para ver el error."
}

# Docker puede no estar en el PATH de todas las terminales
$docker = (Get-Command docker -ErrorAction SilentlyContinue).Source
if (-not $docker) { $docker = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin\docker.exe" }
if (-not (Test-Path $docker)) { Fallar 'No se encontró Docker. Instala o abre Docker Desktop.' }

if ($Detener) {
    Escribir 'Cerrando API y frontend'
    # Las ventanas se reconocen por el título que se pone en su línea de comandos
    Get-CimInstance Win32_Process -Filter "Name = 'powershell.exe'" |
        Where-Object { $_.CommandLine -match "TTR - (API|Frontend)" } |
        ForEach-Object { taskkill /T /F /PID $_.ProcessId | Out-Null }
    # También lo que siga escuchando en los puertos (por ejemplo, la API abierta en otra terminal).
    # Se sube al proceso que lo lanzó (recargador de uvicorn, npm) para que no lo vuelva a abrir.
    foreach ($puerto in 8000, 5173) {
        foreach ($conexion in Get-NetTCPConnection -LocalPort $puerto -State Listen -ErrorAction SilentlyContinue) {
            $id = $conexion.OwningProcess
            while ($true) {
                $actual = Get-CimInstance Win32_Process -Filter "ProcessId = $id"
                $padre = if ($actual) { Get-CimInstance Win32_Process -Filter "ProcessId = $($actual.ParentProcessId)" }
                $lanzador = $padre -and ($padre.Name -in 'python.exe', 'node.exe' -or ($padre.Name -eq 'cmd.exe' -and $padre.CommandLine -match '/c '))
                if (-not $lanzador) { break }
                $id = $padre.ProcessId
            }
            taskkill /T /F /PID $id | Out-Null
        }
    }
    Escribir 'Apagando base de datos y correo (los datos se conservan)'
    & $docker compose -f "$raiz\docker-compose.yml" down
    exit 0
}

# 1. Docker Desktop
& $docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Escribir 'Abriendo Docker Desktop (puede tardar un minuto)'
    $escritorio = "$env:LOCALAPPDATA\Programs\DockerDesktop\Docker Desktop.exe"
    if (-not (Test-Path $escritorio)) { $escritorio = "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe" }
    Start-Process $escritorio
    for ($i = 0; $i -lt 120; $i++) {
        Start-Sleep -Seconds 2
        & $docker info *> $null
        if ($LASTEXITCODE -eq 0) { break }
    }
    if ($LASTEXITCODE -ne 0) { Fallar 'Docker Desktop no terminó de arrancar. Ábrelo a mano y vuelve a correr el script.' }
}

# 2. Base de datos (PostgreSQL) y correo de prueba (Mailpit)
Escribir 'Levantando base de datos y correo'
& $docker compose -f "$raiz\docker-compose.yml" up -d --wait
if ($LASTEXITCODE -ne 0) { Fallar 'docker compose no pudo levantar los contenedores.' }

# 3. API
if (Puerto-Abierto 8000) {
    Escribir 'La API ya estaba corriendo en el puerto 8000'
} else {
    if (-not (Test-Path "$raiz\backend\.venv\Scripts\python.exe")) { Fallar 'Falta backend\.venv. Ver "Instalación desde cero" en backend\README.md.' }
    Escribir 'Iniciando API en una ventana nueva'
    Start-Process powershell -WorkingDirectory "$raiz\backend" -ArgumentList '-NoExit', '-Command',
        "`$Host.UI.RawUI.WindowTitle = 'TTR - API'; .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload"
    Esperar-Puerto 8000 'La API' 60
}

# 4. Frontend
if (Puerto-Abierto 5173) {
    Escribir 'El frontend ya estaba corriendo en el puerto 5173'
} else {
    if (-not (Test-Path "$raiz\frontend\node_modules")) {
        Escribir 'Instalando dependencias del frontend (solo la primera vez)'
        Push-Location "$raiz\frontend"; npm install; Pop-Location
    }
    Escribir 'Iniciando frontend en una ventana nueva'
    Start-Process powershell -WorkingDirectory "$raiz\frontend" -ArgumentList '-NoExit', '-Command',
        "`$Host.UI.RawUI.WindowTitle = 'TTR - Frontend'; npm run dev"
    Esperar-Puerto 5173 'El frontend' 60
}

Start-Process 'http://localhost:5173'

Write-Host "`nTodo listo:" -ForegroundColor Green
Write-Host '  Aplicación        http://localhost:5173'
Write-Host '  API (Swagger)     http://localhost:8000/docs'
Write-Host '  Correos (Mailpit) http://localhost:8025'
Write-Host "`nPara apagar todo:  powershell -ExecutionPolicy Bypass -File .\iniciar.ps1 -Detener"
