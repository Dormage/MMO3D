"""Isolated test relay. Cut upstream before delivery or downstream after SQLite commits."""
import asyncio
import sqlite3
import sys
from pathlib import Path
from latency_link import link


async def main(port, target, folder, database, role):
    marker = Path(folder) / f"cut{role}"
    db = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    connections = 0

    async def client(reader, writer):
        nonlocal connections
        connections += 1
        seed = 100 * role + connections * 2
        remote, upstream = await asyncio.open_connection("127.0.0.1", target)

        def stop(mode):
            marker.unlink()
            print(f"CUT {mode}", flush=True)
            for socket in (upstream, writer):
                socket.transport.abort()
            return False

        def gate():
            if marker.exists() and marker.read_text() == "before":
                return stop("before")
            return True

        async def watch():
            while True:
                await asyncio.sleep(.01)
                if marker.exists():
                    value = marker.read_text()
                    if value == "observe" and db.execute("SELECT sum(quantity) FROM auction_fills").fetchone()[0] == 11:
                        return stop("observe")
                    if value.isdigit():
                        rev = db.execute("SELECT snapshot->>'rev' FROM character_inventory WHERE character_id=?",
                                         (role+1,)).fetchone()[0]
                        if rev > int(value):
                            return stop("after")

        # Suppress receipts while a cut is armed.
        jobs = [asyncio.create_task(task) for task in (
            link(reader, upstream, seed, 105, 30, gate),
            link(remote, writer, seed+1, 105, 30, lambda: not marker.exists()), watch())]
        await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
        for job in jobs:
            job.cancel()
        await asyncio.gather(*jobs, return_exceptions=True)
        writer.close()
        upstream.close()

    async with await asyncio.start_server(client, '127.0.0.1', port) as server:
        print("READY", flush=True)
        await server.serve_forever()


if __name__ == "__main__":
    main_port, destination, directory, file, index = sys.argv[1:]
    asyncio.run(main(int(main_port), int(destination), directory, file, int(index)))
