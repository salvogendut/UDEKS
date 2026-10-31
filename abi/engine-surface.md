# Engine surface wire profile 2 (opt-in)

Application protocol over unchanged UTRQ 0.21 copied IPC, not a kernel operation.
[Implementation and limits](../docs/XWAVE-IPC.md). `SURFENG.BIN` replaces the
version-1 server at endpoint `engine`; the client owns `engreply`. One active
client uses the remaining endpoint in the two-endpoint pool.

Requests are exactly eight bytes. Words are little-endian:

| Offset | Request | Successful reply |
| --- | --- | --- |
| 0 | version 2 | version 2 |
| 1 | REQUEST = 1 | REPLY = 2 |
| 2–3 | nonzero row job sequence | echoed job sequence |
| 4 | surface opcode 5 | errno 0 |
| 5 | row 0–20 | same row |
| 6 | offset 0, 8, 16 or 24 | same offset |
| 7 | count 8, 8, 8 or 1 respectively | same count |
| 8 onward | absent | signed-byte samples encoded as bytes |

Replies are exactly 8 + count bytes. Error replies are eight bytes with nonzero
errno (not 255) at offset 4 and zero bytes 5–7. Invalid length/kind/zero sequence
is EPROTO (71); invalid row/chunk/count is EINVAL (22); unknown opcode is ENOSYS
(38). The server discards unrecoverable headers and unsupported versions.

A job is `(authenticated client handle, job sequence, row)`, independent of
other rows. Only offset 0 can start a new job. It invokes worker opcode 5 for
one complete row, checks returned row/count, and copies all 25 bytes before any
IPC call or yield. Later chunks read that private snapshot. Repeating a chunk
of the cached job does not execute another worker job. A different row with the
same handle/sequence, or a continuation without its matching job, returns EPROTO.

The cache holds only the most recent row, not a durable deduplication history.
A new job at offset 0 replaces it; no allocation/endpoint is retained on behalf
of a departed client. A new handle cannot fetch the previous owner's continuation.
Restart loses the cache and creates a new server handle. There is no protection
against arbitrary RAM writes on a machine without an MPU.

The SDK binds each row to one server handle and owns its reply endpoint until
close. Every reply must match peer/version/kind/job/row/offset/count and exact
length; error shape is also validated. Caller output changes only after all
four replies and successful close. No caller pointer is retained across polls.
A new row may discover a new server; an in-flight row never rebinds. Closed
handles never repeat within a boot, so sequence wrap between transactions cannot
alias a prior `(handle, sequence)` pair.

`begin` does lookup/create. Each `poll` does at most one SEND or RECEIVE and never
sleeps internally; the app processes events and sleeps between calls. Each row
has a **total 600-poll budget**, including successful operations. XWAVEIPC sleeps
two logical ticks per normal iteration; cooperative scheduling gives no hard
wall-time deadline. SEND is retried on EAGAIN only before successful enqueue.
Accepted work is never resent, replayed directly or sent to a replacement server
after timeout. Abort/close and trusted EXIT/CANCEL release owned endpoints. Close
failure is an error, not a published row; the app exits so lifecycle cleanup
handles any remaining endpoint.

The profile retains [version-1](engine-ipc.md) NOP and acknowledged STOP/ACK for
`engtest --nop` / `engtest --stop`. Version-1 WAVE returns ENOSYS; original ENGINE
supports it unchanged. STOP ACKs must match authenticated peer and sequence.
