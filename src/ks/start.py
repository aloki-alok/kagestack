import sys


def main() -> int:
    if sys.argv[1:2] == ['iphone']:
        from ks.iphone_client import main as iphone

        return iphone(sys.argv[2:])
    from ks.cli import main as everything_else

    return everything_else()
