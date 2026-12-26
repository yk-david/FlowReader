# FlowReader 배포 이미지 (T25, DEC-145·154). Railway가 이 파일로 클라우드에서 이미지를 만든다.
# 사용자는 Docker를 설치하거나 이 파일을 직접 실행할 필요가 없다(docs/DEPLOY.md 참고).
#
# 이미지 하나 = 서비스 하나: FastAPI가 화면 파일(프런트 빌드 결과)과 /api를 함께 낸다.
# 검증된 파서 설정은 바꾸지 않는다: Docling 2.157.0, do_ocr=False, generate_picture_images=True,
# 구간 임시 PDF 입력(DEC-001·014·019~021). 파서 코드(backend/app/parser)는 그대로 복사만 한다.
#
# 단계는 두 개다.
#   1단계(frontend): Node로 화면 파일을 만든다. 결과물(frontend/dist)만 2단계로 넘기고 Node는 버린다.
#   2단계(runtime):  Python 3.11에 백엔드와 Docling·CPU 전용 torch·Docling 모델을 넣고 실행한다.

# ---------------------------------------------------------------------------
# 1단계: 화면(프런트엔드) 빌드
# ---------------------------------------------------------------------------
# Node 26: 이 PC의 개발 버전(v26)과 같은 주 버전. package-lock.json의 가장 엄격한
# engines 요구(">=22.19.0", "^22.22.2 || ^24.15.0 || >=26.0.0")를 만족한다.
FROM node:26-bookworm-slim AS frontend

# 작업 폴더를 /src로 정한다(저장소 루트와 같은 구조로 frontend/를 둔다).
WORKDIR /src

# 먼저 의존성 목록 두 파일만 복사하고 설치한다. 소스가 바뀌어도 이 단계는 캐시를 다시 쓸 수 있다.
# npm ci는 package-lock.json에 적힌 버전 그대로 설치한다(새 패키지 0).
COPY frontend/package.json frontend/package-lock.json frontend/
RUN npm --prefix frontend ci --no-audit --no-fund

# 나머지 화면 소스를 복사하고 빌드한다. 결과는 /src/frontend/dist에 생긴다.
COPY frontend/ frontend/
RUN npm --prefix frontend run build

# ---------------------------------------------------------------------------
# 2단계: 실행 이미지(백엔드 + 화면 파일 + Docling 모델)
# ---------------------------------------------------------------------------
# Docling 공식 Dockerfile과 같은 기반 이미지(python:3.11-slim-bookworm).
FROM python:3.11-slim-bookworm AS runtime

# 파이썬 기본 동작: 실행 중에는 .pyc를 만들지 않고(아래에서 미리 만들어 둔다), 로그를 바로 내보내고,
# pip 내려받기 캐시를 이미지에 남기지 않는다.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# 이미지 처리 라이브러리(OpenCV 등)가 쓰는 시스템 라이브러리. Docling 공식 Dockerfile의 목록 중 필요한 둘만 설치한다.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# CPU 전용 torch를 먼저 설치한다(GPU용 기본 휠보다 훨씬 작다). 버전은 이 PC의 검증 환경과 같다.
# 다음 단계의 pip는 이미 설치된 torch를 그대로 쓴다.
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 torchvision==0.29.2

# 백엔드 의존성을 설치한다. requirements.txt가 docling==2.157.0을 고정한다.
# 뒤의 고정 목록은 Docling이 내부에서 쓰는 패키지를 이 PC의 검증 환경과 같은 버전으로 맞춘다.
# 설치가 끝나면 Docling 버전과 CPU 전용 torch인지 확인하고, 다르면 빌드를 실패시킨다.
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install -r /app/backend/requirements.txt \
        docling-slim==2.157.0 \
        docling-core==2.110.0 \
        docling-ibm-models==4.0.5 \
        docling-parse==7.29.0 \
        transformers==5.27.0 \
        huggingface-hub==2.7.0 \
    && python -c "from importlib.metadata import version as v; import torch; assert v('docling') == '2.157.0', v('docling'); assert torch.__version__.endswith('+cpu'), torch.__version__; print('docling', v('docling'), 'torch', torch.__version__)"

# 관리자 권한이 없는 실행 전용 사용자를 만든다(컨테이너를 root로 돌리지 않는다).
RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin flowreader

# 앱 코드와 1단계에서 만든 화면 파일을 복사한다. 이미지에는 이 둘과 의존성만 들어간다
# (samples·spike·docs·e2e·.venv·node_modules는 .dockerignore로 빌드 입력에서 빠진다).
WORKDIR /app
COPY backend/app /app/backend/app
COPY --from=frontend /src/frontend/dist /app/static

# 표준 라이브러리와 앱 코드의 .pyc(컴파일된 파이썬 파일)를 미리 만든다(T53, DEC-420). 기반 이미지는 표준 라이브러리의
# .pyc를 지우고 내보내므로, 없으면 서버가 깰 때마다 다시 컴파일한다. unchecked-hash는 파일 시각을 보지 않는 방식이라
# 이미지 안의 .py를 직접 고쳐도 반영되지 않는다(고치려면 이미지를 다시 만든다).
# 두 번째 명령은 site-packages에서 .pyc가 없는 파일만 채운다(기반 이미지에 들어 있던 setuptools 등. pip가 만든 .pyc는 그대로 쓴다).
# 여기에는 일부러 문법이 틀린 시험 파일도 있어 실패를 넘기고, 빠진 것이 있는지는 아래 모델 단계에서 확인한다.
RUN python -m compileall -q --invalidation-mode unchecked-hash -x '/(site-packages|tests?)/' /usr/local/lib/python3.11 /app/backend/app \
    && { python -m compileall -qq --invalidation-mode unchecked-hash /usr/local/lib/python3.11/site-packages || true; }

# 여기부터는 실행 전용 사용자로 진행한다. 모델 캐시도 이 사용자의 홈 폴더에 생긴다.
USER flowreader
ENV HF_HOME=/home/flowreader/.cache/huggingface \
    OMP_NUM_THREADS=4

# Docling 모델을 빌드 때 내려받아 이미지에 넣는다(실행 중 다운로드 0).
# 앱과 똑같은 변환기 설정(_get_converter: do_ocr=False, generate_picture_images=True)으로 PDF 파이프라인을
# 미리 초기화하면, Docling이 "첫 사용 때" 받는 모델(레이아웃·표 구조)이 Hugging Face 캐시에 저장된다.
# 이어서 네트워크 금지(HF_HUB_OFFLINE=1)로 앱 import와 준비 전체를 한 번 더 돌려 두 가지를 확인하고, 아니면 빌드를 실패시킨다.
#  - 캐시만으로 모델이 올라간다.
#  - 소스에서 새로 컴파일한 모듈이 0개다(T53, DEC-420). python -v는 소스를 컴파일하면 "code object from /경로.py",
#    .pyc를 읽으면 "code object from '/경로.pyc'"를 남긴다. .pyc 쪽도 세어 기록이 비어서 통과하는 일을 막는다.
RUN cd /app/backend \
    && python -c "from docling.datamodel.base_models import InputFormat; from app.parser.docling_adapter import _get_converter; _get_converter().initialize_pipeline(InputFormat.PDF); print('docling models cached')" \
    && { HF_HUB_OFFLINE=1 python -v -c "import app.main; from app.parser.docling_adapter import prepare_converter; prepare_converter(); print('docling models load offline')" 2> /tmp/imports.log || { tail -n 60 /tmp/imports.log; exit 1; }; } \
    && python -c "import re; t = open('/tmp/imports.log', errors='replace').read(); src = re.findall(r'code object from (/.*[.]py)$', t, re.M); pyc = re.findall(r'code object from \'(/.*[.]pyc)\'$', t, re.M); print('modules from .pyc', len(pyc), 'compiled from source', len(src), *src[:40]); assert len(pyc) > 1000 and not src" \
    && rm /tmp/imports.log

# 실행 설정:
#  - HF_HUB_OFFLINE=1: 실행 중에는 모델을 내려받지 않는다(캐시가 없으면 받지 않고 실패한다).
#  - FLOWREADER_STATIC_DIR: 이 값이 있을 때만 FastAPI가 화면 파일을 낸다(로컬 실행은 영향 없음).
#  - FLOWREADER_PASSWORD는 여기 쓰지 않는다. Railway 서비스 변수로만 넣는다.
ENV HF_HUB_OFFLINE=1 \
    FLOWREADER_STATIC_DIR=/app/static

# 컨테이너 시작 명령. Railway가 주는 PORT로 열고(없으면 8000), exec로 uvicorn이 직접 종료 신호(SIGTERM)를
# 받게 해서 종료 때 임시 폴더 정리(lifespan)가 실행되게 한다.
CMD ["sh", "-c", "exec uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-8000}"]
