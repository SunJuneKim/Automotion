# Automotion

Windows 데스크톱 애플리케이션의 화면을 실시간으로 캡처하고, 이미지 패턴을 인식한 뒤 마우스·키보드를 자동 제어하는 Python 프레임워크입니다.

## 기능

- **화면 캡처** — 전체 화면 / 특정 창 / ROI 영역
- **이미지 인식** — OpenCV 템플릿 매칭, 색상 검출
- **입력 제어** — 마우스·키보드 (pydirectinput / pyautogui)
- **실시간 프리뷰** — PyQt6 UI에서 인식 결과 오버레이 확인
- **전략 플러그인** — `BaseStrategy` 상속으로 시나리오 확장

## 요구사항

- Windows 10/11 (캡처·입력 기능)
- Python 3.10+

## 설치

```bash
pip install -r requirements.txt
```

## 실행

```bash
python -m automotion.main
```

## 프로젝트 구조

```
automotion/
├── main.py              # 진입점
├── core/                # Engine, Controller, Config
├── capture/             # 화면·창 캡처
├── vision/              # 템플릿 매칭
├── input/               # 마우스·키보드
├── strategies/          # 자동화 시나리오
└── ui/                  # PyQt6 UI

assets/templates/        # 템플릿 PNG 파일
config.yaml              # 설정
docs/DESIGN.md           # 상세 설계 문서
```

## 사용 방법

1. `assets/templates/`에 인식할 UI 요소의 PNG 스크린샷을 저장합니다.
2. `config.yaml`에서 캡처 모드·ROI·임계값을 설정합니다.
3. 앱을 실행하고 **시작**을 누르면 실시간 프리뷰와 인식·입력이 동작합니다.

## 전략 추가 예시

```python
from automotion.strategies.base import ActionResult, BaseStrategy

class MyStrategy(BaseStrategy):
    name = "my_bot"

    def on_frame(self, frame, recognizer, input_ctrl) -> ActionResult:
        match = recognizer.match_by_name(frame, "start_button")
        if match:
            input_ctrl.click(match.center.x, match.center.y)
            return ActionResult(matches=[match], performed=True)
        return ActionResult()
```

`automotion/core/engine.py`의 `STRATEGY_REGISTRY`에 등록하면 UI에서 선택할 수 있습니다.

## 설계 문서

자세한 아키텍처·데이터 흐름·확장 로드맵은 [docs/DESIGN.md](docs/DESIGN.md)를 참고하세요.
