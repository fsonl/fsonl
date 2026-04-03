#!/usr/bin/env python3
"""FSONL E2E Test Runner

Usage:
    python run_tests.py --bin ./fsonl tests/
    python run_tests.py --bin ./fsonl --log result.log tests/parse/entry.toml
"""

import argparse
import json
import subprocess
import sys
import tomllib
from pathlib import Path


def collect_tests(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    return sorted(path.rglob("*.toml"))


def run_binary(bin_path: str, subcommand: str, mode: str, input_text: str,
               code_schema: list[str] | None = None,
               extra_fields: str | None = None,
               raw: bool = False,
               allow_extra: bool = False,
               exclude_schema: bool = False) -> tuple[int, str, str]:
    import shlex
    cmd_str = f"{bin_path} {subcommand}"

    if subcommand == "parse":
        if mode == "raw":
            cmd_str += " --raw"
        elif mode == "schema":
            cmd_str += " --schema"

        if code_schema:
            for schema_line in code_schema:
                cmd_str += f" --define {shlex.quote(schema_line)}"

        if extra_fields:
            cmd_str += f" --extra-fields {shlex.quote(extra_fields)}"

    elif subcommand == "serialize":
        if raw:
            cmd_str += " --raw"

        if code_schema:
            for schema_line in code_schema:
                cmd_str += f" --define {shlex.quote(schema_line)}"

        if allow_extra:
            cmd_str += " --allow-extra"

        if exclude_schema:
            cmd_str += " --exclude-schema"

    result = subprocess.run(
        cmd_str,
        shell=True,
        input=input_text,
        capture_output=True,
        text=True,
        timeout=10,
    )
    return result.returncode, result.stdout, result.stderr


def parse_json_lines(text: str) -> list:
    lines = [line for line in text.strip().splitlines() if line.strip()]
    return [json.loads(line) for line in lines]


def compare_jsonl(expected_text: str, actual_text: str) -> tuple[bool, str]:
    try:
        expected = parse_json_lines(expected_text)
    except json.JSONDecodeError as e:
        return False, f"failed to parse expected JSON: {e}"

    try:
        actual = parse_json_lines(actual_text)
    except json.JSONDecodeError as e:
        return False, f"failed to parse actual JSON: {e}"

    if len(expected) != len(actual):
        return False, f"line count mismatch: expected {len(expected)}, got {len(actual)}"

    for i, (exp, act) in enumerate(zip(expected, actual)):
        if exp != act:
            return False, (
                f"mismatch at line {i + 1}:\n"
                f"  expected: {json.dumps(exp, ensure_ascii=False)}\n"
                f"  actual:   {json.dumps(act, ensure_ascii=False)}"
            )

    return True, ""


def compare_text(expected_text: str, actual_text: str) -> tuple[bool, str]:
    """Line-by-line exact text comparison for serialize output."""
    expected_lines = [line for line in expected_text.strip().splitlines() if line.strip()]
    actual_lines = [line for line in actual_text.strip().splitlines() if line.strip()]

    if len(expected_lines) != len(actual_lines):
        return False, (
            f"line count mismatch: expected {len(expected_lines)}, got {len(actual_lines)}\n"
            f"  expected: {expected_lines}\n"
            f"  actual:   {actual_lines}"
        )

    for i, (exp, act) in enumerate(zip(expected_lines, actual_lines)):
        if exp != act:
            return False, (
                f"mismatch at line {i + 1}:\n"
                f"  expected: {exp!r}\n"
                f"  actual:   {act!r}"
            )

    return True, ""


def check_error(expected_error: str, stderr: str) -> tuple[bool, str]:
    first_line = stderr.split("\n")[0].strip() if stderr else ""
    if first_line == expected_error:
        return True, ""
    return False, f"stderr first line mismatch:\n  expected: {expected_error}\n  actual:   {first_line}"


def run_test(test: dict, bin_path: str, mode: str, is_serialize: bool = False) -> tuple[bool, str, dict]:
    input_text = test["input"]

    # Parse code_schema: multiline string → list of lines
    code_schema = None
    raw_cs = test.get("code_schema")
    if raw_cs:
        code_schema = [line for line in raw_cs.strip().splitlines() if line.strip()]

    extra_fields = test.get("extra_fields")
    raw = test.get("raw", False)
    allow_extra = test.get("allow_extra", False)
    exclude_schema = test.get("exclude_schema", False)
    reparse_mode = test.get("reparse_mode")

    if is_serialize:
        subcommand = "serialize"
    else:
        subcommand = "parse"

    exit_code, stdout, stderr = run_binary(
        bin_path, subcommand, mode, input_text,
        code_schema=code_schema, extra_fields=extra_fields,
        raw=raw, allow_extra=allow_extra, exclude_schema=exclude_schema)

    log = {
        "input": input_text,
        "exit_code": exit_code,
        "stdout": stdout,
        "stderr": stderr,
    }

    if "expected" in test:
        expected = test["expected"]
        if exit_code != 0:
            return False, f"expected exit 0, got {exit_code}\n  stderr: {stderr.strip()}", log
        if stderr.strip():
            return False, f"expected empty stderr on success, got:\n  {stderr.strip()}", log

        # empty expected = empty stdout
        if not expected.strip() and not stdout.strip():
            return True, "", log
        if not expected.strip():
            return False, f"expected empty stdout, got:\n  {stdout.strip()}", log

        # Roundtrip: serialize → parse, then compare JSONL
        if reparse_mode is not None:
            reparse_raw = reparse_mode == "raw"
            reparse_subcommand = "parse"
            reparse_parse_mode = "raw" if reparse_raw else "bind"

            rc2, stdout2, stderr2 = run_binary(
                bin_path, reparse_subcommand, reparse_parse_mode, stdout,
                code_schema=code_schema)

            log["reparse_exit_code"] = rc2
            log["reparse_stdout"] = stdout2
            log["reparse_stderr"] = stderr2

            if rc2 != 0:
                return False, f"reparse failed with exit {rc2}\n  stderr: {stderr2.strip()}", log

            ok, msg = compare_jsonl(expected, stdout2)
            return ok, msg, log

        # Serialize mode: text comparison
        if is_serialize:
            ok, msg = compare_text(expected, stdout)
            return ok, msg, log

        # Parse mode: JSONL comparison
        ok, msg = compare_jsonl(expected, stdout)
        return ok, msg, log

    elif "error" in test:
        expected_error = test["error"]
        if exit_code != 1:
            return False, f"expected exit 1 (error), got exit {exit_code}\n  stdout: {stdout.strip()}\n  stderr: {stderr.strip()}", log

        ok, msg = check_error(expected_error, stderr)
        return ok, msg, log

    else:
        return False, "test has neither 'expected' nor 'error' field", log


def main():
    parser = argparse.ArgumentParser(description="FSONL E2E Test Runner")
    parser.add_argument("--bin", required=True, help="path to fsonl executable")
    parser.add_argument("--log", help="write detailed log to file")
    parser.add_argument("path", help="test directory or .toml file")
    args = parser.parse_args()

    test_path = Path(args.path)
    if not test_path.exists():
        print(f"Error: {test_path} does not exist", file=sys.stderr)
        sys.exit(2)

    toml_files = collect_tests(test_path)
    if not toml_files:
        print(f"Error: no .toml files found in {test_path}", file=sys.stderr)
        sys.exit(2)

    passed = 0
    failed = 0
    log_entries = []

    for toml_file in toml_files:
        with open(toml_file, "rb") as f:
            data = tomllib.load(f)

        meta = data.get("meta", {})
        mode = meta.get("mode", "bind")
        is_serialize = mode == "serialize"
        # meta-level raw applies to all tests in the file
        meta_raw = meta.get("raw", False)

        tests = data.get("test", [])
        rel_path = toml_file.relative_to(test_path) if test_path.is_dir() else toml_file.name

        for test in tests:
            name = test.get("name", "<unnamed>")
            label = f"{rel_path} :: {name}"

            # Inherit meta-level raw if test doesn't override
            if meta_raw and "raw" not in test:
                test["raw"] = meta_raw

            try:
                ok, msg, log = run_test(test, args.bin, mode, is_serialize=is_serialize)
            except subprocess.TimeoutExpired:
                ok, msg = False, "timeout (10s)"
                log = {"input": test.get("input", ""), "exit_code": -1, "stdout": "", "stderr": "timeout"}
            except FileNotFoundError:
                print(f"Error: binary not found: {args.bin}", file=sys.stderr)
                sys.exit(2)

            if ok:
                print(f"PASS  {label}")
                passed += 1
            else:
                print(f"FAIL  {label}")
                for line in msg.splitlines():
                    print(f"  {line}")
                failed += 1

            log_entries.append({"test": label, "ok": ok, "message": msg, **log})

    # summary
    total = passed + failed
    print(f"\n{passed}/{total} passed", end="")
    if failed > 0:
        print(f", {failed} failed")
    else:
        print()

    # write log file
    if args.log:
        with open(args.log, "w") as f:
            for entry in log_entries:
                f.write(f"{'PASS' if entry['ok'] else 'FAIL'}  {entry['test']}\n")
                f.write(f"  input:     {entry.get('input', '')!r}\n")
                f.write(f"  exit_code: {entry.get('exit_code', '')}\n")
                f.write(f"  stdout:    {entry.get('stdout', '')!r}\n")
                f.write(f"  stderr:    {entry.get('stderr', '')!r}\n")
                if entry.get("message"):
                    f.write(f"  message:   {entry['message']}\n")
                f.write("\n")
        print(f"Log written to {args.log}")

    sys.exit(1 if failed > 0 else 0)


if __name__ == "__main__":
    main()
