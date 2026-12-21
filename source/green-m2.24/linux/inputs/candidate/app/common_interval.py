"""Half-open UTC integer seconds. No clock, domain objects or authority."""
def earliest(bounds, duration):
    if type(duration) is not int or duration <= 0 or not bounds:
        raise ValueError('positive_duration_and_bounds_required')
    for left, right in bounds:
        if type(left) is not int or type(right) is not int or left >= right:
            raise ValueError('nonempty_integer_span_required')
    start = max(x for x, _ in bounds)
    end = start + duration
    if end > min(y for _, y in bounds):
        return None
    return start, end
