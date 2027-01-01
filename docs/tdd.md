# TDD evidence index

Generated from `reports/tdd-evidence.json` by `tools/tdd_index.py`. Each entry
records the Windows GitHub Actions run where the new tests failed before the
implementation (red) and the run where the suite passed after it (green).
Do not edit by hand; regenerate with the tool.

Entries: 45

## ATTRIBUTE-BODY-001

- statement: resident (8-byte) and non-resident (64-byte) attribute body grammar with bounds/enumeration invariants and runlist decoding
- test file: `tests/test_attribute_body.py`
- tests: 9
- red: 9fdf78e `https://github.com/mjgil-gist/top-secret-1/actions/runs/52857695213` (failure)
- green: 62f0528 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52860265987` (success)
- claims: 22
  - `test_attribute_body.AttributeBodyGrammar.test_resident_body_declared`
  - `test_attribute_body.AttributeBodyGrammar.test_non_resident_body_declared`
  - `test_attribute_body.AttributeBodyGrammar.test_resident_fixture_bounds`
  - `test_attribute_body.AttributeBodyGrammar.test_non_resident_fixture_bounds`
  - `test_attribute_body.AttributeBodyGrammar.test_runlist_decodes_dense_and_sparse_entries`
  - `test_attribute_body.AttributeBodyGrammar.test_runlist_rejects_missing_terminator`
  - `test_attribute_body.AttributeBodyGrammar.test_runlist_rejects_truncated_entry`
  - `test_attribute_body.AttributeBodyGrammar.test_runlist_tracks_negative_delta`
  - `test_attribute_body.AttributeBodyGrammar.test_invariant_tools_pass`

## ATTRIBUTE-HEADER-001

- statement: attribute header grammar: 16-byte ATTRIBUTE_HEADER, enumerated attr_type and flags, resident flag rule, name offset rule
- test file: `tests/test_attribute_header.py`
- tests: 5
- red: 60e7f45 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52852777403` (failure)
- green: 8be4ae4 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52855587786` (success)
- claims: 33
  - `test_attribute_header.AttributeHeaderGrammar.test_struct_declared_with_expected_fields`
  - `test_attribute_header.AttributeHeaderGrammar.test_fixture_bounds_and_types`
  - `test_attribute_header.AttributeHeaderGrammar.test_enumerated_type_and_flags`
  - `test_attribute_header.AttributeHeaderGrammar.test_name_offset_rule`
  - `test_attribute_header.AttributeHeaderGrammar.test_invariant_tool_passes`

## BITMAP-META-001

- statement: BITMAP (8 bytes) and MFT_META_LAYOUT (16 bytes) grammar with enumerated metafile index, flags and power-of-two size invariants
- test file: `tests/test_bitmap_meta.py`
- tests: 7
- red: 66acff1 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52874665493` (failure)
- green: 7448d93 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52877673867` (success)
- claims: 32
  - `test_bitmap_meta.BitmapAndMetaGrammar.test_bitmap_struct_declared`
  - `test_bitmap_meta.BitmapAndMetaGrammar.test_meta_layout_struct_declared`
  - `test_bitmap_meta.BitmapAndMetaGrammar.test_bitmap_fixture_bounds`
  - `test_bitmap_meta.BitmapAndMetaGrammar.test_bitmap_flag_enumerated`
  - `test_bitmap_meta.BitmapAndMetaGrammar.test_meta_fixture_bounds`
  - `test_bitmap_meta.BitmapAndMetaGrammar.test_meta_enums`
  - `test_bitmap_meta.BitmapAndMetaGrammar.test_invariant_tool_passes`

## CHAIN-AND-VERSION-MATRIX-001

- statement: cross-structure chain fixture (record header, fixup, data attribute with runlist, trailing index entry referencing the record) verified by chain_check, and per-structure version support in the version matrix
- test file: `tests/test_chain.py`
- tests: 8
- red: d749e6d `https://github.com/mjgil-gist/top-secret-1/actions/runs/52934929253` (failure)
- green: 9d65273 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52940091670` (success)
- claims: 1
  - `test_chain.ChainFixture.test_manifest_and_generator_exist`
  - `test_chain.ChainFixture.test_chain_length_and_manifest_hash`
  - `test_chain.ChainFixture.test_chain_check_passes_on_the_fixture`
  - `test_chain.ChainFixture.test_chain_check_reports_a_broken_index_reference`
  - `test_chain.ChainFixture.test_chain_check_reports_a_broken_runlist`
  - `test_chain.VersionMatrixStructs.test_every_schema_struct_is_declared_by_version_2_0`
  - `test_chain.VersionMatrixStructs.test_unknown_struct_is_not_supported`
  - `test_chain.VersionMatrixStructs.test_version_1_0_declares_only_the_foundation_structs`

## EVIDENCE-RUN-AUDIT-001

- statement: re-evaluation of the recorded evidence: every recorded red run must have observed a failure and every recorded green run an observed success at the recorded commit; the register and evidence file were remapped to the runs that actually passed, and the recorded-run audit gate is wired into acceptance and both CI workflows
- test file: `tests/test_evidence_audit.py`
- tests: 10
- red: 02867ca `https://github.com/mjgil-gist/top-secret-1/actions/runs/53050115002` (failure)
- green: e8ea226 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53051465475` (success)
  - `test_evidence_audit.SnapshotCoverage.test_snapshot_observes_every_recorded_run`
  - `test_evidence_audit.SnapshotCoverage.test_snapshot_entries_carry_a_sha_and_a_conclusion`
  - `test_evidence_audit.RecordedOutcomes.test_every_recorded_red_run_actually_failed`
  - `test_evidence_audit.RecordedOutcomes.test_every_recorded_green_run_actually_succeeded`
  - `test_evidence_audit.RecordedOutcomes.test_every_evidence_sha_is_the_observed_run_commit`
  - `test_evidence_audit.RecordedOutcomes.test_audit_gate_reports_no_findings`
  - `test_evidence_audit.AuditDetectsAMisrecordedRun.test_a_green_run_that_observed_a_failure_is_a_finding`
  - `test_evidence_audit.AuditDetectsAMisrecordedRun.test_an_observed_successing_green_run_has_no_finding`
  - `test_evidence_audit.AuditDetectsAMisrecordedRun.test_a_recorded_sha_that_is_not_the_run_commit_is_a_finding`
  - `test_evidence_audit.AuditDetectsAMisrecordedRun.test_a_run_absent_from_the_snapshot_is_a_finding`

## FILE-NAME-ATTR-LIST-001

- statement: FILE_NAME_ATTRIBUTE (66 bytes) and ATTRIBUTE_LIST_ENTRY (26 bytes) grammar with enumerated flags/namespaces and bounds invariants
- test file: `tests/test_file_name_attr_list.py`
- tests: 7
- red: 73bfd16 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52862301278` (failure)
- green: f7a9da7 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52865119556` (success)
- claims: 34
  - `test_file_name_attr_list.FileNameAndAttrListGrammar.test_file_name_struct_declared`
  - `test_file_name_attr_list.FileNameAndAttrListGrammar.test_attribute_list_struct_declared`
  - `test_file_name_attr_list.FileNameAndAttrListGrammar.test_file_name_fixture_bounds`
  - `test_file_name_attr_list.FileNameAndAttrListGrammar.test_file_name_enumerated_fields`
  - `test_file_name_attr_list.FileNameAndAttrListGrammar.test_attribute_list_fixture_bounds`
  - `test_file_name_attr_list.FileNameAndAttrListGrammar.test_attribute_list_type_matches_attribute_header_enum`
  - `test_file_name_attr_list.FileNameAndAttrListGrammar.test_invariant_tool_passes`

## FIX-FIXUP-001

- statement: update-sequence (fixup) rules: verify accepts a well-formed array and rejects corrupted tails, wrong counts and overrunning arrays; apply restores the saved sector tails
- test file: `tests/test_fixup.py`
- tests: 6
- red: 0e740bd `https://github.com/mjgil-gist/top-secret-1/actions/runs/52839353567` (failure)
- green: ff5f51c `https://github.com/mjgil-gist/top-secret-1/actions/runs/52841165486` (success)
  - `test_fixup.FixupRules.test_verify_accepts_a_well_formed_update_sequence_array`
  - `test_fixup.FixupRules.test_verify_rejects_a_corrupted_sector_tail`
  - `test_fixup.FixupRules.test_verify_rejects_a_count_that_does_not_match_the_sector_count`
  - `test_fixup.FixupRules.test_verify_rejects_an_array_that_does_not_fit_the_record`
  - `test_fixup.FixupRules.test_apply_restores_the_saved_sector_tails`
  - `test_fixup.FixupRules.test_apply_restores_four_sector_record`

## FIXTURE-OPS-001

- statement: fixture-level operations over the pinned manifests: bitmap allocate/free of the whole volume, USN record append and lookup, log frame verification/replay report and quota charge-to-limit refusal
- test file: `tests/test_fixture_ops.py`
- tests: 6
- red: a563e4b `https://github.com/mjgil-gist/top-secret-1/actions/runs/52962543535` (failure)
- green: b43b86d `https://github.com/mjgil-gist/top-secret-1/actions/runs/52965513839` (success)
- claims: 4
  - `test_fixture_ops.FixtureOperations.test_generate_reproduces_the_pinned_fixture_bytes`
  - `test_fixture_ops.FixtureOperations.test_bitmap_flow_allocates_and_frees_the_whole_volume`
  - `test_fixture_ops.FixtureOperations.test_usn_flow_appends_the_pinned_record_and_queries_it`
  - `test_fixture_ops.FixtureOperations.test_log_flow_reports_the_pinned_frame_checksum_state`
  - `test_fixture_ops.FixtureOperations.test_quota_flow_charges_up_to_the_limit_and_refuses_past_it`
  - `test_fixture_ops.FixtureOperations.test_flows_are_declared_for_every_pinned_fixture_family`

## FIXTURE-ROADMAP-001

- statement: fixture-level flows for the remaining roadmap items (header geometry, attribute list, index root + allocation block fixup, metafile layout, security descriptor, reparse point, transaction outcome, EFS span, integrity verdict, dedup match, system version fields) and the dashboard fixture_missing per-tier gate
- test file: `tests/test_fixture_ops_roadmap.py`
- tests: 14
- red: 1184e89 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52981172182` (failure)
- green: 51b640f `https://github.com/mjgil-gist/top-secret-1/actions/runs/52985533478` (success)
- claims: 11
  - `test_fixture_ops_roadmap.RemainingFixtureFlows.test_header_flow_reads_the_pinned_geometry`
  - `test_fixture_ops_roadmap.RemainingFixtureFlows.test_attribute_list_flow_reads_the_pinned_entry`
  - `test_fixture_ops_roadmap.RemainingFixtureFlows.test_index_root_flow_reads_the_pinned_root_and_block`
  - `test_fixture_ops_roadmap.RemainingFixtureFlows.test_metafile_flow_reads_the_pinned_layout`
  - `test_fixture_ops_roadmap.RemainingFixtureFlows.test_secure_flow_reads_the_pinned_descriptor`
  - `test_fixture_ops_roadmap.RemainingFixtureFlows.test_reparse_flow_reads_the_pinned_point`
  - `test_fixture_ops_roadmap.RemainingFixtureFlows.test_txf_flow_returns_the_active_outcome`
  - `test_fixture_ops_roadmap.RemainingFixtureFlows.test_efs_flow_returns_the_encrypted_span`
  - `test_fixture_ops_roadmap.RemainingFixtureFlows.test_integrity_flow_verifies_a_payload_with_the_pinned_header`
  - `test_fixture_ops_roadmap.RemainingFixtureFlows.test_dedup_flow_checks_the_pinned_record_against_its_chunk`
  - `test_fixture_ops_roadmap.RemainingFixtureFlows.test_sys_version_flow_maps_the_pinned_version`
  - `test_fixture_ops_roadmap.RemainingFixtureFlows.test_new_flows_are_named`
  - `test_fixture_ops_roadmap.FixtureCoverageGate.test_dashboard_reports_fixture_missing_per_tier`
  - `test_fixture_ops_roadmap.FixtureCoverageGate.test_no_roadmap_item_is_missing_a_fixture_flow`

## FIXTURE-TIERB-001

- statement: fixture-level Tier B flows over pinned manifests: index insert/split, resident attribute append, two-sector fixup verify, runlist decode of the pinned geometry, rename + hard link, and dashboard fixture coverage per roadmap item
- test file: `tests/test_fixture_ops_tierb.py`
- tests: 7
- red: 4c0cfaa `https://github.com/mjgil-gist/top-secret-1/actions/runs/52973354416` (failure)
- green: 3996160 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52978088577` (success)
- claims: 5
  - `test_fixture_ops_tierb.FixtureLevelTierB.test_index_flow_inserts_a_clone_and_splits_the_node`
  - `test_fixture_ops_tierb.FixtureLevelTierB.test_attribute_flow_appends_the_declared_value_length`
  - `test_fixture_ops_tierb.FixtureLevelTierB.test_fixup_flow_verifies_the_header_fixture_sectors`
  - `test_fixture_ops_tierb.FixtureLevelTierB.test_runlist_flow_decodes_the_idx_entry_geometry`
  - `test_fixture_ops_tierb.FixtureLevelTierB.test_tier_b_flows_are_named`
  - `test_fixture_ops_tierb.RoadmapDerivation.test_dashboard_reports_fixture_coverage_per_roadmap_item`
  - `test_fixture_ops_tierb.RoadmapDerivation.test_tier_b_items_have_fixture_level_flows`

## GAP-CLOSE-DEDUP-001

- statement: closes the c-dedup gap: the chunk store is backed by the pinned dedup record, serving a chunk only when its length and digest prefix match the record and rejecting a short record or an unknown hash algorithm at load
- test file: `tests/test_gap_close_004.py`
- tests: 8
- red: 88a9e9c `https://github.com/mjgil-gist/top-secret-1/actions/runs/53067095241` (failure)
- green: 95f25fe `https://github.com/mjgil-gist/top-secret-1/actions/runs/53067399370` (success)
- claims: 1
  - `test_gap_close_004.FixtureBackedChunkStore.test_the_store_serves_the_pinned_record_fields`
  - `test_gap_close_004.FixtureBackedChunkStore.test_the_stored_record_is_the_pinned_image`
  - `test_gap_close_004.FixtureBackedChunkStore.test_a_chunk_matching_the_recorded_prefix_is_served`
  - `test_gap_close_004.FixtureBackedChunkStore.test_a_chunk_that_does_not_match_the_recorded_prefix_is_not_served`
  - `test_gap_close_004.FixtureBackedChunkStore.test_a_chunk_of_the_recorded_length_other_than_the_record_length_is_rejected`
  - `test_gap_close_004.FixtureBackedChunkStore.test_the_manifest_chunk_length_agrees_with_the_store`
  - `test_gap_close_004.FixtureBackedChunkStore.test_a_short_record_is_rejected`
  - `test_gap_close_004.FixtureBackedChunkStore.test_an_unknown_algorithm_record_is_rejected_at_load`

## GAP-CLOSE-EFS-BOUNDARY-001

- statement: closes the c-efs-boundary gap: the EFS boundary rule is enforced inside a record walk, rejecting a marked record with trailing bytes, a truncated span or a bad length, and passing an unmarked record through as plain
- test file: `tests/test_gap_close_007.py`
- tests: 8
- red: bacbbf1 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53077815753` (failure)
- green: 916336b `https://github.com/mjgil-gist/top-secret-1/actions/runs/53078136677` (success)
- claims: 1
  - `test_gap_close_007.RecordWalkBoundary.test_a_plain_record_passes_the_walk_unchanged`
  - `test_gap_close_007.RecordWalkBoundary.test_an_encrypted_record_is_accepted_with_its_span`
  - `test_gap_close_007.RecordWalkBoundary.test_a_record_with_trailing_bytes_is_rejected_by_the_walk`
  - `test_gap_close_007.RecordWalkBoundary.test_a_record_truncated_before_the_span_end_is_rejected`
  - `test_gap_close_007.RecordWalkBoundary.test_a_record_with_a_bad_length_is_rejected_by_the_walk`
  - `test_gap_close_007.RecordWalkBoundary.test_the_record_verdict_carries_the_status_of_every_record`
  - `test_gap_close_007.RecordWalkBoundary.test_a_walk_reject_stops_the_stream_from_accepting`
  - `test_gap_close_007.RecordWalkBoundary.test_the_pinned_fixture_encrypted_record_round_trips`

## GAP-CLOSE-INTEGRITY-STREAMS-001

- statement: closes the c-integrity-streams gap: a record-level walk decides each integrity record as accept or reject with its findings, rejects a short record or a missing declared payload, and a stream accepts only when every record accepts
- test file: `tests/test_gap_close_006.py`
- tests: 8
- red: a9e797f `https://github.com/mjgil-gist/top-secret-1/actions/runs/53075806707` (failure)
- green: a037f68 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53076582625` (success)
- claims: 1
  - `test_gap_close_006.RecordWalk.test_a_clean_record_accepts`
  - `test_gap_close_006.RecordWalk.test_a_corrupted_record_rejects_with_a_checksum_finding`
  - `test_gap_close_006.RecordWalk.test_a_walked_stream_accepts_every_record_clean_or_not`
  - `test_gap_close_006.RecordWalk.test_stream_accept_requires_every_record_to_accept`
  - `test_gap_close_006.RecordWalk.test_an_empty_stream_accepts_with_no_records`
  - `test_gap_close_006.RecordWalk.test_a_record_shorter_than_its_header_is_rejected`
  - `test_gap_close_006.RecordWalk.test_a_record_missing_its_declared_payload_is_rejected`
  - `test_gap_close_006.RecordWalk.test_the_pinned_fixture_round_trips_as_an_accepted_record`

## GAP-CLOSE-LOG-001

- statement: closes the c-log-replay-protocol gaps: payload-carrying redo/undo history over the pinned LOG_FRAME and LOG_RECORD_PAYLOAD fixtures, and a persisted log chain that reloads its valid frames and accepts new frames only above the persisted tail
- test file: `tests/test_gap_close_001.py`
- tests: 5
- red: 32824aa `https://github.com/mjgil-gist/top-secret-1/actions/runs/53032277703` (failure)
- green: 2961137 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53037438953` (success)
- claims: 2
  - `test_gap_close_001.PayloadLogReplayOverFixtures.test_frame_and_redo_payload_from_pinned_fixtures_apply_and_undo`
  - `test_gap_close_001.PayloadLogReplayOverFixtures.test_a_torn_fixture_frame_rolls_back_the_whole_chain`
  - `test_gap_close_001.PersistedLogChainRestart.test_chain_persists_to_disk_and_restarts_from_the_persisted_tail`
  - `test_gap_close_001.PersistedLogChainRestart.test_appending_a_frame_below_the_persisted_tail_is_rejected`
  - `test_gap_close_001.PersistedLogChainRestart.test_loading_a_chain_with_a_torn_frame_stops_before_it`

## GAP-CLOSE-QUOTAS-001

- statement: closes the c-quotas gap: quota enforcement is wired into a record-level write path (quota_ops.Writer) that charges within the limit, refuses a write past the limit and marks the owner record exceeded, refuses an owner with no quota record, and releases usage on credit
- test file: `tests/test_gap_close_008.py`
- tests: 8
- red: b5f1a1f `https://github.com/mjgil-gist/top-secret-1/actions/runs/53079684674` (failure)
- green: 9cf0702 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53079836564` (success)
- claims: 1
  - `test_gap_close_008.RecordWritePath.test_a_write_within_the_limit_updates_the_owner_record`
  - `test_gap_close_008.RecordWritePath.test_a_write_past_the_limit_is_refused_and_marks_the_record_exceeded`
  - `test_gap_close_008.RecordWritePath.test_a_write_for_an_owner_without_a_quota_record_is_refused`
  - `test_gap_close_008.RecordWritePath.test_a_write_sequence_tracks_every_charge_in_order`
  - `test_gap_close_008.RecordWritePath.test_a_credit_releases_usage_through_the_writer`
  - `test_gap_close_008.RecordWritePath.test_the_writer_exposes_the_updated_record_bytes`
  - `test_gap_close_008.RecordWritePath.test_the_pinned_quota_fixture_round_trips_through_the_writer`
  - `test_gap_close_008.RecordWritePath.test_a_negative_amount_is_rejected`

## GAP-CLOSE-REPARSE-001

- statement: closes the c-reparse-points gap: target resolution walks the generated reparse-chain fixture, following numeric targets to the terminal target, reporting the hops taken, rejecting an out-of-range index, a cycle, a hop-limit overflow and a chain that is not a whole number of records, and ending with no target at a mount point
- test file: `tests/test_gap_close_005.py`
- tests: 9
- red: 5a6f554 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53083995068` (failure)
- green: 62d1f03 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53084207580` (success)
- claims: 1
  - `test_gap_close_005.ReparseChainWalk.test_the_generated_fixture_resolves_to_its_terminal_target`
  - `test_gap_close_005.ReparseChainWalk.test_a_two_link_chain_resolves_through_every_record`
  - `test_gap_close_005.ReparseChainWalk.test_the_hops_taken_are_reported`
  - `test_gap_close_005.ReparseChainWalk.test_an_out_of_range_target_is_rejected`
  - `test_gap_close_005.ReparseChainWalk.test_a_cycle_is_rejected`
  - `test_gap_close_005.ReparseChainWalk.test_a_chain_longer_than_the_hop_limit_is_rejected`
  - `test_gap_close_005.ReparseChainWalk.test_a_mount_point_record_ends_the_walk_with_no_target`
  - `test_gap_close_005.ReparseChainWalk.test_an_empty_image_is_rejected`
  - `test_gap_close_005.ReparseChainWalk.test_a_record_whose_header_does_not_use_the_chain_record_width_is_rejected`

## GAP-CLOSE-SECURE-001

- statement: closes the c-secure-metadata gap: the SDS table is built from a record stream, validating each record's descriptor, indexing the valid ones by sds_id, keeping the later of duplicate ids and reporting rejected records and a trailing partial record
- test file: `tests/test_gap_close_003.py`
- tests: 8
- red: 48a287c `https://github.com/mjgil-gist/top-secret-1/actions/runs/53064837168` (failure)
- green: 2854155 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53065221497` (success)
- claims: 1
  - `test_gap_close_003.SdsStream.test_a_stream_of_valid_records_indexes_every_descriptor`
  - `test_gap_close_003.SdsStream.test_an_invalid_record_is_skipped_and_reported_by_index`
  - `test_gap_close_003.SdsStream.test_the_record_index_counts_every_record_including_rejected_ones`
  - `test_gap_close_003.SdsStream.test_a_duplicate_sds_id_keeps_the_later_descriptor`
  - `test_gap_close_003.SdsStream.test_a_short_trailing_chunk_is_reported_rather_than_ignored`
  - `test_gap_close_003.SdsStream.test_a_zero_record_size_is_rejected`
  - `test_gap_close_003.SdsStream.test_an_empty_stream_yields_an_empty_table`
  - `test_gap_close_003.SdsStream.test_the_pinned_descriptor_round_trips_through_a_single_record_stream`

## GAP-CLOSE-TXF-001

- statement: closes the c-txf gap: a transaction manager drives begin/commit/rollback over the replayed log frames, creating an active record at its start LSN, appending the closing frame on commit or rollback, refusing to close a non-active or unknown transaction and a repeated begin, keeping frame LSNs strictly increasing, and round-tripping every transaction through the replayed outcome
- test file: `tests/test_gap_close_009.py`
- tests: 12
- red: 95a9333 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53090799492` (failure)
- green: 22f8332 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53091407282` (success)
- claims: 1
  - `test_gap_close_009.TransactionManager.test_begin_creates_an_active_record_at_the_start_lsn`
  - `test_gap_close_009.TransactionManager.test_commit_appends_a_commit_frame_and_commits_the_record`
  - `test_gap_close_009.TransactionManager.test_rollback_appends_a_rollback_frame_and_rolls_the_record_back`
  - `test_gap_close_009.TransactionManager.test_an_open_transaction_replays_as_active`
  - `test_gap_close_009.TransactionManager.test_committing_an_unknown_transaction_is_rejected`
  - `test_gap_close_009.TransactionManager.test_a_closed_transaction_can_not_commit_again`
  - `test_gap_close_009.TransactionManager.test_a_rolled_back_transaction_can_not_commit`
  - `test_gap_close_009.TransactionManager.test_frame_lsns_increase_strictly`
  - `test_gap_close_009.TransactionManager.test_every_transaction_round_trips_through_its_own_frame_stream`
  - `test_gap_close_009.TransactionManager.test_an_open_transaction_round_trips_as_active_with_empty_frames`
  - `test_gap_close_009.TransactionManager.test_the_same_transaction_id_can_not_be_begun_twice`
  - `test_gap_close_009.TransactionManager.test_a_begin_lsn_below_the_last_frame_lsn_is_rejected`

## GAP-CLOSE-USN-001

- statement: closes the c-usn-journal gaps: the journal persists to disk and reloads across a restart with ordering enforced, and compaction drops only records below the retention USN derived from the newest record and the retention window
- test file: `tests/test_gap_close_002.py`
- tests: 7
- red: d395ce8 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53039425452` (failure)
- green: afc7173 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53043526152` (success)
- claims: 2
  - `test_gap_close_002.JournalOnDisk.test_journal_survives_a_disk_restart`
  - `test_gap_close_002.JournalOnDisk.test_a_disk_restart_rejects_a_usn_below_the_persisted_tail`
  - `test_gap_close_002.JournalOnDisk.test_a_restarted_journal_can_be_saved_again`
  - `test_gap_close_002.JournalOnDisk.test_loading_a_missing_journal_returns_an_empty_journal`
  - `test_gap_close_002.RetentionPolicyCompaction.test_compaction_keeps_only_records_at_or_above_the_retention_usn`
  - `test_gap_close_002.RetentionPolicyCompaction.test_compaction_by_policy_is_idempotent_and_continues_ordering`
  - `test_gap_close_002.RetentionPolicyCompaction.test_policy_retention_is_the_tail_minus_a_window`

## GAP-CLOSE-VERSION-MATRIX-001

- statement: closes the c-version-matrix gap: the matrix declares a per-build behaviour trait table, every trait is a declared version feature, a declared build resolves its traits and an undeclared build resolves none
- test file: `tests/test_gap_close_005.py`
- tests: 8
- red: f6833ef `https://github.com/mjgil-gist/top-secret-1/actions/runs/53070162181` (failure)
- green: f013b66 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53070720622` (success)
- claims: 1
  - `test_gap_close_005.BuildBehaviourTable.test_the_matrix_declares_a_trait_list_for_every_build`
  - `test_gap_close_005.BuildBehaviourTable.test_every_build_trait_is_a_declared_version_feature`
  - `test_gap_close_005.BuildBehaviourTable.test_a_declared_build_resolves_its_traits`
  - `test_gap_close_005.BuildBehaviourTable.test_an_undeclared_build_has_no_traits`
  - `test_gap_close_005.BuildBehaviourTable.test_traits_are_a_subset_of_the_version_features_of_the_build`
  - `test_gap_close_005.BuildBehaviourTable.test_build_behaviour_answers_per_build`
  - `test_gap_close_005.BuildBehaviourTable.test_build_behaviour_agrees_with_the_build_trait_table`
  - `test_gap_close_005.BuildBehaviourTable.test_a_build_trait_is_checked_per_build_not_only_per_version`

## GEOMETRY-CONSTRAINTS-001

- statement: closes the a-boot-header gap: the boot header geometry agrees with the volume-info geometry (unit count, unit references inside the declared unit span, group size dividing the unit size, and the record area starting inside the volume byte span)
- test file: `tests/test_geometry_constraints.py`
- tests: 17
- red: 7e57c86 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53055831366` (failure)
- green: 3f2ad04 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53060287822` (success)
- claims: 5
  - `test_geometry_constraints.GeometryAgreement.test_the_pinned_header_and_volume_geometry_agrees`
  - `test_geometry_constraints.GeometryAgreement.test_the_geometry_summary_reports_both_sides`
  - `test_geometry_constraints.GeometryAgreement.test_a_total_units_that_disagrees_with_the_volume_unit_count_is_reported`
  - `test_geometry_constraints.GeometryAgreement.test_an_index_reference_past_the_unit_span_is_reported`
  - `test_geometry_constraints.GeometryAgreement.test_a_mirror_reference_past_the_unit_span_is_reported`
  - `test_geometry_constraints.GeometryAgreement.test_a_journal_reference_past_the_unit_span_is_reported`
  - `test_geometry_constraints.GeometryAgreement.test_the_last_unit_reference_is_still_inside_the_span`
  - `test_geometry_constraints.GeometryAgreement.test_a_zero_total_units_geometry_is_reported`
  - `test_geometry_constraints.GeometryAgreement.test_a_group_size_that_does_not_divide_the_unit_size_is_reported`
  - `test_geometry_constraints.GeometryAgreement.test_a_integer_reference_helper_accepts_only_in_span_units`
  - `test_geometry_constraints.GeometryAgreement.test_a_record_offset_past_the_volume_byte_span_is_reported`
  - `test_geometry_constraints.GeometryAgreement.test_a_record_offset_inside_the_volume_byte_span_is_accepted`
  - `test_geometry_constraints.GeometryInvariants.test_inv_hdr_008_rejects_a_unit_count_disagreement`
  - `test_geometry_constraints.GeometryInvariants.test_inv_hdr_009_rejects_a_reference_past_the_unit_span`
  - `test_geometry_constraints.GeometryInvariants.test_inv_hdr_010_rejects_a_group_size_that_does_not_divide_the_unit`
  - `test_geometry_constraints.GeometryInvariants.test_inv_hdr_011_rejects_a_record_offset_past_the_volume_span`
  - `test_geometry_constraints.GeometryFixtureFlow.test_geometry_flow_reports_the_pinned_agreement`

## INDEX-GRAMMAR-001

- statement: INDEX_ENTRY (16 bytes) and INDEX_ALLOCATION_HEADER (24 bytes) grammar with enumerated flags, block signature and fixup verification
- test file: `tests/test_index_grammar.py`
- tests: 6
- red: 36cd35f `https://github.com/mjgil-gist/top-secret-1/actions/runs/52867364419` (failure)
- green: 39ed4d5 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52870444115` (success)
- claims: 18
  - `test_index_grammar.IndexGrammar.test_index_entry_struct_declared`
  - `test_index_grammar.IndexGrammar.test_index_block_struct_declared`
  - `test_index_grammar.IndexGrammar.test_index_entry_fixture_bounds`
  - `test_index_grammar.IndexGrammar.test_index_entry_flags_enumerated`
  - `test_index_grammar.IndexGrammar.test_index_block_fixture_signature_and_fixup`
  - `test_index_grammar.IndexGrammar.test_invariant_tool_passes`

## INDEX-ROOT-ATTR-INSERT-001

- statement: INDEX_ROOT (16-byte) grammar with enumerated collation rule and invariant checks; attribute record insertion eight-byte aligned inside the MFT attribute area
- test file: `tests/test_tier_b_ops5.py`
- tests: 8
- red: 0323737 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52893131947` (failure)
- green: a5cae32 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52895434650` (success)
- claims: 13
  - `test_tier_b_ops5.IndexRootGrammar.test_index_root_struct_declared`
  - `test_tier_b_ops5.IndexRootGrammar.test_index_root_enumerated_fields`
  - `test_tier_b_ops5.IndexRootGrammar.test_index_root_fixture_passes_invariant_tool`
  - `test_tier_b_ops5.AttributeInsertion.test_insert_appends_the_attribute_at_the_used_size_offset`
  - `test_tier_b_ops5.AttributeInsertion.test_insert_aligns_the_new_attribute_to_eight_bytes`
  - `test_tier_b_ops5.AttributeInsertion.test_insert_rejects_a_record_that_is_not_eight_byte_aligned`
  - `test_tier_b_ops5.AttributeInsertion.test_insert_rejects_a_record_that_would_overrun_the_allocation`
  - `test_tier_b_ops5.AttributeInsertion.test_insert_rejects_a_record_length_below_the_attribute_header`

## INVARIANT-API-001

- statement: unified invariant API: every registry invariant id maps to an executable check that passes on its pinned fixture and reports a finding on a mutated input
- test file: `tests/test_invariant_api.py`
- tests: 4
- red: 3e12fe2 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52915971895` (failure)
- green: fb01c04 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52918911689` (success)
- claims: 95
  - `test_invariant_api.InvariantApi.test_every_registry_invariant_is_mapped`
  - `test_invariant_api.InvariantApi.test_every_mapped_invariant_passes_on_its_pinned_fixture`
  - `test_invariant_api.InvariantApi.test_unknown_id_is_rejected`
  - `test_invariant_api.InvariantApi.test_negative_case_is_reported`

## LOG-FIXTURE-CRC-001

- statement: the LOG_FRAME crc is computed over the final frame bytes (reserved zero-filled first) so the pinned log-001 fixture verifies and replays under the replay checksum rule
- test file: `tests/test_log_fixture_crc.py`
- tests: 3
- red: 932b53c `https://github.com/mjgil-gist/top-secret-1/actions/runs/52967417937` (failure)
- green: df48594 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52969644906` (success)
  - `test_log_fixture_crc.LogFixtureChecksum.test_pinned_log_frame_passes_checksum_verification`
  - `test_log_fixture_crc.LogFixtureChecksum.test_pinned_log_frame_replays_completely`
  - `test_log_fixture_crc.LogFixtureChecksum.test_fixture_flow_reports_a_valid_frame`

## MFT-RECORD-HEADER-001

- statement: MFT record header grammar: 48-byte struct MFT_RECORD_HEADER, enumerated flags, fixup-verified two-sector record fixture
- test file: `tests/test_mft_header.py`
- tests: 5
- red: 9eb9298 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52846169790` (failure)
- green: 061a801 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52850880910` (success)
- claims: 24
  - `test_mft_header.MftRecordHeaderGrammar.test_struct_declared_with_expected_fields`
  - `test_mft_header.MftRecordHeaderGrammar.test_fixture_is_a_fixup_verified_record`
  - `test_mft_header.MftRecordHeaderGrammar.test_fixture_signature_and_bounds`
  - `test_mft_header.MftRecordHeaderGrammar.test_flags_are_enumerated`
  - `test_mft_header.MftRecordHeaderGrammar.test_header_invariant_tool_passes`

## OBS-HEADER-PROVENANCE-001

- statement: the header geometry fields unit_size, group_size, total_units, index_lcn, mirror_lcn, record_code and block_code carry OBS provenance backed by the observation intake: the mkntfs matrix boot geometry agrees with the build parameters, mft/mftmirr first runs match the header locations and the signed record codes agree with the record sizes
- test file: `tests/test_observation_backing.py`
- tests: 5
- red: 772ffd4 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53193874808` (failure)
- green: 682389c `https://github.com/mjgil-gist/top-secret-1/actions/runs/53194702414` (success)
- claims: 7
  - `test_observation_backing.HeaderObservationBacking.test_header_geometry_fields_carry_observation_provenance`
  - `test_observation_backing.HeaderObservationBacking.test_observed_boot_geometry_agrees_with_the_build_parameters`
  - `test_observation_backing.HeaderObservationBacking.test_observed_mft_locations_match_the_first_data_run`
  - `test_observation_backing.HeaderObservationBacking.test_observed_record_code_matches_the_record_size`
  - `test_observation_backing.HeaderObservationBacking.test_observed_block_code_is_a_signed_size_encoding`

## ROADMAP-GAP-REPORT-001

- statement: roadmap items declare gaps naming semantics they still lack beyond their covered fixture flow; the dashboard reports per-item and per-tier gap counts plus gaps_total, and strict surfaces the gap total as an incompleteness finding
- test file: `tests/test_gap_report.py`
- tests: 5
- red: f42ab96 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53023990394` (failure)
- green: bd0256b `https://github.com/mjgil-gist/top-secret-1/actions/runs/53030196965` (success)
  - `test_gap_report.GapReport.test_every_roadmap_item_declares_a_gap_list`
  - `test_gap_report.GapReport.test_tier_c_items_declare_their_unimplemented_semantics`
  - `test_gap_report.GapReport.test_dashboard_reports_gap_counts_and_items`
  - `test_gap_report.GapReport.test_gaps_do_not_change_covered_status`
  - `test_gap_report.GapReport.test_strict_surfaces_declared_gaps`

## ROADMAP-GATE-AND-TDD-INDEX-001

- statement: roadmap covered status requires a fixture-level flow for every struct the item names, and docs/tdd.md is a deterministic index rendered from reports/tdd-evidence.json with a staleness check
- test file: `tests/test_roadmap_gate_and_tdd_index.py`
- tests: 7
- red: d848db2 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52987327902` (failure)
- green: 557a246 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52990897905` (success)
  - `test_roadmap_gate_and_tdd_index.FixtureGateInStatus.test_every_covered_item_is_covered_by_fixture`
  - `test_roadmap_gate_and_tdd_index.FixtureGateInStatus.test_tiers_report_zero_fixture_missing`
  - `test_roadmap_gate_and_tdd_index.FixtureGateInStatus.test_a_struct_without_a_flow_is_not_reported_covered`
  - `test_roadmap_gate_and_tdd_index.TddIndexDocument.test_tdd_document_exists_and_lists_every_entry`
  - `test_roadmap_gate_and_tdd_index.TddIndexDocument.test_render_is_deterministic`
  - `test_roadmap_gate_and_tdd_index.TddIndexDocument.test_check_detects_a_stale_document`
  - `test_roadmap_gate_and_tdd_index.TddIndexDocument.test_check_passes_on_the_repository`

## ROADMAP-MATRIX-001

- statement: roadmap coverage matrix: schema/roadmap.json declares Tier A/B/C roadmap items with the structs and transitions each expects; the dashboard derives covered/partial/missing status and verified-claim ratios
- test file: `tests/test_roadmap.py`
- tests: 7
- red: 6658b31 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52902697893` (failure)
- green: 8a865ed `https://github.com/mjgil-gist/top-secret-1/actions/runs/52906624331` (success)
  - `test_roadmap.RoadmapMatrix.test_roadmap_file_declares_all_three_tiers`
  - `test_roadmap.RoadmapMatrix.test_roadmap_items_are_well_formed`
  - `test_roadmap.RoadmapMatrix.test_dashboard_reports_roadmap_section`
  - `test_roadmap.RoadmapMatrix.test_tier_a_items_have_no_missing_structs_or_transitions`
  - `test_roadmap.RoadmapMatrix.test_missing_tier_c_features_are_reported_as_missing`
  - `test_roadmap.RoadmapMatrix.test_unverified_claims_count_against_coverage`
  - `test_roadmap.RoadmapMatrix.test_roadmap_status_is_partial_while_claims_unverified`

## SCAFFOLD-CLAIM-VERIFY-001

- statement: verification of the remaining scaffold claims: every open field offset/size/type/provenance, enumerated meaning and operational transition compared against claims/expected_surface.json, with mutation-detection tests
- test file: `tests/test_claim_checks.py`
- tests: 5
- red: d1a3f78 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52922369255` (failure)
- green: 859a8f4 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52923581146` (success)
- claims: 135
  - `test_claim_checks.ClaimVerification.test_expected_surface_snapshot_exists`
  - `test_claim_checks.ClaimVerification.test_all_scaffold_claims_verify`
  - `test_claim_checks.ClaimVerification.test_verify_reports_a_mutated_field_offset`
  - `test_claim_checks.ClaimVerification.test_verify_reports_a_mutated_enum_meaning`
  - `test_claim_checks.ClaimVerification.test_verified_claim_ids_cover_every_open_claim`

## TIER-B-OPS-001

- statement: Tier B transitions: bitmap allocation/deallocation (first-free search, no-space and invalid-index errors) and MFT record hard link add/remove
- test file: `tests/test_tier_b_ops.py`
- tests: 13
- red: 5a74749 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52879140504` (failure)
- green: a0a724a `https://github.com/mjgil-gist/top-secret-1/actions/runs/52881020653` (success)
- claims: 2
  - `test_tier_b_ops.BitmapTransitions.test_allocate_returns_first_free_clusters_and_marks_them`
  - `test_tier_b_ops.BitmapTransitions.test_deallocate_frees_the_clusters_for_reallocation`
  - `test_tier_b_ops.BitmapTransitions.test_allocate_raises_when_the_bitmap_is_full`
  - `test_tier_b_ops.BitmapTransitions.test_deallocate_rejects_a_cluster_that_is_already_free`
  - `test_tier_b_ops.BitmapTransitions.test_deallocate_rejects_an_out_of_range_cluster`
  - `test_tier_b_ops.BitmapTransitions.test_allocate_rejects_a_cluster_count_that_does_not_fit_the_data`
  - `test_tier_b_ops.BitmapTransitions.test_free_clusters_ignores_trailing_padding_bits`
  - `test_tier_b_ops.HardLinkTransitions.test_add_link_increments_the_hard_link_count`
  - `test_tier_b_ops.HardLinkTransitions.test_remove_link_decrements_and_reports_the_last_link`
  - `test_tier_b_ops.HardLinkTransitions.test_remove_link_on_a_multi_link_record_is_not_last`
  - `test_tier_b_ops.HardLinkTransitions.test_remove_link_rejects_a_record_without_links`
  - `test_tier_b_ops.HardLinkTransitions.test_add_link_rejects_a_record_that_is_not_an_in_use_record`
  - `test_tier_b_ops.HardLinkTransitions.test_link_count_round_trips_through_the_header_offset`

## TIER-B-OPS-002

- statement: Tier B transitions: index node insertion in file-reference order, duplicate/full rejection, median split; resident attribute value extension inside the record envelope
- test file: `tests/test_tier_b_ops2.py`
- tests: 11
- red: dae1d15 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52882437400` (failure)
- green: 0c9eae4 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52884703620` (success)
- claims: 2
  - `test_tier_b_ops2.IndexTransitions.test_insert_keeps_entries_sorted_by_file_reference`
  - `test_tier_b_ops2.IndexTransitions.test_insert_rejects_a_duplicate_file_reference`
  - `test_tier_b_ops2.IndexTransitions.test_insert_raises_when_the_node_is_full`
  - `test_tier_b_ops2.IndexTransitions.test_split_returns_two_halves_and_the_median_separator`
  - `test_tier_b_ops2.IndexTransitions.test_split_keeps_the_last_entry_of_the_left_half_flagged`
  - `test_tier_b_ops2.IndexTransitions.test_insert_then_split_round_trips_all_keys`
  - `test_tier_b_ops2.AttributeExtensionTransitions.test_append_grows_the_value_length_and_writes_the_bytes`
  - `test_tier_b_ops2.AttributeExtensionTransitions.test_append_past_the_record_length_is_rejected`
  - `test_tier_b_ops2.AttributeExtensionTransitions.test_append_to_a_non_resident_attribute_is_rejected`
  - `test_tier_b_ops2.AttributeExtensionTransitions.test_value_reads_the_declared_slice`
  - `test_tier_b_ops2.AttributeExtensionTransitions.test_append_keeps_the_record_length_unchanged`

## TIER-B-OPS-003

- statement: Tier B transitions: compression unit alignment rules and unit mapping, log replay ordering with duplicate rejection and restart point, torn-sector fixup rejection
- test file: `tests/test_tier_b_ops3.py`
- tests: 13
- red: b773586 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52886377194` (failure)
- green: 63f9238 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52887473098` (success)
- claims: 3
  - `test_tier_b_ops3.CompressionUnitRules.test_unit_size_is_cluster_size_shifted_by_the_compression_unit`
  - `test_tier_b_ops3.CompressionUnitRules.test_validate_accepts_runs_aligned_to_the_compression_unit`
  - `test_tier_b_ops3.CompressionUnitRules.test_validate_rejects_a_dense_run_not_aligned_to_the_unit`
  - `test_tier_b_ops3.CompressionUnitRules.test_validate_rejects_a_sparse_run_not_aligned_to_the_unit`
  - `test_tier_b_ops3.CompressionUnitRules.test_map_units_expands_runs_to_unit_granularity`
  - `test_tier_b_ops3.CompressionUnitRules.test_map_units_rejects_an_unaligned_run`
  - `test_tier_b_ops3.LogReplayRules.test_replay_orders_frames_by_log_sequence_number`
  - `test_tier_b_ops3.LogReplayRules.test_replay_rejects_a_duplicate_log_sequence_number`
  - `test_tier_b_ops3.LogReplayRules.test_restart_point_is_the_last_checkpoint_marker`
  - `test_tier_b_ops3.LogReplayRules.test_restart_point_is_zero_without_a_checkpoint_marker`
  - `test_tier_b_ops3.LogReplayRules.test_frames_since_a_checkpoint_returns_later_frames_only`
  - `test_tier_b_ops3.LogReplayRules.test_a_frame_shorter_than_the_header_is_rejected`
  - `test_tier_b_ops3.TornSectorRejection.test_torn_sector_tail_is_rejected_by_fixup`

## TIER-B-OPS-004

- statement: Tier B transitions: rename replaces the UTF-16LE file name and updates name_length; replay stops before the first frame with a mismatched checksum and drops later frames
- test file: `tests/test_tier_b_ops4.py`
- tests: 9
- red: 5abe10c `https://github.com/mjgil-gist/top-secret-1/actions/runs/52889213984` (failure)
- green: 10c1a99 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52890502141` (success)
- claims: 2
  - `test_tier_b_ops4.RenameTransitions.test_rename_replaces_the_name_and_updates_the_length`
  - `test_tier_b_ops4.RenameTransitions.test_rename_rejects_an_empty_name`
  - `test_tier_b_ops4.RenameTransitions.test_rename_rejects_a_name_longer_than_255_characters`
  - `test_tier_b_ops4.RenameTransitions.test_name_reads_the_declared_utf16_slice`
  - `test_tier_b_ops4.RenameTransitions.test_rename_keeps_the_header_fields_other_than_the_length`
  - `test_tier_b_ops4.CrashConsistencyReplay.test_verify_frame_accepts_a_frame_with_a_matching_checksum`
  - `test_tier_b_ops4.CrashConsistencyReplay.test_verify_frame_rejects_a_frame_with_a_bad_checksum`
  - `test_tier_b_ops4.CrashConsistencyReplay.test_replay_until_torn_stops_before_the_first_bad_frame`
  - `test_tier_b_ops4.CrashConsistencyReplay.test_replay_until_torn_applies_everything_when_all_frames_are_valid`

## TIER-C-DESCRIPTORS-001

- statement: Tier C descriptors: USN_RECORD (60 bytes), REPARSE_POINT (8 bytes), QUOTA_RECORD (28 bytes) with enumerated reasons/tags/flags and invariant checks
- test file: `tests/test_tier_c_descriptors.py`
- tests: 5
- red: e98bb5a `https://github.com/mjgil-gist/top-secret-1/actions/runs/52896952211` (failure)
- green: cab36bf `https://github.com/mjgil-gist/top-secret-1/actions/runs/52900957241` (success)
- claims: 40
  - `test_tier_c_descriptors.TierCDescriptors.test_usn_record_declared`
  - `test_tier_c_descriptors.TierCDescriptors.test_reparse_point_declared`
  - `test_tier_c_descriptors.TierCDescriptors.test_quota_record_declared`
  - `test_tier_c_descriptors.TierCDescriptors.test_enumerations_declared`
  - `test_tier_c_descriptors.TierCDescriptors.test_fixtures_pass_invariant_tool`

## TIER-C-FEATURES-001

- statement: Tier C feature descriptors: SECURITY_DESCRIPTOR (16), TXF_TRANSACTION (24), EFS_HEADER (16), INTEGRITY_STREAM (16), DEDUP_CHUNK_RECORD (24) with enumerated fields and invariant checks
- test file: `tests/test_tier_c_features2.py`
- tests: 4
- red: 82329b8 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52908932921` (failure)
- green: 4e328f2 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52913157374` (success)
- claims: 52
  - `test_tier_c_features2.TierCFeatureDescriptors.test_structs_declared_with_expected_fields`
  - `test_tier_c_features2.TierCFeatureDescriptors.test_enums_declared`
  - `test_tier_c_features2.TierCFeatureDescriptors.test_fixtures_pass_invariant_tool`
  - `test_tier_c_features2.TierCFeatureDescriptors.test_roadmap_items_are_no_longer_missing`

## TIER-C-OPS-001

- statement: Tier C operational semantics: transaction outcome from replayed log frames, integrity-stream chunk checksums (CRC-32C / SHA-256), dedup chunk digest prefix matching, EFS boundary span and the version/build feature matrix
- test file: `tests/test_tier_c_ops.py`
- tests: 20
- red: 1f254ce `https://github.com/mjgil-gist/top-secret-1/actions/runs/52928315828` (failure)
- green: bbe5592 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52933386481` (success)
- claims: 4
  - `test_tier_c_ops.TransactionReplay.test_committed_transaction_outcome`
  - `test_tier_c_ops.TransactionReplay.test_rolled_back_transaction_outcome`
  - `test_tier_c_ops.TransactionReplay.test_active_transaction_has_no_closing_frame`
  - `test_tier_c_ops.TransactionReplay.test_outcome_ignores_frames_before_the_transaction_lsn`
  - `test_tier_c_ops.TransactionReplay.test_a_torn_frame_stops_the_replay_before_the_closing_frame`
  - `test_tier_c_ops.IntegrityStreams.test_crc32c_of_known_vector`
  - `test_tier_c_ops.IntegrityStreams.test_verify_chunks_accepts_matching_sha256_chunks`
  - `test_tier_c_ops.IntegrityStreams.test_verify_chunks_reports_a_mutated_payload`
  - `test_tier_c_ops.IntegrityStreams.test_verify_rejects_a_payload_length_mismatch`
  - `test_tier_c_ops.IntegrityStreams.test_checksum_type_none_produces_no_chunks_and_no_findings`
  - `test_tier_c_ops.DedupChunks.test_sha256_chunk_hash_matches_the_digest_prefix`
  - `test_tier_c_ops.DedupChunks.test_a_different_chunk_does_not_match`
  - `test_tier_c_ops.DedupChunks.test_sha1_algorithm_is_honoured`
  - `test_tier_c_ops.DedupChunks.test_unknown_hash_algorithm_is_reported`
  - `test_tier_c_ops.EfsBoundary.test_boundary_span_starts_after_the_header`
  - `test_tier_c_ops.EfsBoundary.test_span_rejects_an_unaligned_data_length`
  - `test_tier_c_ops.EfsBoundary.test_span_rejects_a_wrong_marker`
  - `test_tier_c_ops.VersionMatrix.test_matrix_declares_tiers_for_supported_versions`
  - `test_tier_c_ops.VersionMatrix.test_supports_lookup`
  - `test_tier_c_ops.VersionMatrix.test_requires_rejects_an_unsupported_feature`

## TIER-C-OPS-002

- statement: Tier C operational depth: replay applies committed transactions in LSN order (skipping rolled-back/active, stopping at torn frames, rejecting duplicate ids) and the USN journal enforces increasing sequence numbers with file-reference/reason filtering and retention truncation
- test file: `tests/test_tier_c_ops2.py`
- tests: 11
- red: a8ae972 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52941657957` (failure)
- green: a40789b `https://github.com/mjgil-gist/top-secret-1/actions/runs/52945036432` (success)
- claims: 2
  - `test_tier_c_ops2.ReplayApplication.test_committed_transactions_are_applied_in_lsn_order`
  - `test_tier_c_ops2.ReplayApplication.test_rolled_back_transactions_are_skipped`
  - `test_tier_c_ops2.ReplayApplication.test_active_transactions_are_not_applied`
  - `test_tier_c_ops2.ReplayApplication.test_a_torn_frame_prevents_later_transactions_from_applying`
  - `test_tier_c_ops2.ReplayApplication.test_duplicate_transaction_ids_are_rejected`
  - `test_tier_c_ops2.UsnJournalOps.test_append_requires_a_strictly_increasing_usn`
  - `test_tier_c_ops2.UsnJournalOps.test_by_file_reference_returns_only_matching_records`
  - `test_tier_c_ops2.UsnJournalOps.test_reason_filter_selects_file_create_records`
  - `test_tier_c_ops2.UsnJournalOps.test_truncate_drops_records_below_the_retention_usn`
  - `test_tier_c_ops2.UsnJournalOps.test_a_record_with_a_bad_length_is_rejected`
  - `test_tier_c_ops2.StructConstants.test_usn_record_offsets_match_the_schema`

## TIER-C-OPS-003

- statement: Tier C: LOG_RECORD_PAYLOAD redo record grammar and application (write payload / zero range with crc and bounds checks), integrity failure policy verdict, EFS boundary walk and build->version table
- test file: `tests/test_tier_c_ops3.py`
- tests: 15
- red: 9ecfffb `https://github.com/mjgil-gist/top-secret-1/actions/runs/52947191219` (failure)
- green: c78fe64 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52952359525` (success)
- claims: 15
  - `test_tier_c_ops3.LogRecordPayloadGrammar.test_struct_declared_with_expected_fields`
  - `test_tier_c_ops3.LogRecordPayloadGrammar.test_op_kind_is_enumerated`
  - `test_tier_c_ops3.LogRecordPayloadGrammar.test_fixture_passes_invariant_tool`
  - `test_tier_c_ops3.LogRedoApplication.test_write_payload_overwrites_the_target_range`
  - `test_tier_c_ops3.LogRedoApplication.test_zero_payload_zeroes_the_target_range`
  - `test_tier_c_ops3.LogRedoApplication.test_payload_length_mismatch_is_rejected`
  - `test_tier_c_ops3.LogRedoApplication.test_out_of_bounds_range_is_rejected`
  - `test_tier_c_ops3.LogRedoApplication.test_bad_crc_is_rejected`
  - `test_tier_c_ops3.LogRedoApplication.test_apply_sequence_applies_records_in_transaction_order`
  - `test_tier_c_ops3.IntegrityFailurePolicy.test_policy_reports_reject_on_a_checksum_mismatch`
  - `test_tier_c_ops3.EfsBoundaryWalk.test_walk_returns_the_encrypted_span_bytes`
  - `test_tier_c_ops3.EfsBoundaryWalk.test_walk_rejects_a_record_shorter_than_the_span`
  - `test_tier_c_ops3.BuildTable.test_build_status_map_resolves_a_build_to_its_version`
  - `test_tier_c_ops3.BuildTable.test_unknown_build_is_not_resolved`
  - `test_tier_c_ops3.BuildTable.test_every_build_entry_declares_a_version_in_the_matrix`

## TIER-C-OPS-004

- statement: Tier C operations: quota charge/credit/enforce and usage ratio on QUOTA_RECORD, reparse point target and symlink check on REPARSE_POINT, USN journal serialization round-trip and atomic redo application
- test file: `tests/test_tier_c_ops4.py`
- tests: 14
- red: b818e8a `https://github.com/mjgil-gist/top-secret-1/actions/runs/52956325887` (failure)
- green: efa8d45 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52959988804` (success)
- claims: 4
  - `test_tier_c_ops4.QuotaEnforcement.test_charge_within_limit_updates_quota_used`
  - `test_tier_c_ops4.QuotaEnforcement.test_charge_over_limit_is_denied_and_leaves_the_record_unchanged`
  - `test_tier_c_ops4.QuotaEnforcement.test_credit_releases_usage_never_below_zero`
  - `test_tier_c_ops4.QuotaEnforcement.test_exceeded_flag_is_set_when_a_charge_crosses_the_limit`
  - `test_tier_c_ops4.QuotaEnforcement.test_usage_ratio_and_limit_checks`
  - `test_tier_c_ops4.ReparsePointTargets.test_target_returns_the_declared_reparse_data`
  - `test_tier_c_ops4.ReparsePointTargets.test_target_rejects_a_short_record`
  - `test_tier_c_ops4.ReparsePointTargets.test_is_symlink_matches_the_symbolic_link_tag`
  - `test_tier_c_ops4.ReparsePointTargets.test_reserved_bytes_must_be_zero`
  - `test_tier_c_ops4.UsnJournalPersistence.test_journal_round_trips_through_bytes`
  - `test_tier_c_ops4.UsnJournalPersistence.test_journal_loader_rejects_a_truncated_buffer`
  - `test_tier_c_ops4.UsnJournalPersistence.test_restored_journal_still_enforces_increasing_usn`
  - `test_tier_c_ops4.AtomicRedoApplication.test_apply_atomic_returns_the_result_of_every_record`
  - `test_tier_c_ops4.AtomicRedoApplication.test_apply_atomic_leaves_the_target_unchanged_on_failure`

## TIER-C-OPS-005

- statement: Tier C depth: redo application keeps an undo history that rolls the target back to its original bytes, a quota cycle charges to the limit and recharges after a credit, the EFS record enforcement accepts exact span ends and rejects short or trailing bytes, and a chunk store dedups identical chunks while keeping near-miss chunks separate
- test file: `tests/test_tier_c_ops5.py`
- tests: 14
- red: aa9ab8f `https://github.com/mjgil-gist/top-secret-1/actions/runs/52993962104` (failure)
- green: c1b4543 `https://github.com/mjgil-gist/top-secret-1/actions/runs/52999849494` (success)
- claims: 4
  - `test_tier_c_ops5.UndoHistory.test_apply_with_undo_returns_the_applied_target`
  - `test_tier_c_ops5.UndoHistory.test_rollback_restores_the_original_target`
  - `test_tier_c_ops5.UndoHistory.test_rollback_restores_after_a_zero_range_record`
  - `test_tier_c_ops5.UndoHistory.test_apply_with_undo_history_has_one_entry_per_record`
  - `test_tier_c_ops5.QuotaCycle.test_a_full_cycle_charges_refuses_credits_and_recharges`
  - `test_tier_c_ops5.QuotaCycle.test_exceeded_flag_is_set_when_refused`
  - `test_tier_c_ops5.QuotaCycle.test_credit_after_refusal_restores_room`
  - `test_tier_c_ops5.EfsEnforcement.test_enforce_accepts_a_record_ending_at_the_span`
  - `test_tier_c_ops5.EfsEnforcement.test_enforce_rejects_trailing_bytes`
  - `test_tier_c_ops5.EfsEnforcement.test_enforce_rejects_a_short_record`
  - `test_tier_c_ops5.ChunkStoreTests.test_put_returns_the_same_record_for_identical_chunks`
  - `test_tier_c_ops5.ChunkStoreTests.test_lookup_finds_stored_chunks`
  - `test_tier_c_ops5.ChunkStoreTests.test_near_miss_chunks_get_separate_records`
  - `test_tier_c_ops5.ChunkStoreTests.test_store_length_reflects_unique_chunks`

## TIER-C-OPS-006

- statement: Tier C depth 2: replayed commits apply their redo payloads in LSN order and a failing payload rolls the target back, journal compaction drops records below a retention USN, an integrity record walk rejects tampered or short records, and the strict dashboard checks the TDD evidence index is current
- test file: `tests/test_tier_c_ops6.py`
- tests: 12
- red: 2f70359 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53001932119` (failure)
- green: 194b2b2 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53005436104` (success)
- claims: 3
  - `test_tier_c_ops6.LogApplyWithPayloads.test_committed_payload_is_applied_to_the_target`
  - `test_tier_c_ops6.LogApplyWithPayloads.test_rolled_back_payload_is_not_applied`
  - `test_tier_c_ops6.LogApplyWithPayloads.test_a_failing_payload_rolls_the_target_back`
  - `test_tier_c_ops6.LogApplyWithPayloads.test_two_committed_transactions_apply_in_lsn_order`
  - `test_tier_c_ops6.JournalCompaction.test_compact_drops_records_below_the_retention_and_keeps_the_rest`
  - `test_tier_c_ops6.JournalCompaction.test_compact_keeps_the_journal_able_to_accept_later_records`
  - `test_tier_c_ops6.JournalCompaction.test_compact_with_a_retention_above_all_records_empties_the_journal`
  - `test_tier_c_ops6.IntegrityPropagation.test_walk_accepts_a_clean_record_and_returns_the_payload`
  - `test_tier_c_ops6.IntegrityPropagation.test_walk_rejects_a_tampered_payload`
  - `test_tier_c_ops6.IntegrityPropagation.test_walk_rejects_a_record_shorter_than_the_declared_checksums`
  - `test_tier_c_ops6.StrictDocumentCheck.test_strict_reports_a_stale_tdd_document`
  - `test_tier_c_ops6.StrictDocumentCheck.test_strict_is_clean_on_the_repository`

## TIER-C-OPS-007

- statement: Tier C depth 3: security descriptor validation (offsets in record, enumerated control, non-zero SDS id, SDS table lookup), TxF state machine (state/outcome consistency, active-only transitions), reparse resolve (symlink target, mount point none, trailing bytes rejected), version matrix resolve by version/build
- test file: `tests/test_tier_c_ops7.py`
- tests: 18
- red: 763babe `https://github.com/mjgil-gist/top-secret-1/actions/runs/53009290667` (failure)
- green: 51f4306 `https://github.com/mjgil-gist/top-secret-1/actions/runs/53015046643` (success)
- claims: 4
  - `test_tier_c_ops7.SecureMetadataOps.test_validate_accepts_a_well_formed_descriptor`
  - `test_tier_c_ops7.SecureMetadataOps.test_validate_rejects_an_offset_past_the_record`
  - `test_tier_c_ops7.SecureMetadataOps.test_validate_rejects_an_owner_that_overlaps_the_header`
  - `test_tier_c_ops7.SecureMetadataOps.test_validate_rejects_an_unknown_control_value`
  - `test_tier_c_ops7.SecureMetadataOps.test_validate_rejects_a_zero_sds_id`
  - `test_tier_c_ops7.SecureMetadataOps.test_sds_table_lookup_returns_the_descriptor_by_id`
  - `test_tier_c_ops7.TxfStateMachine.test_a_committed_outcome_matches_the_committed_state`
  - `test_tier_c_ops7.TxfStateMachine.test_a_state_outcome_mismatch_is_reported`
  - `test_tier_c_ops7.TxfStateMachine.test_active_state_with_active_outcome_is_consistent`
  - `test_tier_c_ops7.TxfStateMachine.test_rolled_back_state_requires_the_rolled_back_outcome`
  - `test_tier_c_ops7.TxfStateMachine.test_a_zero_isolation_level_is_serializable_and_accepted`
  - `test_tier_c_ops7.TxfStateMachine.test_transition_matrix_allows_only_active_to_committed_or_rolled_back`
  - `test_tier_c_ops7.ReparseResolve.test_resolve_returns_the_target_of_a_symlink`
  - `test_tier_c_ops7.ReparseResolve.test_resolve_returns_none_for_a_mount_point`
  - `test_tier_c_ops7.ReparseResolve.test_resolve_rejects_a_trailing_byte_record`
  - `test_tier_c_ops7.VersionResolution.test_resolve_returns_the_features_of_a_declared_version`
  - `test_tier_c_ops7.VersionResolution.test_resolve_returns_an_empty_tuple_for_an_undeclared_version`
  - `test_tier_c_ops7.VersionResolution.test_resolve_by_build_uses_the_build_table`

## TIER-C-OPS-008

- statement: Tier C depth 4: end-to-end logged transaction application (committed redo records applied, torn tail rolls the target back, record counts reported), USN journal restart continuing strictly after persisted records, and the security descriptor validation gate
- test file: `tests/test_tier_c_ops8.py`
- tests: 9
- red: 527b36f `https://github.com/mjgil-gist/top-secret-1/actions/runs/53017333508` (failure)
- green: 7144e6e `https://github.com/mjgil-gist/top-secret-1/actions/runs/53020864456` (success)
- claims: 3
  - `test_tier_c_ops8.EndToEndTransaction.test_committed_transaction_rewrites_the_target`
  - `test_tier_c_ops8.EndToEndTransaction.test_rolled_back_transaction_keeps_the_original_target`
  - `test_tier_c_ops8.EndToEndTransaction.test_a_torn_final_frame_rolls_back_the_partial_apply`
  - `test_tier_c_ops8.EndToEndTransaction.test_result_carries_the_applied_record_count`
  - `test_tier_c_ops8.JournalRestart.test_a_restarted_journal_continues_after_the_persisted_records`
  - `test_tier_c_ops8.JournalRestart.test_restart_rejects_a_record_below_the_last_persisted_usn`
  - `test_tier_c_ops8.JournalRestart.test_restart_keeps_the_journal_serializable_again`
  - `test_tier_c_ops8.DescriptorGate.test_validate_reports_nothing_for_a_valid_descriptor`
  - `test_tier_c_ops8.DescriptorGate.test_validate_flags_an_offset_pointing_past_the_record`
