[English](README.md)

# FSONL

**Function-Styled Object Notation Lines**

각 줄의 레코드 타입이 선두에 즉시 드러나는 줄 단위 직렬화 포맷.

```
@schema rm(target: string, --force?: bool = false)
rm("tmp.log", force=true)
rm("/var/cache")
log("info", "server started")
```

## 왜 FSONL인가?

- **타입 시인성** -- 레코드 타입이 줄 선두에 바로 드러남
- **스키마 바인딩** -- positional 인자로 간결한 표기, named 인자로 명확한 표기
- **줄 단위** -- 스트리밍, append, 로그 파일에 최적화
- **JSON 호환 값** -- 문자열, 숫자, 불리언, null, 배열, 객체

## 스펙

- [SPEC.ko.md](spec/SPEC.ko.md) -- 언어 스펙
- [TEST_SPEC.ko.md](spec/TEST_SPEC.ko.md) -- 언어 독립 E2E 테스트 스펙
- [GRAMMAR.ko.peg](spec/GRAMMAR.ko.peg) -- PEG 형식 문법

English: [SPEC.md](spec/SPEC.md), [TEST_SPEC.md](spec/TEST_SPEC.md)

## 구현체

| 언어 | 저장소 | 상태 |
|------|--------|------|
| Python | [fsonl-py](https://github.com/fsonl/fsonl-py) | v0.1.0 |

## 예시

```
@schema rm(target: string, --force?: bool = false)
@schema log(level: string, *msg: string[])

rm("tmp.log", force=true)
rm("/var/cache")
log("info", "server started", "port 8080")
```

## 파일 포맷

- 확장자: `.fsonl`
- MIME type: `text/fsonl`
- 인코딩: UTF-8
- 한 줄 = 한 엔트리

## 라이선스

MIT
