"""Start the server, make a computer's key, or make the code that unlocks the page for a person.

DK_DATABASE="postgresql://..." python -m dkserver            answers on DK_HOST:DK_PORT
DK_DATABASE="postgresql://..." python -m dkserver key NAME   prints a new key for the computer NAME
DK_DATABASE="postgresql://..." python -m dkserver code NAME  prints a new code for the person NAME
"""

from __future__ import annotations

import os
import sys

from dkserver.answers import serve
from dkserver.store import Store


def main() -> int:
    database = os.environ.get("DK_DATABASE", "")
    if not database:
        print("dkserver: say how PostgreSQL is reached in DK_DATABASE")
        return 1
    store = Store(database)
    match sys.argv[1:]:
        case []:
            host, port = os.environ.get("DK_HOST", "127.0.0.1"), os.environ.get("DK_PORT", "8000")
            serve(
                store, host, int(port), lambda address: print(f"answering at {address}", flush=True)
            )
        case ["key", computer]:
            print(store.new_key(computer))
        case ["code", person]:
            print(store.new_key(person, "person"))
        case _:
            print(__doc__)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
