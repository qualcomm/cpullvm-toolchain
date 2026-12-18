# Copyright (c) Qualcomm Technologies, Inc. and/or its subsidiaries.
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

#Requires -Version 7.4

param(
    [Parameter(Mandatory,
    HelpMessage="Path to directory to find Clang/LLVM tools")]
    [string]$ToolsPath,
    [Parameter(Mandatory,
    HelpMessage="Directory for the build")]
    [string]$BaseBuildDir,
    [Parameter(Mandatory,
    HelpMessage="Directory for the install")]
    [string]$BaseInstallDir,
    [Parameter(Mandatory,
    HelpMessage="Directory of the LLVM sources")]
    [string]$LLVMSrcDir
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true

Write-Host "Options: -ToolsPath $ToolsPath -BaseBuildDir $BaseBuildDir -BaseInstallDir $BaseInstallDir -LLVMSrcDir $LLVMSrcDir"

$env:Path = $ToolsPath + ";" + $env:Path

$Variants= @("x86_64", "aarch64")
$VariantTargets = @{
    x86_64 = "x86_64-windows-msvc"
    aarch64 = "aarch64-windows-msvc"
}

# We link against Visual Studio libraries; make sure we can find them.

$vswhere = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\Installer\vswhere.exe"
$vcVarsTargets = $null
# We need to invoke vcvarsall.bat differently depending on the host.
if ($hostArch -eq 'ARM64') {
  $vcVarsTargets = @{
    x86_64 = "arm64_x64"
    aarch64 = "arm64"
  }
} else {
  $vcVarsTargets = @{
    x86_64 = "x64"
    aarch64 = "x64_arm64"
  }
}

# Find an appropriate VS install.
$VS_INSTALL = & $vswhere -latest -products * `
  -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 `
  -requires Microsoft.VisualStudio.Component.VC.Tools.ARM64 `
  -property installationPath

if (-not $VS_INSTALL) {
  throw "*** ERROR: Visual Studio installation missing components (need both x86 and arm64 compilers)"
}

$VCVARSALL = Join-PATH $VS_INSTALL "VC\Auxiliary\Build\vcvarsall.bat"
if (-not (Test-Path $VCVARSALL)) {
  throw "*** ERROR: vcvarsall.bat not found."
}

# TEMP: diagnose which environment variable overflows cmd.exe's 8191
# character line limit when vcvarsall.bat is called repeatedly.
function Write-EnvLengths([string]$Label) {
  Write-Host "=== Longest environment variables ($Label) ==="
  Get-ChildItem env: |
    Sort-Object { $_.Value.Length } -Descending |
    Select-Object -First 10 |
    ForEach-Object { Write-Host ("{0,6}  {1}" -f $_.Value.Length, $_.Name) }
}

# vcvarsall.bat prepends to PATH/INCLUDE/LIB/etc., so calling it repeatedly
# grows them until cmd.exe hits its 8191 character line limit somewhere within
# vcvarsall.bat. Capture the original environment so each variant can start from
# a clean baseline and avoid this problem.
$BaseEnv = [System.Environment]::GetEnvironmentVariables('Process')

foreach ($Variant in $Variants) {
  Write-Host "Variant $Variant"
  $VariantBaseBuildDir="$BaseBuildDir\$Variant"
  mkdir $VariantBaseBuildDir -ErrorAction SilentlyContinue

  # TEMP: report how much work the restore below does.
  $CurEnv = [System.Environment]::GetEnvironmentVariables('Process')
  $Added = @($CurEnv.Keys | Where-Object { -not $BaseEnv.Contains($_) })
  $Changed = @($BaseEnv.Keys | Where-Object { $CurEnv[$_] -cne $BaseEnv[$_] })
  Write-Host ("=== Env restore: {0} saved, {1} to remove, {2} to reset ===" -f `
    $BaseEnv.Count, $Added.Count, $Changed.Count)
  if ($Added) { Write-Host "  Removing: $($Added -join ', ')" }
  if ($Changed) { Write-Host "  Resetting: $($Changed -join ', ')" }

  # Restore the base environment, dropping anything a previous variant added.
  foreach ($Name in [System.Environment]::GetEnvironmentVariables('Process').Keys) {
    if (-not $BaseEnv.Contains($Name)) {
      [System.Environment]::SetEnvironmentVariable($Name, $null, 'Process')
    }
  }
  foreach ($Name in $BaseEnv.Keys) {
    [System.Environment]::SetEnvironmentVariable($Name, $BaseEnv[$Name], 'Process')
  }

  # Switch environment to the current variant.
  $vcvarsTarget = $vcvarsTargets[$Variant]
  Write-EnvLengths "before vcvarsall $vcvarsTarget"
  cmd /c "call `"$VCVARSALL`" $vcvarsTarget && set" | ForEach-Object {
    if ($_ -match '^(.*?)=(.*)$') {
      [System.Environment]::SetEnvironmentVariable($matches[1], $matches[2], 'Process')
    }
  }
  Write-EnvLengths "after vcvarsall $vcvarsTarget"

  $VariantTarget = $VariantTargets[$Variant]
  $CompilerRtBuildDir="$VariantBaseBuildDir/compiler-rt"
  cmake -G Ninja `
      -DCMAKE_INSTALL_PREFIX="$BaseInstallDir" `
      -DCMAKE_BUILD_TYPE="Release" `
      -DCMAKE_C_COMPILER="clang-cl" `
      -DCMAKE_CXX_COMPILER="clang-cl" `
      -DCMAKE_SYSTEM_NAME="Windows" `
      -DCOMPILER_RT_DEFAULT_TARGET_ONLY=ON `
      -DCMAKE_ASM_COMPILER_TARGET="$VariantTarget" `
      -DCMAKE_C_COMPILER_TARGET="$VariantTarget" `
      -DCMAKE_CXX_COMPILER_TARGET="$VariantTarget" `
      -DLLVM_ENABLE_PER_TARGET_RUNTIME_DIR=ON `
      -DCOMPILER_RT_BUILD_BUILTINS=ON `
      -DCOMPILER_RT_BUILD_LIBFUZZER=OFF `
      -DCOMPILER_RT_SANITIZERS_TO_BUILD="" `
      -DCOMPILER_RT_BUILD_ORC=OFF `
      -DCOMPILER_RT_BUILD_XRAY=OFF `
      -DLLVM_ENABLE_RUNTIMES=compiler-rt `
      -DCMAKE_EXE_LINKER_FLAGS="-fuse-ld=lld" `
      -DCMAKE_SHARED_LINKER_FLAGS="-fuse-ld=lld" `
      -DCMAKE_MODULE_LINKER_FLAGS="-fuse-ld=lld" `
      -B "$CompilerRtBuildDir" `
      -S "$LLVMSrcDir/runtimes"
  ninja -C "$CompilerRtBuildDir" install
}
