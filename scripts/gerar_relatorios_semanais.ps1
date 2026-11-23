# Gera os relatórios de conferência (oficial e pela última atualização) do mês
# atual. Na primeira semana do mês gera também os do mês anterior, para fechar
# com o que chegou nos últimos dias.
#
# Feito para o Agendador de Tarefas do Windows (toda segunda, 9h); também roda
# na mão: powershell -ExecutionPolicy Bypass -File scripts\gerar_relatorios_semanais.ps1
# Saída em relatorios\, e o que aconteceu em relatorios\agendamento.log.
# No fim, manda as planilhas por e-mail (scripts\enviar_relatorios_email.py,
# configurado na seção [email] do secrets.toml).
#
# Se a planilha estiver aberta no Excel, aquele relatório falha (o arquivo fica
# travado) e o erro vai para o log; os demais seguem.

$ErrorActionPreference = "Continue"
$raiz = Split-Path -Parent $PSScriptRoot
$log = Join-Path $raiz "relatorios\agendamento.log"
New-Item -ItemType Directory -Force (Join-Path $raiz "relatorios") | Out-Null
$env:PYTHONIOENCODING = "utf-8"
# Sem isto o PowerShell lê a saída do Python como OEM e o log sai com "invent├írio".
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

$python = (Get-Command python -ErrorAction SilentlyContinue).Source
$instalado = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
if (Test-Path $instalado) { $python = $instalado }  # o atalho da Microsoft Store não serve aqui

$hoje = Get-Date
$meses = @($hoje.ToString("yyyy-MM"))
if ($hoje.Day -le 7) { $meses = @($hoje.AddMonths(-1).ToString("yyyy-MM")) + $meses }

Set-Location $raiz
Add-Content -Path $log -Encoding utf8 -Value "===== $($hoje.ToString('dd/MM/yyyy HH:mm')) | meses: $($meses -join ', ')"
$gerados = @()
foreach ($mes in $meses) {
    $relatorios = [ordered]@{
        "relatorio_mensal.py" = "relatorio_conferencia_$mes.xlsx"
        "relatorio_ultima_atualizacao.py" = "relatorio_conferencia_${mes}_ultima_atualizacao.xlsx"
    }
    foreach ($script in $relatorios.Keys) {
        $saida = & $python (Join-Path $raiz "scripts\$script") --mes $mes 2>&1 | Out-String
        $status = if ($LASTEXITCODE -eq 0) { "OK" } else { "ERRO (código $LASTEXITCODE)" }
        Add-Content -Path $log -Encoding utf8 -Value "--- $script $mes : $status`n$($saida.Trim())"
        if ($LASTEXITCODE -eq 0) { $gerados += Join-Path $raiz "relatorios\$($relatorios[$script])" }
    }
}

# Só manda o que foi gerado agora: uma planilha que falhou (ex.: aberta no
# Excel) ficaria com os dados da semana anterior.
if ($gerados.Count -gt 0) {
    $saida = & $python (Join-Path $raiz "scripts\enviar_relatorios_email.py") @gerados 2>&1 | Out-String
    $status = if ($LASTEXITCODE -eq 0) { "OK" } else { "ERRO (código $LASTEXITCODE)" }
    Add-Content -Path $log -Encoding utf8 -Value "--- envio por e-mail : $status`n$($saida.Trim())"
}
