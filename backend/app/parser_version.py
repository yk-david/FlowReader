from importlib import metadata


def parser_version() -> str:
    # 설치된 패키지 메타데이터만 읽는다. docling을 import하지 않는다.
    try:
        return f"docling-{metadata.version('docling')}"
    except metadata.PackageNotFoundError:
        return "unknown"
