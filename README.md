# model-ref-collector (`refcollect`)

3D 캐릭터 모델링용 **참고 사진(레퍼런스)** 을 키워드와 시점(정면/측면/후면…)별로 모아 주는 오픈소스 CLI 도구입니다.
Instagram 릴스 등 영상 제작용 캐릭터를 만들 때, 자유 라이선스 사진만 골라 폴더별로 정리하고 출처·라이선스를 자동 기록합니다.

*English below.*

## 특징

- **시점별 수집**: `front` `side` `back` `three-quarter` `top` `closeup` `pose`, 프리셋 `turnaround`(정면+측면+후면+3/4)
  한국어 별칭도 됩니다: `정면` `측면` `후면` `반측면` `포즈` `클로즈업`
- **여러 출처 동시 검색**: Openverse, Wikimedia Commons (키 불필요) + Pexels, Unsplash, Pixabay (무료 API 키)
- **중복 제거**: 같은 이미지(바이트 해시 기준)나 이미 받은 이미지는 다시 받지 않음. 여러 번 실행해도 안전
- **출처/라이선스 자동 기록**: 폴더마다 `CREDITS.md` 와 `metadata.jsonl`
- **필터**: 최소 해상도(`--min-width`, `--min-height`), 방향(`--orientation portrait`)
- 외부 패키지 의존성 없음 (Python 3.10+ 표준 라이브러리만 사용)

## 설치

```bash
pip install git+https://github.com/oonnu/model-ref-collector
```

## 화면(GUI)으로 쓰기

![GUI](docs/gui.png)

검색어, 시점, 장수, 최소 해상도, 사진 방향, 출처와 API 키, 저장 폴더를 화면에서 고르고 **▶ 수집 시작** 을 누르면 됩니다. 입력값은 다음 실행 때도 그대로 남아 있어요.

**VS Code에서 실행**
1. 이 저장소를 내려받아(초록색 Code 버튼 → Download ZIP 후 압축 풀기, 또는 `git clone`) VS Code에서 **파일 → 폴더 열기** 로 엽니다.
2. VS Code가 추천하는 **Python 확장**을 설치합니다.
3. `run_gui.py` 를 열고 오른쪽 위 **▶(Run Python File)** 을 누르거나, **F5** 를 누르고 "참고 사진 수집기 (GUI)" 를 고릅니다.

설치 없이 바로 뜹니다. pip로 설치했다면 터미널에서 `refcollect gui` 로도 열 수 있어요.

> 맥에서 Homebrew Python을 쓰는데 `No module named '_tkinter'` 가 나오면 `brew install python-tk` 를 실행하세요. 리눅스는 `sudo apt install python3-tk`.

## 명령줄로 쓰기

```bash
# 기사 갑옷, 정면/측면/후면/3/4 각 10장
refcollect search "knight armor" --views turnaround

# 세로 사진, 가로 1500px 이상, 시점당 20장
refcollect search "female dancer" -v 정면 측면 후면 -n 20 --min-width 1500 --orientation portrait

# 특정 출처만, 받기 전에 목록만 확인
refcollect search "sneakers" -v side closeup -s openverse pexels --dry-run

refcollect sources   # 출처별 사용 가능 여부(API 키 설정 상태)
refcollect views     # 시점/프리셋 목록
```

결과 폴더 구조:

```
references/
├── manifest.json            # 중복 방지용 기록 (지우면 처음부터 다시 받음)
└── knight-armor/
    ├── front/
    │   ├── openverse_xxxx.jpg
    │   ├── wikimedia_1234.jpg
    │   ├── CREDITS.md       # 파일별 작가/라이선스/원본 링크
    │   └── metadata.jsonl
    ├── side/
    └── back/
```

### API 키 (선택)

Openverse와 Wikimedia는 키 없이 바로 됩니다. 사진 품질과 양을 늘리려면 무료 키를 발급받아 환경 변수로 넣으세요. 키가 없는 출처는 자동으로 건너뜁니다.

| 출처 | 환경 변수 | 발급 |
|---|---|---|
| Pexels | `PEXELS_API_KEY` | https://www.pexels.com/api/ |
| Unsplash | `UNSPLASH_ACCESS_KEY` | https://unsplash.com/developers |
| Pixabay | `PIXABAY_API_KEY` | https://pixabay.com/api/docs/ |
| Google 이미지 (SerpApi 경유) | `SERPAPI_API_KEY` | https://serpapi.com/users/sign_up (무료 월 250회 검색) |

> **Google 이미지 주의**: Google 공식 Custom Search API는 신규 가입이 막혔고 2027-01-01에 종료돼서, 구글 이미지 검색 결과는 SerpApi를 통해 받습니다.
> 구글에서 나온 사진은 **저작권을 알 수 없으므로 모델링 참고용으로만** 쓰고, 영상에 그대로 넣거나 재배포하지 마세요. `CREDITS.md` 에 원본 페이지 주소가 기록됩니다.

```bash
export PEXELS_API_KEY=...        # Windows PowerShell: $env:PEXELS_API_KEY="..."
```

### 검색 팁

- 영어 키워드가 결과가 훨씬 많습니다: `"man running"`, `"woman portrait"`, `"medieval armor"`, `"hand pose"`
- 의상/소품은 `closeup`, 몸 비율은 `pose` 시점이 유용합니다
- 결과가 적으면 `--min-width` 를 낮추거나 출처를 늘려 보세요

## 왜 Instagram / Pinterest 는 없나요?

그 서비스들은 약관상 자동 수집(스크래핑)을 금지하고 쓸 만한 공개 API가 없으며, 이미지마다 저작권자가 따로 있어 재사용 조건을 알 수 없습니다.
이 도구는 **공식 API가 있고 재사용 라이선스가 명확한 출처만** 사용하므로 계정 차단 걱정이 없고, 모델링 참고용으로 안심하고 쓸 수 있습니다.
라이선스 조건(예: CC BY의 출처 표기)은 `CREDITS.md` 를 참고하세요. 참고 자료로만 쓰더라도 사진 자체를 영상에 그대로 넣을 때는 해당 라이선스를 지켜야 합니다.

---

## English

`refcollect` collects openly-licensed reference photos for 3D character modeling, organized by view
(front / side / back / three-quarter / top / close-up / pose), with deduplication and per-image attribution.

- Sources: **Openverse** and **Wikimedia Commons** (no key), **Pexels**, **Unsplash**, **Pixabay** (free API keys via
  `PEXELS_API_KEY`, `UNSPLASH_ACCESS_KEY`, `PIXABAY_API_KEY`; skipped when unset), and **Google Images** via SerpApi
  (`SERPAPI_API_KEY`, free 250 searches/month; Google's own Custom Search JSON API is closed to new users and ends
  2027-01-01). Google results have unknown licenses: private reference only.
- Output: `references/<query>/<view>/` with images, `CREDITS.md` and `metadata.jsonl`; a root `manifest.json`
  prevents re-downloading the same image (by source id and SHA-256).
- Filters: `--min-width`, `--min-height`, `--orientation {any,portrait,landscape,square}`, `--dry-run`.
- No third-party dependencies, Python 3.10+.
- GUI: `refcollect gui`, or open the repo in VS Code and run `run_gui.py` (F5).

```bash
pip install git+https://github.com/oonnu/model-ref-collector
refcollect search "knight armor" --views turnaround -n 10 --min-width 1200
```

It does not scrape Instagram, Pinterest or Google HTML directly: their terms forbid it. Respect each image's license (see `CREDITS.md`).

### Development

```bash
pip install -e . pytest
pytest
```

## License

MIT
