# FSONL Specification v0.1

**Function-Styled Object Notation Lines**

각 줄의 레코드 타입이 선두에 즉시 드러나는 줄 단위 직렬화 포맷.
문법은 함수 호출 형태를 차용하지만, 실행 가능한 호출 표현식이 아니라 타입 태그가 붙은 구조화 데이터 레코드를 표현한다.

형식 문법은 [GRAMMAR.ko.peg](GRAMMAR.ko.peg)에 정의되어 있다.

## 설계 목적

- 타입의 시인성(visibility): 줄 선두에 타입이 바로 드러남
- schema binding으로 positional 인자를 compact하게 표현 가능
- 줄 단위 스트리밍, append, 로그 기록에 최적화

## 비목표 (Non-goals)

- **멀티라인 지원 없음.** 줄 단위 스트리밍과 append를 위해 설계되었다. 멀티라인은 의도적으로 지원하지 않는다.
- **복잡한 중첩 데이터 표현.** 깊은 중첩 객체가 주 데이터라면 JSON이나 다른 포맷이 더 적합하다.
- **실행 가능한 DSL이 아니다.** 엔트리는 함수 호출처럼 보이지만, 타입 태그가 붙은 레코드 리터럴이다. 실행 의미는 포맷 외부 소비자가 정의한다.

## 파일

- 확장자: `.fsonl`
- MIME type: `text/fsonl`
- 인코딩: UTF-8 필수 (BOM 없이). BOM이 있을 경우 무시한다.
- 줄 종료 문자: `\n` 또는 `\r\n`. `\r` 단독은 줄 종료로 인식하지 않으며, 공백으로도 취급하지 않는다. `\r`이 `\n` 앞이 아닌 위치에 나타나면 문법 에러이다.
- 한 줄 = 한 엔트리

---

## 1. 문법 계층

FSONL 문법은 세 계층으로 구성된다.

| 계층 | 설명 | 문법 |
|------|------|------|
| Entry layer | 엔트리 전체 구조 | `type(...)` |
| Argument layer | positional / named 인자 분리 | `arg1, arg2, key=value` |
| Value layer | 각 인자의 값 | JSON 값 문법 |

값 리터럴 문법은 JSON 값을 따른다. 엔트리와 스키마 문법은 FSONL 고유 문법이다.

---

## 2. 엔트리

한 줄에 하나의 엔트리. 형식은 `type(args)`.

```
type()
type(arg1, arg2)
type(arg1, key=value)
type({ "key": "value" })
```

### 2.1. 타입 이름

- 패턴: `[a-zA-Z_][a-zA-Z0-9_]*`
- 줄의 첫 비공백 토큰이어야 한다 (선행 공백/탭 허용).
- 타입 이름과 여는 `(` 사이에 공백은 허용하지 않는다. `rm(...)` OK, `rm (...)` 에러.
- 파싱 결과에서 `"type"` 예약 키로 매핑된다 (문자열 값으로 저장).
- `true`, `false`, `null`도 유효한 타입 이름이다. `"type": "null"`(문자열)로 저장되므로 값 리터럴 `null`과 구분된다.

### 2.2. 줄 구조

엔트리의 닫는 `)` 이후에는 다음만 허용된다:

- 공백
- `//` 주석
- 줄 종료

그 외 문자가 나오면 문법 에러이다.

---

## 3. 인자 규칙

### 3.1. Positional args

- 순서 기반.
- 항상 named args보다 앞에 위치한다.
- 스키마에 의해 이름이 부여된다.

### 3.2. Named args

- `key=value` 형식.
- 키는 비따옴표 식별자: `[a-zA-Z_][a-zA-Z0-9_]*`
- positional 뒤에만 올 수 있다.
- 순서 무관.
- 중복 금지 (같은 키 두 번 사용 시 에러).

named arg 키 및 스키마 파라미터명은 식별자 규칙을 따르므로, kebab-case(`dry-run`) 및 공백 포함 키는 사용 불가. 이런 키가 필요하면 객체 값으로 감싼다.

### 3.3. 공백 규칙

인자 목록 내부에서 공백은 자유롭게 허용된다:

- `,` 앞뒤 공백 허용: `rm("a", force=true)` OK
- `=` 앞뒤 공백 허용: `rm("a", force = true)` OK
- `(` 뒤, `)` 앞 공백 허용: `rm( "a", force=true )` OK
- 타입 이름과 `(` 사이 공백은 불허 (§2.1 참조).

### 3.4. Trailing comma

금지. 마지막 인자 뒤의 `,`는 문법 에러이다.

```
rm("a", force=true)    // OK
rm("a", force=true,)   // 에러
```

### 3.5. 예시

```
rm("tmp.log", force=true, detail={})
call("ls -al")
rename("a.txt", "b.txt")
```

---

## 4. 값 리터럴

값 리터럴은 JSON 값 문법을 따른다.

- **문자열**: `"hello"` — 큰따옴표만 허용. 이스케이프는 JSON 규칙(`\"`, `\\`, `\n`, `\t`, `\uXXXX` 등). 문자열 내 raw newline(실제 개행 문자)은 불허하며, 개행이 필요하면 이스케이프 시퀀스 `\n`을 사용한다.
- **숫자**: `1`, `3.14`, `-10`, `1e3` — JSON number. 선행 0(`01`), `NaN`, `Infinity`는 불허한다.
- **불리언**: `true`, `false`
- **null**: `null`
- **배열**: `[1, 2, 3]`
- **객체**: `{ "key": "value" }` — 객체 키는 JSON 규칙에 따라 큰따옴표 필수.

---

## 5. 주석 및 빈 줄

- 주석: `//`. 독립 줄 또는 엔트리 뒤 인라인 모두 허용.
- 빈 줄: 무시.
- 주석은 닫는 `)` **이후**에서만 유효하다. 인자 목록 내부(`(` ~ `)` 사이)에서 값 리터럴 밖의 `//`는 문법 에러이다.
- 문자열, 배열, 객체 내부의 `//`는 주석으로 해석하지 않는다 (값 리터럴의 일부).

```
// 파일 정리
rm("tmp.log", force=true)   // 강제 삭제
call("http://example.com")  // URL 안의 //는 문자열 내부
rename("a.txt", "b.txt")
```

---

## 6. 파싱 모델

FSONL 파싱은 두 단계로 구성된다.

### 6.1. 1단계: Syntax Parse → AST

스키마 없이 순수하게 문법만 해석한다. 모든 FSONL 파서는 이 단계를 반드시 지원해야 한다.

1단계 파서는 `@schema` 줄의 문법 구조도 파싱해야 한다. 단, 스키마를 엔트리에 적용(바인딩, 타입 검증)하는 것은 2단계의 책임이다.

```
rm("abc", force=true)
```

결과 (AST):

```json
{
  "type": "rm",
  "positional": ["abc"],
  "named": { "force": true }
}
```

### 6.2. 2단계: Schema Bind → Typed Object

스키마를 기반으로 positional에 이름을 부여하고, 기본값을 적용하고, 타입을 검증한다. 이 단계는 선택사항이다.

스키마는 두 곳에서 올 수 있다:

- **코드 스키마:** 애플리케이션 코드에서 정의 (구조체, 클래스, 빌더 등). 바인딩의 주된 기준.
- **파일 스키마 (`@schema`):** `.fsonl` 파일 내 디렉티브. 가독성 힌트 및 교차 검증용.

스키마 우선순위와 교차 검증에 대해서는 §8.7을 참조한다.

```
@schema rm(target: string, --force?: bool = false)

rm("abc", force=true)
→ { "type": "rm", "target": "abc", "force": true }

rm("abc")
→ { "type": "rm", "target": "abc", "force": false }
```

### 6.3. 파싱 순서

한 줄의 엔트리를 파싱하는 순서:

1. 타입 이름 추출: `(` 이전의 식별자.
2. `(` 이후 인자 파싱: 문자열, 배열, 객체 내부는 JSON lexical rules를 따른다. top-level argument list에서만 `,`와 `=`와 `)`가 구분자 역할을 한다.
3. `)` 이후 나머지: 공백과 `//` 주석만 허용.

---

## 7. 예약 키

`"type"` — 파싱 결과에서 엔트리의 타입을 나타내는 예약 키.

- named arg 키로 사용 불가.
- 스키마 파라미터명으로 사용 불가.
- 값 내부의 JSON 객체 키 `"type"`은 허용.

```
// OK — 값 내부의 "type"은 허용
event({ "type": "warn", "msg": "hello" })

// 에러 — named arg 키로 type 사용 불가
event("hello", type="warn")
```

---

## 8. 스키마 (`@schema`)

타입별 인자 구조를 선언한다. positional은 그대로, named은 `--` 접두어로 구분한다.
`--`는 스키마 선언에서만 사용되며, 실제 엔트리에서는 `key=value` 형태로 작성한다.

스키마 문법은 타입을 기술하는 메타 언어이며, 값 문법(JSON)과는 별개의 문법 체계이다.
스키마에서 객체 타입의 키는 비따옴표 식별자(`{ cmd: string[] }`)이고,
값에서 객체의 키는 JSON 규칙에 따라 따옴표 필수(`{ "cmd": ["ls"] }`)이다.

### 설계 의도

FSONL은 positional 인자를 사용하므로, 직렬화된 데이터만으로는 각 인자의 의미를 파악하기 어렵다:

```fsonl
rm("tmp.log", true)          // 두 번째 인자가 force? recursive? verbose?
```

`@schema` 디렉티브는 파일을 읽는 사람에게 각 인자의 이름과 타입을 알려주는 **인라인 힌트**이다.
실제 바인딩과 검증의 주체는 코드 스키마이며, `@schema`는 보조적 역할을 한다 (§8.7 참조).

```
@schema rm(target: string, --force?: bool = false)
@schema rename(old: string, new: string)
@schema call(data: { cmd: string[], env?: string[], id?: number })
@schema log(level: string, *msg: string[])
```

### 8.1. Positional 인자

`name: type` — 순서대로 선언한다.

### 8.2. Named 인자

`--name: type` 또는 `--name?: type = default`

기본값은 값 리터럴 문법(§4)을 따른다.

### 8.3. Optional과 Nullable

`?`와 `| null`은 직교(orthogonal)한 개념이다.

- `?` = **생략 가능** — 인자 자체를 넘기지 않아도 된다.
- `| null` = **null 값 허용** — 인자를 넘기되 값이 null일 수 있다.
- `= default` = 생략 시 기본값 적용. 기본값이 있으면 `?` 없이도 생략 가능하다 (optional 암시).
- 명시된 `null`은 기본값을 덮어쓴다.

```
--name?: string          // 생략 가능, 값은 string만
--name?: string | null   // 생략 가능, 값은 string 또는 null
--name: string | null    // 생략 불가, 값은 string 또는 null
--name: bool = false     // 기본값이 있으므로 생략 가능
```

### 8.4. 가변 인자

`*name: type[]` — positional의 마지막에만 허용.

- 0개 이상의 인자를 받는다.
- 남은 positional을 모두 소비한다.
- 가변 인자 뒤에 추가 positional은 불가하다.
- 가변 인자 뒤에 **스키마에 선언된** named는 허용된다. 스키마에 선언되지 않은 named arg는 에러이다 (§9.2).

```
@schema log(level: string, *msg: string[])

log("info", "server started", "port 8080")
→ { "type": "log", "level": "info", "msg": ["server started", "port 8080"] }

log("info")
→ { "type": "log", "level": "info", "msg": [] }
```

### 8.5. 타입 목록

| 타입 | 설명 |
|------|------|
| `string` | 문자열 |
| `number` | 숫자. 모든 JSON number. 예: `1`, `-10`, `3.14`, `1e3` |
| `bool` | 불리언 |
| `null` | null |
| `any` | 모든 JSON 값 허용 (string, number, bool, null, array, object). 값의 타입 제약만 해제하며, 존재 여부는 `?`로 별도 제어한다. |
| `type[]` | 배열. 중첩 허용: `string[][]`은 문자열 배열의 배열. |
| `(type \| type)[]` | 유니온 배열. 괄호로 유니온을 감싸서 배열로 만든다. 예: `(string \| number)[]`. |
| `{ key: type }` | 고정 구조 객체 (fixed-shape object). 중첩 깊이에 제한 없음. 스키마에 선언되지 않은 추가 키는 1단계에서는 보존되며, 2단계 바인딩에서는 에러이다. |
| `type \| type` | 유니온. JSON 값의 텍스트 표현으로 타입이 즉시 결정되므로, 나열된 타입 중 하나라도 매칭되면 유효하다. `[]`는 `\|`보다 우선순위가 높다: `string \| number[]`는 `string \| (number[])`로 해석된다. |

### 8.6. 스키마 규칙

- **위치:** `.fsonl` 파일 내 `@schema` 디렉티브로 내장하거나, 코드에서 직접 정의.
- **선언 순서:** `@schema`는 해당 타입의 엔트리보다 **앞에** 선언되어야 한다. 엔트리 뒤에 나오는 `@schema`는 에러이다.
- **유효 범위:** 선언 이후 파일 끝까지 유효.
- **중복 금지:** 같은 파일 내에서 동일 타입에 대해 `@schema`를 두 번 이상 선언하면 에러.

### 8.7. 스키마 우선순위

스키마는 코드에서 정의하거나(코드 스키마), 파일 내 `@schema` 디렉티브로 선언할 수 있다(파일 스키마).
두 출처가 공존할 때의 우선순위와 동작:

| 파일 스키마 | 코드 스키마 | 동작 |
|------------|-----------|------|
| 없음 | 없음 | bind_error (`allow_unknown=True`일 때만 RawEntry fallback) |
| 없음 | 있음 | 코드 스키마로 바인딩 |
| 있음 | 없음 | 파일 스키마(`@schema`)로 바인딩 (fallback) |
| 있음 | 있음 | 교차 검증 후 코드 스키마로 바인딩 |

**코드 스키마가 바인딩의 주된 기준이다.** 파일 스키마는 코드 스키마가 없을 때의 fallback이다.

#### 교차 검증

코드 스키마와 파일 스키마가 모두 존재할 때, 기본적으로 둘의 구조를 비교한다.
파라미터 이름, 종류(positional/named/variadic), 타입, optional 여부, 기본값의 존재 여부 및 값이 일치해야 한다.
불일치 시 `schema_error`를 발생시킨다.

이는 코드와 데이터 파일 사이의 **스키마 드리프트**(schema drift)를 조기에 감지하기 위한 안전장치이다.

```
코드 스키마: rm(target: string, --force?: bool, --recursive?: bool)
파일 스키마: @schema rm(target: string, --force?: bool = false)
→ schema_error: 파라미터 수 불일치 (코드 3개, 파일 2개)
```

**기본값 규칙:** 코드 스키마와 파일 스키마가 모두 존재할 때, 기본값이 다르면 `schema_error`이다. 바인딩에는 코드 스키마의 기본값을 사용한다.

#### 교차 검증 무시

교차 검증을 생략하는 옵션을 제공할 수 있다. 파일의 `@schema`를 무시하고 코드 스키마만 사용한다.
파일의 `@schema`가 오래되었거나, 제3자가 생성하여 부정확한 경우에 유용하다.

---

## 9. 에러 규칙

### 9.1. 문법 에러 (Syntax Errors)

| 상황 | 처리 |
|------|------|
| 닫히지 않은 `)` | 에러 |
| 문자열/배열/객체 malformed | 에러 |
| named 뒤에 positional | 에러 |
| `key=` 뒤 값 없음 | 에러 |
| trailing comma | 에러 |
| 타입 이름과 `(` 사이에 공백 | 에러 |
| `)` 이후 주석/공백 외 문자 | 에러 |
| 인자 목록 내부에서 값 리터럴 밖의 `//` | 에러 |
| 중복 named arg | 에러 |
| named arg 키로 `type` 사용 | 에러 (`'type' is reserved`) |
| 스키마 파라미터명에 `type` 사용 | 에러 (`'type' is reserved`) |
| 스키마 파라미터명 중복 | 에러 |
| positional과 named 파라미터명 충돌 | 에러 |
| 고정 구조 객체 타입의 필드명 중복 | 에러 |
| 기본값이 선언된 타입과 불일치 | 에러 |

### 9.2. 스키마 에러 (Schema Errors)

스키마 정의 자체에 문제가 있을 때 적용된다.

`@schema` 줄 내부의 문법 에러(파라미터 타입 파싱 실패, 예약어 사용, 중복 파라미터명 등)는 `syntax_error`이다 (§9.1).
`@schema` 줄 간의 관계 에러(중복 선언, 선언 순서, 교차 검증)는 `schema_error`이다.

#### 파일 스키마(`@schema`) 에러

| 상황 | 처리 |
|------|------|
| `@schema` 동일 타입 중복 선언 | 에러 |
| `@schema`가 해당 타입 엔트리 뒤에 선언됨 | 에러 |

#### 교차 검증 에러

코드 스키마와 파일 스키마가 모두 존재할 때 (§8.7):

| 상황 | 처리 |
|------|------|
| 파라미터 수 불일치 | 에러 |
| 파라미터 이름 불일치 | 에러 |
| 파라미터 종류 불일치 (positional/named/variadic) | 에러 |
| 파라미터 타입 불일치 | 에러 |
| optional 여부 불일치 | 에러 |
| 기본값 존재 여부 불일치 | 에러 |
| 기본값 값 불일치 | 에러 |

### 9.3. 바인딩 에러 (Bind Errors)

스키마에 따라 엔트리를 바인딩할 때 데이터가 맞지 않으면 적용된다.

| 상황 | 처리 |
|------|------|
| required positional 누락 | 에러 |
| positional 개수 초과 (가변 인자 아닐 때) | 에러 |
| 스키마에 없는 named arg | 기본적으로 에러. 구현체는 에러(error) / 보존(preserve) / 제거(strip) 정책 옵션을 제공할 수 있다. 이 정책은 엔트리 레벨의 named arg에만 적용되며, 고정 구조 객체 값 내부의 추가 키는 항상 에러이다. |
| 타입 불일치 | 에러 |

### 9.4. 에러 복구

라이브러리에서의 에러 복구 전략(줄 건너뛰기, 즉시 중단 등)은 구현체가 결정한다. 단, CLI 인터페이스에서는 첫 에러에서 즉시 중단해야 한다 (TEST_SPEC 참조). 에러 보고 시 해당 줄 번호를 포함해야 한다.

### 9.5. 스키마 없는 타입

1단계 파싱(Syntax Parse)에서 스키마 없는 타입은 문법 에러가 아니다.

2단계 바인딩 모드에서의 동작:
- 기본: 스키마 없는 타입은 `bind_error`를 발생시킨다.
- `allow_unknown=True` 옵션으로 1단계 AST(RawEntry) fallback을 허용할 수 있다.

1단계 AST 형태:

```
event("hello", 1, flag=true)
→ { "type": "event", "positional": ["hello", 1], "named": { "flag": true } }
```

---

## 10. 전체 예시

```fsonl
// 스키마 선언
@schema rm(target: string, --force?: bool = false)
@schema rename(old: string, new: string)
@schema call(data: { cmd: string[], env?: string[] })
@schema log(level: string, *msg: string[])
@schema response(status: number, --body?: any = null)

// 기본 사용
rm("tmp.log")
rm("cache/", force=true)
rename("old.txt", "new.txt")

// 객체 인자
call({ "cmd": ["ls", "-al"], "env": ["PATH=/usr/bin"] })

// 가변 인자
log("info", "server started", "port 8080")
log("error", "connection failed")

// named arg와 함께
response(200, body={ "data": [1, 2, 3] })
response(404)

// 스키마 없는 타입 — AST로 반환
custom_event("hello", 42, verbose=true)

// 주석
rm("debug.log")  // 디버그 로그 삭제
```
