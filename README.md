# Lost Teddy Code Translator Basic

A local, MIT-licensed educational translator for an intentionally tiny subset of C# and Python. It parses source, checks types and integer ranges, emits deterministic destination code and explains each statement. It does **not** run, evaluate, upload, or compile supplied source. It is not a production migration tool or general AI translator. No dependencies or network connection.

## Quick start (Python 3.10+)

```sh
python3 translator.py --from csharp examples/score.cs
python3 translator.py --from python examples/score.py
python3 translator.py --from csharp examples/score.cs --code-only > translated.py
python3 -m unittest -v
```

Omit the filename to read stdin. By default the CLI displays the original, translation, and educational explanation; `--code-only` prints destination code while the same safety contract remains on stderr. Rejections explain why and return exit code 2, with no generated code on stdout.

## Contract and semantics

- Exactly one standalone pure function (C# method syntax, no surrounding class; Python `def`). Parameters and result must have explicit `int` or `bool` types. Python newly declared locals must have `int` or `bool` annotations; use ordinary assignment to update an existing variable. C# destination is a `public static` method snippet, to be placed in a class when working in a real C# project.
- **The caller must supply each integer argument as an exact integer in the inclusive interval −10,000 to 10,000 and each boolean as a true boolean.** No runtime argument guard is inserted. Python's `bool` subclassing `int`, coercion, unbounded integers and dynamic typing are outside the contract. Validated integer expressions remain within the signed 32-bit range on all accepted execution paths. The conservative interval analysis rejects any expression whose potential range exceeds that range, including in an apparently unreachable branch, and intentionally does not infer bounds from branch conditions. Therefore an accepted translation avoids C# checked/unchecked overflow differences within this contract; it makes no claim for outside-domain callers.
- Supports canonical decimal integer constants (nonnegative token ≤ 2,147,483,647), unary `+`, unary `-`, `+`, `-`, `*`, boolean not, comparisons, and boolean short-circuit and/or. A negative bound may be written `-2147483647 - 1`; the C# special literal `-2147483648` is rejected. For C#, `&&`, `||`, and `!` correspond to Python `and`, `or`, and `not`. All supported comparisons require compatible operand types; relational comparisons require integers. Explicit nested grouping in output preserves expression precedence.
- Supports local scalar assignments, explicit `return` on every path, and `if`/`else` blocks. Declare variables before branching; no declarations inside branches. Both branch paths are analyzed; branch updates are merged conservatively. Empty or unreachable statement blocks are rejected. No side effects except updating scalars local to the function. No shared state.
- Division, modulo, floating point, strings, comments, imports, classes, method calls, recursion, collections, indexing, chained comparisons, coercion, increment/decrement, lambdas, loops, decorators, defaults, exceptions and arbitrary code are not supported. In particular C# integer division truncates toward zero while Python `//` floors, so this translator refuses both rather than silently changing meaning.
- ASCII only, bounded source and token count, reserved identifiers in either language rejected. It does not accept a complete `.cs` project or arbitrary Python script. Unsupported input yields an error rather than guessed code.

Python uses the standard-library AST and tokenizer; C# uses a strict token parser and precedence table. Both share one intermediate representation, type and range validator, and deterministic emitter. No shell calls, `eval`, `exec`, dynamic imports from source, or code execution in the translator. Tests run only fixed synthetic output of a project-owned fixture separately. Python runtime verified; C# compiler availability is reported in the release verification notes. The project does not send telemetry or contact a service.

## Future edition

This Basic edition is free/open source under MIT. No paid edition is provided or promised in this repository. A future advanced edition would be separately scoped and licensed, not part of the claims above.

## Repository CI

Hosted checks run the Python unit suite and compile only the repository-owned `Score` fixture after exact comparison against an allowlisted generated method. The CI project uses .NET 10 SDK 10.0.405 without third-party packages. The verifier accepts no user input or command-line arguments. With that exact SDK installed, run `bash scripts/verify_csharp_fixture.sh`. Other SDKs are not selected automatically. A missing compiler is reported as a failed verification, not as a pass. GitHub action commits are pinned and the workflow has read-only repository permissions.
