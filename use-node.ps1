$nodeDir = "C:\Users\123\AppData\Local\Programs\nodejs\node-v24.16.0-win-x64"

if (!(Test-Path (Join-Path $nodeDir "node.exe"))) {
  throw "node.exe not found at $nodeDir"
}

if (!(Test-Path (Join-Path $nodeDir "npm.cmd"))) {
  throw "npm.cmd not found at $nodeDir"
}

$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if (($userPath -split ";") -notcontains $nodeDir) {
  [Environment]::SetEnvironmentVariable("Path", "$nodeDir;$userPath", "User")
}

if (($env:Path -split ";") -notcontains $nodeDir) {
  $env:Path = "$nodeDir;$env:Path"
}

Write-Host "Node.js is ready in this PowerShell session."
node -v
npm -v
