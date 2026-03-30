# FSONL E2E Test Specification v0.1

A language-independent E2E test specification. All FSONL implementations are validated against this specification.

## Design Principles

- Each implementation consists of a **library** (core) and a **CLI executable** (test wrapper) that wraps it.
- The CLI handles only minimal formatting; parsing logic must reside in the library.
- Tests are executed through the CLI, so they are not tied to any specific language.

---

## 1. CLI Interface Contract

### 1.1. Commands

```bash
fsonl parse                    # Default: Stage 2 (bind)
fsonl parse --raw              # Stage 1 (raw, Syntax Parse → AST)
fsonl parse --schema           # Output only @schema directives (ignore entries)
```

- In all modes, `@schema` directives are not included in entry output.
- Only in `--schema` mode are `@schema` directives output, and entries are ignored.
- `--raw` and `--schema` are mutually exclusive.

#### 1.1.1. `--define`

Injects a code schema from outside the file. Can be repeated for multiple types.

```bash
fsonl parse --define '@schema rm(target: string)'
fsonl parse --define '@schema rm(target: string)' --define '@schema cp(src: string, dst: string)'
```

- When `--define` is used together with a file that contains `@schema`, **cross-validation** (§8.7) is performed between the code schema (`--define`) and the file schema (`@schema`).
- In `--raw` and `--schema` modes, `--define` is accepted but has no effect (Stage 1 does not perform binding).

#### 1.1.2. `--extra-fields`

Controls the policy for undeclared named arguments during binding (§9.3).

```bash
fsonl parse --extra-fields error     # Default: raise bind_error
fsonl parse --extra-fields preserve  # Keep undeclared named args in output
fsonl parse --extra-fields strip     # Silently remove undeclared named args
```

- Only applies in bind mode.

### 1.2. Input

- Receives FSONL text via stdin.

```bash
echo 'rm("tmp.log")' | fsonl parse
```

### 1.3. Success Output

- Exit code: `0`
- stdout: JSONL — one JSON per line
- `@schema` directives are output only in `--schema` mode. They are not output in other modes.
- Comments and blank lines are ignored in the output.

### 1.4. Error Output

- Exit code: `1`
- **Abort immediately on the first error.**
- Results for lines processed before the error may be output to stdout (already-output data cannot be retracted due to the streaming nature).
- **Tests do not validate stdout on error.** stdout is used only for logging purposes.
- stderr first line: `<error_kind>:<line_number>` (parseable fixed format)
- stderr remainder: free-form description

Error kinds:

| Error kind | Description |
|------------|-------------|
| `syntax_error` | §9.1 Syntax errors |
| `schema_error` | §9.2 Schema errors |
| `bind_error` | §9.3 Binding errors |

Example:

```
syntax_error:3
Unexpected token after ')' at line 3, column 15
```

---

## 2. Output Format

### 2.1. Entry (Stage 1 AST)

```json
{"type": "rm", "positional": ["tmp.log"], "named": {"force": true}}
```

- `type`: always included
- `positional`: always included (empty `[]` if none)
- `named`: always included (empty `{}` if none)

### 2.2. `@schema` Directive

```json
{"@schema": "rm", "params": [
  {"name": "target", "kind": "positional", "type": "string", "optional": false, "variadic": false, "has_default": false, "default": null},
  {"name": "force", "kind": "named", "type": "bool", "optional": true, "variadic": false, "has_default": true, "default": false}
]}
```

#### Parameter Fields

All fields are always included (static structure).

| Field | Type | Description |
|-------|------|-------------|
| `name` | string | Parameter name |
| `kind` | string | `"positional"` or `"named"` |
| `type` | string \| object | Type representation (see §2.3) |
| `optional` | bool | Whether the argument can be omitted |
| `variadic` | bool | Whether it is a variadic argument |
| `has_default` | bool | Whether a default value exists |
| `default` | any | Default value. `null` if `has_default` is `false` |

#### Constraints

- If `has_default` is `true`, then `optional` must be `true` (SPEC §8.3: a default implies optional).

#### Variadic Argument Example

```
@schema log(level: string, *msg: string[])
```

```json
{"@schema": "log", "params": [
  {"name": "level", "kind": "positional", "type": "string", "optional": false, "variadic": false, "has_default": false, "default": null},
  {"name": "msg", "kind": "positional", "type": {"array": "string"}, "optional": false, "variadic": true, "has_default": false, "default": null}
]}
```

### 2.3. Type Representation

Simple types are represented as strings; compound types as objects.

| FSONL Schema Type | JSON Representation |
|-------------------|---------------------|
| `string` | `"string"` |
| `number` | `"number"` |
| `bool` | `"bool"` |
| `null` | `"null"` |
| `any` | `"any"` |
| `string[]` | `{"array": "string"}` |
| `string[][]` | `{"array": {"array": "string"}}` |
| `string \| number` | `{"union": ["string", "number"]}` |
| `string \| number \| null` | `{"union": ["string", "number", "null"]}` |
| `(string \| number)[]` | `{"array": {"union": ["string", "number"]}}` |
| `{cmd: string[]}` | `{"object": [{"name": "cmd", "type": {"array": "string"}, "optional": false}]}` |
| `{cmd: string[], env?: string[]}` | `{"object": [{"name": "cmd", "type": {"array": "string"}, "optional": false}, {"name": "env", "type": {"array": "string"}, "optional": true}]}` |

### 2.4. Entry (Stage 2 Bind)

When a schema is applied, entries are output as flat objects.

```json
{"type": "rm", "target": "tmp.log", "force": false}
```

- The `positional`/`named` distinction is eliminated.
- Default values are filled in.
- If an optional argument without a default is omitted, that key is not included in the output.
- In a fixed-shape object (`{ key: type }`) schema, extra keys not declared in the schema are an error by default.
- Types without a schema fall back to Stage 1 AST.

---

## 3. Test Case Format

Written as `[[test]]` arrays in TOML files.

### 3.1. Success Cases

```toml
[[test]]
name = "basic positional and named"
input = 'rm("tmp.log", force=true)'
expected = '{"type":"rm","positional":["tmp.log"],"named":{"force":true}}'
```

### 3.2. Error Cases

```toml
[[test]]
name = "trailing comma is error"
input = 'rm("a",)'
error = "syntax_error:1"
```

### 3.3. Multi-line Input

```toml
[[test]]
name = "multiple entries"
input = """
rm("tmp.log")
rename("a.txt", "b.txt")
"""
expected = """
{"type":"rm","positional":["tmp.log"],"named":{}}
{"type":"rename","positional":["a.txt","b.txt"],"named":{}}
"""
```

### 3.4. Meta Section

Specify the test execution mode with `[meta]` at the top of the file.

```toml
[meta]
mode = "bind"  # "bind" (default) or "raw" or "schema"
```

- `"bind"`: Run with `fsonl parse` (default, can be omitted)
- `"raw"`: Run with `fsonl parse --raw` (Stage 1)
- `"schema"`: Run with `fsonl parse --schema` (output @schema only)

### 3.5. Field Rules

- `name`: Required. Test name.
- `input`: Required. FSONL input text.
- `expected`: Success case. JSON(L) to compare against stdout. Semantic comparison after JSON parsing.
- `error`: Error case. Matched against the first line of stderr.
- `expected` and `error` are mutually exclusive — only one must be present.
- `code_schema`: Optional. Multiline string of `@schema` directives injected as code schema via `--define`. Each non-empty line becomes a separate `--define` argument.
- `extra_fields`: Optional. One of `error`, `preserve`, `strip`. Passed as `--extra-fields` to the CLI.

---

## 4. Test File Organization

```
tests/
  parse/
    entry.toml          # §2 Type names, parentheses, trailing
    values.toml         # §4 Strings, numbers, bool, null, arrays, objects
    args.toml           # §3 Positional, named, whitespace, trailing comma
    comments.toml       # §5 Comments, blank lines
    schema.toml         # §8 @schema directive parsing (mode=schema)
    encoding.toml       # BOM handling, CRLF/LF line endings, no-final-newline
    encoding_bind.toml  # BOM handling in bind mode
    raw_extra_keys.toml # Stage 1 preserves undeclared named args (mode=raw)
    edge_cases.toml     # true/false/null as type names, // in URLs, etc. (success edge cases)
  error/
    syntax.toml         # §9.1 Syntax error cases (mode=raw)
    schema.toml         # §9.2 Schema error cases (mode=bind)
    bind.toml           # §9.3 Binding error cases (mode=bind)
  bind/
    schema_bind.toml    # §6.2 Schema binding, defaults, type validation
    variadic.toml       # Variadic argument binding success
    extra_keys.toml     # Extra key rejection in fixed-shape objects
    cross_validation.toml   # §8.7 Cross-validation between code schema and file schema
    extra_fields_policy.toml # §9.3 ExtraFieldPolicy options (error/preserve/strip)
  schema/
    schema_output.toml  # --schema: output only @schema directives (mode=schema)
```

### 4.1. encoding.toml Coverage

- Input with UTF-8 BOM (should be ignored). Represented using TOML Unicode escape `\uFEFF`
- `\r\n` line endings
- `\n` line endings
- Input without a trailing newline on the last line
- Standalone `\r` is not a line terminator and is a syntax error

### 4.2. edge_cases.toml Coverage (Successful Edge Cases)

- `true`, `false`, `null` used as type names: `true()`, `false("a")`, `null(1)`
- `//` inside values is not a comment: `call("http://example.com")`
- Single-character and long type names
- `"type"` key inside object values (allowed)
- Empty object/array as named arg values
- Equals sign inside string values
- Identifier-like named keys (`truefalse`)
- Whitespace-only argument list

### 4.3. error/syntax.toml Additional Coverage

In addition to the basic §9.1 cases, the following are included:

- Error when using `type` as a named arg key: `event("hello", type="warn")`
- `//` outside value literals within argument list is an error: `rm("a" // comment)`
- Duplicate named arg error: `rm("a", force=true, force=false)`
- `NaN`, `Infinity`, `-Infinity` literals rejected
- Positive sign rejected: `+42`
- Unquoted object key rejected: `{key: "val"}`
- Non-final variadic parameter: `@schema x(*a: string[], b: number)`

### 4.4. error/schema.toml Coverage

- `@schema` declaration order violation (error when declared after an entry)
- Error on duplicate `@schema` declaration for the same type

### 4.5. error/bind.toml Coverage

- Missing required positional argument
- Excess positional arguments
- Undeclared named arg error (with and without variadic schema)
- Type mismatch (string vs number, bool vs string)
- Zero-param schema violations (positional and named)
- Null value for non-nullable types
- Array element type mismatch (`string[]` given `[1, 2]`)
- Union type mismatch (value matches no branch)
- Object missing required field

### 4.6. bind/schema_bind.toml Coverage

- Positional argument binding: `rm("a")` → `{"type":"rm","target":"a"}`
- Named argument binding: `rm("a", force=true)` → `{"type":"rm","target":"a","force":true}`
- Default value application: `@schema rm(target: string, --force?: bool = false)` + `rm("a")` → `force` filled as `false`
- Optional without default omitted: the key is not included in the output
- Type validation success: normal binding for each type (string, number, bool, null, array, object)

### 4.7. bind/variadic.toml Coverage

- Zero variadic arguments: `log("info")` → `{"type":"log","level":"info","msg":[]}`
- Multiple variadic arguments: `log("info", "hello", "world")` → `msg: ["hello", "world"]`
- Variadic arguments combined with named args: used with declared named args

### 4.8. bind/extra_keys.toml Coverage

- Error when a fixed-shape object has keys not in the schema (default policy)
- Extra key error in nested objects
- Cases with and without optional fields present

### 4.9. bind/cross_validation.toml Coverage

Tests use the `code_schema` field to inject code schemas via `--define`.

- Matching code schema and file schema: bind succeeds
- Parameter count mismatch: `schema_error`
- Parameter name mismatch: `schema_error`
- Parameter kind mismatch (positional vs named): `schema_error`
- Parameter type mismatch: `schema_error`
- Optional status mismatch: `schema_error`
- Default existence mismatch: `schema_error`
- Default value mismatch: `schema_error`
- Code schema only (no file schema): bind succeeds
- Multiple code schemas for different types

### 4.10. bind/extra_fields_policy.toml Coverage

Tests use the `extra_fields` field to set the `--extra-fields` CLI option.

- Default (error): undeclared named arg raises `bind_error`
- Explicit error: same behavior as default
- Preserve: undeclared named args kept in output
- Strip: undeclared named args silently removed

### 4.11. schema/schema_output.toml Coverage (mode=schema)

- Only `@schema` is output, entries are ignored
- All `@schema` declarations are output when multiple exist
- Input without `@schema`: stdout is empty, exit 0

---

## 5. Test Runner

### 5.1. Execution

```bash
python run_tests.py --bin ./fsonl tests/
```

- `--bin`: path to the executable under test
- Last argument: test directory or specific .toml file

### 5.2. Output

```
PASS  parse/entry.toml :: basic entry
PASS  parse/entry.toml :: empty args
FAIL  parse/args.toml :: trailing comma
  expected exit code 1, got 0
```

On failure, an expected/actual diff is displayed.

### 5.3. Logging

```bash
python run_tests.py --bin ./fsonl --log result.log tests/
```

The `--log` option saves detailed logs (stdin, stdout, stderr, exit code) to a file.

### 5.4. Implementation

- Python 3.11+ (uses standard library `tomllib`)
- No external dependencies

---

## 6. Comparison Rules

- **Semantic comparison** after JSON parsing (key order does not matter)
- Numbers: compared after parsing (`1.0` and `1` are equal)
- Multi-line expected values are split by line, then each line is JSON-parsed and compared
- **Array order is preserved**: array fields such as `params`, `union`, `object` must preserve declaration order. Array comparison is order-sensitive.
