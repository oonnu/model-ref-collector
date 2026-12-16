"""VS Code에서 이 파일을 열고 ▶ 실행 버튼을 누르면 GUI가 뜹니다.
Open this file in VS Code and press Run to launch the GUI (no install needed)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from refcollect.gui import main  # noqa: E402

raise SystemExit(main())
