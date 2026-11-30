# 빌드와 갱신 방법

모든 스크립트는 Python 3.11 이상에서 표준 라이브러리만 사용합니다. 예시는 `uv`로 실행합니다.

## 배포용 언어 폴더 다시 만들기

번역 메모리(`translation/memory.json`, 영어 원문 → 한국어)와 고정 번역(`translation/pinned.json`)으로 언어 폴더를 만듭니다.

```powershell
uv run --no-project python -I tools/build.py "<게임 폴더>\Shadows of Doubt_Data\StreamingAssets\Strings" translation out/Korean
```

`build.py`는 설치된 게임의 영어 CSV 구조(키 순서, 열 구성)를 그대로 따르고, 원문이 메모리에 있으면 번역문으로 바꿉니다. 메모리에 없는 원문은 영어로 남기고 그 개수를 출력합니다. 같은 게임 빌드에서는 결과가 `patch/Korean`과 바이트 단위로 같습니다.

## 게임 업데이트 대응

1. `tools/extract.py`로 새 영어 원문을 번역 단위와 청크로 추출합니다. 검사 스크립트는 `tools` 옆의 `data` 폴더를 기준으로 동작합니다.
   ```powershell
   uv run --no-project python -I tools/extract.py "<Strings 폴더>" data
   ```
2. `translation/memory.json`에 이미 있는 원문은 재사용하고, 새 원문만 번역합니다. 번역 작업자는 `translation/agent-brief.md`, `translation/style.md`, `translation/glossary.md`를 기준으로 작업합니다.
3. `tools/qa.py`로 변수 토큰·태그·줄바꿈·앞뒤 공백·용어집 준수를 검사하고, `tools/consistency.py`로 청크 간 고유 명사 충돌을 확인합니다.
4. `tools/package.py`로 언어 폴더, 패치 매니페스트, 릴리스 zip을 만들고 저장소 파일을 갱신합니다.

## 번역 형식 규칙

- 변수 토큰 `|...|`는 그대로 유지합니다. 대명사 토큰(`heshe`, `himher`, `hisher`)과 시간대 토큰(`timeofday`)만 생략할 수 있습니다.
- 원문에 글자 그대로 들어 있는 `\n`, `\r\n` 시퀀스와 앞뒤 공백을 유지합니다.
- `pinned.json`은 게임이 조합해 쓰는 조각(대명사, 호칭, 월·요일, 날짜 서수, 층수)을 원문 문자열 단위로 고정합니다.
