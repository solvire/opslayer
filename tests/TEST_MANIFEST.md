# opslayer Test Manifest

> Maintained by hand alongside the tests (kidecon convention). Update this
> file whenever tests change - AGENTS.md requires it. Run with:
> `python -m pytest tests/ -v --tb=short` (single domain:
> `python -m pytest tests/test_deploy.py -v`).

## Coverage rule

ALL business logic is covered by **functional tests**. The operations layer
(`src/opslayer/operations/`) is the test surface: tests stub external tools
at the runner/client boundary (kubectl, argocd, restic, sops, boto3) using
monkeypatch -- never make real network calls.

## Test stubbing strategy

- **runners.py**: Tests either run real subprocesses against stub scripts
  (test_runners.py) or monkeypatch runner functions with `StubRunner`/
  `StubKubectl`/`StubArgocd` (operation tests).
- **events.py**: `record` is monkeypatched with a `fake_record` that appends
  to an in-memory list; `_EVENT_ROOT` is pointed at `tmp_path`.
- **config.py**: `_ENV_FILE` is monkeypatched to a `tmp_path` `.env` so tests
  never touch the real repo-root `.env`.
- **boto3 (S3)**: `S3Store._client` is replaced with a `StubS3Client`.
- **CLI transport**: `typer.testing.CliRunner` invokes the app in-process;
  operations are monkeypatched to return canned dicts.
- **MCP transport**: `fastmcp` tool functions are tested by monkeypatching
  the underlying `operations.*` calls.

## Layout

```
tests/
    conftest.py          # Shared fixtures: isolated_env, env_file,
                         #   recorded_events, stub_runner, stub_kubectl,
                         #   stub_ssh, stub_argocd
    framework/
        __init__.py      # Package marker
        fakes.py         # StubRunner, StubKubectl, StubArgocd, StubRestic
    test_smoke.py        # CLI --help smoke test (subprocess)
    test_config.py       # Config .env write semantics, load, field_names
    test_secrets.py      # sops encrypt/decrypt/status operations
    test_events.py       # Append-only event log: record, tail, file I/O
    test_runners.py      # Subprocess wrappers: run, ssh, kubectl, argocd,
                         #   restic, upsc, remote_write, remote_systemctl
    test_cli.py          # CLI transport: command routing, --json output,
                         #   all subcommand groups
    test_mcp_server.py   # MCP server tool delegation to operations
    test_cluster.py      # Node lifecycle: cordon, uncordon, drain
    test_deploy.py       # ArgoCD sync, rollback, history, status
    test_maintenance.py  # Backup, snapshots, restore_check
    test_nut.py          # UPS status parsing, flags, compact output
    test_networking.py   # Route53 DNS: registry, list zones/records,
                         #   upsert, delete, type inference
    test_tunnel.py       # FRP tunnel: provider, TOML rendering,
                         #   multi-route merge, config-hash
    test_monitor_deploy.py # Monitoring deploy, templates, probe,
                           #   bootstrap, beszel_sync
    test_s3.py           # S3 put/get/ls/rm/sync/presign, CLI+ MCP transport
```

## Manifest

## tests/test_smoke.py -- 1 test

| # | Test Name | Description |
|---|---|---|
| 1 | test_cli_help | CLI --help prints "Control layer" and exits 0. |

## tests/test_config.py -- 5 tests

| # | Test Name | Description |
|---|---|---|
| 1 | test_config_writes_env_file | set_value writes the correct OPSLAYER_* key to .env. |
| 2 | test_config_unset_removes_key | unset_value removes the matching line from .env. |
| 3 | test_config_load_reads_from_env | Config.load() reads OPSLAYER_* env vars into attributes. |
| 4 | test_config_unknown_key_raises | set_value with an unknown key raises ValueError. |
| 5 | test_config_field_names | field_names() returns the Config dataclass field names. |

## tests/test_secrets.py -- 6 tests

| # | Test Name | Description |
|---|---|---|
| 1 | test_encrypt_file_calls_sops | encrypt_file runs sops --encrypt --in-place. |
| 2 | test_encrypt_file_not_in_place_raises | encrypt_file with in_place=False raises NotImplementedError. |
| 3 | test_decrypt_file_calls_sops | decrypt_file runs sops --decrypt and returns the secret. |
| 4 | test_decrypt_file_to_file_raises | decrypt_file with to_stdout=False raises ValueError. |
| 5 | test_status_detects_encrypted | status detects sops-encrypted vs plain files. |
| 6 | test_status_skips_missing_paths | status silently skips nonexistent files. |

## tests/test_events.py -- 7 tests

| # | Test Name | Description |
|---|---|---|
| 1 | test_record_returns_entry | record() returns a dict with event/target/result/ts/host. |
| 2 | test_record_writes_to_log_file | record() writes a JSON line to the event log file. |
| 3 | test_record_appends_multiple_entries | Multiple records append distinct lines. |
| 4 | test_record_default_detail_is_empty_dict | detail defaults to {} when omitted. |
| 5 | test_tail_returns_empty_when_no_log | tail() returns [] when the log file does not exist. |
| 6 | test_tail_returns_entries | tail() reads entries from the log file. |
| 7 | test_tail_respects_limit | tail(3) returns the last 3 of 10 entries. |
| 8 | test_tail_creates_parent_dirs | record creates parent directories for the log file. |

## tests/test_runners.py -- 12 tests

| # | Test Name | Description |
|---|---|---|
| 1 | test_run_finds_binary_and_invokes | run() finds the binary by PATH and returns stdout. |
| 2 | test_run_raises_op_error_on_missing_binary | run() raises OpError when the binary is not found. |
| 3 | test_run_raises_op_error_on_nonzero_exit | run() raises OpError on nonzero exit with stderr. |
| 4 | test_run_passes_input_via_stdin | run() sends input to the process stdin. |
| 5 | test_run_with_check_false_returns_output_on_failure | check=False returns stdout even on nonzero exit. |
| 6 | test_run_respects_timeout | run() raises TimeoutExpired when the process exceeds timeout. |
| 7 | test_kubectl_delegates_to_run | kubectl() delegates to run() with correct args. |
| 8 | test_argocd_delegates_with_longer_timeout | argocd() delegates with 120s timeout. |
| 9 | test_restic_delegates_with_hour_timeout | restic() delegates with 3600s timeout. |
| 10 | test_upsc_delegates | upsc() delegates with 15s timeout. |
| 11 | test_ssh_constructs_command | ssh() builds the correct ssh args. |
| 12 | test_remote_status_returns_tuple | remote_status() returns (returncode, stdout). |
| 13 | test_remote_write_pipes_content | remote_write() pipes stdin to sudo tee. |
| 14 | test_remote_systemctl_constructs_command | remote_systemctl() builds the correct systemctl command. |

## tests/test_cli.py -- 20 tests

| # | Test Name | Description |
|---|---|---|
| 1 | test_cli_help | --help returns 0 with usage text. |
| 2 | test_cli_json_flag | --json flag is accepted. |
| 3 | test_cli_deploy_sync | deploy sync routes to operations.deploy.sync with wait=True. |
| 4 | test_cli_deploy_sync_no_wait | deploy sync --no-wait passes wait=False. |
| 5 | test_cli_deploy_rollback | deploy rollback routes to operations.deploy.rollback. |
| 6 | test_cli_deploy_history | deploy history routes to operations.deploy.history. |
| 7 | test_cli_cluster_cordon | cluster cordon routes to operations.cluster.cordon. |
| 8 | test_cli_cluster_uncordon | cluster uncordon routes to operations.cluster.uncordon. |
| 9 | test_cli_cluster_drain | cluster drain routes to operations.cluster.drain. |
| 10 | test_cli_maintenance_backup | maintenance backup routes to operations.maintenance.backup. |
| 11 | test_cli_maintenance_snapshots | maintenance snapshots routes with --limit. |
| 12 | test_cli_maintenance_restore_check | maintenance restore-check routes to restore_check. |
| 13 | test_cli_events_tail | events tail routes to tail(). |
| 14 | test_cli_events_tail_limit | events tail --limit passes the limit. |
| 15 | test_cli_nut_status | nut status routes to operations.nut.compact. |
| 16 | test_cli_nut_details | nut details routes to operations.nut.status. |
| 17 | test_cli_nut_get | nut get routes to operations.nut.get. |
| 18 | test_cli_json_output_deploy | --json deploy sync outputs parseable JSON. |
| 19 | test_cli_json_output_cluster | --json cluster cordon outputs parseable JSON. |

## tests/test_mcp_server.py -- 15 tests

| # | Test Name | Description |
|---|---|---|
| 1 | test_nut_status_tool | nut_status tool returns UPS status. |
| 2 | test_deploy_sync_tool | deploy_sync tool passes wait param. |
| 3 | test_deploy_rollback_tool | deploy_rollback tool passes revision. |
| 4 | test_deploy_history_tool | deploy_history tool returns history. |
| 5 | test_monitor_nodes_tool | monitor_nodes tool returns nodes. |
| 6 | test_monitor_pods_tool | monitor_pods tool passes namespace. |
| 7 | test_monitor_deploy_tool | monitor_deploy tool passes stack. |
| 8 | test_cluster_tools_delegate | cluster cordon/uncordon/drain tools all delegate. |
| 9 | test_maintenance_tools_delegate | maintenance backup/restore_check tools delegate. |
| 10 | test_s3_tools_delegate | S3 put/get/ls/rm/sync/presign tools all delegate. |
| 11 | test_network_tools_delegate | DNS and ingress tools delegate. |
| 12 | test_tunnel_tools_delegate | Tunnel upsert/list/delete/status/verify tools delegate. |
| 13 | test_opslayer_events_tool | events tool returns audit tail. |
| 14 | test_opslayer_config_tool | config tool returns effective config. |

## tests/test_cluster.py -- 4 tests

| # | Test Name | Description |
|---|---|---|
| 1 | test_cordon_calls_kubectl | cordon runs kubectl cordon and records event. |
| 2 | test_uncordon_calls_kubectl | uncordon runs kubectl uncordon and records event. |
| 3 | test_drain_calls_kubectl_with_defaults | drain runs kubectl drain with --delete-emptydir-data and --ignore-daemonsets. |
| 4 | test_drain_without_ignore_daemonsets | drain without ignore_daemonsets omits the flag. |

## tests/test_deploy.py -- 5 tests

| # | Test Name | Description |
|---|---|---|
| 1 | test_sync_calls_argocd_with_wait | sync runs argocd app sync --wait. |
| 2 | test_sync_without_wait | sync without wait omits --wait. |
| 3 | test_rollback_calls_argocd | rollback runs argocd app rollback with revision. |
| 4 | test_history_calls_argocd | history runs argocd app history. |
| 5 | test_status_calls_argocd | status runs argocd app get -o json. |

## tests/test_maintenance.py -- 5 tests

| # | Test Name | Description |
|---|---|---|
| 1 | test_backup_calls_restic | backup runs restic backup with configured root. |
| 2 | test_backup_with_tags | backup passes --tag args for each tag. |
| 3 | test_snapshots_calls_restic | snapshots runs restic snapshots --latest N. |
| 4 | test_snapshots_default_limit | snapshots defaults to --latest 10. |
| 5 | test_restore_check_calls_restic | restore_check runs restic restore. |

## tests/test_nut.py -- 4 tests

| # | Test Name | Description |
|---|---|---|
| 1 | test_status_parses_upsc_output | status parser reads upsc key: value lines. |
| 2 | test_status_flags_online_on_battery | is_online flags are set from UPS status. |
| 3 | test_compact_summarizes | compact() returns a summarized view. |

## tests/test_networking.py -- 12 tests

| # | Test Name | Description |
|---|---|---|
| 1 | test_dns_list_records | dns_list lists Route53 records. |
| 2 | test_dns_list_zones | dns_zones lists hosted zones. |
| 3 | test_dns_upsert | dns_upsert creates or updates records. |
| 4 | test_dns_delete | dns_delete removes a record. |
| 5 | test_dns_type_inference | Record type is inferred from value format. |

## tests/test_tunnel.py -- 10 tests

| # | Test Name | Description |
|---|---|---|
| 1 | test_frp_provider_config_hash | frp provider generates a deterministic config hash. |
| 2 | test_toml_rendering | frp TOML template renders correctly. |
| 3 | test_multi_route_merge | Multiple routes merge without duplication. |

## tests/test_monitor_deploy.py -- 13 tests

| # | Test Name | Description |
|---|---|---|
| 1 | test_bootstrap_gatus | Bootstrap installs gatus binary. |
| 2 | test_bootstrap_all | Bootstrap installs all monitoring components. |
| 3 | test_deploy_gatus_template | deploy renders the gatus template. |
| 4 | test_probe_checks_target | probe validates the target box. |
| 5 | test_beszel_sync_wires_agent | beszel_sync creates user, mints token, writes agent.env. |

## tests/test_s3.py -- 15 tests

| # | Test Name | Description |
|---|---|---|
| 1 | test_config_exposes_s3_keys | s3_bucket and aws_region are in WRITABLE_KEYS. |
| 2 | test_config_set_writes_s3_env_names | set_value writes OPSLAYER_S3_BUCKET and OPSLAYER_AWS_REGION. |
| 3 | test_config_load_reads_s3_env | Config.load() reads S3 env vars. |
| 4 | test_client_is_lazy_and_uses_configured_region | S3Store.client is lazy and uses configured region. |
| 5 | test_put_defaults_key_to_basename | put defaults key to filename basename. |
| 6 | test_put_explicit_key | put accepts an explicit key. |
| 7 | test_put_missing_file_records_error | put records an error for missing files. |
| 8 | test_get_downloads_object | get downloads and writes the object. |
| 9 | test_get_records_error | get records an error on download failure. |
| 10 | test_ls_paginates | ls paginates through list_objects_v2. |
| 11 | test_ls_records_error | ls records an error on list failure. |
| 12 | test_rm_deletes_object | rm deletes the object and records the event. |
| 13 | test_sync_uploads_changed_and_skips_unchanged | sync uploads changed files; skips identical ones. |
| 14 | test_sync_delete_removes_missing_remote_keys | sync --delete removes remote keys missing locally. |
| 15 | test_sync_missing_directory_records_error | sync records an error for missing directories. |
| 16 | test_presign_returns_url | presign generates a presigned URL. |
| 17 | test_unset_bucket_guard | Operations without a configured bucket raise RuntimeError. |
| 18 | test_module_facades_delegate_to_store | Module-level functions delegate to S3Store. |
| 19 | test_cli_s3_command | CLI routes S3 commands to operations. |
| 20 | test_mcp_s3_tools | MCP S3 tools delegate to operations. |