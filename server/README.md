# The DevKit server

Keeps the ticket lists of several projects in PostgreSQL, so that the same project can be
worked from different computers, and hands out one page that shows them all. It starts no
agent and touches no code; `dk` asks it over HTTP. How a project is used on it is in
[Getting started, section 10](../docs/getting-started.md#10-the-same-project-on-several-computers);
why it is as it is, in "One ticket list for several computers" in
[the design](../docs/design.md).

## Run it

It needs a PostgreSQL database of its own and, in front, something that encrypts (nginx).

    DK_DATABASE="postgresql://USER:PASSWORD@HOST:5432/devkit" python -m dkserver

answers on `DK_HOST` (127.0.0.1) and `DK_PORT` (8000); it makes its tables when it starts.

`compose.yml` runs it in Docker beside a PostgreSQL and an nginx already on the machine:
write `DK_DATABASE=...` in `devkit.env` next to it, then `docker compose up -d --build`. It
answers on 127.0.0.1:38190, where nginx sends it what comes to the server's name. The image
is built from the whole repository, not from `server/` alone: the server carries `dk`
itself, whose code carries out what is decided from the page.

nginx takes one megabyte per request unless its site says more; give it ten
(`client_max_body_size 10M;`). A document larger than that does not reach the page.

## Update it

Bring it up to date before `dk` on the computers, as a newer `dk` asks what an older server
does not know. Then update `dk` on every one of them and start again what was running: a `dk`
from before the user could change behaviour tests and lessons on the page writes its own over
what was changed there.

## Let a computer in

    docker exec devkit python -m dkserver key NAME

prints a key for the computer NAME, once; only its fingerprint is kept, and asking again for
the same name replaces the key. On that computer, `dk key https://THE-SERVER` asks for it.

## Let a person see the page

    docker exec devkit python -m dkserver code NAME

prints a code for the person NAME, once; only its fingerprint is kept, and asking again
replaces it. The page, at the server's own address, opens locked and asks for it. With it
that person reads every project, decides on its tickets, and changes its epics and lessons;
the server keeps who decided what of each ticket. A computer's key does not unlock the page: the
agents of a computer can read its key.

Outside Docker, the same two commands are `python -m dkserver key NAME` and
`python -m dkserver code NAME`, with `DK_DATABASE` set.
