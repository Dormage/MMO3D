"""Loopback TCP test relay: ordered delivery, jitter and simulated retransmission stalls."""
import asyncio
import itertools
import random
import sys

async def link(reader, writer, seed, delay, jitter, gate=None):
    rng = random.Random(seed)
    queue = asyncio.Queue(512)
    clock = asyncio.get_running_loop().time
    segments = retries = 0

    async def receive():
        nonlocal segments, retries
        while data := await reader.read(1460):
            segments += 1
            hold = rng.random() < .06
            retries += int(hold)
            due = clock() + (delay + rng.uniform(-jitter, jitter) + 110 * hold) / 1000
            await queue.put((due, data))

    async def stream():
        try:
            await receive()
        finally:
            if not asyncio.current_task().cancelling():
                await queue.put(None)

    producer = asyncio.create_task(stream())
    try:
        while packet := await queue.get():
            due, data = packet
            await asyncio.sleep(max(0, due - clock()))
            if gate and not gate(): continue
            writer.write(data)
            await writer.drain()
    finally:
        producer.cancel()
        await asyncio.gather(producer, return_exceptions=True)
        writer.close()
        print(f'{seed=} {delay=} {jitter=} {segments=} {retries=}', flush=True)

async def main(port, target):
    count = itertools.count()
    async def client(reader, writer):
        n = next(count)
        delay, jitter = (110, 30) if n % 2 else (55, 15)
        remote, upstream = await asyncio.open_connection('127.0.0.1', target)
        async def forward(*args):
            try:
                await link(*args)
            except ConnectionError as error:
                print(f"Connection closed: {error}", flush=True)
        await asyncio.gather(forward(reader, upstream, n*2, delay, jitter),
                             forward(remote, writer, n*2+1, delay, jitter))
    async with await asyncio.start_server(client, '127.0.0.1', port) as server:
        print("READY", flush=True)
        await server.serve_forever()

if __name__ == '__main__':
    asyncio.run(main(*map(int, sys.argv[1:])))
