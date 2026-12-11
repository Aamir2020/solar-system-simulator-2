"""Human-readable playback telemetry, separate from integration and scheduling."""


def format_rate(rate):
    for scale, unit in ((365.25*86400, 'yr'), (86400, 'd'), (3600, 'h'), (60, 'min')):
        if rate >= scale:
            return f'{rate/scale:,.2g} {unit}/s'
    return f'{rate:,.2g} s/s'


def playback_status(snapshot, target, since, now):
    requested = f'Target {format_rate(target)}'
    if snapshot is None or snapshot.published < since or snapshot.achieved_rate <= 0:
        return f'Measuring speed… · {requested}'
    if now-snapshot.published > 2.:
        return f'Waiting for physics… · {requested}'
    actual = snapshot.achieved_rate
    suffix = ' · Below target' if actual < .9*target else ''
    return f'Actual {format_rate(actual)} · {requested}{suffix}'
