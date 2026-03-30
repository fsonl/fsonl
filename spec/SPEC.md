# FSONL Specification v0.1

**Function-Styled Object Notation Lines**

A line-oriented serialization format where the record type is immediately visible at the beginning of each line.
The syntax borrows the form of a function call, but represents type-tagged structured data records rather than executable call expressions.

The formal grammar is defined in [GRAMMAR.ko.peg](GRAMMAR.ko.peg).

## Design Goals

- Type visibility: the type is immediately apparent at the beginning of each line
- Compact representation of positional arguments via schema binding
- Optimized for line-oriented streaming, append, and logging

## Non-goals

- **No multiline support.** Designed for line-oriented streaming and append. Multiline is intentionally not supported.
- **No complex nested data representation.** If deeply nested objects are the primary data, JSON or other formats are more suitable.
- **Not an executable DSL.** Entries look like function calls, but are type-tagged record literals. Execution semantics are defined by consumers outside the format.

## File

- Extension: `.fsonl`
- MIME type: `text/fsonl`
- Encoding: UTF-8 required (without BOM). If a BOM is present, it is ignored.
- Line terminators: `\n` or `\r\n`. A standalone `\r` is not recognized as a line terminator and is not treated as whitespace. If `\r` appears at a position not immediately before `\n`, it is a syntax error.
- One line = one entry

---

## 1. Grammar Layers

The FSONL grammar consists of three layers.

| Layer | Description | Grammar |
|-------|-------------|---------|
| Entry layer | Overall entry structure | `type(...)` |
| Argument layer | Separation of positional / named arguments | `arg1, arg2, key=value` |
| Value layer | Value of each argument | JSON value grammar |

Value literal grammar follows JSON values. Entry and schema grammars are FSONL-specific.

---

## 2. Entry

One entry per line. The format is `type(args)`.

```
type()
type(arg1, arg2)
type(arg1, key=value)
type({ "key": "value" })
```

### 2.1. Type Name

- Pattern: `[a-zA-Z_][a-zA-Z0-9_]*`
- Must be the first non-whitespace token on the line (leading spaces/tabs are allowed).
- No whitespace is allowed between the type name and the opening `(`. `rm(...)` OK, `rm (...)` error.
- Mapped to the reserved key `"type"` in the parse result (stored as a string value).
- `true`, `false`, `null` are valid type names. They are stored as `"type": "null"` (string), which distinguishes them from the value literal `null`.

### 2.2. Line Structure

After the closing `)` of an entry, only the following are allowed:

- Whitespace
- `//` comments
- Line terminator

Any other character is a syntax error.

---

## 3. Argument Rules

### 3.1. Positional Args

- Order-based.
- Must always appear before named args.
- Names are assigned by the schema.

### 3.2. Named Args

- `key=value` format.
- Keys are unquoted identifiers: `[a-zA-Z_][a-zA-Z0-9_]*`
- Can only appear after positional args.
- Order-independent.
- No duplicates (using the same key twice is an error).

Named arg keys and schema parameter names follow identifier rules, so kebab-case (`dry-run`) and keys containing spaces are not allowed. If such keys are needed, wrap them in an object value.

### 3.3. Whitespace Rules

Whitespace is freely allowed inside argument lists:

- Whitespace before/after `,` is allowed: `rm("a", force=true)` OK
- Whitespace before/after `=` is allowed: `rm("a", force = true)` OK
- Whitespace after `(` and before `)` is allowed: `rm( "a", force=true )` OK
- Whitespace between the type name and `(` is not allowed (see §2.1).

### 3.4. Trailing Comma

Forbidden. A `,` after the last argument is a syntax error.

```
rm("a", force=true)    // OK
rm("a", force=true,)   // error
```

### 3.5. Examples

```
rm("tmp.log", force=true, detail={})
call("ls -al")
rename("a.txt", "b.txt")
```

---

## 4. Value Literals

Value literals follow JSON value grammar.

- **String**: `"hello"` — only double quotes are allowed. Escapes follow JSON rules (`\"`, `\\`, `\n`, `\t`, `\uXXXX`, etc.). Raw newlines (actual newline characters) inside strings are not allowed; use the escape sequence `\n` for newlines.
- **Number**: `1`, `3.14`, `-10`, `1e3` — JSON number. Leading zeros (`01`), `NaN`, `Infinity` are not allowed.
- **Boolean**: `true`, `false`
- **null**: `null`
- **Array**: `[1, 2, 3]`
- **Object**: `{ "key": "value" }` — object keys must be double-quoted per JSON rules.

---

## 5. Comments and Blank Lines

- Comments: `//`. Allowed both on standalone lines and inline after an entry.
- Blank lines: ignored.
- Comments are only valid **after** the closing `)`. `//` outside value literals within the argument list (`(` ~ `)`) is a syntax error.
- `//` inside strings, arrays, or objects is not interpreted as a comment (it is part of the value literal).

```
// File cleanup
rm("tmp.log", force=true)   // Force delete
call("http://example.com")  // The // in the URL is inside a string
rename("a.txt", "b.txt")
```

---

## 6. Parsing Model

FSONL parsing consists of two stages.

### 6.1. Stage 1: Syntax Parse → AST

Pure grammar parsing without a schema. All FSONL parsers must support this stage.

The Stage 1 parser must also parse the grammar structure of `@schema` lines. However, applying schemas to entries (binding, type validation) is the responsibility of Stage 2.

```
rm("abc", force=true)
```

Result (AST):

```json
{
  "type": "rm",
  "positional": ["abc"],
  "named": { "force": true }
}
```

### 6.2. Stage 2: Schema Bind → Typed Object

Assigns names to positional arguments based on the schema, applies defaults, and validates types. This stage is optional.

Schemas can come from two sources:

- **Code schema:** Defined in application code (structs, classes, builders, etc.). The primary authority for binding.
- **File schema (`@schema`):** A directive within the `.fsonl` file. Used as a readability hint and for cross-validation.

See §8.7 for schema precedence and cross-validation.

```
@schema rm(target: string, --force?: bool = false)

rm("abc", force=true)
→ { "type": "rm", "target": "abc", "force": true }

rm("abc")
→ { "type": "rm", "target": "abc", "force": false }
```

### 6.3. Parsing Order

The order for parsing a single line entry:

1. Extract the type name: the identifier before `(`.
2. Parse arguments after `(`: strings, arrays, and objects follow JSON lexical rules internally. Only at the top-level argument list do `,`, `=`, and `)` serve as delimiters.
3. Remainder after `)`: only whitespace and `//` comments are allowed.

---

## 7. Reserved Keys

`"type"` — a reserved key representing the type of an entry in the parse result.

- Cannot be used as a named arg key.
- Cannot be used as a schema parameter name.
- The JSON object key `"type"` inside values is allowed.

```
// OK — "type" inside a value is allowed
event({ "type": "warn", "msg": "hello" })

// Error — cannot use type as a named arg key
event("hello", type="warn")
```

---

## 8. Schema (`@schema`)

Declares the argument structure per type. Positional arguments are listed as-is; named arguments are distinguished with the `--` prefix.
`--` is used only in schema declarations; in actual entries, the `key=value` form is used.

The schema grammar is a meta-language that describes types, and is a separate grammar system from the value grammar (JSON).
In schemas, object type keys are unquoted identifiers (`{ cmd: string[] }`),
while in values, object keys must be quoted per JSON rules (`{ "cmd": ["ls"] }`).

### Design Intent

Since FSONL uses positional arguments, the meaning of each argument is hard to determine from serialized data alone:

```fsonl
rm("tmp.log", true)          // Is the second argument force? recursive? verbose?
```

The `@schema` directive serves as an **inline hint** that tells readers the name and type of each argument.
The actual authority for binding and validation is the code schema; `@schema` plays a supplementary role (see §8.7).

```
@schema rm(target: string, --force?: bool = false)
@schema rename(old: string, new: string)
@schema call(data: { cmd: string[], env?: string[], id?: number })
@schema log(level: string, *msg: string[])
```

### 8.1. Positional Arguments

`name: type` — declared in order.

### 8.2. Named Arguments

`--name: type` or `--name?: type = default`

Default values follow the value literal grammar (§4).

### 8.3. Optional and Nullable

`?` and `| null` are orthogonal concepts.

- `?` = **omittable** — the argument itself does not need to be provided.
- `| null` = **null value allowed** — the argument is provided but its value can be null.
- `= default` = a default value is applied when omitted. If a default exists, the argument is omittable even without `?` (optional is implied).
- An explicit `null` overrides the default value.

```
--name?: string          // omittable, value must be string
--name?: string | null   // omittable, value can be string or null
--name: string | null    // not omittable, value can be string or null
--name: bool = false     // has a default, so omittable
```

### 8.4. Variadic Arguments

`*name: type[]` — allowed only as the last positional argument.

- Accepts zero or more arguments.
- Consumes all remaining positional arguments.
- No additional positional arguments can follow a variadic argument.
- Named arguments **declared in the schema** are allowed after variadic arguments. Named args not declared in the schema are an error (§9.2).

```
@schema log(level: string, *msg: string[])

log("info", "server started", "port 8080")
→ { "type": "log", "level": "info", "msg": ["server started", "port 8080"] }

log("info")
→ { "type": "log", "level": "info", "msg": [] }
```

### 8.5. Type List

| Type | Description |
|------|-------------|
| `string` | String |
| `number` | Number. Any JSON number. e.g., `1`, `-10`, `3.14`, `1e3` |
| `bool` | Boolean |
| `null` | null |
| `any` | Any JSON value allowed (string, number, bool, null, array, object). Only removes type constraints on the value; presence is controlled separately with `?`. |
| `type[]` | Array. Nesting allowed: `string[][]` is an array of string arrays. |
| `(type \| type)[]` | Union array. Wraps a union in parentheses to form an array. e.g., `(string \| number)[]`. |
| `{ key: type }` | Fixed-shape object. No limit on nesting depth. Extra keys not declared in the schema are preserved in Stage 1, but are an error in Stage 2 binding. |
| `type \| type` | Union. Since the type is immediately determined from the text representation of JSON values, it is valid if it matches any of the listed types. `[]` has higher precedence than `\|`: `string \| number[]` is interpreted as `string \| (number[])`. |

### 8.6. Schema Rules

- **Location:** Embedded as `@schema` directives within `.fsonl` files, or defined directly in code.
- **Declaration order:** `@schema` must be declared **before** any entry of that type. An `@schema` appearing after an entry is an error.
- **Scope:** Valid from the declaration to the end of the file.
- **No duplicates:** Declaring `@schema` more than once for the same type within a file is an error.

### 8.7. Schema Precedence

Schemas can be defined in code (code schema) or declared via `@schema` directives within the file (file schema).
When both sources coexist, the precedence and behavior are as follows:

| File schema | Code schema | Behavior |
|-------------|-------------|----------|
| Absent | Absent | bind_error (`allow_unknown=True` enables RawEntry fallback) |
| Absent | Present | Bind using code schema |
| Present | Absent | Bind using file schema (`@schema`) (fallback) |
| Present | Present | Cross-validate, then bind using code schema |

**The code schema is the primary authority for binding.** The file schema is a fallback when no code schema exists.

#### Cross-validation

When both code schema and file schema exist, their structures are compared by default.
Parameter names, kinds (positional/named/variadic), types, optional status, and the existence and values of defaults must match.
Mismatches raise a `schema_error`.

This is a safety mechanism for early detection of **schema drift** between code and data files.

```
Code schema: rm(target: string, --force?: bool, --recursive?: bool)
File schema: @schema rm(target: string, --force?: bool = false)
→ schema_error: parameter count mismatch (code 3, file 2)
```

**Default value rules:** When both code schema and file schema exist, differing default values result in a `schema_error`. The code schema's default values are used for binding.

#### Skipping Cross-validation

An option to skip cross-validation may be provided. This ignores the file's `@schema` and uses only the code schema.
Useful when the file's `@schema` is outdated or inaccurate due to third-party generation.

---

## 9. Error Rules

### 9.1. Syntax Errors

| Situation | Handling |
|-----------|----------|
| Unclosed `)` | Error |
| Malformed string/array/object | Error |
| Positional after named | Error |
| No value after `key=` | Error |
| Trailing comma | Error |
| Whitespace between type name and `(` | Error |
| Characters other than comment/whitespace after `)` | Error |
| `//` outside value literals within argument list | Error |
| Duplicate named arg | Error |
| Using `type` as a named arg key | Error (`'type' is reserved`) |
| Using `type` as a schema parameter name | Error (`'type' is reserved`) |
| Duplicate schema parameter name | Error |
| Positional and named parameter name collision | Error |
| Duplicate field name in fixed-shape object type | Error |
| Default value does not match declared type | Error |

### 9.2. Schema Errors

Applied when there is an issue with the schema definition itself.

Grammar errors within a single `@schema` line (parameter type parse failure, reserved name usage, duplicate parameter names, etc.) are `syntax_error` (§9.1).
Relationship errors across `@schema` lines (duplicate declaration, declaration order, cross-validation) are `schema_error`.

#### File Schema (`@schema`) Errors

| Situation | Handling |
|-----------|----------|
| Duplicate `@schema` declaration for the same type | Error |
| `@schema` declared after an entry of that type | Error |

#### Cross-validation Errors

When both code schema and file schema exist (§8.7):

| Situation | Handling |
|-----------|----------|
| Parameter count mismatch | Error |
| Parameter name mismatch | Error |
| Parameter kind mismatch (positional/named/variadic) | Error |
| Parameter type mismatch | Error |
| Optional status mismatch | Error |
| Default existence mismatch | Error |
| Default value mismatch | Error |

### 9.3. Bind Errors

Applied when data does not conform to the schema during entry binding.

| Situation | Handling |
|-----------|----------|
| Missing required positional | Error |
| Excess positional count (when not variadic) | Error |
| Named arg not in schema | Error by default. Implementations may provide error / preserve / strip policy options. This policy applies only to entry-level named args; extra keys inside fixed-shape object values are always an error. |
| Type mismatch | Error |

### 9.4. Error Recovery

Error recovery strategies in libraries (skip line, abort immediately, etc.) are determined by the implementation. However, CLI interfaces must abort immediately on the first error (see TEST_SPEC). Error reports must include the relevant line number.

### 9.5. Types Without Schema

In Stage 1 parsing (Syntax Parse), types without a schema are not syntax errors.

Behavior in Stage 2 binding mode:
- Default: types without a schema raise a `bind_error`.
- The `allow_unknown=True` option enables Stage 1 AST (RawEntry) fallback.

Stage 1 AST form:

```
event("hello", 1, flag=true)
→ { "type": "event", "positional": ["hello", 1], "named": { "flag": true } }
```

---

## 10. Complete Example

```fsonl
// Schema declarations
@schema rm(target: string, --force?: bool = false)
@schema rename(old: string, new: string)
@schema call(data: { cmd: string[], env?: string[] })
@schema log(level: string, *msg: string[])
@schema response(status: number, --body?: any = null)

// Basic usage
rm("tmp.log")
rm("cache/", force=true)
rename("old.txt", "new.txt")

// Object argument
call({ "cmd": ["ls", "-al"], "env": ["PATH=/usr/bin"] })

// Variadic arguments
log("info", "server started", "port 8080")
log("error", "connection failed")

// With named args
response(200, body={ "data": [1, 2, 3] })
response(404)

// Type without schema — returned as AST
custom_event("hello", 42, verbose=true)

// Comments
rm("debug.log")  // Delete debug log
```
