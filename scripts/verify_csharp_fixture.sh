#!/usr/bin/env bash
# Fixed repo-owned fixture only; this script accepts no user inputs.
set -euo pipefail
if [[ $# -ne 0 ]]; then
  printf 'This verifier accepts no arguments.\n' >&2
  exit 2
fi
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
python3 "$root/translator.py" --from python "$root/examples/score.py" --code-only > "$work/method.txt"
# Reject every output except the exact known-safe synthetic fixture method,
# BEFORE wrapping it in a program or passing it to the compiler.
cat > "$work/expected-method.txt" <<'CS'
public static int Score(int x, int y, bool boost)
{
    int n = (x + (y * 2));
    if ((boost && (x >= 5)))
    {
        n = (n + 3);
    }
    else
    {
        n = (n - 2);
    }
    return n;
}
CS
cmp "$work/expected-method.txt" "$work/method.txt"
printf '%s\n' 'Synthetic C# method exactly matches the allowlisted fixture.'
{
  printf 'using System;\npublic static class Program\n{\n'
  cat "$work/method.txt"
  cat <<'CS'
    private static void AssertEqual(int expected, int actual)
    {
        if (expected != actual)
            throw new InvalidOperationException($"Expected {expected}, got {actual}");
    }
    public static void Main()
    {
        AssertEqual(12, Score(5, 2, true));
        AssertEqual(6, Score(4, 2, true));
        AssertEqual(7, Score(5, 2, false));
        AssertEqual(-30002, Score(-10000, -10000, true));
        AssertEqual(30003, Score(10000, 10000, true));
        Console.WriteLine("Five fixed C# fixture cases passed.");
    }
}
CS
} > "$work/Program.cs"
cat > "$work/Fixture.csproj" <<'XML'
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <OutputType>Exe</OutputType>
    <CheckForOverflowUnderflow>true</CheckForOverflowUnderflow>
    <EnableDefaultCompileItems>false</EnableDefaultCompileItems>
    <NuGetAudit>false</NuGetAudit>
  </PropertyGroup>
  <ItemGroup>
    <Compile Include="Program.cs" />
  </ItemGroup>
</Project>
XML
cat > "$work/NuGet.Config" <<'XML'
<?xml version="1.0" encoding="utf-8"?>
<configuration><packageSources><clear /></packageSources><fallbackPackageFolders><clear /></fallbackPackageFolders></configuration>
XML
cat > "$work/global.json" <<'JSON'
{"sdk":{"version":"10.0.405","rollForward":"disable","allowPrerelease":false}}
JSON
if ! command -v dotnet >/dev/null; then
  printf '%s\n' 'C# compiler unavailable; fixture text matched, compile/runtime not performed.' >&2
  exit 3
fi
export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1
cd "$work"
[[ "$(dotnet --version)" == '10.0.405' ]]
dotnet restore Fixture.csproj --configfile NuGet.Config
dotnet build Fixture.csproj --configuration Release --no-restore
dotnet run --project Fixture.csproj --configuration Release --no-build --no-restore > run.txt
cat run.txt
grep -Fx 'Five fixed C# fixture cases passed.' run.txt >/dev/null
