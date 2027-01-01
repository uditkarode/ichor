# Headless multiplayer measurements

Build from the repository root. This executable uses the public Blood API and real sockets. It has no dependency on the game runtime.

```sh
blood build ichor.netbench.main --release -o build/netbench
build/netbench load 10000 90
build/netbench load 100000 90
```

`load RECORDS SECONDS [CHANGES [CLIENTS [secure|plain [stream|datagram|impaired]]]]` prints a JSON report after convergence. The defaults are 16 shared writes per member, 64 clients and TLS with DTLS. `plain` explicitly selects TCP with UDP. These parameter ranges keep the measurement repeatable and are specific to this tool. `probe HOST:PORT NAME ROOT.pem` tests a separate secure forwarding host as described in the [server guide](../multiplayer/README.md).

Use `stream` for default reliable replication or `datagram` to opt into datagrams on all independent writes. `impaired` also emulates both directions on the three groups that stall, reconnect or join late. Each of these clients gets a separate seed, 20 ms of one-way latency, up to 10 ms of jitter, 256,000 bytes/s per direction, 5% packet loss, 2% duplication and a 10% chance of an extra 40 ms delay. The healthy group uses an unmodified connection. Packet decisions are repeatable for a given packet sequence. Scheduling, packet boundaries and the number of packets can vary between runs.

```sh
build/netbench load 10000 90 16 64 secure impaired
```

The `state_via_datagram` count includes delivered values. `health.traffic.state_datagrams` counts transmitted packets and `health.traffic.state_repairs` counts records sent reliably after missing feedback. `emulated_lost`, `emulated_delayed` and `emulated_duplicated` count all affected packets across both directions, including connection setup and feedback. `input_to_socket` measures local handoff. On impaired clients this is handoff to the simulator, and its delays are part of `socket_to_decode`.

## What runs

A server and real clients share a single thread, process and monotonic clock on loopback. The driver sleeps for 0.5 ms between polls. It skips missed input and publication slots and reports the actual counts. This setup includes time spent servicing the other endpoints. It measures no rendering, game simulation, wide area latency or external service.

- Each active client generates a 32-byte binary update at 60 Hz, expiring after 50 ms.
- Every 50 ms the server updates the selected number of shared values per member, one private value per member and one public value. Each payload is 64 bytes. The server changes recipients for one shared record per member each publication.
- Each member contributes 128 shared records with overlapping audiences and one private record. There are 32 public records. Excess records are real retained values with empty audiences. Increasing their number leaves the requested views and update load unchanged.
- At 64 clients, 60 start together and four join after 750 ms. Every three seconds one group of four stops polling for 400 ms and another group of four reconnects. The remaining 52 continuously serviced clients form the healthy cohort. At other scales a group is one sixteenth of the client count, rounded down with a minimum of one.
- The client checks each delivered value's encoded recipient set. Once writes stop, the server waits for state receipts or reliable repairs, then sends a reliable marker to bound the final check. Each client compares its event-derived view and native cache with the independently tracked authorized records and current payloads. A failed check returns a nonzero exit status.

## Reading the report

Durations are in milliseconds unless otherwise named. The fixed histogram uses 0.025 ms bins up to 100 ms and 10 ms bins through 10.09 seconds. Percentiles use upper bounds capped at the sample maximum. These intervals can overlap. Do not add percentile values together.

- `server_poll` measures server work including publication, serialization, socket handling and input consumption. `server_publish` covers only service turns that publish changes. `server_authoring` isolates the part of those turns spent generating and submitting the changes. `drive_interval` includes client work and the driver sleep. These measure wall time.
- `ready` includes creating a client, the handshake and catch-up. `reconnect` includes reconnection through readiness. `resumed` counts connections that used a checkpoint.
- `input_slots` counts elapsed input slots. `inputs_queued` excludes skipped slots and periods without a usable path. `inputs_sent` and `input_age.count` count datagram updates sent and delivered. Compare `healthy_inputs` with `healthy × seconds × 60` using the configured duration, then compare it with `healthy_input_age.count` to check how many of those reached the server. The driver checks the payload and increasing input slot number per peer.
- `input_age` spans creation to the return of the server poll. `input_to_socket` covers creation through the end of the sending poll when its queue emptied. `socket_to_decode` covers the gap to decoding at the server, including the loopback socket, service scheduling and transport processing. It is an upper bound on transit between those observations. `input_dispatch` spans decoding to poll return.
- `state_age` spans a live write to the receiving application on a healthy client. `state_dispatch` measures the local read and application of that batch through poll return. `state_delivered` includes snapshots and other clients too.
- `max_server_queue_p99_ms` and `max_client_queue_p99_ms` take the worst individual p99 of the healthy connections, including startup and settling. `startup_queue` covers sends completed through the initial cohort becoming ready with working datagrams. `live_queue` covers the timed phase including the effect of late joins, stalls and reconnects. Each reports the total sample count, worst individual p99 and maximum in each direction. Short intervals with fewer than 100 samples per connection put the slowest send in p99. See [queue timing](../multiplayer/README.md#reading-the-counters).
- `peak_dirty` samples pending references before publication flushes. `peak_queue` samples aggregate remaining bytes after polls.
- Bandwidth sums socket bytes during the timed phase and divides by duration and configured client count. This includes churn and transport overhead. `rss_bytes` samples process memory once per second and after settling, including all clients, the server, crypto and measurement storage. A zero means RSS was unavailable.


## Measured on Linux

A release build with Blood 0.0.30 ran on an AMD Ryzen 7 7700 (8 cores, 16 hardware threads), 30.4 GiB RAM, x86-64 Linux 7.3.11-arch1-2. The following are individual loopback runs with 64 clients and TLS 1.3 plus DTLS. The two 90-second commands above used the same binary and the same changing views. Values separated by a slash are median and p99 in milliseconds unless labeled otherwise.

| Measurement | 10,000 records | 100,000 records |
|---|---:|---:|
| Server writes in 1,800 publications | 1,959,112 | 1,959,112 |
| Server work on a publication turn | 2.63 / 3.45 | 2.80 / 3.78 |
| Server work across all polls | 0.05 / 2.58 | 0.05 / 2.75 |
| First ready | 52.55 / 66.96 | 50.10 / 59.79 |
| Reconnect ready | 10.98 / 16.35 | 11.38 / 12.38 |
| Resumed from checkpoint | 120 of 120 | 120 of 120 |
| Healthy input slots filled | 280,800 of 280,800 | 280,800 of 280,800 |
| All inputs queued and delivered | 342,404 | 342,408 |
| Input age | 0.43 / 3.48 | 0.43 / 3.68 |
| Input creation through sending poll | ≤0.025 / ≤0.025 | ≤0.025 / ≤0.025 |
| Sending poll through server decode | 0.35 / 1.70 | 0.35 / 1.85 |
| Input dispatch | 0.10 / 1.93 | 0.10 / 2.00 |
| Healthy live state age | 3.33 / 5.63 | 3.45 / 5.83 |
| Healthy local state dispatch | 0.025 / 0.050 | 0.025 / 0.050 |
| Worst healthy queue p99, client / server | 1 / 5 | 1 / 5 |
| Bytes per client per second, up / down | 9,162 / 45,431 | 9,162 / 45,431 |
| Process RSS in MB, start / 20 s / end | 41.5 / 54.8 / 54.9 | 68.9 / 82.1 / 82.2 |
| Final marker received by all, ms | 1.47 | 1.42 |

Both runs had 345,416 input slots across the full cohort. The unfilled slots include intentional client stalls, setup and reconnects. All queued inputs reached the server, with zero replacements, expirations or inferred losses in these runs. Each run delivered 3,905,992 state events. The healthy clients received 3,088,800 patches saving 144,323,712 payload bytes. Checks found no unauthorized payloads or final view mismatches. The additional 90,000 retained records increased memory while the visible subscription count, update traffic and observed queue p99 stayed similar.

With `load 10000 20 64`, the server made 1,660,240 writes in 400 publications. Publication work rose to 6.65 / 9.50 ms. State age reached 7.18 / 9.73 ms. Average downstream traffic rose to 151,944 bytes/s per client. All 75,884 queued inputs arrived, all 28 reconnects resumed and the worst healthy server queue p99 was 9 ms. That run used the same workload before adding the split input timing probes.

These figures describe this CPU, polling schedule, payload distribution, compression opportunities and local transport. Capacity planning also needs the actual game's simulation, hardware, protocol and network conditions.
