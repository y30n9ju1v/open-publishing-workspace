# Open Publishing Workspace

컴퓨터 그래픽스, 3D 비전, 함수형 프로그래밍, 컴퓨터 과학 고전 분야의 오픈 기술 도서 번역·집필 프로젝트와 출판 자동화 도구를 Git 서브모듈로 통합 관리하는 워크스페이스입니다.

## 디렉터리 구조

```text
open-publishing-workspace/
├── books/          # AsciiDoc 기반 오픈 도서 원고 서브모듈 (15종)
├── tools/          # 도서 집필 오케스트레이션 및 AsciiDoc → Typst / EPUB 3 코어 (2종)
├── publishing/     # 워크스페이스 출판 매니페스트(books.toml)
├── scripts/        # PDF/EPUB 렌더링, 출판 위생 검사, 자동 품질 검증 스크립트
├── output/pdf/     # publishing/books.toml 기준으로 빌드·버전 관리되는 완성 PDF
├── output/epub/    # publishing/books.toml 기준으로 생성되는 EPUB 3 패키지
└── Makefile        # 빌드·검증·테스트·서브모듈 동기화 단축 명령
```

---

## 도서 목록 (`books/`)

| 디렉터리 | 도서 제목 | 비고 / 원저 | PDF | 원격 저장소 |
| --- | --- | --- | --- | --- |
| `books/a_trip_through_the_graphics_pipeline_2011` | **그래픽스 파이프라인 여행 (2011)** | Fabian Giesen 원저 한국어 AsciiDoc 번역판 (CC0) | [PDF](output/pdf/a_trip_through_the_graphics_pipeline_2011/book.pdf) | [GitHub](https://github.com/y30n9ju1v/A-trip-through-the-Graphics-Pipeline-2011) |
| `books/category_theory_for_programmers` | **프로그래머를 위한 범주론** | Bartosz Milewski 원저 한국어 AsciiDoc 번역판 | [PDF](output/pdf/category_theory_for_programmers/book.pdf) | [GitHub](https://github.com/y30n9ju1v/Category-Theory-for-Programmers) |
| `books/computer_graphics_from_scratch` | **밑바닥부터 만드는 컴퓨터 그래픽스** | Gabriel Gambetta 원저 한국어 AsciiDoc 번역판 + Python/`viser` 예제 | [PDF](output/pdf/computer_graphics_from_scratch/book.pdf) | [GitHub](https://github.com/y30n9ju1v/Computer-Graphics-from-Scratch) |
| `books/computer_vision` | **컴퓨터 비전** | CMU 16-385 기반 · 영상 처리·3D 기하·인식·추적을 합성 영상으로 실습 | [PDF](output/pdf/computer_vision/book.pdf) | [GitHub](https://github.com/y30n9ju1v/computer-vision) |
| `books/fp_backbone_of_async` | **비동기 프로그래밍의 함수형 뼈대** | 함수형 프로그래밍과 비동기 모델 (Python 예제 포함) | [PDF](output/pdf/fp_backbone_of_async/book.pdf) | [GitHub](https://github.com/y30n9ju1v/fp-backbone-of-async) |
| `books/learning_for_3d_vision` | **3D 비전 딥러닝** | CMU 16-825 기반 · 3D 표현·뉴럴 렌더링·다중 시점 복원을 PyTorch로 실습 | [PDF](output/pdf/learning_for_3d_vision/book.pdf) | [GitHub](https://github.com/y30n9ju1v/Learning-for-3D-Vision) |
| `books/math_for_ml_and_graphics` | **머신러닝과 그래픽스를 위한 수학** | D2L 수학 부록 한국어판 + Python/`viser` 시각화 (CC BY-SA 4.0 / MIT) | [PDF](output/pdf/math_for_ml_and_graphics/book.pdf) | [GitHub](https://github.com/y30n9ju1v/math-for-ml-and-graphics) |
| `books/micro_lie_theory_for_slam` | **마이크로 리 이론과 4주 SLAM 기초 워크북** | Joan Solà 외 원저(arXiv:1812.01537) 번역 + Python 드릴 (CC BY-NC-SA 4.0) | [PDF](output/pdf/micro_lie_theory_for_slam/book.pdf) | [GitHub](https://github.com/y30n9ju1v/micro-lie-theory-for-slam) |
| `books/nand2ai` | **NAND에서 AI까지 (5부작 + 트랜스포머 별책)** | RV32I/IM CPU(`hw-cpu/`), GPU(+HDMI)·NPU(`hw-accel/`), 미니 OS(`sw/`), 2륜 자율 로버(`robotics/`), 2D SLAM(`slam/`), 별책(`bonus-transformer/`) | [1권](output/pdf/nand2ai_hw_cpu/book.pdf) · [2권](output/pdf/nand2ai_hw_accel/book.pdf) · [3권](output/pdf/nand2ai_sw/book.pdf) · [4권](output/pdf/nand2ai_robotics/book.pdf) · [5권](output/pdf/nand2ai_slam/book.pdf) · [별책](output/pdf/nand2ai_bonus_transformer/book.pdf) | [GitHub](https://github.com/y30n9ju1v/nand2ai) |
| `books/learn_wgpu` | **wgpu로 배우는 현대 그래픽스 (Learn wgpu)** | Ben Hansen(sotrh) 원저 한국어 AsciiDoc 번역판 (MIT) | [PDF](output/pdf/learn_wgpu/book.pdf) | [GitHub](https://github.com/y30n9ju1v/learn-wgpu) |
| `books/neural_graphics` | **뉴럴 그래픽스** | CMU 15-474/674 기반 · 텍스처 압축·디노이징·프레임 보간·뉴럴 셰이딩 | [PDF](output/pdf/neural_graphics/book.pdf) | [GitHub](https://github.com/y30n9ju1v/Neural-Graphics) |
| `books/ray_tracing_in_one_weekend` | **주말에 끝내는 레이 트레이싱** | Peter Shirley 외 원저 한국어 번역·각색판 (Python + `viser` 에디션) | [PDF](output/pdf/ray_tracing_in_one_weekend/book.pdf) | [GitHub](https://github.com/y30n9ju1v/Ray-Tracing-in-One-Weekend) |
| `books/seven_sketches_in_compositionality` | **구성의 일곱 스케치 (Seven Sketches in Compositionality)** | Brendan Fong · David I. Spivak 원저 한국어 AsciiDoc 번역판 | [PDF](output/pdf/seven_sketches_in_compositionality/book.pdf) | [GitHub](https://github.com/y30n9ju1v/Seven-Sketches-in-Compositionality) |
| `books/sicp_in_lean4` | **컴퓨터 프로그램의 구조와 해석 (Lean 4 판)** | Abelson & Sussman 원저(SICP) Lean 4 한국어 번안판 (CC BY-SA 4.0) | [PDF](output/pdf/sicp_in_lean4/book.pdf) | [GitHub](https://github.com/y30n9ju1v/sicp-in-lean4) |
| `books/slam_in_autonomous_driving` | **자율주행과 로보틱스를 위한 SLAM** | Xiang Gao 원저 한국어 AsciiDoc 번역판 (MIT) | [PDF](output/pdf/slam_in_autonomous_driving/book.pdf) | [GitHub](https://github.com/y30n9ju1v/slam-in-autonomous-driving) |

---

## 출판 도구 (`tools/`)

| 디렉터리 | 설명 | 원격 저장소 |
| --- | --- | --- |
| `tools/asciidoc-typst` | AsciiDoc → SafeDocument → Typst / EPUB 3 출판 변환 파이프라인 | [GitHub](https://github.com/y30n9ju1v/asciidoc-typst) |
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
make sync-submodules
# 또는: git submodule update --init --recursive
```

### PDF / EPUB 3 빌드 및 품질 검증

출판 정책과 산출물은 워크스페이스가 관리합니다. 원고 서브모듈 안의
`book.pdf` / `book.epub`을 덮어쓰지 않고 `output/pdf/<book-id>/book.pdf` 및
`output/epub/<book-id>/book.epub`에 생성하며, 완성된 PDF는 워크스페이스
저장소에서 버전 관리합니다.

```bash
# 대표 도서 한 권 렌더링 (PDF / EPUB 3)
make render-one BOOK=computer_graphics_from_scratch
make render-epub-one BOOK=computer_graphics_from_scratch

# publishing/books.toml에 등록된 전체 도서 렌더링
make render
make render-epub

# 서브모듈 출판 위생 검사
make check

# 생성된 PDF / EPUB 3 자동 품질 검증
make verify
make verify-epub

# Rust + Python 출판 파이프라인 단위 테스트
make test

# 위생 검사 + PDF 품질 검증 일괄 실행
make ci
```

직접 스크립트를 호출할 수도 있습니다.

```bash
uv run python scripts/render_books_typst.py [book_id ...] [--format pdf|epub|both]
uv run python scripts/render_books_epub.py [book_id ...]
uv run python scripts/check_publishing_hygiene.py
uv run python scripts/verify_pdfs.py [book_id ...] [--strict]
uv run python scripts/verify_epubs.py [book_id ...] [--require-all]
```

---

## 라이선스

각 도서와 도구는 해당 서브모듈 저장소에 명시된 개별 라이선스(CC0, CC BY-SA 4.0 등)를 따릅니다.
