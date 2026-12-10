# Recorder journal and editions

The recorder registry supplies the active profile for a fleet, device and event time. Capture decoding validates the installed profile before accepting frame payloads. Physical slots contain inactive lanes, and the frame layout determines which codes are admitted to a window.

The journal uses one SQLite transaction per ingestion call. An identical transport replay shares a frame identity, and its earliest receipt is retained. The origin includes the boot generation because a reboot may start the sequence at zero. Operator previews read one consistent journal snapshot.

The window layer selects eligible frames and supplies one reading per occupied slot. It also reports absent deliveries, unused slots and sequence gaps. The counter layer preserves counts by recorded code and rejects incompatible resolutions within a fleet. A fleet without observations is represented explicitly.

Publication seals a preview under a caller-supplied edition name and signs the canonical payload with a content digest. Panels use the stored edition to resolve scope and dictionary membership. A restarted operator process can read the same data with the same name and digest.

The limit dictionaries treat the recorded rail code as ambiguous. The `limits` layer joins each rail-code reading with the staged auxiliary marks on the full origin (fleet, recorder, boot, sequence) and logical slot, ignoring marks that arrive outside the event/cutoff window or target a below-rail slot. A reading with only `at` is proven at the rail, only `above` is proven past it, both marks contradict each other, and no mark leaves the reading unknown. The join is keyed, so repeated deliveries and delivery order cannot change the result. The fine dictionary seals a fleet only when every rail reading is proven; the merged dictionary seals any observed fleet because the at-or-above total is the recorded rail-code count. Excluded fleets and reasons are stored inside the signed edition, and the sealed payload never changes when later marks arrive.
