# Automotion — Windows 화면 인식 · 입력 제어 프레임워크 설계

## 1. 목표

Windows 데스크톱 애플리케이션의 화면을 실시간으로 캡처하고, 이미지 패턴을 인식한 뒤, 마우스·키보드 입력을 자동으로 수행하는 자동화 프레임워크의 **확장 가능한 틀**을 제공한다.

| 요구사항 | 설명 |
|---------|------|
| 화면 캡처 | 전체 화면 / 특정 창 / 지정 영역(ROI) 캡처 |
| 이미지 인식 | 템플릿 매칭, 색상·픽셀 검출, (확장) OCR |
| 입력 제어 | 마우스 이동·클릭, 키보드 입력, 딜레이·시퀀스 |
| 실시간 확인 | 캡처 영역을 UI에서 라이브 프리뷰, 인식 결과 오버레이 |
| 확장성 | 시나리오(전략) 단위로 로직 분리, 설정 파일 기반 |

---

## 2. 시스템 아키텍처

```
┌──────────────────────────────────────────────────────────────────┐
│                        Presentation Layer                         │
│  MainWindow ─ PreviewWidget ─ ControlPanel ─ LogPanel            │
└────────────────────────────┬─────────────────────────────────────┘
                             │ Qt Signals / Slots
┌────────────────────────────▼─────────────────────────────────────┐
│                      Application Layer                            │
│  AppController ─ Engine (Capture → Vision → Input 파이프라인)     │
└───┬──────────────┬───────────────┬───────────────┬───────────────┘
    │              │               │               │
┌───▼───┐    ┌─────▼─────┐   ┌─────▼─────┐   ┌─────▼─────┐
│Capture│    │  Vision   │   │   Input   │   │ Strategy  │
│Module │    │  Module   │   │  Module   │   │  Module   │
└───┬───┘    └─────┬─────┘   └─────┬─────┘   └─────┬─────┘
    │              │               │               │
┌───▼──────────────▼───────────────▼───────────────▼───────────────┐
│                     Platform Layer (Windows)                        │
│  win32gui / mss / OpenCV / pydirectinput / SendInput               │
└────────────────────────────────────────────────────────────────────┘
```

### 2.1 레이어 역할

| 레이어 | 책임 |
|--------|------|
| **Presentation** | 사용자 UI, 프리뷰 렌더링, 시작/중지, 설정 편집 |
| **Application** | 스레드·타이머 관리, 모듈 조합, 이벤트 라우팅 |
| **Domain Modules** | 캡처·인식·입력·시나리오 각각의 단일 책임 |
| **Platform** | OS·하드웨어 API 래핑 |

---

## 3. 핵심 모듈 설계

### 3.1 Capture Module (`automotion/capture/`)

**목적:** Windows 화면/창/ROI에서 프레임을 획득한다.

```
ScreenCapturer
  ├── capture_full()          → numpy BGR frame
  ├── capture_window(hwnd)    → 창 클라이언트 영역
  ├── capture_region(rect)    → (x, y, w, h) ROI
  └── get_fps()               → 현재 캡처 FPS

WindowFinder
  ├── list_windows()          → [(hwnd, title, class), ...]
  ├── find_by_title(partial)  → hwnd
  └── get_window_rect(hwnd)   → (x, y, w, h)
```

**기술 선택**

| 항목 | 선택 | 이유 |
|------|------|------|
| 캡처 엔진 | `mss` | GDI 기반, 빠른 전체/영역 캡처 |
| 창 핸들 | `pywin32` (`win32gui`) | HWND 조회·좌표 변환 |
| 프레임 형식 | `numpy.ndarray` (BGR) | OpenCV와 직접 호환 |

**스레드 모델:** 캡처는 별도 `CaptureThread`(QThread)에서 주기적으로 실행하고, 최신 프레임만 `FrameBuffer`(thread-safe)에 보관한다.

---

### 3.2 Vision Module (`automotion/vision/`)

**목적:** 캡처된 프레임에서 패턴·색상·영역을 탐지한다.

```
Recognizer
  ├── match_template(frame, template, threshold) → MatchResult | None
  ├── match_all(frame, template, threshold)      → list[MatchResult]
  ├── find_color(frame, hsv_range)               → list[Point]
  └── draw_results(frame, results)               → annotated frame

MatchResult = { x, y, width, height, confidence, center }
TemplateStore
  ├── load(path) / save(path)
  └── get(name) → template image
```

**인식 파이프라인 (확장 포인트)**

1. **전처리** — 그레이스케일, 블러, 이진화 (선택)
2. **탐지** — `cv2.matchTemplate` (TM_CCOEFF_NORMED)
3. **후처리** — NMS(중복 제거), confidence 필터
4. **(향후)** OCR — `easyocr` / `pytesseract` 플러그인

---

### 3.3 Input Module (`automotion/input/`)

**목적:** 인식 결과 좌표 기준으로 마우스·키보드를 제어한다.

```
InputController
  ├── move_to(x, y, duration?)
  ├── click(x?, y?, button='left', clicks=1)
  ├── drag(from, to, duration?)
  ├── press_key(key) / type_text(text)
  ├── hotkey(*keys)
  └── delay(seconds)

InputSequence
  └── steps: list[InputAction]  → 순차 실행 (클릭 → 대기 → 키 입력)
```

**기술 선택**

| 항목 | 선택 | 이유 |
|------|------|------|
| 기본 입력 | `pydirectinput` | DirectInput 호환 (일부 게임/앱) |
| 대안 | `pyautogui` | 일반 데스크톱 앱 |
| 저수준 | `win32api.SendInput` | 필요 시 직접 주입 |

**안전장치:** `FAILSAFE`(화면 모서리 이동 시 중단), `enabled` 플래그, UI에서 긴급 중지(Emergency Stop).

---

### 3.4 Strategy Module (`automotion/strategies/`)

**목적:** 실제 자동화 시나리오를 플러그인 형태로 분리한다.

```python
class BaseStrategy(ABC):
    name: str
    def on_frame(self, frame, recognizer, input_ctrl) -> ActionResult: ...
    def on_start(self): ...
    def on_stop(self): ...
```

- `ExampleStrategy`: 템플릿 발견 시 해당 위치 클릭 (데모용)
- 사용자는 `BaseStrategy`를 상속해 `on_frame`만 구현하면 엔진에 등록 가능

---

### 3.5 Engine & AppController (`automotion/core/`)

**Engine** — 메인 루프 (비 UI 스레드):

```
while running:
    frame = frame_buffer.latest()
    if frame is None: continue

    # 1) UI 프리뷰용 프레임 emit
    preview = frame.copy()
    results = []

    # 2) Strategy 또는 기본 Recognizer 호출
    if strategy:
        action = strategy.on_frame(frame, recognizer, input_ctrl)
    else:
        results = recognizer.match_all(...)

    # 3) 인식 결과 오버레이
    annotated = recognizer.draw_results(preview, results)
    emit frame_ready(annotated, results, fps)

    sleep(1 / target_fps)
```

**AppController** — UI와 Engine 사이 중재:

- 설정 로드/저장 (`config.yaml`)
- 캡처 대상(창/ROI) 변경
- 전략 등록·전환
- 시작/일시정지/중지

---

## 4. UI 설계

```
┌─────────────────────────────────────────────────────────────┐
│  Automotion                                    [_ □ ×]      │
├──────────────────────────────┬──────────────────────────────┤
│                              │  ■ 캡처 설정                  │
│                              │  대상: [창 선택 ▼]            │
│     Live Preview             │  ROI:  x y w h               │
│     (인식 박스 오버레이)       │  FPS:  [30]                  │
│                              ├──────────────────────────────┤
│                              │  ■ 인식 설정                  │
│                              │  템플릿: [example.png]        │
│                              │  임계값: [0.85]               │
│                              ├──────────────────────────────┤
│                              │  ■ 제어                       │
│                              │  [▶ 시작] [⏸ 일시정지] [⏹ 중지]│
│                              │  전략: [ExampleStrategy ▼]    │
├──────────────────────────────┴──────────────────────────────┤
│  Log: [12:01:03] Template matched at (320, 180) conf=0.92   │
└─────────────────────────────────────────────────────────────┘
```

**UI ↔ Engine 통신:** PyQt6 `Signal`/`Slot`

| Signal | 방향 | 데이터 |
|--------|------|--------|
| `frame_ready` | Engine → UI | `QImage`, `list[MatchResult]`, `fps` |
| `log_message` | Engine → UI | `str` |
| `start_requested` | UI → Controller | `CaptureConfig`, `VisionConfig` |
| `stop_requested` | UI → Controller | — |

---

## 5. 데이터 흐름

```mermaid
sequenceDiagram
    participant UI as MainWindow
    participant AC as AppController
    participant CT as CaptureThread
    participant EN as Engine
    participant VS as Vision
    participant IN as Input

    UI->>AC: start(config)
    AC->>CT: start capture loop
    loop every frame
        CT->>CT: mss.grab(region)
        CT->>EN: frame_buffer.update(frame)
        EN->>VS: match_template(frame)
        VS-->>EN: MatchResult[]
        alt strategy says click
            EN->>IN: click(center)
        end
        EN->>UI: frame_ready(annotated, results)
    end
    UI->>AC: stop()
    AC->>CT: stop
    AC->>EN: stop
```

---

## 6. 설정 구조 (`config.yaml`)

```yaml
capture:
  mode: window          # full | window | region
  window_title: ""      # 부분 일치
  region: [0, 0, 800, 600]
  fps: 30

vision:
  templates_dir: assets/templates
  default_threshold: 0.85

input:
  backend: pydirectinput   # pydirectinput | pyautogui
  failsafe: true
  click_delay_ms: 100

engine:
  strategy: example
  preview_fps: 30
  action_cooldown_ms: 500   # 동일 액션 반복 방지
```

---

## 7. 디렉터리 구조

```
automotion/
├── main.py                 # 진입점
├── core/
│   ├── config.py           # 설정 로드/저장
│   ├── engine.py           # 메인 루프
│   ├── controller.py       # AppController
│   └── frame_buffer.py     # 스레드 안전 프레임 버퍼
├── capture/
│   ├── screen_capturer.py
│   └── window_finder.py
├── vision/
│   ├── recognizer.py
│   └── models.py           # MatchResult 등
├── input/
│   └── controller.py
├── strategies/
│   ├── base.py
│   └── example.py
└── ui/
    ├── main_window.py
    └── preview_widget.py

assets/templates/           # 템플릿 이미지
config.yaml
requirements.txt
docs/DESIGN.md
```

---

## 8. 기술 스택

| 구분 | 라이브러리 | 용도 |
|------|-----------|------|
| UI | PyQt6 | 실시간 프리뷰, 컨트롤 패널 |
| 캡처 | mss, pywin32 | 화면·창 캡처 |
| 비전 | opencv-python, numpy | 템플릿 매칭, 그리기 |
| 입력 | pydirectinput | 마우스·키보드 |
| 설정 | PyYAML | YAML 설정 |

**실행 환경:** Windows 10/11, Python 3.10+

> Linux/macOS에서는 캡처·입력 모듈이 동작하지 않으며, UI·엔진 구조만 개발·검토 가능하다.

---

## 9. 확장 로드맵

| 단계 | 내용 |
|------|------|
| **Phase 1 (현재)** | 모듈 틀, 실시간 프리뷰, 템플릿 매칭, 기본 클릭 |
| Phase 2 | ROI 편집기(드래그), 템플릿 캡처 도구, 다중 모니터 |
| Phase 3 | OCR 플러그인, 상태 머신 기반 복합 시나리오 |
| Phase 4 | 녹화/재생(매크로), 원격 모니터링 WebSocket |

---

## 10. 비기능 요구사항

- **성능:** 1080p ROI 기준 30 FPS 프리뷰 목표
- **안정성:** 캡처 실패 시 재시도, Engine 예외는 로그 후 루프 유지
- **테스트:** Vision·Config는 단위 테스트 가능 (OS API mock)
- **보안:** 입력 주입은 사용자 명시적 시작 후에만 동작
