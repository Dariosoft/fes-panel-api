def build_panel_return_to(panel_public_origin: str, return_to: str | None) -> str:
    origin = panel_public_origin.rstrip("/")
    if not _is_safe_relative_path(return_to):
        return origin
    return f"{origin}{return_to}"


def _is_safe_relative_path(return_to: object) -> bool:
    return (
        isinstance(return_to, str) and return_to.startswith("/") and not return_to.startswith("//")
    )
