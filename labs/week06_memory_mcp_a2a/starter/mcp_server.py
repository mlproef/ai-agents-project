"""The memory store, exposed over MCP. TODO 4 and 5.

    python mcp_server.py            # serves on 8000
    PORT=8001 python mcp_server.py  # a second instance, same store

Targets MCP specification revision 2026-07-28. Every place this file relies
on that revision carries the date in a comment, because the protocol runs a
twelve month deprecation policy and a file without a date is a file nobody
can safely re-check.
"""

from __future__ import annotations

import asyncio
import json
import os

from memory import MemoryStore

try:
    from mcp.server import MCPServer   # revision 2026-07-28. SDK v1 had FastMCP.
except ImportError as exc:             # noqa: BLE001
    raise SystemExit(
        "Could not import MCPServer from mcp.server.\n"
        "The stable v1 line has no MCPServer class, so an unpinned install\n"
        "resolves to something that cannot run this file. Install the pin:\n"
        "    pip install --pre 'mcp==2.0.0rc1'\n"
    ) from exc


app = MCPServer("memory-desk")


# --------------------------------------------------------------------------
# TODO 4. The memory tools, over the wire.
# --------------------------------------------------------------------------
#
# These are the same three methods you wrote in block 1. What is new is that
# the description is now an interface contract for a model that is not in
# this process, which is the same lesson as week 4's tool schemas one layer
# further out.
#
# The store is loaded per call rather than held in a module global. That
# looks wasteful and it is the point: two server instances share one file, so
# each call reads the current state rather than a copy it cached at startup.
# A server that caches the store in memory is a server with session state
# hiding inside it, whatever the protocol says.

# revision 2026-07-28: a tool call is one self-describing request. The store
# is loaded inside the call, not kept on the server between requests.

@app.tool()
def remember(subject: str, kind: str, fact: str) -> str:
    """Save one fact about one resident and return its handle.

    Returns a handle such as fact- plus random hex. Pass that handle to
    forget. This does not return an empty result: a call that saved a fact
    always returns the new handle.

    Do not use this for the conversation itself, and do not use it for a
    fact about anyone other than subject. Do not call it with an empty fact.
    """
    return MemoryStore.load().write(subject, kind, fact)


@app.tool()
def recall(subject: str, query: str, k: int = 3) -> list[str]:
    """Return at most k remembered facts about this one resident.

    Returns a list of fact texts, the closest matches first. An empty list
    means nothing this resident has overlaps the query. It does not mean
    the store failed or that the resident has no facts at all.

    Do not use this to read another resident's facts, and do not raise k to
    dump the whole store.
    """
    return MemoryStore.load().search(subject, query, k)


@app.tool()
def forget(handle: str) -> bool:
    """Delete one fact by the handle remember returned.

    Returns True when that fact was in the store and is now gone. Returns
    False when the handle is unknown. False does not mean a copy already
    sent in this conversation was removed.

    Do not use this with a case handle, and do not use it to wipe every
    fact about a resident.
    """
    return MemoryStore.load().forget(handle)


# --------------------------------------------------------------------------
# TODO 5. The handle, which is the week's central move.
# --------------------------------------------------------------------------
#
# open_case mints a name for a piece of ongoing state, and every later call
# takes that name as an ordinary argument.
#
# That is the lecture's claim made executable. The protocol carries no
# session, so the state cannot hide in the transport. It has to be somewhere
# the request can point at, and the request is written by the model, so the
# state becomes something the model can see and reason about.
#
# Compare the two shapes:
#
#   session-based   the server remembers who you are between calls
#   stateless       you say who you are, every time, in the call
#
# The second is more typing and it is the one that scales, because any
# request can land on any instance. 02_stateless.py measures that at the
# wire.

# revision 2026-07-28: the case handle is an ordinary argument. The server
# does not keep the caller in memory between calls.

@app.tool()
def open_case(subject: str) -> str:
    """Open a case for one resident and return its handle and token.

    Returns a JSON object with two fields. handle is case- plus random hex.
    token is a separate random key. Later calls pass both back as ordinary
    arguments. The server does not remember who the caller was, and the
    handle alone does not authorize a read.

    Do not use this to store a fact. Use remember for that. A call that
    opens a case always returns both fields, never an empty result.
    """
    handle, token = MemoryStore.load().open_case(subject)
    return json.dumps({"handle": handle, "token": token})


@app.tool()
def case_subject(handle: str, token: str) -> str:
    """Return the resident a case handle names, if the token matches.

    Returns the resident's name. An empty string means the handle is not
    in the store or the token does not match. It does not mean the server
    lost a session. Holding the handle is not enough.

    Do not use this with a fact handle from remember, and do not use it to
    list every open case.
    """
    return MemoryStore.load().subject_of(handle, token) or ""


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"MCP revision 2026-07-28, streamable HTTP, stateless")
    print(f"http://127.0.0.1:{port}/mcp")
    # stateless_http=True is the 2026-07-28 core: no initialize handshake,
    # no Mcp-Session-Id, every request self-describing. Leaving it off puts
    # the server back on the old session-based model, and 02_stateless.py
    # shows you the difference at the wire.
    asyncio.run(app.run_streamable_http_async(
        host="127.0.0.1", port=port, stateless_http=True))
