# NaxRiscv cfg.json (written by us; upstream Hartbreaker ships none)

Upstream's generator reads `<simulators>/naxriscv/cfg.json`, but no file creates it for NaxRiscv
(Chipyard/Toooba/XiangShan have theirs under `hartbreaker/docker/*/cfg/`). Values come from
NaxRiscv source (master 9f452d5):

| field | value | source |
|---|---|---|
| hartids | [0,1,2] | `fuzzsim.py` runs `--nax-count 3` when FUZZ_MCM (2 for interrupt runs: use [0,1] then) |
| bootaddr | 0x80000000 | `SocDemo.scala` memory at 0x80000000; ELF template `link.ld` |
| clint | 0x10010000 | `SocDemo.scala`: peripheral bus at 0x10000000, `clint.node at 0x10000` |
| medeleg | 0xb309 | `PrivilegedPlugin.scala` medeleg mapping: causes 0,3,8,9,12,13,15 |
| mideleg | 0x222 | `PrivilegedPlugin.scala`: MIDELEG bits 1 (SSI), 5 (STI), 9 (SEI) |
| misaligned_data_supported | false | `LsuPlugin.scala` raises LOAD/STORE_MISALIGNED traps |
| mmu | sv39 | `MmuPlugin.scala` |
| marchflags | rv64gc | sim runs `--withFloat --withDouble --withRvc --xlen 64` |
| wfi_u_mode | false | conservative (same as Toooba/XiangShan) |
