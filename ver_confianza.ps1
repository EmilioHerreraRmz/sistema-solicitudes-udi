# Muestra, mensaje por mensaje, la intención y la confianza que registró el asistente.
# Uso: doble clic en "Ver confianza.cmd", o en PowerShell:  .\ver_confianza.ps1  [-Folio TKT-2026-0005] [-Ultimos 15]
param([string]$Folio = "", [int]$Ultimos = 15)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$limpio = $Folio -replace "[^A-Za-z0-9-]", ""
$filtro = if ($limpio) { "AND t.folio = '$limpio'" } else { "" }
$sql = @"
SELECT to_char(m.creado_en AT TIME ZONE 'America/Mexico_City', 'HH24:MI:SS') AS hora,
       coalesce(t.folio, '(sin ticket)') AS folio,
       left(m.contenido, 50) AS mensaje,
       coalesce(m.intencion, '-') AS intencion,
       coalesce(to_char(m.confianza * 100, '990.0') || ' %', '-') AS confianza
FROM mensaje m
JOIN conversacion c ON c.id = m.conversacion_id
LEFT JOIN ticket t ON t.conversacion_id = c.id
WHERE m.emisor = 'usuario' $filtro
ORDER BY m.creado_en DESC
LIMIT $Ultimos;
"@
Write-Host ""
Write-Host "  Intencion y confianza de los ultimos mensajes del solicitante" -ForegroundColor Cyan
Write-Host "  (antes de identificar el servicio la da el clasificador BETO; despues, Gemini)" -ForegroundColor DarkGray
Write-Host ""
docker exec -e PGCLIENTENCODING=UTF8 ttr-db psql -U udi -d udi_solicitudes -P pager=off -c $sql
if ($LASTEXITCODE -ne 0) { Write-Host "No se pudo consultar. Revisa que TTR este abierto (Abrir TTR.cmd)." -ForegroundColor Red }
