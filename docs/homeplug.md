# HomePlug pair (experimental, read only)

One virtual switch, two logical ports. Port 1 is `PLC_FIRST`, port 2 is `PLC_SECOND`, regardless of reply order.
Up means each adapter reported the other as its only peer, not that traffic passes. The agent reports no clients
or LLDP neighbours. A bridged address is not a forwarding table. The agent acknowledges configuration locally;
it cannot send commands to the adapters.

## Read the rates

Watch the agent log (`docker logs -f <container>`). The agent logs both estimates on the first good reading,
when a rate changes and on recovery. TX and RX are from that adapter's point of view, not measured throughput
or negotiated Ethernet speeds. For example:

```text
HomePlug PHY: PLC 1 TX 140 RX 165 Mbps; PLC 2 TX 165 RX 140 Mbps
HomePlug PHY: PLC 1 TX 141 RX 165 Mbps; PLC 2 TX 165 RX 141 Mbps
```

The agent sends these rates in the port names too, but UniFi can replace them. It does not write port overrides
or require controller credentials to keep the names up to date.

## Publish snapshots

Start with [examples/homeplug.env](../examples/homeplug.env). Use a unique proxy MAC, set `INFORM_URL` as in
[deployment](deploy.md) and replace both adapter addresses. On a trusted Linux host on the same Ethernet segment,
use open-plc-utils with raw socket permission. Publish stdout only in a private directory (it can include network
identifiers). Mount the **directory** read-only at `/plc`, not the file: each rename replaces the inode. The agent
needs neither raw sockets nor host networking.

```sh
# Set iface, PLC_FIRST and PLC_SECOND on the host. Run once per sample, e.g. every 30 seconds.
set -eu
umask 027
tmp=$(mktemp /srv/plc/.pair.XXXXXX)
trap 'rm -f "$tmp"' EXIT
timeout 5 plctool -i "${iface:?}" -t 350 -m "${PLC_FIRST:?}" "${PLC_SECOND:?}" > "$tmp"
# plctool can exit 0 without a reply from one or both addresses.
awk -v a="$PLC_FIRST" -v b="$PLC_SECOND" '
    $1 == "source" && $2 == "address" && $3 == "=" { seen[tolower($4)]++; n++ }
    END { exit !(n == 2 && tolower(a) != tolower(b) &&
                 seen[tolower(a)] == 1 && seen[tolower(b)] == 1) }
' "$tmp"
chmod 640 "$tmp"  # use a directory with setgid group shared with the agent
mv -f "$tmp" /srv/plc/pair
```

Use lowercase `-m` only. Both `Primary` and `Alternate` rates are accepted. The agent checks for reciprocal
replies, logs a rejection when its reason changes and can keep a good reading in memory across a missing or
incomplete sample. The limit is 90 seconds from the **good file's modification time**, not from the failed
read. Oversized (>64 KiB), expired or future-dated files stop informs immediately. Without a usable reading the
agent stops informing and the health check reports the problem. That alone does not prove a powerline failure.

## Controller test

Two NetComm NP511 adapters (QCA7420 1.1.1.1193-03-20140207-CS). Replayed two readings with addresses replaced
and unrelated fields removed, separated by a one-reply snapshot, on a disposable UniFi Network **10.6.109**
controller. The virtual `USMINI` adopted, stayed online through the missed reply and logged the change above.
Both times the controller returned two up ports named `Port 1` and `Port 2`, not the rate labels.

Without `speed`, `media` or `is_uplink`, Port Manager showed two grey ports, `Auto` in the Speed column,
`In Use (2)` and `FE (2)` in the filters, and no uplink marker. These are UI defaults, not PLC measurements.
The device panel's GbE uplink and traffic are the shared agent's management interface, not the adapters.

![Port Manager after adoption: generic port names and Auto speed](images/homeplug.png)
