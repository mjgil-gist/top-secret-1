# Export artifact schemas

All artifacts under `corpus/observations/` are sanitized boundary artifacts: deterministic
generator scripts, fixture manifests with hashes, normalized observation
reports, and regression tests. No raw volume images, binaries, PDBs, symbol
dumps, disassembly, VM snapshots, or third-party source text are ever exported.

## `corpus/observations/mkntfs_matrix/manifest.json`

Schema id: `mkntfs-matrix-manifest/1`

| Field | Meaning |
| --- | --- |
| `schema` | `mkntfs-matrix-manifest/1` |
| `generated_by` | repo-relative generator script path |
| `generated_by_sha256` | sha256 of the generator script |
| `tool.name` | `mkntfs` |
| `tool.version` | version banner string |
| `tool.binary_sha256` | sha256 of the mkntfs binary that built the fixtures (hash only; the binary is never exported) |
| `determinism` | how determinism is enforced (`-F -Q -T`, geometry flags) |
| `fixture_count` | number of fixtures |
| `fixtures[]` | list of fixture records |

Fixture record:

| Field | Meaning |
| --- | --- |
| `fixture_id` | deterministic id derived from the parameters |
| `params` | `{sector_size, cluster_size, size_mib, label, compression, no_indexing, mft_zone}` |
| `mkntfs_returncode` | mkntfs exit code |
| `status` | `ok` or `error` |
| `image_bytes` | size of the generated volume image |
| `output_sha256` | sha256 of the generated volume image |
| `bytes_per_sector_from_boot` | sector size read back from the boot sector |

## `corpus/observations/mkntfs_matrix/observations.json`

Schema id: `ntfs-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, observations}` where
`observations` maps `fixture_id` → observation:

| Field | Meaning |
| --- | --- |
| `fixture_id`, `params`, `output_sha256` | same as manifest |
| `boot` | normalized boot-sector fields (see below) |
| `mft_records[]` | normalized MFT record headers (index, signature, sequence, flags, sizes, attribute types) |
| `ntfsinfo` | normalized fields parsed from `ntfsinfo -m` output |
| `differential` | `{match, fields: {name: {ours, ntfsinfo, match}}}` comparing the pure-Python reader to ntfsinfo |

Boot-sector fields: `valid`, `oem_id`, `signature_55aa`, `bytes_per_sector`,
`sectors_per_cluster`, `cluster_bytes`, `reserved_sectors`,
`media_descriptor`, `sectors_per_track`, `heads`, `hidden_sectors`,
`total_sectors`, `volume_bytes`, `mft_lcn`, `mftmirr_lcn`,
`clusters_per_mft_record_raw`, `mft_record_bytes`,
`clusters_per_index_buffer_raw`, `index_buffer_bytes`, `volume_serial`,
`boot_checksum_stored`, `boot_checksum_computed`, `boot_checksum_ok`.

`boot_checksum_ok` is `null` when the stored checksum field is zero (mkntfs
leaves it zero), otherwise whether the computed checksum matches.

## `corpus/observations/mkntfs_matrix/observations.tsv`

One row per fixture; columns:

`fixture_id, sector_size, cluster_size, size_mib, label, compression,
no_indexing, mft_zone, status, output_sha256, boot_bytes_per_sector,
boot_cluster_bytes, boot_mft_lcn, boot_mftmirr_lcn, boot_mft_record_bytes,
boot_index_buffer_bytes, boot_volume_serial, differential_match`

## `corpus/observations/differential/differential.json`

Schema id: `ntfs-differential-report/1`

Top-level: `{schema, generated_by, generated_by_sha256, clean_parser_sha256,
fixtures_compared, fields_compared, fields_agree, all_agree, results}` where
`results[fixture_id]` holds `clean_parser`, `clean_accept`,
`ntfsinfo_returncode`, `ntfsfix`, `ntfscluster`, `comparisons{field: {clean,
ntfs_3g, agree}}` and `all_agree`.

## `corpus/observations/mutation_oracle/mutations.json`

Schema id: `ntfs-mutation-oracle/1`

Top-level: `{schema, generated_by, generated_by_sha256, base_fixture,
base_sha256, baseline, mutation_count, invariants_met, mutations[]}` where each
mutation records `mutation`, `applied_offset`, `applied_bytes_hex`,
`expect_clean_accept`, `clean_accept`, `expectation_met`,
`ntfsinfo_returncode`, `ntfsinfo_accepted`, `ntfsfix_verdict`,
`mutated_sha256`.

## `corpus/observations/read_outcome_oracle/read_outcomes.json`

Schema id: `ntfs-read-outcome-oracle/1`

Top-level: `{schema, generated_by, generated_by_sha256, base_fixture,
base_sha256, payload, baseline, mutation_count, mutations[]}`; per mutation:
`clean_accept`, `clean_read_ok`, `ntfscat_returncode`, `ntfscat_read_ok`,
`readers_agree`.

## `corpus/observations/attribute_observations/attributes.json`

Schema id: `ntfs-attribute-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, volumes{fixture_id}}`; each volume holds `fixture_id`,
`image_sha256`, `inodes{"<n>": [attribute headers + decoded
$STANDARD_INFORMATION / $VOLUME_NAME / $VOLUME_INFORMATION payloads]}`,
`differential`, `all_agree`, `disagreements`.

## `corpus/observations/boot_backup/boot_backup.json`

Schema id: `ntfs-boot-backup-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_equal, fixtures{fixture_id}}`; each fixture: `primary_sha256`,
`backup_sha256`, `backup_equals_primary`, `backup_in_image`,
`backup_sector_index`, `sector_size`, `image_bytes`.

## `corpus/observations/read_path_differential/report.json`

Schema id: `ntfs-read-path-differential/1`

Top-level: `{schema, generated_by, generated_by_sha256, base_fixture,
base_sha256, listing{clean, ntfsls, agree}, content{name: {...}},
all_agree}`.

## `corpus/observations/fuzz_corpus/summary.json`

Schema id: `ntfs-fuzz-corpus-report/1`

Top-level: `{schema, generated_by, generated_by_sha256, seed, cases,
base_fixtures, base_sha256, accepted_by_clean_parser,
rejected_by_clean_parser, boot_offsets_hit, mft_offsets_hit,
disagreement_count, disagreements[], cases_detail[]}`.

## `corpus/observations/fuzz_campaign/campaign.json`

Schema id: `oracle-fuzz-campaign/1`

Top-level: `{schema, generated_by, generated_by_sha256, base_seed,
cases_per_round, archive_policy{keep_detail, rule}, rounds[],
totals{rounds, total_cases, total_accepted, total_rejected,
total_disagreements}, total_disagreements, minimized_regressions[],
regressions_verified{total, verified}}`.

## `corpus/observations/operation_delta/delta.json`

Schema id: `ntfs-operation-delta-corpus/1`

Top-level: `{schema, generated_by, generated_by_sha256, base_fixture,
base_sha256, operations[], notes}`; per operation: `operation`, `description`,
`tool_returncode`, `pre_sha256`, `post_sha256`, `changed`,
`changed_byte_total`, `changed_range_count`, `classified`, `mft_record_changes`.
Note: `pre_sha256`/`post_sha256` and byte counts are timestamp-volatile; the
`--verify-only` comparison compares stable structure only.

## `corpus/observations/specs/`

Schema ids: `oracle-vm-matrix-spec/1` (`specs/vm_matrix.json`),
`oracle-crash-timeline-spec/1` (`specs/crash_timeline.json`),
`oracle-operation-delta-spec/1` (`specs/operation_delta.json`).

These declare the KVM/VM-matrix, QEMU `blkdebug` crash timeline and Windows
operation->delta workstreams that are blocked on this host.

## `corpus/observations/upcase_observations/upcase.json`

Schema id: `ntfs-upcase-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count, all_agree, unique_table_count, fixtures}`;
`fixtures` maps `fixture_id` → `{length, ntfscat_returncode, clean_sha256, ntfscat_sha256, clean_equals_ntfscat, invariants}`.
`invariants` = `{length_ok, ascii_lowercase_mapped, ok}` for the `$UpCase` table read
from MFT record 10 `$DATA` (expected length 131072 bytes = 65536 UTF-16 code units).
`unique_table_count` is the number of distinct table sha256 across fixtures.

## `corpus/observations/logfile_observations/logfile.json`

Schema id: `ntfs-logfile-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count, fixtures}`;
`fixtures` maps `fixture_id` → `{record_index, data_non_resident, data_size,
allocated_size, run_count, first_page_kind, first_page_signature}` for the
`$LogFile` MFT record 2 `$DATA` stream (`first_page_kind` is `RSTR`, `RCRD`,
`ff-filled` or `other`).

## `corpus/observations/bitmap_observations/bitmap.json`

Schema id: `ntfs-bitmap-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count, all_agree, fixtures}`;
`fixtures` maps `fixture_id` → `{record_index, data_size, total_clusters,
used_clusters, free_clusters, ntfsinfo_free_clusters, agree}`. `used_clusters`
is the popcount of the first `total_clusters` bits of the `$Bitmap` (MFT
record 6) `$DATA` stream; `free_clusters` is compared with `ntfsinfo -m`'s
`Free Clusters` field.

## `corpus/observations/mftmirr_observations/mftmirr.json`

Schema id: `ntfs-mftmirr-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count, all_agree, fixtures}`;
`fixtures` maps `fixture_id` → `{mirrored_records, mft_lcn, mftmirr_lcn,
records[], record_count_mismatch, all_agree}` where `records[i]` =
`{record_index, equal, mft_sha256, mftmirr_sha256}` for the first 4 MFT records
compared after USA fixup against the MFTMirr copies.

## `corpus/observations/attrdef_observations/attrdef.json`

Schema id: `ntfs-attrdef-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
unique_table_count, all_agree, fixtures}`; `fixtures` maps `fixture_id` →
`{record_index, data_size, table_sha256, entry_count, entries[], invariants}`
for the `$AttrDef` (MFT record 4) `$DATA` stream. Each of the 15 named entries
(160-byte slots; the final 16th slot is an all-zero terminator) is
`{name, attr_type, display_rule, collation_rule, flags, min_size, max_size}`.
`invariants` = `{has_standard_information, has_data, types_unique,
sorted_by_type, ok}`.

## `corpus/observations/bootrecord_observations/bootrecord.json`

Schema id: `ntfs-bootrecord-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_index, data_size,
volume_boot_sha256, record_first_sector_sha256,
first_sector_matches_volume_boot}`: the $Boot MFT record 7 `$DATA` stream's
first 512 bytes compared with the volume boot sector at offset 0.

## `corpus/observations/mft_lcn_observations/mft_lcn.json`

Schema id: `ntfs-mft-lcn-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_index,
boot_mft_lcn, first_run_lcn, first_run_length, run_count,
first_run_matches_boot}`: the $MFT record 0 $DATA runlist's first run LCN vs
the boot-sector mft_lcn.

## `corpus/observations/mftmirr_lcn_observations/mftmirr_lcn.json`

Schema id: `ntfs-mftmirr-lcn-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_index,
boot_mftmirr_lcn, first_run_lcn, first_run_length, run_count,
first_run_matches_boot}`: the $MFTMirr record 1 $DATA runlist's first run LCN
vs the boot-sector mftmirr_lcn.

## `corpus/observations/volume_record_observations/volume_record.json`

Schema id: `ntfs-volume-record-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_index,
volume_name, volume_version, volume_flags, ntfsinfo_volume_name,
ntfsinfo_volume_version, ntfsinfo_volume_flags, ntfsinfo_returncode, agree}`:
the $Volume (MFT record 3) metadata read by the clean parser, cross-checked
against `ntfsinfo -i 3` (Volume Name / Version / Flags).

## `corpus/observations/logfile_ntfsinfo_crosscheck/crosscheck.json`

Schema id: `ntfs-logfile-ntfsinfo-crosscheck/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_index,
clean_data_size, clean_allocated_size, ntfsinfo_data_size,
ntfsinfo_allocated_size, ntfsinfo_initialized_size, ntfsinfo_returncode, agree}`:
$LogFile (MFT record 2) $DATA sizes read by the clean parser, cross-checked
against `ntfsinfo -i 2`.

## `corpus/observations/upcase_ntfsinfo_crosscheck/crosscheck.json`

Schema id: `ntfs-upcase-ntfsinfo-crosscheck/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_index,
clean_data_size, clean_allocated_size, ntfsinfo_data_size,
ntfsinfo_allocated_size, ntfsinfo_initialized_size, ntfsinfo_returncode,
agree}`: $UpCase (MFT record 10) $DATA sizes read by the clean parser,
cross-checked against the first $DATA attribute block of `ntfsinfo -i 10`.

## `corpus/observations/bitmap_ntfsinfo_crosscheck/crosscheck.json`

Schema id: `ntfs-bitmap-ntfsinfo-crosscheck/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_index,
clean_data_size, clean_allocated_size, ntfsinfo_data_size,
ntfsinfo_allocated_size, ntfsinfo_initialized_size, ntfsinfo_returncode,
agree}`: $Bitmap (MFT record 6) $DATA sizes read by the clean parser,
cross-checked against `ntfsinfo -i 6`.

## `corpus/observations/mft_ntfsinfo_crosscheck/crosscheck.json`

Schema id: `ntfs-mft-ntfsinfo-crosscheck/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{mft, mftmirr, agree}`
where each of `mft` (record 0) and `mftmirr` (record 1) is `{record_index,
clean_data_size, clean_allocated_size, ntfsinfo_data_size,
ntfsinfo_allocated_size, ntfsinfo_initialized_size, ntfsinfo_returncode, agree}`
— the $MFT/$MFTMirr $DATA sizes vs `ntfsinfo -i 0` / `-i 1`.

## `corpus/observations/attrdef_ntfsinfo_crosscheck/crosscheck.json`

Schema id: `ntfs-attrdef-ntfsinfo-crosscheck/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_index,
clean_data_size, clean_allocated_size, ntfsinfo_data_size,
ntfsinfo_allocated_size, ntfsinfo_initialized_size, ntfsinfo_returncode,
agree}`: $AttrDef (MFT record 4) $DATA sizes vs `ntfsinfo -i 4`. On volumes
where $AttrDef's $DATA is resident (4096-byte sectors) `ntfsinfo` prints no
`Allocated size`; the row is then compared on data size only and
`ntfsinfo_allocated_size` is null.

## `corpus/observations/bootrecord_ntfsinfo_crosscheck/crosscheck.json`

Schema id: `ntfs-bootrecord-ntfsinfo-crosscheck/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_index,
clean_data_size, clean_allocated_size, ntfsinfo_data_size,
ntfsinfo_allocated_size, ntfsinfo_initialized_size, ntfsinfo_returncode,
agree}`: $Boot (MFT record 7) $DATA sizes vs `ntfsinfo -i 7`; resident
`$DATA` (no Allocated size line) is compared on data size only with
`ntfsinfo_allocated_size: null`.

## `corpus/observations/volume_ntfsinfo_crosscheck/crosscheck.json`

Schema id: `ntfs-volume-ntfsinfo-crosscheck/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_index,
clean_data_size, clean_allocated_size, ntfsinfo_data_size,
ntfsinfo_allocated_size, ntfsinfo_initialized_size, ntfsinfo_returncode,
agree}`: $Volume (MFT record 3) $DATA sizes vs `ntfsinfo -i 3` (the $DATA
attribute is resident and empty; `ntfsinfo_allocated_size` is null).

## `corpus/observations/root_index_ntfsinfo_crosscheck/crosscheck.json`

Schema id: `ntfs-root-index-ntfsinfo-crosscheck/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_index,
clean_data_size, ntfsinfo_data_size, ntfsinfo_index_block_size,
ntfsinfo_index_size, ntfsinfo_returncode, agree}`: root directory (MFT record
5) $INDEX_ROOT size vs `ntfsinfo -i 5`.

## `corpus/observations/extend_ntfsinfo_crosscheck/crosscheck.json`

Schema id: `ntfs-extend-ntfsinfo-crosscheck/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_index,
clean_data_size, ntfsinfo_data_size, ntfsinfo_index_block_size,
ntfsinfo_index_size, ntfsinfo_returncode, agree}`: $Extend directory (MFT
record 11) $INDEX_ROOT size vs `ntfsinfo -i 11`.

## `corpus/observations/secure_index_ntfsinfo_crosscheck/crosscheck.json`

Schema id: `ntfs-secure-index-ntfsinfo-crosscheck/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_index, clean,
ntfsinfo, ntfsinfo_returncode, agree}`: $Secure (MFT record 9) named
$INDEX_ROOT attributes ($SDH, $SII) sizes vs the named `$INDEX_ROOT` blocks
of `ntfsinfo -i 9` (`data_size`, `collation_rule`, `index_block_size`).

## `corpus/observations/badclus_observations/badclus.json`

Schema id: `ntfs-badclus-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_index,
clean_default_data_size, clean_bad_data_size, ntfsinfo_default_data_size,
ntfsinfo_bad_data_size, ntfsinfo_returncode, agree}`: $BadClus (MFT record 8)
unnamed empty $DATA and named `$Bad` $DATA sizes vs `ntfsinfo -i 8`.

## `corpus/observations/extend_subrecords_ntfsinfo_crosscheck/crosscheck.json`

Schema id: `ntfs-extend-subrecords-ntfsinfo-crosscheck/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{records, clean,
ntfsinfo, agree}` where `records` = `[24, 25, 26]` ($Quota/$ObjId/$Reparse
sub-records), `clean` and `ntfsinfo` map record index (as string) to named
`$INDEX_ROOT` data sizes (e.g. `$O`, `$Q`, `$R`) read by the clean parser and
`ntfsinfo -i <record>`.

## `corpus/observations/extend_presence_observations/presence.json`

Schema id: `ntfs-extend-presence-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_indices,
records[], ntfsinfo_returncodes, agree}`: presence fields (signature, in-use,
flags, sequence number, attribute types) for `$Extend`-area MFT records 12–15
compared against `ntfsinfo -i 12..15` return codes.

## `corpus/observations/unused_mft_records_observations/unused_records.json`

Schema id: `ntfs-unused-mft-records-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_indices,
records[], ntfsinfo_returncodes, agree}` for MFT records 16–23 after mkntfs.
Each record is `{record_index, signature, sequence_number, flags, in_use,
attrs_offset, first_attr_len, expected_bytes_in_use, bytes_in_use,
attribute_types}`; `expected_bytes_in_use = attrs_offset + first_attr_len + 8`
(attrs_offset grows with the MFT record size: 56/64/72 for 1024/2048/4096-byte
records).

## `corpus/observations/extend_index_entries_observations/entries.json`

Schema id: `ntfs-extend-index-entries-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_index,
clean_entries, ntfsls_entries, ntfsls_returncode, agree}`: the $Extend
directory (MFT record 11) $I30 index entries (`{name, inode}` sorted by
inode) vs `ntfsls -a -i -p '$Extend'`.

## `corpus/observations/root_index_entries_observations/entries.json`

Schema id: `ntfs-root-index-entries-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_index,
clean_entries, ntfsls_entries, ntfsls_returncode, agree}`: root directory
(MFT record 5) $I30 index entries (`{name, inode}` sorted by inode, including
the `.` entry) vs `ntfsls -s -i` (system files with inodes; `.` is dropped
from the comparison).

## `corpus/observations/root_entry_namespace_observations/namespaces.json`

Schema id: `ntfs-root-entry-namespace-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_index,
entry_count, entries[], invariants}`: root directory $I30 entry `{name,
namespace, flags, record_number}` plus invariants (`all_namespace_win32_dos`,
`system_files_have_hidden_system`, `ok`).

## `corpus/observations/file_name_payload_observations/file_names.json`

Schema id: `ntfs-file-name-payload-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_count,
records[], agree}` for MFT records 0–11. Each record is `{record_index,
parent_ref, allocated_size, data_size, name_length, namespace, name,
ntfsinfo_parent_directory, ntfsinfo_allocated_size, ntfsinfo_data_size,
ntfsinfo_name_length, ntfsinfo_namespace_text, ntfsinfo_name,
ntfsinfo_returncode, agree}`: the clean parser's `$FILE_NAME` payload fields
vs the `ntfsinfo -i N` `$FILE_NAME` block (`parent_ref` is the record number
portion of the 64-bit parent file reference, the high 16 bits carry the
sequence number).

## `corpus/observations/standard_information_observations/standard_information.json`

Schema id: `ntfs-standard-information-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` → `{record_count,
records[], agree}` for MFT records 0–11. Each record is `{record_index,
creation_time, altered_time, mft_changed_time, last_accessed_time,
file_attributes, security_id, ntfsinfo_file_attributes, ntfsinfo_security_id,
ntfsinfo_creation_time_text, ntfsinfo_returncode, agree}`: the
$STANDARD_INFORMATION payload (FILETIME timestamps, attributes bitmask,
security id at payload offset 52) vs the `ntfsinfo -i N`
`$STANDARD_INFORMATION` block.

## `corpus/observations/runlist_observations/runlist.json`

Schema id: `ntfs-runlist-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, base_fixture,
base_sha256, file_count, all_agree, files}`; `files` maps a file name to
`{inode, ntfsls_inode, non_resident, data_size, allocated_size, run_count,
run_clusters, runs[], covered_bytes, ntfscluster_non_resident,
ntfscluster_runs[], ntfscluster_returncode, agree}`. `runs` is the clean
parser's decoded unnamed `$DATA` runlist (`{vcn, lcn, length}` per run, VCN
accumulated from 0); `ntfscluster_runs` is the `ntfscluster -F /name`
VCN/LCN/Length rows for the same `$DATA` attribute. The populated volume is
built from the base mkntfs fixture with `ntfscp` and is never exported; only
this normalized report crosses the boundary.

## `corpus/observations/dir_index_tree_observations/index_tree.json`

Schema id: `ntfs-dir-index-tree-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, all_agree,
base_fixture, base_sha256, file_count, index_root_present,
index_allocation_present, index_allocation_non_resident,
index_allocation_data_size, index_allocation_allocated_size,
index_buffer_bytes, block_count, block_kinds[], internal_entry_count,
internal_entries[{name, record_number}], clean_name_count, ntfsls_name_count,
clean_names[], missing_from_clean[], extra_in_clean[], agree}`. The populated
volume (60 long-named files in the root directory created with `ntfscp`)
forces the root `$I30` index into an `$INDEX_ALLOCATION` B-tree whose
internal node entries (INDEX_ENTRY_NODE) carry `$FILE_NAME` keys; the clean
parser's root listing must equal `ntfsls -a` (60/60 names). `block_kinds` is
one of `leaf` / `internal` per INDX block.

## `corpus/observations/secure_index_observations/secure_index.json`

Schema id: `ntfs-secure-index-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` to `{fixture_id,
ntfsinfo_returncode, sdh{entry_count, ntfsinfo_entry_count, end_entry_last,
keys[{hash, id}]}, sii{entry_count, ntfsinfo_entry_count, end_entry_last,
ids[]}, sds{keys_found[{hash, id, found, offset, length, revision}]},
agree}`. It records MFT record 9 ($Secure): the clean parser's entry count
for the named `$SDH` and `$SII` `$INDEX_ROOT` attributes compared with the
`ntfsinfo -i 9` "Index entries total", the (hash, id) / id keys decoded from
the raw index entry keys, and for each `$SDH` key the matching `$SDS` record
header found in the security descriptor stream (length field and descriptor
revision byte).

## `corpus/observations/version_matrix/versions.json`

Schema id: `ntfs-tool-version-matrix/1`

Top-level: `{schema, generated_by, generated_by_sha256, tool_dir, tools,
all_versions_same, mkntfs_manifest, manifest_agree}`. `tools` maps each
ntfs-3g tool name (mkntfs, ntfsinfo, ntfsfix, ntfsls, ntfscat, ntfscluster,
ntfscp, ntfslabel, ntfsfallocate, ntfstruncate, ntfsresize, ntfsclone,
ntfscmp, ntfsrecover, ntfs-3g) to `{name, version, version_string,
binary_sha256, binary_size}`: the version token parsed from the tool's
`--version` output and the binary's sha256/size (hashes only - binaries stay
in the git-ignored `tools/` prefix and are never exported).
`mkntfs_manifest` repeats the `tool` block of
`corpus/observations/mkntfs_matrix/manifest.json`; `manifest_agree` is true when its
version token and binary sha256 match the `mkntfs` entry.

## `corpus/observations/sds_layout_observations/sds.json`

Schema id: `ntfs-sds-layout-observations/1`

Top-level: `{schema, generated_by, generated_by_sha256, fixture_count,
all_agree, fixtures}`; `fixtures` maps `fixture_id` to `{fixture_id,
data_size, allocated_size, last_vcn, record_count, records[{offset, hash, id,
record_offset, length, revision}], duplicate{prefix_len, offset, equal,
records_match}, agree}`. It records the `$SDS` data stream of MFT record 9
($Secure): the two 20-byte record headers at the stream start (hash, id,
record offset, length; descriptor revision byte at header+20), and that the
first `prefix_len` (252) stream bytes are repeated byte-for-byte at
`offset == data_size - prefix_len` with the same record headers
(`records_match`).
