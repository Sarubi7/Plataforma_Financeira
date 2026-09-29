@echo off
chcp 65001 >nul
title PIF — Atualizar Dados (Completo)
cd /d "%~dp0backend"

echo ============================================================
echo  Plataforma de Inteligencia Financeira — Atualizacao completa
echo ============================================================
echo.
echo  Isto atualiza: universo de ativos, precos, macro (Selic/CDI/
echo  IPCA/PTAX), indicadores fundamentalistas (Fundamentus), CVM
echo  (Camada 1), FIIs e valor de mercado.
echo.
echo  Pode levar de 15 a 30 minutos. Nao feche esta janela.
echo  (Pode deixar o app aberto no navegador enquanto isso roda.)
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [ERRO] Ambiente virtual nao encontrado em backend\.venv
    echo Rode a instalacao do projeto primeiro (ver README.md).
    pause
    exit /b 1
)

".venv\Scripts\python.exe" -m scripts.manage atualizar-tudo

echo.
if %ERRORLEVEL% EQU 0 (
    echo ============================================================
    echo  Atualizacao concluida com sucesso.
    echo ============================================================
) else (
    echo ============================================================
    echo  Atualizacao terminou com falhas parciais — veja o log acima.
    echo ============================================================
)
echo.
pause
