# Decisions log

Why a choice was made in the ROM or the tools. Agents and people can add to it; the newest row goes first. Keep a row
short: the choice, the reason, who decided, and the issue or pull request that has the evidence. Test results stay in
the issue and the logs. What the ROM does is in [bios.md](bios.md), what the tools do in [tools.md](tools.md).

| Date | Decision | Why | By, evidence |
| --- | --- | --- | --- |
| 2 January 2027 | A Trio64V+ with EDO memory of 60 ns or faster takes the `m60` image, any other Trio64V+ `m50` | Video playback on a 1 MB card needs the bandwidth; slower or fast page memory does not take the clock | Owner, #656 |
| 1 January 2027 | POST sets 2-cycle EDO on the Trio64V+ whatever the strap says, against POST-47 | With 1-cycle EDO, reads through the linear window can lock up the machine | Owner, #650 |
| 1 January 2027 | PCI disconnects are off by default | With them on, the STB Powergraph 64 lost writes to video memory | Owner, #646 |
| 31 December 2026 | The ECS VI-940 and VI-941B profiles take the display FIFO M from 12.3 MCLKs a memory cycle, not MODE-137's 9 | Both boards streaked in video playback at MODE-137's M | Owner, #616 |
