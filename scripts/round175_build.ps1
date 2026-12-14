param(
    [string]$Build = 'E:\codes\ExactEBRP-work\build-cache\round175\I',
    [string]$Native = 'D:\gurobi1302\win64',
    [string]$Toolchain = 'D:\msys64\ucrt64\bin',
    [string]$CMakeTools = 'D:\Program Files\Microsoft Visual Studio\2022\Professional\Common7\IDE\CommonExtensions\Microsoft\CMake',
    [int]$Jobs = 6
)
$ErrorActionPreference = 'Stop'
$scratch = 'E:\codes\ExactEBRP-work\temp\round175'
[System.IO.Directory]::CreateDirectory($scratch) | Out-Null
$env:TEMP = $env:TMP = $scratch
$root = Split-Path -Parent $PSScriptRoot
$cmake = Join-Path $CMakeTools 'CMake\bin\cmake.exe'
$ninja = Join-Path $CMakeTools 'Ninja\ninja.exe'
$env:PATH = "$Toolchain;$Native\bin;$env:PATH"
& $cmake -S $root -B $Build -G Ninja "-DCMAKE_MAKE_PROGRAM=$ninja" "-DCMAKE_CXX_COMPILER=$Toolchain\g++.exe" '-DCMAKE_BUILD_TYPE=Release' '-DEXACT_EBRP_ENABLE_GUROBI=ON' "-DGUROBI_ROOT=$Native"
if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
& $cmake --build $Build --target ExactEBRP Round174ControllerTests Round175ControllerTests Round175ScheduleTests Round175Reference Round175Diagnostics NativeEvidenceJournalTests --parallel $Jobs
exit $LASTEXITCODE
