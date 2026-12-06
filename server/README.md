# The DevKit server

Keeps the ticket lists of several projects in PostgreSQL, so that the same project can be
worked from different computers, and hands out one page that shows them all. It starts no
agent and touches no code; `dk` asks it over HTTP. See "One ticket list for several computers" in `../docs/design.md`.

## Run it

It needs a PostgreSQL database of its own and, in front, something that encrypts (nginx).

    DK_DATABASE="postgresql://USER:PASSWORD@HOST:5432/devkit" python -m dkserver

answers on `DK_HOST` (127.0.0.1) and `DK_PORT` (8000); it makes its tables when it starts.
`compose.yml` runs it in Docker beside a PostgreSQL already on the machine: write
`DK_DATABASE=...` in `devkit.env` next to it, then `docker compose up -d --build`. The
image is built from the whole repository, not from `server/` alone: the server carries
`dk` itself, whose code carries out what is decided from the page.

## Let a computer in

    docker exec devkit python -m dkserver key NAME

prints a key for the computer NAME, once; only its fingerprint is kept. Asking again for
the same name replaces the key. On that computer, `dk key https://THE-SERVER` asks for it
and keeps it in `~/.config/devkit/keys.toml`.

## Let a person see the page

    docker exec devkit python -m dkserver code NAME

prints a code for the person NAME, once; only its fingerprint is kept, and asking again
replaces it. The page, at the server's own address, opens locked and asks for it. With it
that person reads every project and decides on its tickets; the server keeps who decided each thing. It is not a computer's key and a key does not unlock the page: the
agents of a computer can read its key.

## Put a project on it

    dk init --model MODEL --server https://THE-SERVER

writes `[server]` in the project's `devkit.toml`; commit it. A project that already has
tickets in its folder is moved with `dk transfer https://THE-SERVER` instead. Every clone of the project,
on any computer with a key, then works on the same tickets, several at once: the server
gives each ticket to the first computer that asks for it.
