# FSONL E2E Test Specification v0.1

언어 독립적인 E2E 테스트 규격. 모든 FSONL 구현체는 이 규격에 따라 검증된다.

## 설계 원칙

- 각 구현체는 **라이브러리**(핵심)와 이를 감싸는 **CLI executable**(테스트용 래퍼)로 구성된다.
- CLI는 최소한의 포맷 맞추기만 담당하며, 파싱 로직은 라이브러리에 있어야 한다.
- 테스트는 CLI를 통해 실행되므로 특정 언어에 종속되지 않는다.

---

## 1. CLI 인터페이스 규약

### 1.1. 명령

```bash
fsonl parse                    # 기본: Stage 2 (bind)
fsonl parse --raw              # Stage 1 (raw, Syntax Parse → AST)
fsonl parse --schema           # @schema 디렉티브만 출력 (엔트리 무시)
```

- 모든 모드에서 `@schema` 디렉티브는 엔트리 출력에 포함하지 않는다.
- `--schema` 모드에서만 `@schema` 디렉티브를 출력하며, 엔트리는 무시한다.
- `--raw`과 `--schema`는 상호 배타적이다.

#### 1.1.1. `--define`

파일 외부에서 code schema를 주입한다. 여러 타입을 위해 반복 사용할 수 있다.

```bash
fsonl parse --define '@schema rm(target: string)'
fsonl parse --define '@schema rm(target: string)' --define '@schema cp(src: string, dst: string)'
```

- `--define`과 파일 내 `@schema`가 공존하면 code schema(`--define`)와 file schema(`@schema`) 간 **교차 검증**(§8.7)이 수행된다.
- `--raw`, `--schema` 모드에서는 `--define`을 받지만 효과가 없다 (Stage 1은 바인딩을 수행하지 않음).

#### 1.1.2. `--extra-fields`

바인딩 시 미선언 named argument에 대한 정책을 제어한다 (§9.3).

```bash
fsonl parse --extra-fields error     # 기본값: bind_error 발생
fsonl parse --extra-fields preserve  # 미선언 named arg를 출력에 유지
fsonl parse --extra-fields strip     # 미선언 named arg를 조용히 제거
```

- bind 모드에서만 적용된다.

### 1.2. 입력

- stdin으로 FSONL 텍스트를 받는다.

```bash
echo 'rm("tmp.log")' | fsonl parse
```

### 1.3. 성공 출력

- 종료 코드: `0`
- stdout: JSONL — 한 줄당 하나의 JSON
- `@schema` 디렉티브는 `--schema` 모드에서만 출력한다. 다른 모드에서는 출력하지 않는다.
- 주석과 빈 줄은 출력에서 무시한다.

### 1.4. 에러 출력

- 종료 코드: `1`
- **첫 에러에서 즉시 중단한다.**
- 에러 이전까지 처리된 줄의 결과는 stdout에 출력될 수 있다 (스트리밍 특성상 이미 출력된 데이터는 되돌릴 수 없음).
- **테스트에서는 에러 시 stdout을 검증하지 않는다.** stdout은 로그 기록 용도로만 사용된다.
- stderr 첫 줄: `<에러종류>:<줄번호>` (파싱 가능한 고정 포맷)
- stderr 이후: 자유 형식 설명

에러 종류:

| 에러 종류 | 설명 |
|-----------|------|
| `syntax_error` | §9.1 문법 에러 |
| `schema_error` | §9.2 스키마 에러 |
| `bind_error` | §9.3 바인딩 에러 |

예시:

```
syntax_error:3
Unexpected token after ')' at line 3, column 15
```

---

## 2. 출력 포맷

### 2.1. 엔트리 (1단계 AST)

```json
{"type": "rm", "positional": ["tmp.log"], "named": {"force": true}}
```

- `type`: 항상 포함
- `positional`: 항상 포함 (비어 있으면 `[]`)
- `named`: 항상 포함 (비어 있으면 `{}`)

### 2.2. `@schema` 디렉티브

```json
{"@schema": "rm", "params": [
  {"name": "target", "kind": "positional", "type": "string", "optional": false, "variadic": false, "has_default": false, "default": null},
  {"name": "force", "kind": "named", "type": "bool", "optional": true, "variadic": false, "has_default": true, "default": false}
]}
```

#### 파라미터 필드

모든 필드는 항상 포함된다 (정적 구조).

| 필드 | 타입 | 설명 |
|------|------|------|
| `name` | string | 파라미터 이름 |
| `kind` | string | `"positional"` 또는 `"named"` |
| `type` | string \| object | 타입 표현 (§2.3 참조) |
| `optional` | bool | 생략 가능 여부 |
| `variadic` | bool | 가변 인자 여부 |
| `has_default` | bool | 기본값 존재 여부 |
| `default` | any | 기본값. `has_default`가 `false`이면 `null` |

#### 제약 조건

- `has_default`가 `true`이면 `optional`은 반드시 `true`여야 한다 (SPEC §8.3: 기본값이 있으면 optional 암시).

#### 가변 인자 예시

```
@schema log(level: string, *msg: string[])
```

```json
{"@schema": "log", "params": [
  {"name": "level", "kind": "positional", "type": "string", "optional": false, "variadic": false, "has_default": false, "default": null},
  {"name": "msg", "kind": "positional", "type": {"array": "string"}, "optional": false, "variadic": true, "has_default": false, "default": null}
]}
```

### 2.3. 타입 표현

단순 타입은 문자열, 복합 타입은 객체로 표현한다.

| FSONL 스키마 타입 | JSON 표현 |
|-------------------|-----------|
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

### 2.4. 엔트리 (2단계 Bind)

스키마가 적용되면 플랫한 객체로 출력된다.

```json
{"type": "rm", "target": "tmp.log", "force": false}
```

- `positional`/`named` 구분이 사라진다.
- 기본값이 채워진다.
- 기본값이 없는 optional 인자가 생략되면 해당 키는 출력에 포함하지 않는다.
- 고정 구조 객체(`{ key: type }`)의 스키마에 없는 추가 키는 기본적으로 에러이다.
- 스키마가 없는 타입은 1단계 AST로 fallback한다.

---

## 3. 테스트 케이스 포맷

TOML 파일에 `[[test]]` 배열로 작성한다.

### 3.1. 성공 케이스

```toml
[[test]]
name = "basic positional and named"
input = 'rm("tmp.log", force=true)'
expected = '{"type":"rm","positional":["tmp.log"],"named":{"force":true}}'
```

### 3.2. 에러 케이스

```toml
[[test]]
name = "trailing comma is error"
input = 'rm("a",)'
error = "syntax_error:1"
```

### 3.3. 여러 줄 입력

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

### 3.4. 메타 섹션

파일 상단에 `[meta]`로 테스트 실행 모드를 지정한다.

```toml
[meta]
mode = "bind"  # "bind" (기본값) 또는 "raw" 또는 "schema"
```

- `"bind"`: `fsonl parse`로 실행 (기본값, 생략 가능)
- `"raw"`: `fsonl parse --raw`로 실행 (Stage 1)
- `"schema"`: `fsonl parse --schema`로 실행 (@schema만 출력)

### 3.5. 필드 규칙

- `name`: 필수. 테스트 이름.
- `input`: 필수. FSONL 입력 텍스트.
- `expected`: 성공 케이스. stdout과 비교할 JSON(L). JSON 파싱 후 의미적 비교.
- `error`: 에러 케이스. stderr 첫 줄과 매칭.
- `expected`와 `error`는 상호 배타적 — 둘 중 하나만 존재해야 한다.
- `code_schema`: 선택. `@schema` 디렉티브의 멀티라인 문자열. `--define`으로 code schema를 주입한다. 비어있지 않은 각 줄이 별도의 `--define` 인자가 된다.
- `extra_fields`: 선택. `error`, `preserve`, `strip` 중 하나. CLI에 `--extra-fields`로 전달된다.

---

## 4. 테스트 파일 구성

```
tests/
  parse/
    entry.toml          # §2 타입이름, 괄호, trailing
    values.toml         # §4 문자열, 숫자, bool, null, 배열, 객체
    args.toml           # §3 positional, named, 공백, trailing comma
    comments.toml       # §5 주석, 빈 줄
    schema.toml         # §8 @schema 디렉티브 파싱 (mode=schema)
    encoding.toml       # BOM 처리, CRLF/LF 줄바꿈, no-final-newline
    encoding_bind.toml  # bind 모드에서의 BOM 처리
    raw_extra_keys.toml # Stage 1에서 미선언 named arg 보존 (mode=raw)
    edge_cases.toml     # true/false/null 타입이름, URL 내 // 등 성공 엣지 케이스
  error/
    syntax.toml         # §9.1 문법 에러 모음 (mode=raw)
    schema.toml         # §9.2 스키마 에러 모음 (mode=bind)
    bind.toml           # §9.3 바인딩 에러 모음 (mode=bind)
  bind/
    schema_bind.toml    # §6.2 스키마 바인딩, 기본값, 타입 검증
    variadic.toml       # 가변 인자 바인딩 성공
    extra_keys.toml     # 고정 구조 객체의 추가 키 제거
    cross_validation.toml   # §8.7 code schema와 file schema 교차 검증
    extra_fields_policy.toml # §9.3 ExtraFieldPolicy 옵션 (error/preserve/strip)
  schema/
    schema_output.toml  # --schema: @schema 디렉티브만 출력 (mode=schema)
```

### 4.1. encoding.toml 커버리지

- UTF-8 BOM이 있는 입력 (무시되어야 함). TOML 유니코드 이스케이프 `\uFEFF`로 표현한다
- `\r\n` 줄바꿈
- `\n` 줄바꿈
- 마지막 줄에 줄바꿈 없는 입력
- `\r` 단독은 줄 종료가 아니며 문법 에러이다

### 4.2. edge_cases.toml 커버리지 (성공하는 엣지 케이스)

- `true`, `false`, `null`을 타입 이름으로 사용: `true()`, `false("a")`, `null(1)`
- 값 내부의 `//`는 주석이 아님: `call("http://example.com")`
- 한 글자 및 긴 타입 이름
- 객체 값 내부의 `"type"` 키 (허용)
- 빈 객체/배열을 named arg 값으로 사용
- 문자열 내부의 등호
- 식별자와 유사한 named 키 (`truefalse`)
- 공백만 있는 인자 목록

### 4.3. error/syntax.toml 추가 커버리지

§9.1 기본 케이스에 더해 다음을 포함한다:

- named arg 키로 `type` 사용 시 에러: `event("hello", type="warn")`
- 인자 목록 내부에서 값 리터럴 밖의 `//`는 에러: `rm("a" // comment)`
- 중복 named arg 에러: `rm("a", force=true, force=false)`
- `NaN`, `Infinity`, `-Infinity` 리터럴 거부
- 양수 부호 거부: `+42`
- 따옴표 없는 객체 키 거부: `{key: "val"}`
- 비마지막 가변 인자: `@schema x(*a: string[], b: number)`

### 4.4. error/schema.toml 커버리지

- `@schema` 선언 순서 위반 (엔트리 뒤에 선언 시 에러)
- `@schema` 동일 타입 중복 선언 시 에러

### 4.5. error/bind.toml 커버리지

- 필수 positional 인자 누락
- positional 인자 초과
- 미선언 named arg 에러 (가변 인자 스키마 포함)
- 타입 불일치 (string vs number, bool vs string)
- 파라미터 없는 스키마 위반 (positional 및 named)
- non-nullable 타입에 null 값
- 배열 요소 타입 불일치 (`string[]`에 `[1, 2]`)
- union 타입 불일치 (어느 branch에도 안 맞는 값)
- 객체 필수 필드 누락

### 4.6. bind/schema_bind.toml 커버리지

- positional 인자 바인딩: `rm("a")` → `{"type":"rm","target":"a"}`
- named 인자 바인딩: `rm("a", force=true)` → `{"type":"rm","target":"a","force":true}`
- 기본값 적용: `@schema rm(target: string, --force?: bool = false)` + `rm("a")` → `force`가 `false`로 채워짐
- 기본값 없는 optional 생략: 해당 키가 출력에 포함되지 않음
- 타입 검증 성공: 각 타입(string, number, bool, null, array, object)별 정상 바인딩

### 4.7. bind/variadic.toml 커버리지

- 가변 인자 0개: `log("info")` → `{"type":"log","level":"info","msg":[]}`
- 가변 인자 여러 개: `log("info", "hello", "world")` → `msg: ["hello", "world"]`
- 가변 인자 + named arg 조합: 선언된 named arg와 함께 사용

### 4.8. bind/extra_keys.toml 커버리지

- 고정 구조 객체에서 스키마에 없는 키가 있으면 에러 (기본 정책)
- 중첩 객체에서의 추가 키 에러
- optional 필드가 존재하는 경우와 없는 경우

### 4.9. bind/cross_validation.toml 커버리지

`code_schema` 필드로 `--define`을 통해 code schema를 주입하는 테스트.

- 동일한 code schema와 file schema: 바인딩 성공
- 파라미터 수 불일치: `schema_error`
- 파라미터 이름 불일치: `schema_error`
- 파라미터 종류 불일치 (positional vs named): `schema_error`
- 파라미터 타입 불일치: `schema_error`
- optional 상태 불일치: `schema_error`
- 기본값 존재 불일치: `schema_error`
- 기본값 값 불일치: `schema_error`
- code schema만 있는 경우 (file schema 없음): 바인딩 성공
- 여러 타입의 code schema

### 4.10. bind/extra_fields_policy.toml 커버리지

`extra_fields` 필드로 `--extra-fields` CLI 옵션을 설정하는 테스트.

- 기본값 (error): 미선언 named arg가 `bind_error` 발생
- 명시적 error: 기본값과 동일 동작
- preserve: 미선언 named arg를 출력에 유지
- strip: 미선언 named arg를 조용히 제거

### 4.11. schema/schema_output.toml 커버리지 (mode=schema)

- `@schema`만 출력, 엔트리는 무시
- 여러 `@schema` 선언 시 모두 출력
- `@schema` 없는 입력: stdout 비어있음, exit 0

---

## 5. 테스트 러너

### 5.1. 실행

```bash
python run_tests.py --bin ./fsonl tests/
```

- `--bin`: 테스트할 실행 파일 경로
- 마지막 인자: 테스트 디렉토리 또는 특정 .toml 파일

### 5.2. 출력

```
PASS  parse/entry.toml :: basic entry
PASS  parse/entry.toml :: empty args
FAIL  parse/args.toml :: trailing comma
  expected exit code 1, got 0
```

실패 시 expected/actual diff를 표시한다.

### 5.3. 로그

```bash
python run_tests.py --bin ./fsonl --log result.log tests/
```

`--log` 옵션으로 세부 로그(stdin, stdout, stderr, exit code)를 파일에 저장한다.

### 5.4. 구현

- Python 3.11+ (표준 라이브러리 `tomllib` 사용)
- 외부 의존성 없음

---

## 6. 비교 규칙

- JSON 파싱 후 **의미적 비교** (키 순서 무관)
- 숫자: 파싱 후 비교 (`1.0`과 `1`은 같음)
- 여러 줄 expected는 줄 단위로 분리 후 각 줄을 JSON 파싱하여 비교
- **배열 순서 보존**: `params`, `union`, `object` 등 배열 필드는 선언 순서를 보존해야 한다. 배열 비교는 순서 포함 비교이다.
