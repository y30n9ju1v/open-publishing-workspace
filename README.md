# Open Publishing Workspace

컴퓨터 그래픽스, 3D 비전, 함수형 프로그래밍, 컴퓨터 과학 고전 분야의 오픈 기술 도서 번역·집필 프로젝트와 출판 자동화 도구를 Git 서브모듈로 통합 관리하는 워크스페이스입니다.

## 디렉터리 구조

```text
open-publishing-workspace/
├── books/      # AsciiDoc / Markdown 기반 오픈 도서 및 한국어 번역·번안판 (9종)
└── tools/      # 도서 집필 오케스트레이션 및 AsciiDoc → Typst 변환 도구 (2종)
```

---

## 도서 목록 (`books/`)

| 디렉터리 | 도서 제목 | 비고 / 원저 | 원격 저장소 |
| --- | --- | --- | --- |
| `books/a_trip_through_the_graphics_pipeline_2011` | **그래픽스 파이프라인 여행 (2011)** | Fabian Giesen 원저 한국어 AsciiDoc 번역판 (CC0) | [GitHub](https://github.com/y30n9ju1v/A-trip-through-the-Graphics-Pipeline-2011) |
| `books/category_theory_for_programmers` | **프로그래머를 위한 범주론** | Bartosz Milewski 원저 한국어 AsciiDoc 번역판 | [GitHub](https://github.com/y30n9ju1v/Category-Theory-for-Programmers) |
| `books/computer_graphics_from_scratch` | **밑바닥부터 만드는 컴퓨터 그래픽스** | Gabriel Gambetta 원저 한국어 AsciiDoc 번역판 + Python/`viser` 예제 | [GitHub](https://github.com/y30n9ju1v/Computer-Graphics-from-Scratch) |
| `books/computer_vision` | **컴퓨터 비전 입문** | CMU 16-385 커리큘럼 기반 학습서 | [GitHub](https://github.com/y30n9ju1v/computer-vision) |
| `books/fp_backbone_of_async` | **비동기 프로그래밍의 함수형 뼈대** | 함수형 프로그래밍과 비동기 모델 (Python 예제 포함) | [GitHub](https://github.com/y30n9ju1v/fp-backbone-of-async) |
| `books/learning_for_3d_vision` | **입문자를 위한 친절한 3D 비전 딥러닝** | CMU 16-825 울트라 러닝 가이드 | [GitHub](https://github.com/y30n9ju1v/Learning-for-3D-Vision) |
| `books/neural_graphics` | **뉴럴 그래픽스 독학 동반서** | CMU 15-474/674 커리큘럼 비공식 학습 가이드 | [GitHub](https://github.com/y30n9ju1v/Neural-Graphics) |
| `books/ray_tracing_in_one_weekend` | **주말에 끝내는 레이 트레이싱** | Peter Shirley 외 원저 한국어 번역·각색판 (Python + `viser` 에디션) | [GitHub](https://github.com/y30n9ju1v/Ray-Tracing-in-One-Weekend) |
| `books/sicp_in_lean4` | **컴퓨터 프로그램의 구조와 해석 (Lean 4 판)** | Abelson & Sussman 원저(SICP) Lean 4 한국어 번안판 (CC BY-SA 4.0) | [GitHub](https://github.com/y30n9ju1v/sicp-in-lean4) |

---

## 출판 도구 (`tools/`)

| 디렉터리 | 설명 | 원격 저장소 |
| --- | --- | --- |
| `tools/asciidoc-typst` | AsciiDoc → SafeDocument → Typst 출판 변환 파이프라인 | [GitHub](https://github.com/y30n9ju1v/asciidoc-typst) |
| `tools/book-orchestra` | IT·엔지니어링 도서 집필 및 출판을 위한 멀티 에이전트 오케스트레이션 프레임워크 | [GitHub](https://github.com/y30n9ju1v/book-orchestra) |

---

## 시작하기

### 저장소 및 서브모듈 클론

```bash
git clone --recurse-submodules https://github.com/y30n9ju1v/open-publishing-workspace.git
cd open-publishing-workspace
```

이미 클론한 저장소에서 서브모듈을 초기화하거나 최신 상태로 동기화하려면 다음 명령을 실행합니다.

```bash
git submodule update --init --recursive
```

### PDF 빌드

PDF 출판 정책과 산출물은 워크스페이스가 관리합니다. 원고 서브모듈 안의
`book.pdf`를 덮어쓰지 않고 `output/pdf/<book-id>/book.pdf`에 생성하며,
완성된 PDF는 워크스페이스 저장소에서 버전 관리합니다.

```bash
# 대표 도서 한 권
uv run python scripts/render_books_typst.py computer_graphics_from_scratch

# publishing/books.toml에 등록된 전체 도서
uv run python scripts/render_books_typst.py

# 서브모듈 출판 위생 검사
uv run python scripts/check_publishing_hygiene.py
```

---

## 라이선스

각 도서와 도구는 해당 서브모듈 저장소에 명시된 개별 라이선스(CC0, CC BY-SA 4.0 등)를 따릅니다.
