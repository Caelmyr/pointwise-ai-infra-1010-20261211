# Recorder journal and editions

The recorder registry supplies the active profile for a fleet, device and event time. Capture decoding validates the installed profile before accepting frame payloads. Physical slots contain inactive lanes, and the frame layout determines which codes are admitted to a window.

The journal uses one SQLite transaction per ingestion call. An identical transport replay shares a frame identity, and its earliest receipt is retained. The origin includes the boot generation because a reboot may start the sequence at zero. Operator previews read one consistent journal snapshot.

The window layer selects eligible frames and supplies one reading per occupied slot. It also reports absent deliveries, unused slots and sequence gaps. The counter layer preserves counts by recorded code and rejects incompatible resolutions within a fleet. A fleet without observations is represented explicitly.

Publication seals a preview under a caller-supplied edition name and signs the canonical payload with a content digest. Panels use the stored edition to resolve scope and dictionary membership. A restarted operator process can read the same data with the same name and digest.
