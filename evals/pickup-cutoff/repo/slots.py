CUTOFF = 16 * 60


def pickup(minute):
    return minute < CUTOFF


def delivery(minute):
    return minute < CUTOFF
