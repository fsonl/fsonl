[한국어](README.ko.md)

# FSONL

**Function-Styled Object Notation Lines**

A line-based serialization format where each record's type is immediately visible at the start of the line.

```
@schema rm(target: string, --force?: bool = false)
rm("tmp.log", force=true)
rm("/var/cache")
log("info", "server started")
```

## Why FSONL?

- **Type visibility** -- record type appears first, immediately identifying each line
- **Schema binding** -- positional args for compact notation, named args for clarity
- **Line-oriented** -- optimized for streaming, append, and log files
- **JSON-compatible values** -- strings, numbers, booleans, null, arrays, objects

## Specification

- [SPEC.md](spec/SPEC.md) -- Language specification
- [TEST_SPEC.md](spec/TEST_SPEC.md) -- Language-independent E2E test specification
- [GRAMMAR.ko.peg](spec/GRAMMAR.ko.peg) -- PEG formal grammar (Korean)

Korean: [SPEC.ko.md](spec/SPEC.ko.md), [TEST_SPEC.ko.md](spec/TEST_SPEC.ko.md)

## Implementations

| Language | Repository | Status |
|----------|------------|--------|
| Python | [fsonl-py](https://github.com/fsonl/fsonl-py) | v0.1.0 |

## Example

```
@schema rm(target: string, --force?: bool = false)
@schema log(level: string, *msg: string[])

rm("tmp.log", force=true)
rm("/var/cache")
log("info", "server started", "port 8080")
```

## File Format

- Extension: `.fsonl`
- MIME type: `text/fsonl`
- Encoding: UTF-8
- One entry per line

## License

MIT
