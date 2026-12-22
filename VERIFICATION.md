# Basic release verification

- Python 3.12.16: 11 unittest methods passed, including more than 50 independent rejection cases, both directions and canonical round-trips, type/range/branch checks, malformed/overly nested source, and real CLI exit behavior.
- Generated Python from the included synthetic C# fixture ran in a separate process against five known expected results (both branches and argument bounds). The translator itself never executes user source.
- Both documented CLI commands were executed successfully. C# output was checked by deterministic parse/emit round-trip only. `dotnet`, `csc`, and `mcs` were unavailable in the test environment; C# compilation and runtime were **not** verified. No toolchain or dependencies were installed.
- No arbitrary production translation, client code, secrets, integrations, network operations, or external services were used.

- Hosted GitHub workflow is prepared with read-only `contents`, no persisted checkout credentials, pinned official checkout/setup-dotnet commits, .NET SDK 10.0.405, fixed package-source-free project, and five C# assertions. External fork PR executions are skipped. Local `bash -n` passed; local verifier compared the exact safe generated method and reached the expected no-compiler exit (3). Hosted compilation/runtime are not yet executed or claimed.
