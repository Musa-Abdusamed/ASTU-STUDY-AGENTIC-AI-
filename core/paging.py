def page_slice(total: int, page: int, size: int) -> tuple[int, int, int]:
    """(start, end, pages) for a 0-based page number, clamped to a valid range."""
    pages = max(1, -(-total // max(1, size)))
    page = min(max(0, page), pages - 1)
    return page * size, min(total, (page + 1) * size), pages
